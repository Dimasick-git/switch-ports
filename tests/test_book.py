"""Из всего, что узнал сканер, складывается одна запись списка."""
import unittest

from ports import book


def card(**k):
    return dict({"repo": "NaGaa95/hl2_nx", "about": "🎮 Port of Half Life 2 for Switch.", "license": "MIT", "stars": 9, "issues": True, "template": "", "archived": False, "fork": False, "parent": "", "topics": [], "home": "",
                 "created": "2025-01-01T00:00:00Z", "releases": [],
                 "readme": "### How to install\nTake files from your own copy and create `/switch/hl2/` on your SD card.\n```\n/switch/hl2/hl2_nx.nro\n```\n"}, **k)


def looked(kind="nro", **k):
    f = {"name": "hl2_nx-v1.2.nro", "url": "https://github.com/NaGaa95/hl2_nx/releases/download/v1.2/hl2_nx-v1.2.nro", "size": 100, "sha256": "ab" * 32, "kind": "nro", "from": "", "to": "switch/hl2_nx-v1.2/",
         "binary": "switch/hl2_nx-v1.2/hl2_nx-v1.2.nro", "count": 1, "extra": 0, "bytes": 100, "data": 0, "game": [], "system": [], "left": [], "odd": "",
         "programs": [{"path": "hl2_nx.nro", "name": "Half-Life 2", "author": "NaGa", "version": "1.2.0", "icon": "0123", "size": 100}]}
    if kind == "zip":
        f.update(name="hl2.zip", kind="zip", **{"from": "switch/", "to": "switch/", "binary": "switch/hl2/hl2.nro", "bytes": 500})
    f.update(k.pop("file", {}))
    return dict({"tag": "v1.2", "date": "2026-11-05T10:00:00Z", "pre": False, "notes": "**Fixed** sound", "files": [f], "others": [], "package": [], "closed": []}, **k)


HUB = {"repo": "NaGaa95/hl2_nx", "kind": "native", "state": "playable", "platform": "Android", "title": "Half-Life 2"}


