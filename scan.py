"""Собрать список портов. python scan.py find — где искать; look — что внутри; where — спросить сами программы, где они ищут файлы; book — сложить список. Без слова — всё по порядку.
Отдельно: own — личный список владельца, personal/ports.json.

Токен GitHub берётся из переменной GITHUB_TOKEN. Всё, что уже выяснено, лежит в state/ и второй раз не спрашивается.
"""
import collections
import concurrent.futures as pool
import datetime
import json
import os
import shutil
import sys
import threading
import time
import types

from ports import asset, book, find, home, howto, judge, look, net, nro, pick, repos, ziplist

HERE = os.path.dirname(os.path.abspath(__file__))


def at(*path):
    return os.path.join(HERE, *path)


def load(path, empty):
    try:
        with open(at(path), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return empty


def save(path, data, rows=None):
    """rows — поле со списком, который пишем по записи в строке: файл меньше, а разница между двумя видна глазами."""
    os.makedirs(os.path.dirname(at(path)), exist_ok=True)
    with open(at(path) + ".new", "w", encoding="utf-8", newline="\n") as f:
        if rows:
            f.write(json.dumps(dict(data, **{rows: []}), ensure_ascii=False)[:-2] + "\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in data[rows]) + "\n]}\n")
        else:
            json.dump(data, f, ensure_ascii=False, indent=0, sort_keys=isinstance(data, dict))
    os.replace(at(path) + ".new", at(path))


def lines(path):
    with open(at(path), encoding="utf-8") as f:
        return [s.strip() for s in f if s.strip() and not s.startswith("#")]


def catalogs():
    """Чужие каталоги. Не ответил — остаётся прошлый список."""
    for path, ask in (("state/porthub.json", find.porthub), ("state/store.json", find.store)):
        try:
            save(path, ask())
        except (net.Refused, ValueError) as x:
            print("не ответил, берём прошлый список:", path, x, flush=True)


def other_lists():
    """state/links.json — {адрес чужого списка: репозитории, на которые он ссылается}. Адреса — в lists/catalogs.txt."""
    was, out = load("state/links.json", {}), {}
    for url in lines("lists/catalogs.txt"):
        try:
            out[url] = find.links(url)
        except (net.Refused, ValueError) as x:
            print("не ответил, берём прошлые ссылки:", url, x, flush=True)
            if url in was:
                out[url] = was[url]
    save("state/links.json", out)


def free_games(api):
    """state/games.json — свободные игры, в чьих выпусках есть файл для Switch: в описании такой игры о Switch часто ни слова, и поиск её не показывает. Списки — в lists/games.txt."""
    names, got, silent = set(), set(), False
    for url in lines("lists/games.txt"):
        try:
            names |= set(find.links(url))
        except (net.Refused, ValueError) as x:
            silent = True
            print("не ответил, берём прошлые находки:", url, x, flush=True)
    names = sorted(names, key=str.lower)
    with pool.ThreadPoolExecutor(4) as p:
        for job in [p.submit(repos.with_files, api, names[i:i + 40]) for i in range(0, len(names), 40)]:
            try:
                got |= set(job.result())
            except net.Refused as x:
                silent = True
                print("НЕТ ОТВЕТА", x, flush=True)
    save("state/games.json", sorted(got | set(load("state/games.json", []) if silent else [])))
    print("свободных игр", len(names), "с файлами для Switch", len(got), flush=True)


def listed():
    """Репозитории из чужих списков, под нынешними именами."""
    moved = load("state/moved.json", {})
    return {moved.get(r.lower(), r.lower()) for links in [*load("state/links.json", {}).values(), load("state/games.json", [])] for r in links}


def games(store):
    """Репозитории, чьи пакеты в Homebrew App Store числятся играми."""
    return {k for k, packages in store.items() if any(p["category"] == "game" for p in packages)}


