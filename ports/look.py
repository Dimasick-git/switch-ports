"""Один репозиторий: какой выпуск взять и какие его файлы. Имена только подсказывают, решает содержимое."""
import fnmatch
import gzip
import hashlib
import json
import os
import re
import threading

from ports import asset, net, pick

FORM = 3                    # поменялось то, что собирает asset.gather, — прежние записки собрать заново
PAUSE = net._nap
MOST = 6                    # столько файлов одного выпуска смотрим
BACK = 12                   # и столько выпусков назад


class Trouble(Exception):
    """Подвела сеть: ответа нет, и запоминать нечего."""


class Memory:
    """Что лежит в файлах, которые уже смотрели: по записке на файл. Файл в выпуске могли заменить, поэтому помним его вместе с размером и датой."""

    def __init__(self, facts, icons):
        self.facts, self.icons, self.used, self.pictures = facts, icons, set(), set()
        self.guard, self.locks = threading.Lock(), {}
        os.makedirs(facts, exist_ok=True)
        os.makedirs(icons, exist_ok=True)

    def see(self, f, to="", start=""):
        """Выводы о файле. {"bad": почему} — если он не тот, за который себя выдаёт. to — куда на карту, если это назвал человек, start — какую папку архива."""
        got = self._note(f)
        if got.get("form") != FORM or not self._enough(got):
            got = self._keep(f, dict(self._ask(f), form=FORM))
        if "bad" in got:
            return {"bad": got["bad"]}
        self.pictures.update(p["icon"] + ".jpg" for p in got["programs"] if p.get("icon"))
        try:
            return asset.look(f, got, to, start)
        except asset.Bad as x:
            return {"bad": str(x)}

    def alone(self, f):
        """Замок на один файл выпуска."""
        with self.guard:
            return self.locks.setdefault(f["url"], threading.Lock())

    def gift(self, f, to, start=""):
        """Бесплатные файлы из чужого выпуска. to с «/» на конце — папка для архива, иначе файл ложится как есть, под этим именем."""
        if not to.endswith("/"):
            sha = (f.get("digest") or "").partition("sha256:")[2].lower() or self._note(f).get("sha256", "")
            got = {"name": f["name"], "url": f["url"], "size": f["size"], "sha256": sha, "kind": "file", "from": "", "to": to, "bytes": f["size"]}
        else:
            got = self.see(f, to, start)
            if "bad" in got:
                raise ValueError("бесплатные файлы: " + got["bad"])
        return {k: v for k, v in self.summed(f, got).items() if k in ("name", "url", "size", "sha256", "kind", "from", "to", "bytes")}

    def summed(self, f, seen):
        """Те же выводы, но с суммой. О старых файлах GitHub её не говорит, и ради неё файл качается целиком: спрашиваем только о том, что берём."""
        if seen["sha256"]:
            return seen
        try:
            got = self._keep(f, dict(self._note(f), sha256=net.digest(f["url"], f["size"], PAUSE)))
        except net.Refused as x:
            raise Trouble(str(x))
        return dict(seen, sha256=got["sha256"])

    def launchers(self, f):
        """Ярлыки для главного экрана: сам файл выпуска или пакеты внутри архива — [{path, url, size, sha256[, at][, packed, crc]}]."""
        if f["name"].lower().endswith(".nsp"):
            seen = self.see(f)
            return [dict({"path": f["name"]}, **{k: v for k, v in self.summed(f, seen).items() if k in ("url", "size", "sha256")})] if seen.get("launcher") else []
        return [dict(x, url=f["url"]) for x in self._note(f).get("launchers", []) if not x.get("fake")]

    def _path(self, f):
        name = hashlib.sha256(("%s|%d|%s" % (f["url"], f["size"], f["updated"])).encode()).hexdigest()[:24] + ".json.gz"
        self.used.add(name)
        return os.path.join(self.facts, name)

    def _note(self, f):
        try:
            with gzip.open(self._path(f), "rt", encoding="utf-8") as h:
                return json.load(h)
        except (OSError, EOFError, ValueError):
            return {}

    def _keep(self, f, got):
        path = self._path(f)
        with gzip.open(path + ".new", "wt", encoding="utf-8") as h:
            json.dump(got, h, ensure_ascii=False)
        os.replace(path + ".new", path)
        return got

    @staticmethod
    def _enough(got):
        """Правила могли смениться: о нужных теперь программах и ярлыках знаем? А о безымянных — не плагины ли это?"""
        if "bad" not in got and not {x["path"] for x in got.get("launchers", [])} >= set(asset.launchers(got["entries"])):
            return False
        return "bad" in got or {p["path"] for p in got["programs"]} >= set(asset.wanted([e[0] for e in got["entries"]])) and all("plugin" in p or p.get("name") or p.get("icon") or "name" not in p for p in got["programs"])

    def _ask(self, f):
        try:
            got = asset.gather(f, pause=PAUSE)
        except (asset.Bad, net.Gone) as x:
            return {"bad": str(x)}
        except net.Refused as x:
            raise Trouble(str(x))
        for p in got["programs"]:
            if p.get("icon"):
                name = hashlib.sha256(p["icon"]).hexdigest()[:16]
                with open(os.path.join(self.icons, name + ".jpg"), "wb") as h:
                    h.write(p["icon"])
                p["icon"] = name
            else:
                p["icon"] = ""
        return got

    def forget(self):
        """Выбросить записки о файлах, о которых в этот раз никто не спросил, и значки, оставшиеся без записок."""
        for folder, keep in ((self.facts, self.used), (self.icons, self.pictures)):
            for name in set(os.listdir(folder)) - keep:
                os.remove(os.path.join(folder, name))


