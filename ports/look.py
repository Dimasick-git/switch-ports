"""Один репозиторий: какой выпуск взять и какие его файлы. Имена только подсказывают, решает содержимое."""
import fnmatch
import gzip
import hashlib
import json
import os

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
        os.makedirs(facts, exist_ok=True)
        os.makedirs(icons, exist_ok=True)

    def see(self, f, to=""):
        """Выводы о файле. {"bad": почему} — если он не тот, за который себя выдаёт. to — куда на карту, если это назвал человек."""
        got = self._note(f)
        if got.get("form") != FORM or not self._enough(got):
            got = self._keep(f, dict(self._ask(f), form=FORM))
        if "bad" in got:
            return {"bad": got["bad"]}
        self.pictures.update(p["icon"] + ".jpg" for p in got["programs"] if p.get("icon"))
        try:
            return asset.look(f, got, to)
        except asset.Bad as x:
            return {"bad": str(x)}

    def summed(self, f, seen):
        """Те же выводы, но с суммой. О старых файлах GitHub её не говорит, и ради неё файл качается целиком: спрашиваем только о том, что берём."""
        if seen["sha256"]:
            return seen
        try:
            got = self._keep(f, dict(self._note(f), sha256=net.digest(f["url"], f["size"], PAUSE)))
        except net.Refused as x:
            raise Trouble(str(x))
        return dict(seen, sha256=got["sha256"])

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
        """Правила могли смениться: о нужных теперь программах знаем? А о безымянных — не плагины ли это?"""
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
        seen = [memory.see(by[n]) for n in pick.switch_files(by)[:MOST]]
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
            return out
        if not spare and (out["package"] or out["closed"]):
            out["files"] = [memory.summed(by[g["name"]], g) if "title_id" in rule else g for g in (memory.see(by[n]) for n in out["package"][:1]) if g.get("kind") == "nsp"]
            spare = out
    return spare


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
