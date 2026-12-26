"""Один файл выпуска: что это на самом деле, что у него внутри и куда это класть на карту. Имени не верим — смотрим в содержимое.

gather ходит в сеть, look делает выводы. Правила меняются чаще, чем файлы: поменялось правило — качать заново ничего не надо.
"""
import fnmatch
import hashlib
import re
import struct

from ports import content, net, nro, pick, ziplist

TINY = 2 << 20              # такой файл проще взять целиком
SMALL = 4 << 20             # и такой тоже, если GitHub не назвал его суммы: её всё равно считать. Больше — уже не в память
MANY = 6                    # о стольких программах архива узнаём подробности
LAUNCHER = 1 << 20          # ярлык для главного экрана — картинка и ссылка на программу; пакет больше — уже сама игра
MAX_FILE = 0xFFFFFFFE       # файл в 4 ГБ карта с FAT32 не вместит
MAX_COUNT = 20000           # столько файлов в архиве читает HOME
PAPER = re.compile(r"(?:^|/)(?:readme|licen[cs]e|copying|changelog|changes|credits|authors|install|news|todo|version|notice)[^/]*$|\.(?:txt|md|pdf|html?|url|rtf|docx?|nfo|sha256|png|jpe?g)$", re.I)
COMMON = re.compile(r"^(?:release|build|bin|out|output|dist|nx|switch|nintendo.?switch|sd|sdcard|sdmc|root|game|homebrew|nro|package|files|data|app)$", re.I)
# папки рядом со switch/, которые нужны не консоли: исходники, подготовка файлов на компьютере, бумаги
READS = re.compile(r"(?:^|[/_.-])(?:config|settings?|options?|args|env|environment|client|bindings|portable|gamecontrollerdb|\w*(?:pipeline|variants)\w*)\.txt$", re.I)          # а это программа читает сама
DESK = re.compile(r"(?:^|[-_. ])(?:git\w*|sources?|src|include|tools?|scripts?|patch(?:es)?|licen[cs]es?|docs?|notes?|info|setup|settings|prepare|extract|generator|build(?:er)?|evidence|nsp|forwarders?|installer|third|device|assets|pc|examples?|shader)(?:$|[-_. ])", re.I)


class Bad(Exception):
    """Файл не тот, за который себя выдаёт, или порта в нём нет."""


def gather(a, small=SMALL, pause=net._nap):
    """Сходить в сеть за тем, что лежит в файле, без выводов. a — {name, url, size, digest}. Отдаёт {sha256, entries: [[имя, размер, сжатие]], odd, programs}. sha256 пуст, если GitHub её не назвал, а файл велик."""
    told = (a.get("digest") or "").partition("sha256:")[2].lower()
    if a["size"] > MAX_FILE:
        raise Bad("больше 4 ГБ: карта такой файл не вместит")
    if a["size"] <= (min(small, TINY) if told else small):
        data = net.whole(a["url"], a["size"], pause)
        sha = hashlib.sha256(data).hexdigest()
        if told and told != sha:
            raise Bad("сумма не та, что назвал GitHub")
        read = lambda at, n: data[at:at + n]
    else:
        read, sha = net.Far(a["url"], a["size"], pause), told
    low = a["name"].lower()
    try:
        out = _single(read, a) if low.endswith(".nro") else _package(read, a["size"]) if low.endswith((".nsp", ".nsz")) else _archive(read, a["size"])
    finally:
        if isinstance(read, net.Far):
            read.close()
    return dict(out, sha256=sha)


def _program(read, size, path):
    p = nro.read(read, size)
    return {"path": path, "size": size, "name": p.name, "author": p.author, "version": p.version, "icon": p.icon, "second": p.second, "plugin": p.plugin, "files": [[f, n] for f, n in p.files]}


def _single(read, a):
    try:
        return {"entries": [], "odd": "", "programs": [_program(read, a["size"], a["name"])]}
    except nro.NotNro as x:
        raise Bad("не программа Switch: %s" % x)