class Entry(unittest.TestCase):
    def test_everything_in_its_place(self):
        e = book.entry("hl2_nx", card(), looked(), HUB, {})
        self.assertEqual({k: e[k] for k in ("id", "title", "author", "about", "license", "repo", "tag", "version", "date", "platform", "kind", "state", "size", "unpacked", "icon")}, {
            "id": "hl2_nx", "title": "Half-Life 2", "author": "NaGa", "about": "Port of Half Life 2 for Switch.", "license": "MIT", "repo": "NaGaa95/hl2_nx", "tag": "v1.2", "version": "1.2",
            "date": "2026-11-05", "platform": "Android", "kind": "native", "state": "playable", "size": 100, "unpacked": 100, "icon": "0123"})
        self.assertEqual(e["news"], "Fixed sound")

    def test_platform_from_the_words_of_the_author(self):
        words = card(about="Fallout 3 (Xbox 360) static recompilation for Nintendo Switch")
        self.assertEqual([book.entry("a", words, looked(), *w)["platform"] for w in ((None, {}), (HUB, {}), (HUB, {"platform": "PC"}))], ["Xbox 360", "Android", "PC"])
        self.assertEqual(book.entry("a", words, looked(), None, {})["needs"]["platform"], "Xbox 360")
        by_hand = book.entry("a", words, looked(), None, {"needs": {"platform": "PC"}})                    # чьи файлы нужны, оттуда и игра
        self.assertEqual((by_hand["platform"], by_hand["needs"]["platform"]), ("PC", "PC"))

    def test_bare_program_goes_where_its_author_says(self):
        e = book.entry("hl2_nx", card(), looked(), HUB, {})
        self.assertEqual(e["binary"], "switch/hl2/hl2_nx.nro")
        self.assertEqual(e["files"], [{"name": "hl2_nx-v1.2.nro", "url": looked()["files"][0]["url"], "size": 100, "sha256": "ab" * 32, "kind": "nro", "to": "switch/hl2/hl2_nx.nro"}])

    def test_bare_program_with_no_word_from_the_author(self):
        e = book.entry("hl2_nx", card(readme=""), looked(), HUB, {})
        self.assertEqual(e["binary"], "switch/hl2_nx/hl2_nx.nro")

    def test_archive_ready_for_the_card_stays_as_it_is(self):
        e = book.entry("hl2_nx", card(), looked("zip"), HUB, {})
        self.assertEqual((e["binary"], e["files"][0]["from"], e["files"][0]["to"], e["unpacked"]), ("switch/hl2/hl2.nro", "switch/", "switch/", 500))

    def test_archive_without_a_card_layout_goes_where_its_author_says(self):
        e = book.entry("hl2_nx", card(), looked("zip", file={"from": "build/", "to": "switch/other/", "binary": "switch/other/a/b.nro"}), HUB, {})
        self.assertEqual((e["binary"], e["files"][0]["to"]), ("switch/hl2/a/b.nro", "switch/hl2/"))

    def test_archive_moved_by_hand(self):
        """Две разные игры собраны под одно имя папки: одну из них переселяем вместе со всем, что лежит рядом с программой."""
        got = looked("zip", file={"binary": "switch/engine/engine.nro"})
        e = book.entry("hl2_nx", card(), got, HUB, {"move": "switch/nermal/"})
        self.assertEqual((e["binary"], e["files"][0]["from"], e["files"][0]["to"], e["needs"]["to"]), ("switch/nermal/engine.nro", "switch/engine/", "switch/nermal/", "switch/nermal/"))
        self.assertEqual(got["files"][0]["from"], "switch/")

    def test_archive_placed_by_hand(self):
        got = looked()
        got["files"] += [dict(got["files"][0], name=n, kind="data", to="switch/", placed=placed) for n, placed in (("levels.zip", True), ("more.zip", False))]
        self.assertEqual([f["to"] for f in book.entry("hl2_nx", card(), got, HUB, {})["files"]], ["switch/hl2/hl2_nx.nro", "switch/", "switch/hl2/"])

    def test_folder_that_the_program_looks_into(self):
        e = book.entry("hl2_nx", card(readme="Bring your own copy"), looked(), HUB, {}, said={"valve": 3})
        self.assertEqual((e["binary"], e["needs"]["to"]), ("switch/valve/hl2_nx.nro", "switch/valve/"))
        e = book.entry("hl2_nx", card(readme="Bring your own copy"), looked("zip"), HUB, {}, said={"valve": 3})
        self.assertEqual((e["binary"], e["needs"]["to"]), ("switch/hl2/hl2.nro", "switch/valve/"))

    def test_folder_of_the_last_list_and_of_the_owner(self):
        self.assertEqual(book.entry("hl2_nx", card(), looked(), HUB, {}, "switch/old/", {})["binary"], "switch/old/hl2_nx.nro")
        self.assertEqual(book.entry("hl2_nx", card(), looked(), HUB, {"folder": "switch/mine/"}, "switch/old/", {})["needs"]["to"], "switch/mine/")

    def test_program_named_by_the_owner(self):
        """В архиве несколько программ, и главная — не та, что первая: её называет правило."""
        two = [{"path": "switch/brewser.nro", "name": "brewser", "author": "N", "version": "3", "icon": "01", "size": 9}, {"path": "switch/pk/PK.nro", "name": "Survivor", "author": "V", "version": "1.2.0", "icon": "02", "size": 9}]
        got = looked("zip", file={"binary": "switch/brewser.nro", "programs": two})
        take = lambda rule: [book.entry("pk", card(readme=""), got, None, rule)[k] for k in ("title", "author", "icon", "binary")]
        self.assertEqual(take({}), ["brewser", "N", "01", "switch/brewser.nro"])
        self.assertEqual(take({"program": "PK.nro"}), ["Survivor", "V", "02", "switch/pk/PK.nro"])

    def test_where_to_write_about_a_mistake(self):
        self.assertEqual([(e["issues"], e["template"]) for e in (book.entry("x", card(**k), looked(), HUB, {}) for k in ({}, {"issues": False}, {"template": "bug.md"}))], [(True, ""), (False, ""), (True, "bug.md")])

    def test_news_give_no_way_to_the_game(self):
        self.assertEqual(book.entry("x", card(), looked(notes="New sound. Take the game from archive.org.\n- Fixed menu"), HUB, {})["news"], "New sound.\n• Fixed menu")

    def test_news_without_signatures_mail_and_papers(self):
        notes = "New sound, see README.md.\nCo-Authored-By: Somebody\n  signed-off-by: Nobody\n- Pix (Brazil): who.ever+x@mail.example.com\n- **CONTRIBUTING.md**, and the main branch by @who in https://github.com/a/b/pull/5\n- Fixed menu @ 60 FPS, thanks @who"
        self.assertEqual(book.entry("x", card(), looked(notes=notes), HUB, {})["news"], "New sound, see README.md.\n• Fixed menu @ 60 FPS, thanks @who")
        self.assertEqual(book.entry("x", card(), looked(notes="Step by step in ONLINE.txt or\nONLINE.md. Bring your disc."), HUB, {})["news"], "Step by step in ONLINE.txt or ONLINE.md. Bring your disc.")

    def test_author_from_the_rule(self):
        self.assertEqual([book.entry("x", card(), looked(), HUB, r)["author"] for r in ({}, {"author": "Somebody"})], ["NaGa", "Somebody"])

    def test_line_about_the_port(self):
        self.assertEqual(book.entry("x", card(about="Port of Lucid Blocks for the Switch;"), looked(), HUB, {})["about"], "Port of Lucid Blocks for the Switch")
        readme = "# Some port\n\n[![ci](a.svg)](b) **v1.2**\n\n> [!NOTE]\n> A native port of *Some Game* for the Switch. " + "It needs files. " * 30 + "\n\n## Install\nCopy it"
        got = book.entry("x", card(about="", readme=readme), looked(), HUB, {})["about"]
        self.assertTrue(got.startswith("A native port of Some Game for the Switch. It needs files."), got)
        self.assertTrue(len(got) <= 200 and got.endswith("."), got)
        self.assertEqual(book.entry("x", card(about="", readme="# Some port\n\n## Install\nCopy it"), looked(), HUB, {})["about"], "")

    def test_name_that_says_nothing(self):
        for name in ("nintendoswitch", "Switch", "app", "Hello World", "SDL2"):
            got = looked()
            got["files"][0]["programs"][0]["name"] = name
            self.assertEqual(book.entry("x", card(repo="a/flappybird-nx"), got, None, {})["title"], "flappybird-nx", name)

    def test_name_with_a_gap_is_not_a_name(self):
        e = book.entry("h4", card(readme="## Install\nNintendo Switch — `reHoMM4-v<version>-switch.nro` to `/switch/reHoMM4/`"), looked(file={"name": "reHoMM4-v0.5.7-switch.nro"}), HUB, {})
        self.assertEqual(e["binary"], "switch/reHoMM4/reHoMM4.nro")

    def test_package_of_the_system(self):
        e = book.entry("hl2_nx", card(readme=""), looked(file={"name": "hl2.nsp", "kind": "nsp", "to": "", "binary": "", "programs": [{"path": "hl2.nsp", "name": "", "author": "", "version": "", "icon": "", "size": 100}]}), HUB, {})
        self.assertEqual((e["binary"], e["title"], e["author"], e["needs"]["to"]), ("", "Half-Life 2", "NaGaa95", ""))
        self.assertEqual(sorted(e["files"][0]), ["kind", "name", "sha256", "size", "url"])

    def test_picture_put_by_the_toolchain_is_no_picture(self):
        got = looked()
        got["files"][0]["programs"][0]["icon"] = "0b942950df9fb30f"
        self.assertEqual(book.entry("a", card(), got, None, {})["icon"], "")

    def test_package_of_the_system_with_its_number(self):
        got = looked(file={"name": "a.nsp", "kind": "nsp", "to": "", "binary": "", "programs": [{"path": "a.nsp", "name": "", "author": "", "version": "", "icon": "", "size": 100}]})
        e = book.entry("a", card(), got, None, {"title_id": "0100963461c50000", "free": True, "icon": "abcd"})
        self.assertEqual((e["files"][0]["title"], e["needs"], e["icon"]), ("0100963461C50000", None, "abcd"))

    def test_free_data_goes_along_and_says_where_it_lies(self):
        far = "https://github.com/free/data/releases/download/v1/"
        gifts = [{"name": "set.zip", "url": far + "set.zip", "size": 50, "sha256": "ef" * 32, "kind": "data", "from": "set/", "to": "switch/hl2/id1/", "bytes": 70, "repo": "free/data"},
                 {"name": "a.mpq", "url": far + "a.mpq", "size": 6, "sha256": "ab" * 32, "kind": "file", "from": "", "to": "switch/hl2/spawn.mpq", "bytes": 6, "repo": "free/data"}]
        bare, e = book.entry("hl2_nx", card(), looked(), HUB, {}), book.entry("hl2_nx", card(), dict(looked(), gifts=gifts), HUB, {"bring": [{}]})
        self.assertTrue(bare["needs"] and e["needs"] is None)               # игра приехала с портом: своей копии он не просит
        self.assertEqual(e["files"][1:], [{k: v for k, v in g.items() if k != "bytes" and (k, v) != ("from", "")} for g in gifts])
        self.assertEqual((e["size"], e["unpacked"], e["binary"], book.wrong(e)), (bare["size"] + 56, bare["unpacked"] + 76, bare["binary"], ""))
        for field, value in {"repo": "free/other", "to": "switch/hl2/", "url": "https://example.org/a.mpq"}.items():
            self.assertTrue(book.wrong(dict(e, files=e["files"][:2] + [dict(e["files"][2], **{field: value})])), field)
        self.assertTrue(book.wrong(dict(e, files=e["files"][:2] + [dict(e["files"][2], to="switch/hl2/a.nro")])))
        self.assertTrue(book.wrong(dict(e, files=[e["files"][0], {k: v for k, v in e["files"][1].items() if k != "repo"}])))
        self.assertTrue(book.wrong(dict(e, files=e["files"][:1] + e["files"][1:2] * 8)))

    def test_launcher_for_the_main_screen(self):
        """Ярлык открывает программу по пути, который вписал автор. Раскладку выбрали мы — такой путь не наш, и нужен ли ярлык, скажет человек."""
        x = {"path": "Game.nsp", "url": looked()["files"][0]["url"], "size": 9, "sha256": "cd" * 32, "at": 70, "packed": 8, "crc": 5}
        want = {k: x[k] for k in ("url", "size", "sha256", "at", "packed", "crc")}
        ready, ours = looked("zip", launcher=x), looked(launcher=x)
        self.assertEqual(book.entry("hl2_nx", card(), ready, HUB, {})["launcher"], want)
        self.assertNotIn("launcher", book.entry("hl2_nx", card(), ours, HUB, {}))
        self.assertEqual(book.entry("hl2_nx", card(), ours, HUB, {"launcher": "*.nsp"})["launcher"], want)
        self.assertNotIn("launcher", book.entry("hl2_nx", card(), ready, HUB, {"move": "switch/other/"}))
        self.assertNotIn("launcher", book.entry("hl2_nx", card(), looked("zip", launcher=None), HUB, {}))
        self.assertNotIn("launcher", book.entry("hl2_nx", card(), looked("zip"), HUB, {}))

    def test_needs_files_of_the_own_copy(self):
        e = book.entry("hl2_nx", card(), looked(), HUB, {})
        self.assertEqual({k: e["needs"][k] for k in ("game", "platform", "to")}, {"game": "Half-Life 2", "platform": "Android", "to": "switch/hl2/"})
        self.assertIn("Take files from your own copy", e["needs"]["how"])

    def test_port_of_a_known_game_needs_files_even_if_the_author_is_silent(self):
        e = book.entry("hl2_nx", card(readme=""), looked(), HUB, {})
        self.assertEqual(e["needs"], {"game": "Half-Life 2", "platform": "Android", "to": "switch/hl2_nx/", "how": ""})

    def test_word_that_only_ends_with_switch(self):
        """Tetriswitch — это имя, а не «Tetri для Switch»."""
        for file, name in (("tetriswitch.nro", "tetriswitch.nro"), ("chessswitch.nro", "chessswitch.nro"), ("2PlanesSwitch.nro", "2Planes.nro"), ("dw3-switch.nro", "dw3.nro"), ("reHoMM4-v0.5.7-switch.nro", "reHoMM4.nro"), ("Switch.nro", "Switch.nro")):
            self.assertEqual(book._program(file, "", ""), name)

    def test_name_of_the_game_is_not_the_name_of_the_port(self):
        for title, game in (("Buckshot Roulette NX", "Buckshot Roulette"), ("Castlevania 64: Recompiled", "Castlevania 64"), ("Sonic Advance Recomp", "Sonic Advance"), ("postal-nx", "postal"),
                            ("Skate 3 Recompiled NX", "Skate 3"), ("LYNX", "LYNX"), ("NX", "NX"), ("Half-Life 2", "Half-Life 2")):
            e = book.entry("a", card(), looked(), HUB, {"title": title})
            self.assertEqual((e["title"], e["needs"]["game"]), (title, game))
        self.assertEqual(book.entry("a", card(), looked(), HUB, {"title": "X NX", "needs": {"game": "Mega Man NX"}})["needs"]["game"], "Mega Man NX")

    def test_free_game_needs_nothing(self):
        self.assertIsNone(book.entry("pong", card(readme="A free game."), looked(), None, {})["needs"])
        self.assertIsNone(book.entry("hl2_nx", card(), looked(), HUB, {"free": True})["needs"])

    def test_words_by_hand_win(self):
        e = book.entry("hl2_nx", card(), looked(), HUB, {"title": "HL2", "platform": "PC", "needs": {"to": "switch/x/"}, "about": "Своё"})
        self.assertEqual((e["title"], e["platform"], e["needs"]["to"], e["about"]), ("HL2", "PC", "switch/x/", "Своё"))

    def test_title_and_author_when_the_program_has_none(self):
        got = looked()
        got["files"][0]["programs"][0].update(name="hl2_nx", author="Unspecified Author")
        e = book.entry("hl2_nx", card(), got, None, {})
        self.assertEqual((e["title"], e["author"]), ("hl2_nx", "NaGaa95"))


