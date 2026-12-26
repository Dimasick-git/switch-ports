"""Сложить список из того, что уже выяснено: на маленьком state/ в пустой папке."""
import contextlib
import io
import json
import os
import re
import tempfile
import unittest
import unittest.mock

import scan
from tests.make import nro
from tests.server import Server
from tests.test_judge import card, looked


class Folder(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        was, scan.HERE = scan.HERE, self.dir.name
        self.addCleanup(setattr, scan, "HERE", was)
        scan.save("lists/rules.json", {})
        self.cards, self.looked = {}, {}


class Book(Folder):
    def add(self, repo, was="", icon="", **k):
        c = dict(card(repo, "Port of a game"), license="MIT", readme="")
        got = looked(repo.split("/")[1], **k)
        got["files"][0].update({"url": "https://github.com/%s/releases/download/1/a.zip" % repo, "sha256": repo.encode().hex().ljust(64, "0")[:64], "from": "switch/", "to": "switch/", "binary": "switch/x/x.nro"})
        got["files"][0]["programs"][0]["icon"] = icon
        self.cards[repo.lower()] = c
        self.looked[repo.lower()] = got
        if was:
            scan.save("state/moved.json", dict(scan.load("state/moved.json", {}), **{was.lower(): repo.lower()}))

    def book(self, api=None):
        scan.save("state/cards.json", self.cards)
        scan.save("state/looked.json", self.looked)
        with contextlib.redirect_stdout(io.StringIO()):
            scan.write_book(api=api)
        return {e["repo"]: e for e in scan.load("out/ports.json", {})["ports"]}

    def picture(self, path, data=b"\xff\xd8\xff\xe0jpeg"):
        os.makedirs(os.path.dirname(scan.at(path)), exist_ok=True)
        with open(scan.at(path), "wb") as f:
            f.write(data)

    def test_renamed_repository_is_still_known(self):
        self.add("New/game-nx", was="Old/game")
        scan.save("state/porthub.json", [{"repo": "Old/game", "kind": "native", "state": "playable", "platform": "PC", "title": "The Game"}])
        self.assertEqual(self.book()["New/game-nx"]["title"], "The Game")

    def test_id_stays_when_repository_is_renamed(self):
        self.add("Old/game")
        self.assertEqual(self.book()["Old/game"]["id"], "game")
        self.cards, self.looked = {}, {}
        self.add("New/game-nx", was="Old/game")
        self.assertEqual(self.book()["New/game-nx"]["id"], "game")

    def test_package_of_the_store_keeps_its_name(self):
        self.add("a/fheroes2-git")
        scan.save("state/store.json", {"a/fheroes2-git": [{"name": "fheroes2", "category": "game", "title": "fheroes2"}]})
        self.assertEqual(self.book()["a/fheroes2-git"]["id"], "fheroes2")

    def test_launchers_a_person_must_choose_from_are_named(self):
        self.add("A/game")
        self.looked["a/game"]["launchers"] = ["Game.nsp", "Other.nsp"]
        self.assertIn("A/game", self.book())            # сам порт в списке, ждёт только ярлык
        self.assertEqual(scan.load("out/review.json", {}), {"A/game": "ярлыков несколько, нужно правило launcher: Game.nsp, Other.nsp"})

    def test_entry_home_would_refuse_is_left_out(self):
        self.add("a/good-nx")
        self.add("b/bad-nx")
        self.looked["b/bad-nx"]["files"][0]["url"] = "https://example.com/x.nro"
        self.assertEqual(sorted(self.book()), ["a/good-nx"])
        self.assertIn("ссылка", scan.load("out/skipped.json", {})["b/bad-nx"])

    def test_fork_older_than_its_source_is_left_out(self):
        for repo, date in (("a/x-nx", "2026-05-01T00:00:00Z"), ("b/x-nx", "2026-01-01T00:00:00Z"), ("c/x-nx", "2026-06-01T00:00:00Z"), ("d/x-nx", "2025-01-01T00:00:00Z")):
            self.add(repo)
            self.looked[repo]["date"] = date
            self.cards[repo].update({} if repo == "a/x-nx" else {"fork": True, "parent": "gone/x-nx" if repo == "d/x-nx" else "A/x-NX"})
        self.assertEqual(sorted(self.book()), ["a/x-nx", "c/x-nx", "d/x-nx"])
        self.assertIn("a/x-nx", scan.load("out/skipped.json", {})["b/x-nx"])
        scan.save("lists/rules.json", {"b/x-nx": {"put": "yes"}})
        self.assertIn("b/x-nx", self.book())

    def test_source_of_a_listed_fork_is_a_game_too(self):
        """По словам исходного проекта игру не узнать, но его форк уже в списке."""
        for fork, source, about in (("a/game-nx", "up/stream", "Port of a game"), ("b/some-nx", "up/tool", "Save manager for Nintendo Switch")):
            self.add(fork)
            self.add(source)
            self.cards[fork].update(fork=True, parent=source.title(), about=about)
            self.cards[source].update(about="Some project")
            self.looked[fork]["date"] = "2026-06-01T00:00:00Z"
        self.assertEqual(sorted(self.book()), ["a/game-nx", "up/stream"])

    def test_author_of_known_ports(self):
        """«Hero of Sparta for Nintendo Switch» — по словам не понять, но у автора уже два порта на PortHub."""
        for repo in ("maker/one-nx", "maker/two-nx", "maker/sparta_nx", "other/sparta_nx"):
            self.add(repo)
            self.cards[repo].update(about="Hero of Sparta for Nintendo Switch", readme="Use your own copy of the game.")
        for repo, about, readme in (("maker/boot2android", "Reboot to Android from HorizonOS", ""), ("maker/localsend-nx", "Unofficial LocalSend client for the Nintendo Switch", "Use your own copy of the game."), ("maker/some-shell", "3DShell port for the Nintendo Switch.", "")):
            self.add(repo)                                                      # и среди них же — программы, которые не игры
            self.cards[repo].update(about=about, readme=readme)
        scan.save("state/porthub.json", [{"repo": r, "title": "T", "platform": "PC", "kind": "native", "state": "playable"} for r in ("Maker/one-nx", "maker/two-nx")])
        self.assertEqual(sorted(self.book()), ["maker/one-nx", "maker/sparta_nx", "maker/two-nx"])

    def test_pictures_follow_the_list(self):
        self.picture("state/icons/aa.jpg")
        self.picture("out/icons/gone.jpg")
        self.add("a/one", icon="aa")
        self.add("a/two", icon="lost")
        got = self.book()
        self.assertEqual((got["a/one"]["icon"], got["a/two"]["icon"]), ("aa", ""))
        self.assertEqual(os.listdir(scan.at("out/icons")), ["aa.jpg"])

    def test_what_the_program_cannot_draw_is_left_out(self):
        self.picture("state/icons/aa.jpg", b"\x89PNG\r\n\x1a\npng")
        self.picture("state/icons/bb.jpg", b"BM6D\0\0")
        self.picture("out/icons/cc.jpg", b"<?xml version")
        for n, icon in enumerate(("aa", "bb", "cc")):
            self.add("a/%d" % n, icon=icon)
        got = self.book()
        self.assertEqual([got["a/%d" % n]["icon"] for n in range(3)], ["aa", "", ""])
        self.assertEqual(os.listdir(scan.at("out/icons")), ["aa.jpg"])

    def test_list_that_shrank_is_not_written(self):
        for i in range(40):
            self.add("a/game%d" % i)
        self.book()
        for i in range(10):
            del self.cards["a/game%d" % i]
        with self.assertRaises(SystemExit):
            self.book()
        self.assertEqual(len(scan.load("out/ports.json", {})["ports"]), 40)

    def test_a_few_may_leave(self):
        for i in range(40):
            self.add("a/game%d" % i)
        self.book()
        del self.cards["a/game1"]
        self.assertEqual(len(self.book()), 39)

    def test_how_many_times_it_was_downloaded(self):
        """По этому числу HOME ставит впереди популярное."""
        self.add("a/one")
        self.assertEqual(self.book()["a/one"]["downloads"], 0)
        with unittest.mock.patch.object(scan.repos, "downloads", lambda api, files: {f: 40 + len(f[1]) for f in files}):
            self.assertEqual(self.book(api="GitHub")["a/one"]["downloads"], 40 + len(self.looked["a/one"]["files"][0]["name"]))

    def test_numbers_of_yesterday_when_github_refuses(self):
        def refuse(api, files):
            raise scan.net.Refused("лимит")
        self.add("a/one")
        with unittest.mock.patch.object(scan.repos, "downloads", lambda api, files: {f: 7 for f in files}):
            self.book(api="GitHub")
        with unittest.mock.patch.object(scan.repos, "downloads", refuse):
            self.assertEqual(self.book(api="GitHub")["a/one"]["downloads"], 7)

    def test_list_is_one_line_per_port(self):
        self.add("a/one")
        self.add("a/two")
        self.book()
        with open(scan.at("out/ports.json"), encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(text.count("\n"), 4)
        self.assertEqual(len(json.loads(text)["ports"]), 2)


class Catalogs(Folder):
    """Чужие каталоги: один не ответил — его прошлые ссылки остаются."""

    def write(self, path, text):
        os.makedirs(os.path.dirname(scan.at(path)), exist_ok=True)
        with open(scan.at(path), "w", encoding="utf-8") as f:
            f.write(text)

    def look_for(self, with_files=lambda api, part: [], perhaps=lambda api, part: part, authors=lambda api, part: [], search=lambda api, q: ["c/found"]):
        with unittest.mock.patch.object(scan.find, "search", search), unittest.mock.patch.object(scan.find, "authors", authors), \
                unittest.mock.patch.object(scan.repos, "with_files", with_files), unittest.mock.patch.object(scan.repos, "perhaps", perhaps), contextlib.redirect_stdout(io.StringIO()):
            scan.look_for(unittest.mock.Mock(asked=0))
        return scan.load("state/found.json", {})

    def test_key_not_accepted(self):
        """Ключ не подошёл — встали, а не записали «ничего не нашлось»."""
        def deny(api, q):
            raise scan.net.NoKey("ключ")
        scan.save("state/found.json", {"a/old": ["q"]})
        self.write("lists/queries.txt", "switch port\n")
        self.write("lists/games.txt", "")
        with unittest.mock.patch.object(scan.find, "search", deny), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(scan.net.NoKey):
            scan.look_for(unittest.mock.Mock(asked=0))
        self.assertEqual(scan.load("state/found.json", {}), {"a/old": ["q"]})

    def test_free_games_that_say_nothing_about_switch(self):
        """Игра выпускает сборку для Switch, а в описании о ней ни слова: таких ищем по файлам в списках свободных игр, раз в неделю."""
        asked = []

        def with_files(api, part):
            asked.extend(part)
            return [n for n in part if n == "a/one"]
        self.write("lists/queries.txt", "topic:switch-port\n")
        with Server({"/games": b"https://github.com/a/one https://github.com/b/two"}) as s:
            self.write("lists/games.txt", "# игры\n%s/games\n" % s.url)
            self.assertEqual(self.look_for(with_files), {"a/one": ["games"], "c/found": ["topic:switch-port"]})
            self.assertEqual((sorted(asked), scan.listed()), (["a/one", "b/two"], {"a/one"}))
            self.assertEqual((sorted(self.look_for(with_files)), len(asked)), (["a/one", "c/found"], 2))
            self.write("lists/games.txt", "%s/gone\n" % s.url)
            scan.save("state/search.json", {"full": "2020-01-01", "last": "2020-01-01"})        # через неделю список не ответил — прошлые находки остаются
            self.assertEqual((sorted(self.look_for(with_files)), scan.listed()), (["a/one", "c/found"], {"a/one"}))

    def test_only_those_with_files_for_switch_stay(self):
        """Сколько бы вопросов ни нашли репозиторий, о его файлах спрашиваем раз; о тех, кто в чужих списках, не спрашиваем вовсе."""
        asked = []

        def perhaps(api, part):
            asked.extend(part)
            return [n for n in part if n != "c/pc"]
        self.write("lists/queries.txt", "topic:switch-port\nnx port\n")
        self.write("lists/games.txt", "")
        scan.save("state/porthub.json", [{"repo": "Hub/One"}])
        got = self.look_for(perhaps=perhaps, search=lambda api, q: ["c/found", "c/pc", "Hub/One"], authors=lambda api, part: ["c/found", "c/more"])
        self.assertEqual({k: sorted(v) for k, v in got.items()}, {"Hub/One": ["nx port", "porthub", "topic:switch-port"], "c/found": ["author", "nx port", "topic:switch-port"], "c/more": ["author"]})
        self.assertEqual(sorted(asked), ["c/found", "c/more", "c/pc"])

    def test_files_github_says_nothing_about(self):
        def perhaps(api, part):
            raise scan.net.Refused("нет ответа")
        self.write("lists/queries.txt", "topic:switch-port\n")
        self.write("lists/games.txt", "")
        scan.save("state/found.json", {"a/old": ["q"]})
        self.assertEqual(sorted(self.look_for(perhaps=perhaps)), ["a/old"])
        self.assertEqual(scan.load("state/search.json", {}), {})

    def test_author_github_says_nothing_about(self):
        """GitHub не ответил об одном авторе — обход идёт дальше, прошлые находки остаются, а завтра спросим обо всех снова."""
        def authors(api, part):
            if "hub" in part:
                raise scan.net.Refused("нет ответа")
            return ["%s/other" % login for login in part]
        self.write("lists/queries.txt", "topic:switch-port\n")
        self.write("lists/games.txt", "")
        scan.save("state/found.json", {"hub/old": ["author"]})
        scan.save("state/porthub.json", [{"repo": "Hub/One"}, {"repo": "me/two"}])
        self.assertEqual(sorted(self.look_for(authors=authors)), ["Hub/One", "c/found", "hub/old", "me/other", "me/two"])
        self.assertEqual(scan.load("state/search.json", {}), {})

    def test_games_of_the_store_are_looked_at_too(self):
        self.write("lists/queries.txt", "topic:switch-port\n")
        self.write("lists/games.txt", "")
        scan.save("state/porthub.json", [{"repo": "Hub/One"}])
        scan.save("state/store.json", {"a/game-nx": [{"category": "game", "name": "game", "title": "Game"}], "b/tool": [{"category": "tool", "name": "tool", "title": "Tool"}]})
        self.assertEqual(sorted(self.look_for()), ["Hub/One", "a/game-nx", "c/found"])

    def test_links_of_every_list(self):
        with Server({"/one": b"https://github.com/a/one-nx", "/two": b"https://github.com/b/two-nx https://github.com/c/three-nx"}) as s:
            self.write("lists/catalogs.txt", "# списки\n%s/one\n%s/two\n%s/gone\n" % (s.url, s.url, s.url))
            scan.save("state/links.json", {s.url + "/gone": ["d/old-nx"], s.url + "/two": ["x/x"], "http://removed": ["y/y"]})
            with contextlib.redirect_stdout(io.StringIO()):
                scan.other_lists()
            self.assertEqual(scan.load("state/links.json", {}), {s.url + "/one": ["a/one-nx"], s.url + "/two": ["b/two-nx", "c/three-nx"], s.url + "/gone": ["d/old-nx"]})
            self.assertEqual(scan.listed(), {"a/one-nx", "b/two-nx", "c/three-nx", "d/old-nx"})


class GitHub:
    """Отвечает о репозиториях всё, что бы ни спросили; помнит, о ком спрашивали подробно."""

    def __init__(self, server):
        self.server, self.full, self.asked = server, [], 0

    def graphql(self, query, **v):
        names = re.findall(r'(r\d+): repository\(owner: "([^"]+)", name: "([^"]+)"\)', query)
        if "readme" in query:
            self.full += [n for _, _, n in names]
        about = {"port-nx": "Port of a game to Switch", "tool": "Save manager for Nintendo Switch", "listed": "Save manager for Nintendo Switch", "fork-nx": "Port of a game to Switch", "stream": "Some project", "data": "Save manager for Nintendo Switch"}
        parent = {"fork-nx": {"nameWithOwner": "up/stream"}}
        return {a: {"nameWithOwner": {"old/data": "a/tool"}.get(o + "/" + n, o + "/" + n), "description": about[n], "licenseInfo": None, "stargazerCount": 1, "isArchived": False, "isFork": n in parent, "isPrivate": False, "homepageUrl": None, "parent": parent.get(n),
                    "isLocked": False, "isDisabled": False, "hasIssuesEnabled": True, "isBlankIssuesEnabled": True, "issueTemplates": None,
                    "repositoryTopics": {"nodes": []}, "readme": None, "createdAt": "2024-01-01T00:00:00Z", "releases": {"nodes": [{
                        "tagName": "1", "name": "", "isDraft": False, "isPrerelease": False, "publishedAt": "2024-01-01T00:00:00Z", "description": "",
                        "releaseAssets": {"nodes": [{"name": n + ".nro", "size": len(PROGRAM), "digest": None, "downloadUrl": self.server.url + "/a.nro", "updatedAt": n}]}}]}} for a, o, n in names}        # день у каждого свой: записка о файле одна на адрес и день


PROGRAM = nro({0: ("Some Port", "Me")}, strings=b"\0sdmc:/switch/some/data\0")


class LookAt(Folder):
    def setUp(self):
        super().setUp()
        here = unittest.mock.patch.object(scan.book, "wrong", lambda e, own=False: "")        # файлы здесь отдаёт свой сервер, а не GitHub
        here.start()
        self.addCleanup(here.stop)

    def run_look(self, *names, **k):
        with Server({"/a.nro": PROGRAM}) as s, contextlib.redirect_stdout(io.StringIO()):
            gh = GitHub(s)
            scan.look_at(gh, names, **k)
        return sorted(gh.full), scan.load("state/looked.json", {})

    def test_plain_tools_are_not_opened(self):
        full, looked_at = self.run_look("a/port-nx", "a/tool")
        self.assertEqual((full, sorted(looked_at)), (["port-nx"], ["a/port-nx"]))
        self.assertEqual(looked_at["a/port-nx"]["files"][0]["programs"][0]["name"], "Some Port")

    def test_listed_and_known_ones_are_opened_whatever_they_say(self):
        scan.save("state/ids.json", {"a/listed": "listed"})
        self.assertEqual(self.run_look("a/listed")[0], ["listed"])
        scan.save("state/ids.json", {})
        scan.save("state/porthub.json", [{"repo": "a/tool"}])
        self.assertEqual(self.run_look("a/tool")[0], ["tool"])

    def test_source_of_a_fork_is_looked_at_too(self):
        """Исходный проект нередко выпускает сборку для Switch и сам, а поиск его не показывает: в описании о ней ни слова."""
        self.assertEqual(sorted(self.run_look("a/fork-nx", full=True)[1]), ["a/fork-nx", "up/stream"])
        scan.save("lists/rules.json", {"up/stream": {"put": "no"}})
        self.assertEqual(sorted(self.run_look("a/fork-nx", full=True)[1]), ["a/fork-nx"])
        scan.save("lists/rules.json", {})
        with unittest.mock.patch.object(scan.pick, "named", lambda names: False):
            self.assertEqual(sorted(self.run_look("a/fork-nx", full=True)[1]), ["a/fork-nx"])

    def test_everyone_named_by_hand_is_looked_at(self):
        """Порт вписан в правила рукой, а поиск о нём молчит."""
        scan.save("state/found.json", {"a/found": ["topic:x"]})
        scan.save("state/ids.json", {"b/listed": "listed", "b/listed#two": "two"})
        scan.save("lists/rules.json", {"c/by-hand": {"put": "yes"}, "c/by-hand#two": {"put": "yes"}, "d/no": {"put": "no"}, "e/title": {"title": "X"}})
        self.assertEqual({scan.whole(n) for n in scan.everyone()}, {"a/found", "b/listed", "c/by-hand"})

    def left(self):
        return [len(os.listdir(scan.at("state/" + d))) for d in ("facts", "icons")]

    def test_full_round_forgets_what_is_gone(self):
        self.run_look("a/port-nx", "a/tool", full=True)
        self.assertEqual((self.left(), sorted(scan.load("state/glance.json", {}))), ([1, 1], ["a/port-nx", "a/tool"]))
        _, looked_at = self.run_look("a/tool", full=True)
        self.assertEqual((looked_at, self.left(), sorted(scan.load("state/glance.json", {}))), ({}, [0, 0], ["a/tool"]))

    def test_partial_round_forgets_nothing(self):
        self.run_look("a/port-nx", "a/tool", full=True)
        _, looked_at = self.run_look("a/tool")
        self.assertEqual((sorted(looked_at), self.left(), len(scan.load("state/glance.json", {}))), (["a/port-nx"], [1, 1], 2))

    def test_round_with_trouble_forgets_nothing(self):
        self.run_look("a/port-nx", full=True)
        was, scan.look.at = scan.look.at, lambda *a: 1 / 0
        self.addCleanup(setattr, scan.look, "at", was)
        self.run_look("a/port-nx", full=True)
        self.assertEqual(self.left(), [1, 1])

    def test_own_list_is_apart_from_the_common_one(self):
        scan.save("lists/rules.json", {"a/port-nx": {"put": "no", "why": "личный список"}})
        scan.save("personal/rules.json", {"a/port-nx": {"title": "My Port", "free": True}})
        with Server({"/a.nro": PROGRAM}) as s, contextlib.redirect_stdout(io.StringIO()):
            scan.write_own(GitHub(s))
            scan.write_book()
        got = scan.load("personal/ports.json", {})["ports"]
        self.assertEqual([(e["id"], e["title"], e["needs"], e["files"][0]["to"]) for e in got], [("port-nx", "My Port", None, "switch/port-nx/port-nx.nro")])
        self.assertEqual(os.listdir(scan.at("personal/icons")), [got[0]["icon"] + ".jpg"])
        self.assertEqual(scan.load("out/ports.json", {})["ports"], [])
        self.assertEqual(scan.load("state/ids.json", {}), {})
        self.assertEqual(scan.load("state/looked.json", {}), {})

    def folder(self):
        with contextlib.redirect_stdout(io.StringIO()):
            scan.write_book()
        return [e["binary"].rsplit("/", 1)[0] for e in scan.load("out/ports.json", {})["ports"]]

    def test_doubtful_programs_are_asked_where_they_look(self):
        with Server({"/a.nro": PROGRAM}) as s, contextlib.redirect_stdout(io.StringIO()):
            scan.look_at(GitHub(s), ["a/port-nx"])
            self.assertEqual(self.folder(), ["switch/port-nx"])
            os.remove(scan.at("out/ports.json"))
            asked = len(s.seen)
            scan.ask_folders()
            self.assertGreater(len(s.seen), asked)
            asked = len(s.seen)
            scan.ask_folders()
            self.assertEqual(len(s.seen), asked)
        self.assertEqual(self.folder(), ["switch/some"])

    def test_folder_stays_while_the_program_does_not_mind(self):
        self.run_look("a/port-nx")
        self.assertEqual(self.folder(), ["switch/port-nx"])
        cards = scan.load("state/cards.json", {})
        cards["a/port-nx"]["readme"] = "Copy to /switch/new/port.nro"
        scan.save("state/cards.json", cards)
        key = scan.load("state/looked.json", {})["a/port-nx"]["files"][0]["sha256"]
        scan.save("state/where.json", {key: {}})
        self.assertEqual(self.folder(), ["switch/port-nx"])
        scan.save("state/where.json", {key: {"new": 1}})
        self.assertEqual(self.folder(), ["switch/new"])

    def test_two_games_of_one_repository(self):
        """«владелец/репозиторий#часть» в правилах — ещё одна игра того же репозитория, пусть и под прежним его именем: карточка общая, запись своя."""
        scan.save("state/moved.json", {"old/port": "a/port-nx"})
        scan.save("lists/rules.json", {"a/port-nx": {"put": "yes", "title": "One"}, "Old/Port#Two": {"put": "yes", "title": "Two", "take": ["*.nro"]}, "a/port-nx#three": {"put": "yes", "title": "Three", "take": ["no.nro"]}, "gone/port#two": {"put": "yes"}})
        full, looked_at = self.run_look("a/port-nx", full=True)
        self.assertEqual((full, sorted(looked_at)), (["port-nx"], ["a/port-nx", "a/port-nx#three", "a/port-nx#two"]))
        self.folder()
        self.assertEqual([(e["id"], e["title"], e["repo"]) for e in scan.load("out/ports.json", {})["ports"]], [("port-nx", "One", "a/port-nx"), ("port-nx-two", "Two", "a/port-nx")])
        self.assertEqual(scan.load("out/skipped.json", {}), {"a/port-nx#three": "в выпусках нет файлов для Switch"})
        self.assertEqual(self.run_look(*scan.load("state/ids.json", {}), full=True), ([], looked_at))         # имена записей — тоже список репозиториев

    def test_free_game_of_another_repository_comes_along(self):
        """Игру отдаёт даром другой репозиторий, а в правиле он ещё под прежним именем: спрашиваем и о нём, но сам он в список не попадает."""
        scan.save("state/moved.json", {"old/data": "a/tool"})
        scan.save("lists/rules.json", {"a/port-nx": {"put": "yes", "bring": [{"repo": "Old/Data", "file": "*.nro", "to": "switch/port-nx/free.bin"}]}})
        full, looked_at = self.run_look("a/port-nx", full=True)
        self.assertEqual((full, sorted(looked_at)), (["data", "port-nx"], ["a/port-nx"]))
        self.assertEqual([(g["repo"], g["to"], g["kind"]) for g in looked_at["a/port-nx"].get("gifts", [])], [("a/tool", "switch/port-nx/free.bin", "file")])
        self.folder()
        self.assertEqual([(e["id"], [f["to"] for f in e["files"]]) for e in scan.load("out/ports.json", {})["ports"]], [("port-nx", ["switch/port-nx/port-nx.nro", "switch/port-nx/free.bin"])])

    def test_free_game_that_is_gone_does_not_drop_the_port(self):
        """Раздачу убрали: порт остаётся в списке таким, каким его видели в прошлый раз."""
        rule = {"put": "yes", "bring": [{"repo": "a/tool", "file": "*.nro", "to": "switch/port-nx/free.bin"}]}
        scan.save("lists/rules.json", {"a/port-nx": rule})
        was = self.run_look("a/port-nx", full=True)[1]
        scan.save("lists/rules.json", {"a/port-nx": dict(rule, bring=[dict(rule["bring"][0], file="*.zip")])})
        self.assertEqual(self.run_look("a/port-nx", full=True)[1], was)
        self.assertEqual(len(was["a/port-nx"]["gifts"]), 1)

    def test_words_of_the_owner_reach_the_choice_of_files(self):
        scan.save("lists/rules.json", {"a/port-nx": {"put": "yes", "skip": ["*.nro"]}})
        self.assertEqual(self.run_look("a/port-nx")[1], {"a/port-nx": None})

    def test_word_no_by_hand_saves_the_work(self):
        scan.save("lists/rules.json", {"a/port-nx": {"put": "no", "why": "так"}})
        self.assertEqual(self.run_look("a/port-nx")[0], [])


if __name__ == "__main__":
    unittest.main()