def _package(read, size):
    """Пакет системы: оглавление PFS0. Сами файлы зашифрованы, внутрь не заглянуть."""
    head = read(0, 16)
    count, names_n = struct.unpack_from("<II", head, 4) if len(head) == 16 else (0, 0)
    if head[:4] != b"PFS0" or not 0 < count < 4096 or names_n > 1 << 20:
        raise Bad("не пакет системы")
    table = read(16, count * 24 + names_n)
    if len(table) < count * 24 + names_n:
        raise Bad("пакет обрезан")
    entries = []
    for i in range(count):
        _, n, at = struct.unpack_from("<QQI", table, i * 24)
        entries.append([table[count * 24 + at:].split(b"\0", 1)[0].decode("utf-8", "replace"), n, 0])
    return {"entries": entries, "odd": "", "programs": []}


def _archive(read, size):
    try:
        z = ziplist.read(read, size)
    except ziplist.NotZip as x:
        raise Bad("не архив zip: %s" % x)
    by, programs = {e.name: e for e in z.entries}, []
    for name in wanted(by):
        e = by[name]
        if z.odd == "encrypted" or e.method not in (0, 8):
            programs.append({"path": name, "size": e.size})
            continue
        try:
            programs.append(_program(ziplist.File(read, e), e.size, name))
        except (nro.NotNro, ziplist.NotZip):
            programs.append({"path": name, "size": e.size, "fake": True})
    entries = [[e.name, e.size, e.method] for e in z.entries]
    return {"entries": entries, "odd": z.odd, "programs": programs, "launchers": [_launcher(read, by[n], z.odd) for n in launchers(entries)]}


def _launcher(read, e, odd):
    """Пакет из архива, если это ярлык: где его данные лежат в самом файле выпуска, — HOME возьмёт только их. fake — не ярлык."""
    try:
        f = ziplist.File(read, e)
        data = b"" if odd == "encrypted" else f(0, e.size)
        if len(data) != e.size or not _installs(_package(lambda at, n: data[at:at + n], e.size)["entries"]):
            raise Bad("не ярлык")
    except (Bad, ziplist.NotZip):
        return {"path": e.name, "fake": True}
    return dict({"path": e.name, "size": e.size, "sha256": hashlib.sha256(data).hexdigest(), "at": f.start}, **{"packed": e.packed, "crc": e.crc} if e.method else {})


def launchers(entries):
    """Пакеты архива, которые могут быть ярлыком порта. Модули системы — не они."""
    return [n for n, size, method in entries if n.lower().endswith(".nsp") and 0 < size <= LAUNCHER and method in (0, 8) and not re.search(r"(?:^|/)atmosphere/", n, re.I)][:MANY]


def _installs(entries):
    """Такой пакет система поставит: в нём описание, программа и картинка с названием. В exefs.nsp и подобных — только код."""
    low = [n.lower() for n, *_ in entries]
    return sum(n.endswith(".cnmt.nca") for n in low) == 1 and sum(n.endswith(".nca") for n in low) >= 3


def wanted(names):
    """Программы архива, о которых надо знать подробности: первой — главная."""
    at = layout(names)
    mine = [n for n in names if at and n.startswith(at["from"]) and n.lower().endswith(".nro") and not content.RUBBISH.search(n.lower())]
    return sorted(mine, key=lambda n: (n != at["main"], n.count("/"), n.lower()))[:MANY]


def look(a, facts, to="", start=""):
    """Выводы из того, что собрал gather; сети не нужно. kind: nro — программа, zip — архив с ней, data — архив с её файлами, nsp — пакет системы."""
    out, low = {"name": a["name"], "url": a["url"], "size": a["size"], "sha256": facts["sha256"]}, a["name"].lower()
    if low.endswith(".nro"):
        p = _ours(facts["programs"][0])
        stem = _stem(a["name"])
        files = [(p["path"] + "!romfs/" + f, n) for f, n in p["files"]]
        return dict(out, kind="nro", **{"from": "", "to": "switch/%s/" % stem}, binary="switch/%s/%s.nro" % (stem, stem), count=1, extra=0, bytes=a["size"], programs=[_named(p)], game=_game(files), system=[], left=[], odd="", **_data(files))
    if low.endswith((".nsp", ".nsz")):
        return dict(out, kind="nsp", **{"from": "", "to": ""}, binary="", count=len(facts["entries"]), extra=0, bytes=sum(e[1] for e in facts["entries"]), programs=[_named({"path": a["name"], "size": a["size"]})],
                    game=_game([(a["name"], a["size"])]), system=[], left=[], odd="", data=0, media=0, big=[], launcher=low.endswith(".nsp") and a["size"] <= LAUNCHER and _installs(facts["entries"]))
    return dict(out, **(_placed(facts, to, start) if to else _unpacked(facts)))