def look_for(api):
    """state/found.json: репозиторий -> на какие вопросы нашёлся."""
    today, past = datetime.date.today(), load("state/search.json", {})
    found = load("state/found.json", {})
    ask, anew = find.questions(lines("lists/queries.txt"), past if found else {}, today)
    fresh, bad = {}, []
    if anew:
        free_games(api)
    known = {"porthub": [r["repo"] for r in load("state/porthub.json", [])], "list": sorted({r.lower(): r for links in load("state/links.json", {}).values() for r in links}.values()), "store": sorted(games(load("state/store.json", {}))), "games": load("state/games.json", [])}
    for name, repositories in known.items():
        for r in repositories:
            fresh.setdefault(r, []).append(name)

    def one(q):
        t = time.time()
        got = find.search(api, q)
        print("%5d  %4.0f c  %s" % (len(got), time.time() - t, q), flush=True)
        return q, got

    def whose(got):
        for r in got[1]:
            fresh.setdefault(r, []).append(got[0])

    def take(jobs, use):
        """Ответы — в дело; на что GitHub не ответил, то остальному не помеха."""
        for job in jobs:
            try:
                use(job.result())
            except net.Refused as x:
                bad.append(str(x))
                print("НЕТ ОТВЕТА", x, flush=True)
    sure, good = set(fresh), set()
    with pool.ThreadPoolExecutor(3) as p:
        take([p.submit(one, q) for q in ask], whose)
        if anew:
            take([p.submit(lambda login: ("author", find.authors(api, [login])), login) for login in sorted({r.split("/")[0].lower() for r in sure})], whose)
        names = sorted(set(fresh) - sure)
        take([p.submit(repos.perhaps, api, names[i:i + 40]) for i in range(0, len(names), 40)], good.update)
    fresh = {r: why for r, why in fresh.items() if r in sure or r in good}
    if bad or not anew:                             # ответили не на всё — прошлые находки не забываем
        fresh = dict(found, **fresh)
    save("state/found.json", fresh)
    if not bad:
        save("state/search.json", {"full": str(today) if anew else past["full"], "last": str(today)})
    print("нашлось", len(fresh), "из", len(names) + len(sure), "вопросов без ответа", len(bad), "обращений", api.asked, flush=True)


def choose(api, names, full):
    """Чьи выпуски вскрывать: всех, кто уже в списке, в чужих каталогах игр или разрешён рукой, а из прочих — кого по описанию не назовёшь утилитой."""
    rules = {k.lower(): v.get("put") for k, v in load("lists/rules.json", {}).items()}
    sure = {k.lower() for k in load("state/ids.json", {})} | {r["repo"].lower() for r in load("state/porthub.json", [])} | {k for k, v in rules.items() if v == "yes"}
    sure |= games(load("state/store.json", {})) | listed()
    names = {n.lower(): n for n in names if rules.get(n.lower()) != "no"}
    glance = load("state/glance.json", {})
    ask = sorted(n for k, n in names.items() if k not in sure and k not in glance)
    with pool.ThreadPoolExecutor(4) as p:
        for got in p.map(lambda part: repos.glance(api, part), [ask[i:i + 50] for i in range(0, len(ask), 50)]):
            glance.update(got)
    save("state/glance.json", {k: v for k, v in glance.items() if k in names or not full})
    return [n for k, n in names.items() if k in sure or k in glance and judge.worth(glance[k])]


def whole(name):
    """В правилах бывает «владелец/репозиторий#часть»: ещё одна игра того же репозитория. Отдаёт сам репозиторий."""
    return name.split("#")[0]


def now(known, moved):
    """Репозитории переименовывают: то, что известно под прежним именем, — под нынешним."""
    return {moved.get(whole(k).lower(), whole(k).lower()) + k.lower()[len(whole(k)):]: v for k, v in known.items()}


def know(api, names):
    """state/cards.json — что GitHub знает о репозиториях, state/moved.json — кого как звали раньше. Отдаёт карточки и нынешние имена тех, о ком он ответил."""
    cards, moved = load("state/cards.json", {}), load("state/moved.json", {})
    if cards and time.time() - os.path.getmtime(at("state/cards.json")) > 6 * 3600:       # карточки — черновик одного обхода, в репозиторий не идут
        cards = {}
    ask = sorted(n for n in names if moved.get(n.lower(), n.lower()) not in cards)
    with pool.ThreadPoolExecutor(3) as p:
        for got in p.map(lambda part: repos.read(api, part), [ask[i:i + 15] for i in range(0, len(ask), 15)]):
            for old, c in got.items():
                name = c["repo"].lower()
                cards[name] = c
                if name != old:
                    moved[old] = name
    save("state/cards.json", cards)
    save("state/moved.json", moved)
    return cards, sorted({moved.get(n.lower(), n.lower()) for n in names} & set(cards))


