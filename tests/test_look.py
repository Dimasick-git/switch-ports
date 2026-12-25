"""Какой выпуск и какие его файлы попадут в список: решаем по содержимому."""
import gzip
import hashlib
import json
import os
import re
import tempfile
import unittest
import zipfile

from ports import content, look
from tests.make import nro, nsp
from tests.server import Server
from tests.test_asset import pack

GAME = nro({0: ("Game", "Author")}, "1.0")
OTHER = nro({0: ("Second", "Author")}, "1.0")


class Look(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.memory = look.Memory(folder.name + "/facts", folder.name + "/icons")

    def run_on(self, *releases, trial=(), **k):
        """releases — (метка, дата, {имя: данные}); trial — метки пробных выпусков"""
        with Server({"/%s/%s" % (tag, n): d for tag, _, files in releases for n, d in files.items()}) as s:
            self.server = s
            card = {"repo": "a/b", "releases": [{"tag": tag, "name": "", "date": date, "pre": tag in trial, "draft": False, "notes": "",
                                                "files": [{"name": n, "size": len(d), "digest": None, "url": "%s/%s/%s" % (s.url, tag, n), "updated": date} for n, d in files.items()]} for tag, date, files in releases]}
            return look.at(card, self.memory, **k)

    def names(self, got):
        return [f["name"] for f in got["files"]]

    def test_newest_release_with_a_program(self):
        got = self.run_on(("2", "2025-01-01", {"game.nro": GAME}), ("1", "2024-01-01", {"old.nro": GAME}))
        self.assertEqual((got["tag"], self.names(got)), ("2", ["game.nro"]))

    def test_trial_release_when_it_is_allowed_by_hand(self):
        both = ("2", "2025-02-01", {"game.nro": GAME}), ("1", "2025-01-01", {"game.nro": GAME})
        self.assertEqual([self.run_on(*both, trial=["2"], rule={"pre": pre})["tag"] for pre in (False, True)], ["1", "2"])

    def test_files_named_by_hand_are_left_out(self):
        files = {"game.zip": pack({"switch/game/game.nro": GAME}), "Levels_UK.zip": pack({"switch/game/uk.txt": b"1"}), "second.zip": pack({"switch/second/second.nro": OTHER})}
        self.assertEqual([self.names(self.run_on(("1", "2025-01-01", files), rule=rule)) for rule in ({}, {"skip": ["levels*.ZIP"]}, {"skip": ["game.zip"]})],
                         [["game.zip", "Levels_UK.zip"], ["game.zip"], ["second.zip"]])

    def test_only_files_named_by_hand(self):
        files = {"game.nro": GAME, "second.nro": OTHER}
        self.assertEqual([self.names(self.run_on(("1", "2025-01-01", files), rule={"take": [t]})) for t in ("game.nro", "SECOND*")], [["game.nro"], ["second.nro"]])

    def test_newest_release_is_for_another_console(self):
        got = self.run_on(("2", "2025-01-01", {"game.vpk": b"1", "game-windows.zip": b"1"}), ("1", "2024-01-01", {"game.nro": GAME}))
        self.assertEqual(got["tag"], "1")

    def test_archive_with_data_is_better_than_the_bare_program(self):
        got = self.run_on(("1", "2025-01-01", {"game.nro": GAME, "game.zip": pack({"switch/game/game.nro": GAME, "switch/game/data.bin": b"1" * 9999})}))
        self.assertEqual(self.names(got), ["game.zip"])

    def test_bare_program_is_better_than_the_same_program_in_an_archive(self):
        got = self.run_on(("1", "2025-01-01", {"game.zip": pack({"game.nro": GAME, "readme.txt": b"hi"}), "game.nro": GAME}))
        self.assertEqual(self.names(got), ["game.nro"])

    def test_ready_program_is_better_than_a_builder_for_a_computer(self):
        builder = pack(dict({"Builder/kit/game.nro": GAME, "Builder/kit/a.bin": b"1"}, **{"Builder/%d.exe" % i: b"MZ" for i in range(4)}))
        self.assertEqual(self.names(self.run_on(("1", "2025-01-01", {"builder.zip": builder, "game.nro": GAME}))), ["game.nro"])

    def test_main_build_is_better_than_a_side_one_even_with_files(self):
        full = {"switch/game/game.nro": GAME, "switch/game/data.bin": b"1" * 9999}
        for side in ("Vietnamese.language.zip", "game-switch-0.2.0-macos-arm64.zip", "GameNX-Prepare.zip"):
            self.assertEqual(self.names(self.run_on(("1", "2025-01-01", {side: pack(full), "game.nro": GAME}))), ["game.nro"], side)
            self.assertEqual(self.names(self.run_on(("1", "2025-01-01", {side: pack(full)}))), [side])

    def test_program_without_additions_in_its_name_is_the_main_one(self):
        self.assertEqual(self.names(self.run_on(("1", "2025-01-01", {"Game-OldMenus.nro": GAME, "Game.nro": GAME}))), ["Game.nro"])

    def test_data_in_a_separate_archive_goes_along(self):
        got = self.run_on(("1", "2025-01-01", {"part1.zip": pack({"switch/game/game.nro": GAME}), "part2.zip": pack({"switch/game/data/a.bin": b"1" * 999})}))
        self.assertEqual(self.names(got), ["part1.zip", "part2.zip"])
        self.assertEqual(got["files"][1]["to"], "switch/")

    def test_language_pack_does_not_go_along(self):
        got = self.run_on(("1", "2025-01-01", {"game.zip": pack({"switch/game/game.nro": GAME}), "game-chinese.zip": pack({"switch/game/chinese.dat": b"1" * 99})}))
        self.assertEqual(self.names(got), ["game.zip"])

    def test_archive_placed_by_hand_goes_along(self):
        """В архиве одни данные, и по нему не видно, куда их: место назвал человек."""
        files = {"game.nro": GAME, "game_data.zip": pack({"game/levels/1.dat": b"1" * 99, "game/": b""}), "runtime.zip": pack({"game.toml": b"1"}), "second.zip": pack({"other.txt": b"1"})}
        got = self.run_on(("1", "2025-01-01", files), rule={"with": {"*_DATA.zip": "switch/", "runtime.zip": "switch/game/"}})
        self.assertEqual([(f["name"], f["kind"], f["from"], f["to"], f["bytes"]) for f in got["files"][1:]], [("game_data.zip", "data", "", "switch/", 99), ("runtime.zip", "data", "", "switch/game/", 1)])

    def test_archive_of_something_else_does_not_go_along(self):
        got = self.run_on(("1", "2025-01-01", {"game.nro": GAME, "source.zip": pack({"main.c": b"1"}), "other.zip": pack({"switch/second/second.nro": OTHER})}))
        self.assertEqual(self.names(got), ["game.nro"])

    def test_other_programs_of_the_release_are_named(self):
        got = self.run_on(("1", "2025-01-01", {"game.nro": GAME, "second.nro": OTHER}))
        self.assertEqual([p["name"] for p in got["others"]], ["Second"])

    def test_broken_file_gives_way_to_the_next(self):
        got = self.run_on(("1", "2025-01-01", {"a-switch.zip": b"broken" * 100, "game.nro": GAME}))
        self.assertEqual(self.names(got), ["game.nro"])

    def test_only_a_package(self):
        got = self.run_on(("1", "2025-01-01", {"game.nsp": nsp({"a.nca": b"1" * 50})}))
        self.assertEqual([(f["name"], f["kind"], f["bytes"]) for f in got["files"]], [("game.nsp", "nsp", 50)])

    def test_program_is_better_than_a_package_even_in_an_older_release(self):
        got = self.run_on(("2", "2025-02-01", {"game.nsp": nsp({"a.nca": b"1" * 50})}), ("1", "2025-01-01", {"game.nro": GAME}))
        self.assertEqual(self.names(got), ["game.nro"])

    def test_only_a_closed_archive(self):
        got = self.run_on(("1", "2025-01-01", {"Game_NX.7z": b"1"}))
        self.assertEqual((got["files"], got["closed"]), ([], ["Game_NX.7z"]))

    def test_nothing(self):
        self.assertIsNone(self.run_on(("1", "2025-01-01", {"game-windows.zip": b"1"})))

    def one(self, s, data, name="game.nro"):
        return {"name": name, "size": len(data), "digest": None, "url": s.url + "/" + name, "updated": "x"}

    def test_only_the_taken_file_is_read_whole_for_its_sum(self):
        """Сумму старого файла GitHub не называет, и ради неё он качается целиком. Так — только с тем, что берём: образы Android весят по гигабайту."""
        pad = bytes(range(256)) * 20000
        game, image, second = (pack({name: data, "a/pad.bin": pad}, zipfile.ZIP_STORED) for name, data in (("a/game.nro", GAME), ("system.img", b"1"), ("a/second.nro", OTHER)))
        got = self.run_on(("2", "2026-01-01", {"android-switch.zip": image}), ("1", "2025-01-01", {"game.zip": game, "second.zip": second}))
        self.assertEqual([(f["name"], f["sha256"]) for f in got["files"]], [("game.zip", hashlib.sha256(game).hexdigest())])
        self.assertEqual({path for path, h in self.server.seen if "Range" not in h}, {"/1/game.zip"})

    def test_sum_is_counted_once(self):
        data = pack({"a/game.nro": GAME, "a/pad.bin": bytes(range(256)) * 20000}, zipfile.ZIP_STORED)
        with Server({"/x.zip": data}) as s:
            f = self.one(s, data, "x.zip")
            got = self.memory.summed(f, self.memory.see(f))
            self.assertEqual(got["sha256"], hashlib.sha256(data).hexdigest())
            asked, again = len(s.seen), look.Memory(self.memory.facts, self.memory.icons)
            self.assertEqual((again.summed(f, again.see(f)), len(s.seen)), (got, asked))

    def test_sum_of_a_package_is_for_the_list_of_the_owner(self):
        """В общий список пакеты не идут, и качать их целиком незачем."""
        data = nsp({"a.nca": bytes(range(256)) * 20000})
        self.assertEqual([self.run_on(("1", "2025-01-01", {"game.nsp": data}), rule=rule)["files"][0]["sha256"] for rule in ({}, {"title_id": "0100000000001000"})], ["", hashlib.sha256(data).hexdigest()])

    def test_looked_at_files_are_not_asked_again(self):
        with Server({"/game.nro": GAME, "/bad.nro": b"no" * 300}) as s:
            for f in (self.one(s, GAME), self.one(s, b"no" * 300, "bad.nro")):
                first, asked = self.memory.see(f), len(s.seen)
                again = look.Memory(self.memory.facts, self.memory.icons).see(f)       # в другой раз, с карты
                self.assertEqual((again, len(s.seen)), (first, asked))

    def test_new_rule_is_applied_without_asking_again(self):
        data = pack({"switch/x/x.nro": GAME, "switch/x/a.newgame": b"1"})
        with Server({"/x.zip": data}) as s:
            f = self.one(s, data, "x.zip")
            self.assertEqual(self.memory.see(f)["game"], [])
            asked, was = len(s.seen), content.GAME
            content.GAME = was + [("New", re.compile(r"\.newgame$"), 0)]
            self.addCleanup(setattr, content, "GAME", was)
            self.assertEqual([g["kind"] for g in self.memory.see(f)["game"]], ["New"])
            self.assertEqual(len(s.seen), asked)

    def test_facts_of_an_older_scanner_are_asked_again(self):
        with Server({"/game.nro": GAME}) as s:
            f = self.one(s, GAME)
            self.memory.see(f)
            asked, was = len(s.seen), look.FORM
            look.FORM = was + 1
            self.addCleanup(setattr, look, "FORM", was)
            self.memory.see(f)
            self.assertGreater(len(s.seen), asked)

    def test_nameless_program_of_an_old_note_is_asked_again(self):
        """Прежние записки не знают, плагин ли это; у программы с названием и спрашивать нечего."""
        plugin = nro(assets=False, plugin=True)
        with Server({"/game.nro": GAME, "/lib.nro": plugin}) as s:
            for f, again in ((self.one(s, GAME), False), (self.one(s, plugin, "lib.nro"), True)):
                first = self.memory.see(f)
                self.assertEqual("bad" in first, again)
                for name in os.listdir(self.memory.facts):
                    with gzip.open(os.path.join(self.memory.facts, name), "rt", encoding="utf-8") as h:
                        note = json.load(h)
                    for p in note.get("programs", []):
                        p.pop("plugin", None)
                    with gzip.open(os.path.join(self.memory.facts, name), "wt", encoding="utf-8") as h:
                        json.dump(note, h)
                asked = len(s.seen)
                self.assertEqual(self.memory.see(f), first)
                self.assertEqual(len(s.seen) > asked, again)

    def test_forgets_what_nobody_asked_for(self):
        with Server({"/game.nro": GAME, "/old.nro": OTHER}) as s:
            self.memory.see(self.one(s, GAME))
            self.memory.see(self.one(s, OTHER, "old.nro"))
            later = look.Memory(self.memory.facts, self.memory.icons)
            later.see(self.one(s, GAME))
            later.forget()
            asked = len(s.seen)
            later.see(self.one(s, GAME))
            self.assertEqual(len(s.seen), asked)
            later.see(self.one(s, OTHER, "old.nro"))
            self.assertGreater(len(s.seen), asked)

    def test_trouble_with_the_network_is_not_remembered(self):
        def broken(h):
            h.send(500, b"")
        was, look.PAUSE = look.PAUSE, lambda n: None
        self.addCleanup(setattr, look, "PAUSE", was)
        with Server({"/game.nro": broken}) as s:
            card = {"repo": "a/b", "releases": [{"tag": "1", "name": "", "date": "2025-01-01", "pre": False, "draft": False, "notes": "", "files": [{"name": "game.nro", "size": 5, "digest": None, "url": s.url + "/game.nro", "updated": "x"}]}]}
            with self.assertRaises(look.Trouble):
                look.at(card, self.memory)
        self.assertEqual(os.listdir(self.memory.facts), [])


if __name__ == "__main__":
    unittest.main()