def _ours(p):
    """Программа, которую можно запустить на первой Switch."""
    if p.get("second"):
        raise Bad("программа только для Switch 2")
    if p.get("plugin"):
        raise Bad("это плагин к игре, а не программа")
    return p


def folders(f, pause=net._nap):
    """{папка карты: сколько раз её называет главная программа}. f — выводы look: файл приходится открыть ещё раз, поэтому спрашиваем, только когда без этого не понять."""
    far = net.Far(f["url"], f["size"], pause)
    try:
        if f["kind"] == "nro":
            return nro.folders(far, f["size"])
        e = next(e for e in ziplist.read(far, f["size"]).entries if e.name == f["programs"][0]["path"])
        return nro.folders(ziplist.File(far, e), e.size)
    finally:
        far.close()


def _named(p):
    return {k: p.get(k, "") for k in ("path", "name", "author", "version", "icon", "size")}


def _unpacked(facts):
    entries = [(n, size) for n, size, _ in facts["entries"]]
    at = layout([n for n, _ in entries])
    if not at:
        return _extra(entries, facts["odd"])
    mine = [(n, size) for n, size in entries if n.startswith(at["from"]) and not content.RUBBISH.search(n.lower())]
    known = {p["path"]: p for p in facts["programs"]}
    programs = [known[n] for n in wanted([n for n, _ in entries]) if not known[n].get("fake")]
    if not programs or programs[0]["path"] != at["main"]:
        raise Bad("программа в архиве — не программа Switch")
    _ours(programs[0])
    files = mine + [(p["path"] + "!romfs/" + f, n) for p in programs for f, n in p.get("files", [])]
    odd = facts["odd"] or names_odd([at["to"] + n[len(at["from"]):] for n, _ in mine]) or ("%d files" % len(entries) if len(entries) > MAX_COUNT else "")
    return {"kind": "zip", "from": at["from"], "to": at["to"], "binary": at["binary"], "count": len(mine), "extra": sum((not PAPER.search(n) or bool(READS.search(n))) and not n.lower().endswith(".nro") for n, _ in mine), "bytes": sum(size for _, size in mine),
            "programs": [_named(p) for p in programs], "game": _game(files), "system": content.look(entries).system[:20], "left": at["left"][:20], "beside": _beside(at), "odd": odd, "pc": _builder(at), **_data(files)}


def _builder(at):
    """Порт собирают на компьютере: рядом с программой не карта, а набор программ Windows."""
    return not re.search(r"(?:^|/)switch/$", at["from"], re.I) and sum(n.lower().endswith(".exe") for n in at["left"]) >= 3


def _beside(at):
    """Папки, которые автор велит положить в корень карты рядом со switch/: без них порт не заработает, а HOME их не перенесёт."""
    m = re.search(r"(?:^|/)(switch/)$", at["from"], re.I)
    root = at["from"][:m.start(1)] if m else ""
    names = {n[len(root):].split("/")[0] for n in at["left"] if m and n.startswith(root) and "/" in n[len(root):]}
    return sorted(n for n in names if not DESK.search(n) and not pick.foreign(n))


def _extra(entries, odd):
    """Программы нет, но файлы разложены для карты: возможно, это данные к программе из соседнего файла."""
    mine = [(n, size) for n, size in entries if re.search(r"(?:^|/)switch/[^/]+/.", n, re.I) and not content.RUBBISH.search(n.lower())]
    if not mine:
        raise Bad("в архиве нет программы .nro")
    start = re.match(r"(.*?(?:^|/)?switch/)", mine[0][0], re.I)[1]
    return _files(start, "switch/", [(n, size) for n, size in mine if n.startswith(start)], odd)