class Namesakes(unittest.TestCase):
    def test_ports_of_one_game_are_told_apart_by_the_author(self):
        """Два порта одной игры под одним названием в списке не различить. Части одного выпуска и единственный порт остаются как есть."""
        ports = [{"title": "Max Payne", "repo": "maafeu/MPayne-nx"}, {"title": "MAX PAYNE", "repo": "fgsfdsfgs/max_nx"}, {"title": "Descent", "repo": "aagallag/DXX-Switch"},
                 {"title": "Blur", "repo": "one/blur"}, {"title": "Blur", "repo": "one/blur"}]
        book.apart(ports)
        self.assertEqual([e["title"] for e in ports], ["Max Payne (maafeu)", "MAX PAYNE (fgsfdsfgs)", "Descent", "Blur", "Blur"])

    def test_name_of_the_author_is_not_said_twice(self):
        ports = [{"title": "Postal", "repo": "lantus/postal-nx"}, {"title": "Postal", "repo": "Sch-LikA/postal-nx"}, {"title": "Postal (miraficus)", "repo": "miraficus/postal-nx"}]
        book.apart(ports)
        self.assertEqual([e["title"] for e in ports], ["Postal (lantus)", "Postal (Sch-LikA)", "Postal (miraficus)"])


class Ids(unittest.TestCase):
    def test_name_of_the_repository(self):
        self.assertEqual(book.ids(["NaGaa95/hl2_nx", "a/Mega.Man-X"], {}, {}), {"nagaa95/hl2_nx": "hl2_nx", "a/mega.man-x": "Mega.Man-X"})

    def test_same_names_get_the_author(self):
        self.assertEqual(book.ids(["a/mw3-nx", "b/MW3-nx"], {}, {}), {"a/mw3-nx": "mw3-nx", "b/mw3-nx": "b-MW3-nx"})

    def test_first_in_the_row_gets_the_short_name(self):
        self.assertEqual(book.ids(["b/x", "a/x"], {}, {}), {"b/x": "x", "a/x": "a-x"})

    def test_name_once_given_stays(self):
        self.assertEqual(book.ids(["b/x", "a/x"], {}, {"b/x": "x"}), {"b/x": "x", "a/x": "a-x"})

    def test_name_home_can_take(self):
        self.assertEqual(book.ids(["r/Project_G.E.C.K.", "a/x..y", "b/" + "q" * 63 + ".z", "c/..."], {}, {}), {"r/project_g.e.c.k.": "Project_G.E.C.K", "a/x..y": "x.y", "b/" + "q" * 63 + ".z": "q" * 63, "c/...": "c"})

    def test_same_program_in_the_store_keeps_its_name(self):
        self.assertEqual(book.ids(["ihhub/fheroes2-git"], {"ihhub/fheroes2-git": "fheroes2"}, {}), {"ihhub/fheroes2-git": "fheroes2"})

    def test_other_program_of_the_store_with_this_name(self):
        self.assertEqual(book.ids(["me/abuse"], {"xenoserpent/abuse": "abuse"}, {}), {"me/abuse": "me-abuse"})

    def test_letters_home_does_not_take(self):
        self.assertEqual(book.ids(["me/" + "x" * 90], {}, {})["me/" + "x" * 90], "x" * 64)


