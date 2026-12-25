"""Где искать порты: поиск GitHub, другие работы известных авторов, каталоги PortHub и Homebrew App Store, ссылки из других списков. Берём только репозитории, в чьих выпусках есть файл, похожий на наш."""
import datetime
import json
import re

from ports import net, pick

PORTHUB = "https://porthub-cache.atomiccat404.workers.dev/catalog"
STORE = "https://switch.cdn.fortheusers.org/repo.json"
WEEK = 7

CARD = """nameWithOwner createdAt isFork
releases(first: 6, orderBy: {field: CREATED_AT, direction: DESC}) { nodes { tagName isDraft isPrerelease publishedAt releaseAssets(first: 40) { nodes { name } } } }"""
SEARCH = """query($q: String!, $n: Int!, $after: String) { search(query: $q, type: REPOSITORY, first: $n, after: $after) {
repositoryCount pageInfo { hasNextPage endCursor } nodes { ... on Repository { %s } } } }""" % CARD
AUTHOR = """query($login: String!, $n: Int!, $after: String) { repositoryOwner(login: $login) {
repositories(first: $n, after: $after, ownerAffiliations: OWNER, privacy: PUBLIC) { pageInfo { hasNextPage endCursor } nodes { %s } } } }""" % CARD


def _ours(r):
    names = [a["name"] for rel in r["releases"]["nodes"] if not rel["isDraft"] for a in rel["releaseAssets"]["nodes"]]
    return bool(pick.switch_files(names) or pick.packages(names) or pick.closed_files(names))


def _pages(api, query, where, **v):
    """Все страницы ответа; where достаёт из него нужную часть."""
    after, first = None, None
    while True:
        try:
            part = where(api.graphql(query, after=after, **v))
        except net.Heavy:
            if v["n"] < 2:
                raise
            v["n"] //= 2
            continue
        if part is None:
            return
        yield part
        if not part["pageInfo"]["hasNextPage"]:
            return
        after = part["pageInfo"]["endCursor"]


def questions(lines, past, today):
    """(вопросы, заново ли всё). past — {full: когда спрашивали обо всём, last: когда в прошлый раз}: GitHub даёт тысячу вопросов в час, а обновляется за день немногое."""
    day = datetime.date.fromisoformat
    if not past or (today - day(past["full"])).days >= WEEK:
        return list(lines), True
    return ["%s pushed:>=%s" % (q, day(past["last"]) - datetime.timedelta(2)) for q in lines], False


def search(api, q, step=50, most=1000, since=datetime.date(2017, 1, 1), till=None):
    """{репозиторий: форк ли}. GitHub показывает не больше тысячи находок на вопрос, поэтому большой вопрос делим по дате создания."""
    out, todo = {}, [(since, till or datetime.date.today())]
    while todo:
        a, b = todo.pop()
        for i, part in enumerate(_pages(api, SEARCH, lambda d: d["search"], q="%s created:%s..%s" % (q, a, b), n=step)):
            if not i and part["repositoryCount"] > most and a < b:
                mid = a + (b - a) // 2
                todo += [(a, mid), (mid + datetime.timedelta(1), b)]
                break
            out.update((r["nameWithOwner"], r["isFork"]) for r in part["nodes"] if r and _ours(r))
    return out


def authors(api, logins, step=50):
    """Остальные репозитории тех, кто уже делал порты."""
    out = {}
    for login in logins:
        for part in _pages(api, AUTHOR, lambda d: (d["repositoryOwner"] or {}).get("repositories"), login=login, n=step):
            out.update((r["nameWithOwner"], r["isFork"]) for r in part["nodes"] if r and _ours(r))
    return out


KIND = {"Рекомпиляция": "recompilation", "Нативный порт": "native", "Декомпиляция": "decompilation", "Реимплементация": "reimplementation", "Фанатский порт": "fan"}
STATE = {"Играбельно": "playable", "Полноценный порт": "complete", "В разработке": "unfinished", "Заброшен": "abandoned", "Техническое демо": "demo"}
PLATFORM = {"Super Nintendo": "Super Nintendo", "Nintendo GameCube": "GameCube", "Nintendo Wii": "Wii", "Nintendo Wii U": "Wii U", "WEB": "Web"}


def porthub(url=PORTHUB):
    """Каталог PortHub: берём только адреса репозиториев, название игры и откуда она родом."""
    out = []
    for r in json.loads(net.page(url, 8 << 20)):
        repo = name(r.get("repo") or "")
        if not repo or r.get("published") is not True:
            continue
        p = r.get("platform") or ""
        out.append({"repo": repo, "kind": KIND.get(r.get("type"), ""), "state": STATE.get(r.get("status"), ""), "platform": PLATFORM.get(p, p.replace("Playstation", "PlayStation")), "title": (r.get("title") or "").strip()})
    return out


def store(url=STORE):
    """Homebrew App Store: {репозиторий строчными: [{name, category, title}]} — чтобы одна программа не стояла в HOME дважды."""
    out = {}
    for p in json.loads(net.page(url, 16 << 20)).get("packages") or []:
        repo = name(p.get("url") or "")
        if repo:
            out.setdefault(repo.lower(), []).append({"name": p["name"], "category": p["category"], "title": p["title"]})
    if not out:
        raise ValueError("в каталоге Homebrew App Store пусто")
    return out


SERVICE = set("topics orgs sponsors features search users settings marketplace apps login about collections trending explore notifications issues pulls contact site security enterprise readme".split())


def links(url):
    """Репозитории, на которые ссылается чужой список, каким бы он ни был: файл данных или страница. Кроме ссылок, ничего из него не берём."""
    out = {}
    for m in re.finditer(r'github\.com/([\w-]+)/([\w.-]+)|"repo"\s*:\s*"([\w-]+)/([\w.-]+)"', str(net.page(url, 8 << 20), "utf-8", "replace")):
        owner, repo = m[1] or m[3], re.sub(r"(?:\.git)?\.*$", "", m[2] or m[4])
        if repo and owner.lower() not in SERVICE:
            out.setdefault(("%s/%s" % (owner, repo)).lower(), "%s/%s" % (owner, repo))
    if not out:
        raise ValueError("ни одной ссылки на GitHub")
    return sorted(out.values(), key=str.lower)


def name(link):
    """владелец/репозиторий из ссылки на GitHub, иначе пусто."""
    m = re.match(r"https?://(?:www\.)?github\.com/([\w-]+)/([\w.-]+)", link.strip(), re.I)
    return "%s/%s" % (m[1], re.sub(r"\.git$", "", m[2])) if m else ""