def _placed(facts, to, start=""):
    """Архив без программы, которому место на карте назвал человек. start — какую папку архива взять, можно маской: номер версии в ней меняется."""
    mine = [(n, size) for n, size, _ in facts["entries"] if not content.RUBBISH.search(n.lower())]
    if start:
        deep = start.count("/")
        start = next((s for s in ("/".join(n.split("/")[:deep]) + "/" for n, _ in mine if n.count("/") >= deep) if fnmatch.fnmatchcase(s.lower(), start.lower())), "")
        if not start:
            raise Bad("нет такой папки в архиве")
    return dict(_files(start, to, [(n, size) for n, size in mine if n.startswith(start)], facts["odd"]), placed=True)


def _files(start, to, mine, odd):
    return {"kind": "data", "from": start, "to": to, "binary": "", "folders": sorted({n[len(start):].split("/")[0] for n, _ in mine})[:20], "count": len(mine), "extra": len(mine), "bytes": sum(size for _, size in mine),
            **_data(mine), "programs": [], "game": _game(mine), "system": [], "left": [], "odd": odd or names_odd([to + n[len(start):] for n, _ in mine])}


def _data(files):
    """Что лежит рядом с программой и внутри неё — не код и не описания: сколько байт, сколько из них музыка и видео и какие файлы крупнее прочих."""
    mine = [(f, n) for f, n in files if not f.lower().endswith(".nro") and not PAPER.search(f)]
    return {"data": sum(n for _, n in mine), "media": content.look(mine).media, "big": [[f, n] for f, n in sorted(mine, key=lambda x: (-x[1], x[0]))[:12]]}


def _game(files):
    return [{"kind": g.kind, "example": g.example, "bytes": g.bytes} for g in content.look(files).game]


def _stem(name):
    s = re.sub(r"\.nro$", "", name.rsplit("/", 1)[-1], flags=re.I)
    return re.sub(r"[^\w .+-]", "_", s, flags=re.A).strip(" .") or "port"


def _plain(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def layout(names):
    """Откуда в архиве и куда на карте. Всегда внутрь switch/; что лежит в архиве мимо, перечислено в left."""
    names = [n for n in names if not content.RUBBISH.search(n.lower())]
    programs = [n for n in names if n.lower().endswith(".nro")]
    if not programs:
        return None

    folders = {n.rsplit("/", 1)[0].lower() for n in names if "/" in n}

    def order(n):
        """В папке switch/, названная как своя папка; потом лежащая в папке, потом рядом с папками; потом что глубже."""
        parts = n.split("/")
        deep = next((len(parts) - 1 - i for i, p in enumerate(parts[:-1]) if p.lower() == "switch"), 0)
        own = len(parts) > 1 and _plain(parts[-2]) == _plain(_stem(n)) or deep == 1 and re.sub(r"\.nro$", "", n.lower()) in folders
        return not deep, not own, {2: 0, 1: 1}.get(deep, 2), len(parts), n.lower()
    main = min(programs, key=order)
    parts = main.split("/")
    at = next((i for i, p in enumerate(parts[:-1]) if p.lower() == "switch"), None)
    if at is not None:
        start, to = "/".join(parts[:at + 1]) + "/", "switch/"
    else:
        stem, folder = _stem(main), parts[-2] if len(parts) > 1 else ""
        start = "/".join(parts[:-1]) + "/" if folder else ""
        near = folder and not COMMON.match(folder) and _plain(folder) == _plain(stem)
        to = "switch/%s/" % (folder if near else stem)
    return {"from": start, "to": to, "binary": to + main[len(start):], "main": main, "left": [n for n in names if not n.startswith(start) and not PAPER.search(n)]}


def names_odd(names):
    """Пусто — карта примет все имена буква в букву, и HOME тоже (hbcat.cpp, SafePath)."""
    seen, folders = {}, set()
    for n in names:
        for part in n.split("/"):
            if not part or part[-1] in ". " or len(part.encode("utf-16-le")) > 480 or re.search(r'[\x00-\x1f\x7f\\:*?"<>|]', part):
                return "name " + n[:80]
        if len(n.encode()) > 0x2E0:
            return "long name " + n[:80]
        low = n.lower()
        if low in seen:
            return "double name " + n[:80]
        seen[low] = 1
        parts = low.split("/")
        folders.update("/".join(parts[:i]) for i in range(1, len(parts)))
    both = next((n for n in seen if n in folders), "")
    return "file and folder " + both[:80] if both else ""
