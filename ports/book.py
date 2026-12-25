"""Список портов: из карточки репозитория, того, что нашлось в выпуске, и слов, вписанных рукой, складываем одну запись. Формат описан в docs/format.md."""
import re

from ports import asset, home, howto, origin, pick

BLANK = "0b942950df9fb30f"               # знак вопроса из libnx: его кладёт сборка, когда своего значка у программы нет
NOBODY = re.compile(r"^(?:|unspecified author|unknown|none|author|homebrew|devkitpro|you|n/?a)$", re.I)

# строки, которые игроку ничего не говорят: подписи git, чужая почта, рассказ о файле репозитория («• CONTRIBUTING.md, и …»)
IDLE = re.compile(r"^\W*(?i:co-authored-by|signed-off-by)\s*:|^\s*[-*+•├└│]\W*[A-Z][A-Z_-]*\.md\b|[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}")

PORT = re.compile(r"(?:(?:[\s:,_-]+|^)(?:NX|nx|[Rr]ecomp(?:iled|ilation)?))+$")          # хвост в названии порта: у самой игры его нет
NOTHING = re.compile(r"^(?:|(?:nintendo ?)?switch|nx|sdl2?|app(?:lication)?|hello ?world|template|title|untitled|unknown|game|main|nro)$", re.I)        # под таким именем игру не узнать


def entry(id, card, got, hub, rule, was="", said=None):
    """id — имя записи, hub — строка PortHub или None, rule — вписанное рукой в lists/rules.json, was — папка порта в прошлом списке, said — какие папки называет сама программа (home.choose)."""
    main = got["files"][0]
    program = next((p for p in main["programs"] if p["path"].rsplit("/", 1)[-1] == rule.get("program")), main["programs"][0])
    if program is not main["programs"][0]:
        main = dict(main, binary=main["to"] + program["path"][len(main["from"]):])
        got = dict(got, files=[main] + got["files"][1:])
    if rule.get("move"):
        main = _moved(main, rule["move"])
        got = dict(got, files=[main] + got["files"][1:])
    owner, name = card["repo"].split("/")
    how = howto.told(card, got["notes"])
    called = program["name"].strip()
    title = rule.get("title") or (hub or {}).get("title") or (name if NOTHING.match(called) else called)
    usual = main["to"].split("/")[1] if main["kind"] == "zip" and not lies(main) else id
    folder = rule.get("move") or rule.get("folder") or (home.choose(how, lies(main), was, said, (usual, name, title, program["name"], program["path"].rsplit("/", 1)[-1][:-4])) if main["kind"] != "nsp" else how["folder"])
    files, binary = _places(got["files"], folder, how["text"], rule.get("title_id", "").upper())
    e = {
        "id": id, "title": title, "author": rule.get("author") or (program["author"].strip() if not NOBODY.match(program["author"].strip()) else owner),
        "about": rule.get("about") or _line(howto.clean(card["about"])) or howto.clean(howto.about(card["readme"])), "license": card["license"] if card["license"] != "NOASSERTION" else "", "repo": card["repo"],
        "tag": got["tag"], "version": pick.version(got["tag"], program["version"], got["date"]), "date": got["date"][:10],
        "platform": rule.get("platform") or rule.get("needs", {}).get("platform") or (hub or {}).get("platform") or origin.platform(card), "kind": rule.get("kind") or (hub or {}).get("kind", ""), "state": rule.get("state") or (hub or {}).get("state", ""),
        "size": sum(f["size"] for f in files), "unpacked": sum(f["bytes"] for f in got["files"]), "files": files, "binary": binary, "icon": rule.get("icon") or (program["icon"] if program["icon"] != BLANK else ""), "news": _news(got["notes"]), "issues": card.get("issues", False), "template": card.get("template", ""), "needs": None,
    }
    if not rule.get("free") and (hub or how["own"] or rule.get("needs")):
        e["needs"] = dict({"game": PORT.sub("", title) or title, "platform": e["platform"], "to": folder, "how": how["text"]}, **rule.get("needs", {}))
    return e


def apart(ports):
    """Порты одной игры от разных авторов под одним названием в списке не различить: к названию каждого дописываем автора."""
    same = {}
    for e in ports:
        same.setdefault(e["title"].lower(), []).append(e)
    for group in same.values():
        if len({e["repo"].split("/")[0].lower() for e in group}) > 1:
            for e in group:
                e["title"] += " (%s)" % e["repo"].split("/")[0]