def at(card, memory, rule={}):
    """Что ставить из этого репозитория, или None, если для Switch в нём ничего нет. rule — вписанное рукой: pre — пробные выпуски наравне с настоящими, take — брать только эти файлы, skip — какие не брать, with — какие архивы с данными нужны порту и куда их: {"*_data.zip": "switch/"}."""
    def named(f, by):
        return any(fnmatch.fnmatchcase(f["name"].lower(), s.lower()) for s in rule.get(by, []))
    spare = None
    for r in pick.releases(card["releases"], rule.get("pre"))[:BACK]:
        by = {f["name"]: f for f in r["files"] if not named(f, "skip") and ("take" not in rule or named(f, "take"))}
        looked = pick.switch_files(by)[:MOST]
        seen = [memory.see(by[n]) for n in looked]
        good = [g for g in seen if g.get("kind") in ("nro", "zip")]
        out = {"tag": r["tag"], "date": r["date"], "pre": r["pre"], "notes": r["notes"], "files": [], "others": [], "package": pick.packages(by), "closed": pick.closed_files(by)}
        if good:
            main = _best(good)
            folder = main["binary"].split("/")[1]
            placed = [memory.see(by[n], to) for n in by for s, to in rule.get("with", {}).items() if fnmatch.fnmatchcase(n.lower(), s.lower())]
            if any("bad" in g for g in placed):
                raise ValueError("архив с данными порта: " + next(g["bad"] for g in placed if "bad" in g))
            files = [main] + [g for g in seen if g.get("kind") == "data" and folder in g["folders"] and not pick.side(g["name"])] + placed
            out["files"] = [memory.summed(by[g["name"]], g) for g in files]
            out["others"] = _others(main, good)
            inside = [f["name"] for f in files] + [n for n in looked if n not in {f["name"] for f in files}]
            every = {f["name"]: f for f in r["files"] if not named(f, "skip")}
            beside = [n for n in every if n.lower().endswith(".nsp") and every[n]["size"] <= asset.LAUNCHER and not pick.SWITCH2.search(n.lower())]      # «Game.Xbox.nsp» — ярлык порта с Xbox
            out["launcher"], out["launchers"] = _launcher([x for n in inside + beside for x in memory.launchers(every[n])], rule)
            return out
        if not spare and (out["package"] or out["closed"]):
            out["files"] = [memory.summed(by[g["name"]], g) if "title_id" in rule else g for g in (memory.see(by[n]) for n in out["package"][:1]) if g.get("kind") == "nsp"]
            spare = out
    return spare


def gifts(rule, cards, memory):
    """Игру отдают даром, но выпускает её не автор порта. bring в правиле: [{repo, file — маска имени, to[, from]}]; берём из самого свежего выпуска, где такой файл есть."""
    out = []
    for g in rule.get("bring", []):
        card = cards[g["repo"].lower()]
        f = next((f for r in pick.releases(card["releases"], True) for f in r["files"] if fnmatch.fnmatchcase(f["name"].lower(), g["file"].lower())), None)
        if not f:
            raise ValueError("нет бесплатных файлов: %s, %s" % (g["repo"], g["file"]))
        with memory.alone(f):                   # одну раздачу берут несколько портов сразу: качаем её один раз
            out.append(dict(memory.gift(f, g["to"], g.get("from", "")), repo=card["repo"]))
    return out


ODD_ID = re.compile(r"(?<![0-9a-f])[0-9a-f]{13}(?!000)[0-9a-f]{3}(?![0-9a-f])", re.I)    # номер программы не кончается на 000: HOME такой пакет не поставит


def _launcher(found, rule):
    """Какой из ярлыков выпуска — этого порта, и как зовут остальных, если решать человеку. launcher в правиле — имя файла, пусто — ярлык не нужен."""
    by_hand = rule.get("launcher")
    if by_hand == "" or by_hand is None and "take" in rule:
        return None, []
    once = [x for x in list({x["sha256"]: x for x in reversed(found)}.values())[::-1] if not ODD_ID.search(x["path"])]
    called = [(x["path"].rsplit("/", 1)[-1].lower(), x) for x in once]
    if by_hand:
        return next((x for n, x in called if fnmatch.fnmatchcase(n, by_hand.lower())), None), []
    good = [x for n, x in called if "forwarder" in n] or once
    return (good[0], []) if len(good) == 1 else (None, [x["path"] for x in good])


def _same(a, b):
    a, b = a["programs"][0], b["programs"][0]
    return (a["name"].lower(), a["author"].lower()) == (b["name"].lower(), b["author"].lower()) or a["size"] == b["size"]


def _best(good):
    """Из одинаковых программ — та, что HOME сможет поставить, не побочная, и где при программе лежат её файлы; если файлов нет — просто программа без архива."""
    twins = [g for g in good if _same(g, good[0])]
    names = [g["name"] for g in good]
    return min(twins, key=lambda g: (bool(g["odd"]), g.get("pc", False), pick.side(g["name"]), not g["extra"], g["kind"] != "nro", pick.variant(g["name"], names), twins.index(g)))


def _others(main, good):
    out, seen = [], {main["programs"][0]["name"].lower()}
    for p, g in [(p, main) for p in main["programs"][1:]] + [(p, g) for g in good if g is not main for p in g["programs"][:1]]:
        if p["name"].lower() not in seen:
            seen.add(p["name"].lower())
            out.append({"name": p["name"], "author": p["author"], "file": g["name"], "path": p["path"]})
    return out