class Sound(unittest.TestCase):
    """Последняя сверка: HOME проверит то же самое, и негодная запись до списка дойти не должна."""

    def say(self, file={}, **k):
        e = book.entry("hl2_nx", card(), looked(), HUB, {})
        e["files"][0].update(file)
        e.update(k)
        return book.wrong(e)

    def test_good_one(self):
        self.assertEqual(self.say(), "")
        self.assertEqual(book.wrong(book.entry("hl2_nx", card(), looked("zip"), HUB, {})), "")

    def test_bad_ones(self):
        for file, k in (({"sha256": ""}, {}), ({"sha256": "AB" * 32}, {}), ({"size": 0}, {}), ({"url": "https://example.com/a.nro"}, {}), ({"url": "http://github.com/NaGaa95/hl2_nx/releases/download/v1/a.nro"}, {}), ({"url": "https://github.com/other/one/releases/download/v1/a.nro"}, {}),
                        ({"to": "atmosphere/x.nro"}, {}), ({"to": "switch/../x.nro"}, {}), ({"to": "switch/a:b/x.nro"}, {}), ({"to": "switch//x.nro"}, {}), ({"kind": "zip", "from": "", "to": "switch"}, {}), ({"kind": "nsp"}, {}), ({"kind": "exe"}, {}),
                        ({}, {"binary": "switch/x.txt"}), ({}, {"binary": ""}), ({}, {"id": "a/b"}), ({}, {"id": "x" * 65}), ({}, {"files": []})):
            self.assertTrue(self.say(file, **k), (file, k))

    def test_game_files_from_steam(self):
        """Запись о файлах из Steam HOME проверяет сама и негодную молча отбрасывает: об ошибке в правиле говорим здесь."""
        def said(**k):
            steam = dict({"app": 38410, "size": 650000000, "depots": [38411], "take": [{"from": "master.dat", "to": "switch/fallout2/"}]}, **k)
            return self.say(needs={"game": "Fallout 2", "steam": steam})
        for good in ({}, {"depots": []}, {"take": [{"from": "", "to": "switch/a/"}]}, {"take": [{"from": "data/*.dat", "to": "switch/a/data/"}]}, {"take": [{"from": "data/", "to": "switch/a/"}] * 16}):
            self.assertEqual("", said(**good), good)
        for bad in ({"app": 0}, {"app": "38410"}, {"size": 0}, {"depots": ["38411"]}, {"depots": list(range(1, 18))}, {"take": []}, {"take": [{"from": "a", "to": "switch/a/"}] * 17},
                    {"take": [{"from": "a", "to": "switch/"}]}, {"take": [{"from": "a", "to": "switch/a"}]}, {"take": [{"from": "a", "to": "config/a/"}]}, {"take": [{"from": "a", "to": "switch/../b/"}]},
                    {"take": [{"from": "*/a", "to": "switch/a/"}]}, {"take": [{"from": "a*b*", "to": "switch/a/"}]}, {"take": [{"from": "../a", "to": "switch/a/"}]}, {"take": [{"from": "a"}]}, {"extra": 1}):
            self.assertIn("Steam", said(**bad), bad)

    def test_package_only_in_the_personal_list(self):
        e = book.entry("lb", card(readme=""), looked(file={"name": "lb.nsp", "kind": "nsp", "to": "", "binary": "", "programs": [{"path": "lb.nsp", "name": "", "author": "", "version": "", "icon": "", "size": 100}]}), None, {"title_id": "0100963461c50000"})
        self.assertEqual((bool(book.wrong(e)), book.wrong(e, own=True)), (True, ""))
        e["files"][0]["title"] = "0100"
        self.assertTrue(book.wrong(e, own=True))


if __name__ == "__main__":
    unittest.main()