def sources(api, cards, names, rules):
    """Исходные репозитории форков: многие выпускают сборку для Switch и сами, а поиск их не показывает."""
    cards, more = know(api, {cards[n]["parent"] for n in names if cards[n]["fork"] and rules.get(cards[n]["parent"].lower(), {}).get("put") != "no"} - {""})
    return cards, sorted({*names, *(n for n in more if pick.named([f["name"] for r in cards[n]["releases"] for f in r["files"]]))})


def open_up(cards, names, rules, memory, keep=lambda looked: None):
    """Что в выпусках на самом деле. keep — сохранить сделанное: обход долгий. Отдаёт и то, что не вышло."""
    lock, begun, done, looked, bad = threading.Lock(), time.time(), 0, {}, []

    def one(name):
        nonlocal done
        try:
            got = look.at(cards[whole(name)], memory, rules.get(name, {}))
            if got and got["files"]:
                got["gifts"] = look.gifts(rules.get(name, {}), cards, memory)
            with lock:
                looked[name] = got
        except Exception as x:                      # один негодный выпуск не должен ронять весь обход
            bad.append((name, "%s: %s" % (type(x).__name__, x)))
        with lock:
            done += 1
            if done % 25 == 0:
                keep(looked)
                print("%d из %d, %.0f с, без ответа %d" % (done, len(names), time.time() - begun, len(bad)), flush=True)
    with pool.ThreadPoolExecutor(10) as p:
        for parts in (False, True):                 # записка у файла одна: вторые игры репозитория — после первых
            list(p.map(one, [n for n in names if ("#" in n) == parts]))
    for b in bad:
        print("НЕ ВЫШЛО", *b, flush=True)
    print("посмотрели", len(names), "за %.0f с" % (time.time() - begun), flush=True)
    return looked, bad


def givers(api, cards, names, rules):
    """Карточки тех, у кого порты берут бесплатные файлы: сами эти репозитории — не порты, и в списке их не будет."""
    want = {g["repo"].lower() for n in names for g in rules.get(n, {}).get("bring", [])}
    if not want:
        return cards
    got, moved = know(api, want)[0], load("state/moved.json", {})
    return dict(cards, **got, **{old: got[moved[old]] for old in want if moved.get(old, old) != old and moved[old] in got})


def everyone():
    """Кого смотреть: кого нашёл поиск, кого вписали рукой и кто уже в списке — из него порт не пропадёт, даже если поиск о нём промолчал."""
    return {*load("state/found.json", {}), *load("state/ids.json", {}), *(n for n, r in load("lists/rules.json", {}).items() if r.get("put") == "yes")}


def look_at(api, names, full=False):
    """state/looked.json — что в выпусках. full — смотрим всех: о ком не спросили, тех больше нет."""
    was, memory = load("state/looked.json", {}), look.Memory(at("state/facts"), at("state/icons"))
    cards, names = know(api, choose(api, {whole(n) for n in names}, full))
    rules = now(load("lists/rules.json", {}), load("state/moved.json", {}))
    cards, names = sources(api, cards, names, rules)
    print("карточек", len(cards), "смотрим", len(names), flush=True)
    names += [n for n in rules if "#" in n and whole(n) in names]
    cards = givers(api, cards, names, rules)
    looked, bad = open_up(cards, names, rules, memory, lambda looked: save("state/looked.json", dict(was, **looked)))
    if full and not bad:
        memory.forget()
        was = {}
    save("state/looked.json", dict(was, **looked))