def wrong(e, own=False):
    """Пусто — HOME такую запись примет; иначе чем она негодна. Сверяет то же, что проверит консоль. own — личный список: там бывают и пакеты .nsp."""
    if not re.fullmatch(r"(?! )[\w. +-]{1,64}(?<![ .])", e["id"], re.A) or ".." in e["id"]:
        return "негодное имя записи: " + e["id"]
    if not e["files"]:
        return "нечего ставить"
    for f in e["files"]:
        if not f["url"].lower().startswith("https://github.com/%s/releases/download/" % e["repo"].lower()) or re.search(r"[^\x21-\x7e]", f["url"]):
            return "ссылка ведёт не в выпуск: " + f["url"]
        if not re.fullmatch(r"[0-9a-f]{64}", f["sha256"]) or not f["size"] > 0:
            return "нет суммы или размера: " + f["name"]
        if f["kind"] == "nsp" and own:
            if not re.fullmatch(r"[0-9A-F]{16}", f.get("title", "")):
                return "нет номера программы: " + f["name"]
        elif f["kind"] not in ("nro", "zip", "data") or not f["to"].startswith("switch/") or f["to"].endswith("/") == (f["kind"] == "nro") or asset.names_odd([f["to"].rstrip("/")]) or f.get("from", "")[-1:] not in ("", "/"):
            return "негодное место на карте: %s → %s" % (f["name"], f.get("to"))
    if not re.fullmatch(r"switch/.+\.nro", e["binary"], re.I) and not (own and e["files"][0]["kind"] == "nsp" and not e["binary"]) or e["binary"] and asset.names_odd([e["binary"]]):
        return "негодный путь программы: " + e["binary"]
    return ""


def lies(f):
    """Папка программы в архиве, готовом для карты: его раскладку не трогаем. Пусто — место выбираем мы."""
    return f["binary"].rsplit("/", 1)[0] + "/" if f["kind"] != "nro" and f["binary"] and re.search(r"(?:^|/)switch/$", f["from"], re.I) else ""


def _moved(f, folder):
    """Архив, готовый для карты, — но папка программы ляжет под другим именем: под этим уже живёт другая игра."""
    home = lies(f)
    return dict(f, **{"from": f["from"] + home[len(f["to"]):], "to": folder, "binary": folder + f["binary"][len(home):]})


def _places(files, folder, text, title):
    """Куда что ляжет. folder — папка порта: туда всё, кроме архивов, готовых для карты."""
    out, binary = [], files[0]["binary"]
    for f in files:
        one = {"name": f["name"], "url": f["url"], "size": f["size"], "sha256": f["sha256"], "kind": f["kind"]}
        if f["kind"] == "nsp":
            out.append(dict(one, title=title) if title else one)
            continue
        if f["kind"] == "nro":
            binary = one["to"] = folder + _program(f["name"], text, folder)
        else:
            one.update({"from": f["from"], "to": f["to"] if f.get("placed") or re.search(r"(?:^|/)switch/$", f["from"], re.I) else folder})
            if f is files[0]:
                binary = one["to"] + f["binary"][len(f["to"]):]
        out.append(one)
    return out, binary


def _program(name, text, folder):
    """Имя программы на карте: какое назвал автор, а если молчит — имя файла без номера версии и слов о консоли."""
    named = {n for n in re.findall(r"(?<![\w>*})\].+-])\w[\w.+-]*\.nro\b", text) if not pick.SWITCH2.search(n.lower())}
    if name in named:
        return name
    if len(named) == 1:
        return named.pop()
    stem = re.sub(r"\.nro$", "", name, flags=re.I)
    short = re.sub(r"[-_. ]*(?:v?\d+(?:\.\d+)+\w*|v\d+|(?<![a-z](?=(?-i:s)))(?:nintendo[-_ ]?)?switch|release)(?=[-_. ]|$)", "", stem, flags=re.I).strip("-_. ")
    return re.sub(r"[^\w .+-]", "_", short or stem, flags=re.A) + ".nro"


def _line(text):
    return re.sub(r"\s+", " ", howto._inline(text)).strip(" ;,:|")


def _news(text, most=700):
    """Что нового — первые строки простым текстом."""
    s = howto._plain([n for n in re.sub(r"<!--.*?-->", "", text, flags=re.S).replace("\r", "").split("\n") if not IDLE.search(n)])
    s = re.sub(r"\n{2,}", "\n", howto.clean(s)).strip()
    return s if len(s) <= most else s[:max(s.rfind("\n", 0, most), s.rfind(" ", 0, most))].rstrip() + "…"


def ids(repos, store, given):
    """{репозиторий строчными: имя записи}. Кто в ряду раньше, тому и короткое имя. Имя, раз выданное, не меняется: по нему HOME узнаёт поставленное. store — {репозиторий: имя пакета в Homebrew App Store}."""
    out = {r.lower(): given[r.lower()] for r in repos if r.lower() in given}
    taken = {v.lower() for v in given.values()} | {v.lower() for v in store.values()}
    for r in repos:
        low = r.lower()
        if low in out:
            continue
        if low in store:
            out[low] = store[low]
            continue
        owner, name = (re.sub(r"[^\w. +-]", "-", s, flags=re.A) for s in r.split("/"))
        name = re.sub(r"\.{2,}", ".", name).strip(". ")
        for id in [name[:64], ("%s-%s" % (owner, name))[:64]] + ["%s-%d" % (name[:60], i) for i in range(2, 99)]:
            id = id.strip(". -")
            if id and id.lower() not in taken:
                break
        out[low] = id
        taken.add(id.lower())
    return out
