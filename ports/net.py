"""Сеть: файлы выпусков кусками, их суммы и вопросы к GitHub. Токен уходит только в API и никогда — за файлами."""
import hashlib
import http.client
import json
import time
import urllib.parse

AGENT = "switch-ports"
TRIES = 6
BLOCK = 256 << 10


class Refused(Exception):
    """Ответ не тот, что нужен: другой файл, другой размер, отказ сервера."""


class NoKey(Exception):
    """GitHub не принял ключ. Не отказ на вопрос: ни на один другой он тоже не ответит."""


class Gone(Refused):
    """Файла нет."""


class Heavy(Refused):
    """GitHub не успел ответить или бросил на середине: вопрос слишком велик, спрашивать надо о меньшем."""


class Limited(Refused):
    """GitHub просит ждать дольше, чем мы готовы."""


def _nap(n):
    time.sleep(min(2 ** n, 30))


def _ask(url, headers, method="GET", body=None, link=None):
    """Один вопрос серверу. link — соединение, оставшееся от прошлого вопроса ему же."""
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" and u.hostname != "127.0.0.1":       # свой сервер проверок — единственное исключение
        raise Refused("только https: " + url)
    path = urllib.parse.quote(u.path, safe="/%:@!$&'()*+,;=~") + ("?" + u.query if u.query else "")

    def go(c):
        c.request(method, path or "/", body, {"User-Agent": AGENT, "Accept-Encoding": "identity", **headers})
        r = c.getresponse()
        r.link = c              # пока читают ответ, соединение должно жить
        return r
    if link:
        try:
            return go(link)
        except (OSError, http.client.HTTPException):            # сервер уже ушёл — подключимся заново
            link.close()
    return go((http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection)(u.hostname, u.port, timeout=60))


class _Way:
    """Дорога к файлу: ссылка выпуска переадресует на раздачу, адрес которой живёт около часа."""

    def __init__(self, url):
        self.url, self.real, self.idle = url, None, (None, None)

    def rest(self, r):
        """Ответ прочитан до конца: соединение ещё пригодится."""
        self.close()
        if r.will_close:
            r.link.close()
        else:
            self.idle = (urllib.parse.urlsplit(self.real).netloc, r.link)

    def close(self):
        if self.idle[1]:
            self.idle[1].close()
        self.idle = (None, None)

    def _link(self, url):
        """Свободное соединение, если оно ведёт туда же."""
        host, link = self.idle
        if host != urllib.parse.urlsplit(url).netloc:
            return None
        self.idle = (None, None)
        return link

    def open(self, at):
        url = self.real or self.url
        for _ in range(6):
            r = _ask(url, {"Range": "bytes=%d-%s" % at} if at else {}, link=self._link(url))
            if r.status not in (301, 302, 303, 307, 308):
                break
            url = urllib.parse.urljoin(url, r.getheader("Location") or "")
            r.link.close()
        if r.status in (200, 206):
            self.real = url
            return r
        r.link.close()
        if self.real:           # адрес раздачи устарел — спросить ссылку заново
            self.real = None
            raise OSError("ответ %d" % r.status)
        if r.status in (404, 410):
            raise Gone(self.url)
        if r.status in (429, 500, 502, 503, 504):
            raise OSError("ответ %d" % r.status)
        raise Refused("ответ %d: %s" % (r.status, self.url))


class Far:
    """Файл из сети: f(откуда, сколько) -> bytes. Кто читает подряд, тот со второго куска читает из одного открытого соединения."""

    def __init__(self, url, size, pause=_nap):
        self.way, self.size, self.pause = _Way(url), size, pause
        self.flow, self.next = None, 0

    def __len__(self):
        return self.size

    def __call__(self, at, n):
        n = max(0, min(n, self.size - at))
        if not n:
            return b""
        for turn in range(TRIES):
            try:
                got = self._take(at, n)
                if len(got) == n:
                    self.next = at + n
                    return got
            except (OSError, http.client.HTTPException):
                pass
            self.close()
            if turn + 1 < TRIES:
                self.pause(turn)
        raise Refused("связь рвётся: " + self.way.url)

    def _take(self, at, n):
        if self.flow and at == self.next:
            return self.flow.read(n)
        self._drop()
        go_on = at and at == self.next
        r = self.way.open((at, "" if go_on else at + n - 1))
        if r.status != 206 and not (at == 0 and n == self.size):
            r.link.close()
            raise Refused("сервер не отдаёт куски: " + self.way.url)
        if go_on:
            self.flow = r
            return r.read(n)
        try:
            data = r.read()
        except Exception:
            r.link.close()
            raise
        self.way.rest(r)
        return data

    def close(self):
        """Бросить начатое чтение подряд и свободное соединение."""
        self._drop()
        self.way.close()

    def _drop(self):
        if self.flow:
            self.flow.link.close()
            self.flow = None