def gathered():
    """Всё, что выяснено о репозиториях, под их нынешними именами."""
    moved = load("state/moved.json", {})
    s = types.SimpleNamespace(cards=load("state/cards.json", {}), looked=load("state/looked.json", {}), rules=now(load("lists/rules.json", {}), moved), store=now(load("state/store.json", {}), moved),
                              hub=now({r["repo"]: r for r in load("state/porthub.json", [])}, moved), given=now(load("state/ids.json", {}), moved))
    s.listed = listed()
    makers = collections.Counter(n.split("/")[0] for n in {*s.hub, *games(s.store)})
    s.known = judge.titles([r["title"] for r in s.hub.values()] + [p["title"] for packages in s.store.values() for p in packages if p["category"] == "game"])
    for n in s.looked:
        if "#" in n and n in s.rules and whole(n) in s.cards:
            s.cards[n] = s.cards[whole(n)]
            if whole(n) in s.hub:
                s.hub[n] = s.hub[whole(n)]
    called = {n: s.cards[n]["repo"] + n[len(whole(n)):] for n in s.cards}

    def verdict(name, listed):
        return judge.decide(s.cards[name], s.looked[name], s.hub.get(name), s.store.get(name, []), s.rules.get(name, {}), s.known, listed, makers[name.split("/")[0]] > 1)
    said = {n: verdict(n, n in s.listed) for n in sorted(s.looked) if n in s.cards}
    for source in {s.cards[n]["parent"].lower() for n, (put, _) in said.items() if put == "yes" and s.cards[n]["fork"]}:
        source = moved.get(source, source)
        if source in said:
            said[source] = verdict(source, True)            # форк — игра, значит, и исходный проект тоже
    s.yes, s.ask, s.no = [], {}, {}
    for name, (put, why) in said.items():
        if put == "yes":
            s.yes.append(name)
        else:
            (s.ask if put == "ask" else s.no)[called[name]] = why
    for name in [n for n in s.yes if s.cards[n]["fork"] and not s.rules.get(n, {}).get("put")]:
        source = moved.get(s.cards[name]["parent"].lower(), s.cards[name]["parent"].lower())
        if source in s.yes and s.looked[name]["date"] <= s.looked[source]["date"]:
            s.yes.remove(name)
            s.no[s.cards[name]["repo"]] = "форк, и он старее исходного " + s.cards[source]["repo"]
    row = sorted(s.yes, key=lambda n: (n not in s.hub, n not in s.listed, -s.cards[n]["stars"], n))         # короткое имя — тому, кого уже знают
    s.ids = book.ids([called[n] for n in row], {n: p[0]["name"] for n, p in s.store.items() if len(p) == 1}, s.given)
    s.was = {e["id"]: e["binary"].rsplit("/", 1)[0] + "/" for e in load("out/ports.json", {}).get("ports", []) if e["binary"]}
    return s


def ask_folders():
    """state/where.json — {сумма файла: {папка карты: сколько раз её называет программа}}. Стоит скачивания, поэтому только там, где подсказки расходятся, и раз на файл."""
    s, said = gathered(), load("state/where.json", {})
    todo = {}
    for n in s.yes:
        main = s.looked[n]["files"][0]
        if main["kind"] != "nsp" and main["sha256"] not in said and not s.rules.get(n, {}).get("folder") and home.doubt(howto.told(s.cards[n], s.looked[n]["notes"]), book.lies(main), s.was.get(s.ids[n], "")):
            todo[main["sha256"]] = main
    print("спросить программ", len(todo), flush=True)
    bad, begun = 0, time.time()

    def one(main):
        try:
            return asset.folders(main)
        except (net.Refused, nro.NotNro, ziplist.NotZip) as x:
            print("НЕ ВЫШЛО", main["url"], x, flush=True)
            return None
    with pool.ThreadPoolExecutor(6) as p:
        for i, (sha, got) in enumerate(zip(todo, p.map(one, todo.values())), 1):
            bad += got is None
            if got is not None:
                said[sha] = got
            if i % 25 == 0:
                save("state/where.json", said)
                print("%d из %d, %.0f с, без ответа %d" % (i, len(todo), time.time() - begun, bad), flush=True)
    save("state/where.json", said)