def digest(url, size, pause=_nap, look=None):
    """sha256 всего файла; оборвалось — дальше с того же места. look(кусок) — подсмотреть данные по дороге."""
    way, sha, have, dry = _Way(url), hashlib.sha256(), 0, 0
    while True:
        was = have
        try:
            r = way.open((have, "") if have else None)
            try:
                total = int((r.getheader("Content-Range") or "/0").rsplit("/", 1)[1]) if r.status == 206 else int(r.getheader("Content-Length") or 0)
                if total != size:
                    raise Refused("размер %d вместо %d: %s" % (total, size, url))
                if have and r.status == 200:
                    sha, have = hashlib.sha256(), 0
                while True:
                    part = r.read(BLOCK)
                    if not part:
                        break
                    sha.update(part)
                    have += len(part)
                    if look:
                        look(part)
            finally:
                r.link.close()
        except (OSError, http.client.HTTPException):
            pass
        if have == size:
            return sha.hexdigest()
        dry = 0 if have > was else dry + 1
        if dry >= TRIES:
            raise Refused("связь рвётся: " + url)
        pause(dry)


def whole(url, size, pause=_nap):
    """Небольшой файл целиком."""
    parts = []
    digest(url, size, pause, parts.append)
    data = b"".join(parts)
    return data[-size:] if size else b""         # начинали сначала — в хвосте последняя, полная копия


def page(url, most, pause=_nap):
    """Небольшой ответ, чей размер заранее неизвестен: не больше most байт."""
    way = _Way(url)
    for turn in range(TRIES):
        try:
            r = way.open(None)
            try:
                data = r.read(most + 1)
            finally:
                r.link.close()
            if len(data) > most:
                raise Refused("ответ больше %d байт: %s" % (most, url))
            return data
        except (OSError, http.client.HTTPException):
            if turn + 1 < TRIES:
                pause(turn)
    raise Refused("связь рвётся: " + url)


def _spent(answer):
    """GraphQL и о кончившемся лимите говорит ответом 200."""
    return isinstance(answer, dict) and any(e.get("type") == "RATE_LIMITED" or "rate limit" in str(e.get("message")).lower() for e in answer.get("errors") or [])


class Api:
    """GitHub. Кончился лимит — ждём, сколько он сказал, но не дольше patience секунд на вопрос."""

    def __init__(self, token, base="https://api.github.com", pause=time.sleep, clock=time.time, patience=3700):
        self.token, self.base, self.pause, self.clock, self.patience = token, base, pause, clock, patience
        self.asked = 0

    def _call(self, path, body=None):
        if not self.token:
            raise NoKey("нет ключа GitHub: переменная GITHUB_TOKEN пуста")
        headers = {"Authorization": "Bearer " + self.token, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        waited, late = 0, 0
        for turn in range(TRIES):
            wait = min(2 ** turn, 30)
            try:
                r = _ask(self.base + path, headers, "POST" if body is not None else "GET", body)
                try:
                    data = r.read()
                finally:
                    r.link.close()
                self.asked += 1
                if r.status == 200:
                    answer = json.loads(data)
                    if not _spent(answer):
                        return answer
                if r.status in (404, 410, 451):
                    return None
                if r.status == 401:
                    raise NoKey("GitHub не принял ключ из GITHUB_TOKEN")
                if r.status in (200, 403, 429):
                    if r.getheader("Retry-After"):
                        wait = int(r.getheader("Retry-After"))
                    elif r.getheader("X-RateLimit-Remaining") == "0":
                        wait = max(1, int(r.getheader("X-RateLimit-Reset")) - int(self.clock()) + 1)
                    elif r.status == 200 or b"rate limit" in data.lower():
                        wait = 60
                    else:
                        raise Refused("GitHub отказал: %s %s" % (path, data[:200].decode("utf-8", "replace")))
                elif r.status < 500:
                    raise Refused("GitHub ответил %d: %s %s" % (r.status, path, data[:200].decode("utf-8", "replace")))
                elif path == "/graphql":            # на ответ у него десять секунд
                    late += 1
                    if late > 1:
                        raise Heavy("GitHub не успел ответить: вопрос слишком велик")
            except (OSError, http.client.HTTPException, ValueError):
                pass
            waited += wait
            if waited > self.patience:
                raise Limited("GitHub просит ждать %d с: %s" % (wait, path))
            self.pause(wait)
        raise Refused("GitHub не отвечает: " + path)

    def get(self, path, **query):
        return self._call(path + ("?" + urllib.parse.urlencode(query) if query else ""))

    def graphql(self, query, **variables):
        r = self._call("/graphql", json.dumps({"query": query, "variables": variables}).encode())
        if any(e.get("type") == "RESOURCE_LIMITS_EXCEEDED" for e in (r or {}).get("errors") or []):
            raise Heavy("GitHub не ответил целиком: вопрос слишком велик")
        if not r or not r.get("data"):
            raise Refused("GitHub не понял вопроса: %s" % json.dumps((r or {}).get("errors"))[:300])
        return r["data"]