def write_book(anyway=False, api=None):
    """ports.json — список, review.json — о чём должен решить человек (порт или его ярлык), skipped.json — кто не прошёл и почему."""
    s, said = gathered(), load("state/where.json", {})
    ports = [book.entry(s.ids[n], s.cards[n], s.looked[n], s.hub.get(n), s.rules.get(n, {}), s.was.get(s.ids[n], ""), said.get(s.looked[n]["files"][0]["sha256"])) for n in s.yes]
    for e in list(ports):
        if why := book.wrong(e):
            ports.remove(e)
            s.no[e["repo"]] = why
            print("НЕ ГОДИТСЯ", e["repo"], why, flush=True)
    book.apart(ports)
    ports.sort(key=lambda e: (e["title"].lower(), e["id"]))
    was = len(load("out/ports.json", {}).get("ports", []))
    if was >= 20 and len(ports) < was * 0.9 and not anyway:
        sys.exit("Было портов %d, стало %d. Похоже на поломку, прежний список остаётся. Если так и надо: python scan.py book anyway" % (was, len(ports)))
    save("state/ids.json", dict(s.given, **s.ids))
    count(api, ports)
    put_out("out", ports)
    several = {s.cards[n]["repo"]: s.looked[n]["launchers"] for n in s.yes if s.looked[n].get("launchers")}
    save("out/review.json", dict(s.ask, **{repo: "ярлыков несколько, нужно правило launcher: " + ", ".join(names) for repo, names in several.items()}))
    save("out/skipped.json", s.no)
    print("в списке", len(ports), "на просмотр", len(s.ask), "мимо", len(s.no), flush=True)


def count(api, ports):
    """Сколько раз каждый порт скачали: по этому числу HOME ставит впереди популярное. GitHub не ответил — остаются прежние числа."""
    was = {e["id"]: e.get("downloads", 0) for e in load("out/ports.json", {}).get("ports", [])}
    got = {}
    try:
        got = repos.downloads(api, [(e["repo"], e["files"][0]["name"]) for e in ports]) if api else {}
    except net.Refused as x:
        print("счётчики загрузок прежние:", x, flush=True)
    for e in ports:
        e["downloads"] = got.get((e["repo"], e["files"][0]["name"]), was.get(e["id"], 0))


def write_own(api):
    """personal/ports.json — порты самого владельца, перечисленные в personal/rules.json. В git их нет, и на общий список они не влияют."""
    rules = load("personal/rules.json", {})
    cards, names = know(api, rules)
    rules = now(rules, load("state/moved.json", {}))
    looked, _ = open_up(givers(api, cards, names, rules), names, rules, look.Memory(at("state/facts"), at("state/icons")))
    ready = [n for n in names if looked.get(n) and looked[n]["files"]]
    ids = book.ids([cards[n]["repo"] for n in ready], {}, {})
    ports = [book.entry(ids[n], cards[n], looked[n], None, rules[n]) for n in ready]
    for e in ports:
        if why := book.wrong(e, own=True):
            sys.exit("%s: %s" % (e["repo"], why))
    put_out("personal", ports)
    print("в личном списке", len(ready), "из", len(rules), flush=True)


def put_out(folder, ports):
    pictures(folder, ports)
    save(folder + "/ports.json", {"format": 1, "made": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "ports": ports}, rows="ports")


def is_picture(path):
    """Программа рисует JPEG и PNG, а вшито в порты бывает всякое: и BMP, и страница с ошибкой."""
    if not os.path.exists(path):
        return False
    with open(path, "rb") as f:
        return f.read(8).startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n"))


def pictures(folder, ports):
    """icons — ровно те значки, что есть в списке. Потерялся значок или он не картинка — запись без него, программа покажет букву."""
    folder += "/icons"
    os.makedirs(at(folder), exist_ok=True)
    for e in ports:
        there, here = at(folder, e["icon"] + ".jpg"), at("state/icons", e["icon"] + ".jpg")
        if e["icon"] and not os.path.exists(there) and os.path.exists(here):
            shutil.copyfile(here, there)
        if not is_picture(there):
            e["icon"] = ""
    for name in set(os.listdir(at(folder))) - {e["icon"] + ".jpg" for e in ports}:
        os.remove(at(folder, name))


def main(todo):
    api = net.Api(os.environ.get("GITHUB_TOKEN", ""))
    if "find" in todo:
        catalogs()
        other_lists()
        look_for(api)
    if "hub" in todo:
        look_at(api, {r["repo"] for r in load("state/porthub.json", [])})
    if "look" in todo:
        look_at(api, everyone(), full=True)
    if "where" in todo:
        ask_folders()
    if "own" in todo:
        write_own(api)
    if "book" in todo:
        write_book("anyway" in todo, api)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main(sys.argv[1:] or ["find", "look", "where", "book"])
    except net.NoKey as x:
        sys.exit("ОСТАНОВКА: %s" % x)
