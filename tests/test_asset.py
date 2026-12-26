"""Файл выпуска целиком: что это, что внутри и куда это класть на карту."""
import hashlib
import io
import unittest
import zipfile
import zlib

from ports import asset
from tests.make import launcher, nro, nsp
from tests.server import Server

GAME = nro({0: ("OpenTTD", "OpenTTD Team")}, "14.1", b"\xff\xd8pic")


def pack(files, method=zipfile.ZIP_DEFLATED):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", method) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return out.getvalue()


class Look(unittest.TestCase):
    def look(self, name, data, digest=None, **k):
        with Server({"/" + name: data}) as s:
            self.server = s
            a = {"name": name, "url": s.url + "/" + name, "size": len(data), "digest": digest}
            return asset.look(a, asset.gather(a, **k))

    def test_single_program(self):
        got = self.look("openttd.nro", GAME)
        self.assertEqual(got["kind"], "nro")
        self.assertEqual(got["sha256"], hashlib.sha256(GAME).hexdigest())
        p = got["programs"][0]
        self.assertEqual((p["name"], p["author"], p["version"], p["path"]), ("OpenTTD", "OpenTTD Team", "14.1", "openttd.nro"))
        self.assertEqual(p["icon"], b"\xff\xd8pic")

    def test_sum_told_by_github_is_taken_without_downloading_everything(self):
        big = nro(code=0x1800000)
        got = self.look("big.nro", big, digest="sha256:" + "ab" * 32, small=1 << 20)
        self.assertEqual(got["sha256"], "ab" * 32)
        self.assertTrue(all("Range" in h for _, h in self.server.seen))

    def test_wrong_sum_from_github_is_noticed_when_the_file_was_read_whole(self):
        with self.assertRaises(asset.Bad):
            self.look("a.nro", GAME, digest="sha256:" + "00" * 32)

    def test_middle_file_with_a_known_sum_is_read_by_pieces_too(self):
        middle = nro(code=0x600000)
        got = self.look("a.nro", middle, digest="sha256:" + "ab" * 32)
        self.assertEqual(got["sha256"], "ab" * 32)
        self.assertTrue(all("Range" in h for _, h in self.server.seen))

    def test_not_a_program(self):
        with self.assertRaises(asset.Bad):
            self.look("a.nro", b"\x7fELF" + b"\0" * 5000)

    def test_archive(self):
        data = pack({"switch/openttd/openttd.nro": GAME, "switch/openttd/data/a.grf": b"1" * 500, "readme.txt": b"hi"})
        got = self.look("openttd.zip", data)
        self.assertEqual((got["kind"], got["from"], got["to"], got["binary"]), ("zip", "switch/", "switch/", "switch/openttd/openttd.nro"))
        self.assertEqual((got["count"], got["bytes"]), (2, len(GAME) + 500))
        self.assertEqual(got["programs"][0]["name"], "OpenTTD")

    def test_program_only_for_the_second_switch(self):
        later = nro({0: ("Game", "Me")}, console=2)
        for name, data in (("a.nro", later), ("a.zip", pack({"switch/a/a.nro": later}))):
            with self.assertRaisesRegex(asset.Bad, "Switch 2"):
                self.look(name, data)

    def test_plugin_of_a_game_is_not_a_port(self):
        """Плагины Skyline лежат в romfs/skyline/plugins/ мода и называются тоже .nro."""
        plugin = nro(assets=False, plugin=True)
        for name, data in (("libmod.nro", plugin), ("mod.zip", pack({"mod/romfs/skyline/plugins/libmod.nro": plugin}))):
            with self.assertRaisesRegex(asset.Bad, "плагин"):
                self.look(name, data)

    def test_archive_without_a_program(self):
        with self.assertRaises(asset.Bad):
            self.look("data.zip", pack({"data/a.txt": b"1"}))

    def test_archive_whose_program_is_a_fake(self):
        with self.assertRaises(asset.Bad):
            self.look("x.zip", pack({"switch/x.nro": b"nothing" * 1000}))

    def test_files_of_the_game_inside_the_archive_are_seen(self):
        got = self.look("x.zip", pack({"switch/x/x.nro": GAME, "switch/x/data.win": b"1" * 10}))
        self.assertEqual([g["kind"] for g in got["game"]], ["GameMaker"])

    def test_files_of_the_game_inside_the_program_are_seen(self):
        got = self.look("x.nro", nro(files={"game.droid": b"1" * 10}))
        self.assertEqual([g["kind"] for g in got["game"]], ["GameMaker"])

    def test_counts_the_data_next_to_the_program_and_inside_it(self):
        inner = nro(files={"music.ogg": b"1" * 3000})
        got = self.look("x.nro", inner)
        self.assertEqual((got["data"], got["media"]), (3000, 3000))
        self.assertEqual(self.look("x.zip", pack({"switch/x/x.nro": inner, "switch/x/a.bin": b"1" * 200, "readme.txt": b"1" * 50}))["data"], 3200)

    def test_names_the_largest_files(self):
        got = self.look("x.zip", pack({"switch/x/x.nro": GAME, "switch/x/shaders.bin": b"1" * 900, "switch/x/a.bin": b"1" * 200, "readme.txt": b"1" * 5000}))
        self.assertEqual(got["big"], [["switch/x/shaders.bin", 900], ["switch/x/a.bin", 200]])

    def test_archive_home_cannot_open_is_marked(self):
        got = self.look("x.zip", pack({"switch/x/x.nro": GAME}, zipfile.ZIP_LZMA))
        self.assertEqual(got["odd"], "method 14")

    def test_backslashes_of_windows_are_plain_folders(self):
        got = self.look("x.zip", pack({"switch\\x\\x.nro".replace("\\", "/"): GAME}).replace(b"switch/x/x.nro", b"switch\\x\\x.nro"))
        self.assertEqual((got["binary"], got["odd"]), ("switch/x/x.nro", ""))

    def test_builder_for_a_computer_is_marked(self):
        exe = {"Builder/%d.exe" % i: b"MZ" for i in range(4)}
        self.assertTrue(self.look("x.zip", pack(dict({"Builder/kit/x.nro": GAME}, **exe)))["pc"])
        self.assertFalse(self.look("x.zip", pack(dict({"sd/switch/x/x.nro": GAME}, **exe)))["pc"])
        self.assertFalse(self.look("x.zip", pack({"x/x.nro": GAME, "tools/a.exe": b"MZ"}))["pc"])

    def test_folders_beside_switch_that_home_will_not_take(self):
        """Часть своих файлов программа ищет в корне карты, рядом с папкой switch, а HOME туда ничего не кладёт. Исходники, подготовка файлов на компьютере и чужие платформы — не о том."""
        def beside(*names):
            return self.look("x.zip", pack(dict({"sd/switch/x/x.nro": GAME}, **{n: b"1" * 40 for n in names})))["beside"]
        self.assertEqual(beside("sd/mono/etc/a.dll", "sd/mono/config.ini", "sd/skins/a.bin"), ["mono", "skins"])
        self.assertEqual(beside("sd/tools/extract.py", "sd/source/main.c", "sd/third_party/a.h", "sd/extract-tools/a.py", "sd/vita/a.vpk", "sd/x-forwarder.nsp", "sd/notes/readme.txt", "elsewhere/a.dll"), [])
        self.assertEqual(self.look("x.zip", pack({"x/x.nro": GAME, "mono/a.dll": b"1"}))["beside"], [])

    def test_package_of_the_system(self):
        got = self.look("x.nsp", nsp({"aa.nca": b"1" * 700, "bb.cnmt.nca": b"2" * 90}))
        self.assertEqual((got["kind"], got["count"], got["bytes"], got["programs"][0]["name"], got["game"]), ("nsp", 2, 790, "", []))
        with self.assertRaises(asset.Bad):
            self.look("x.nsp", b"nothing" * 100)

    def test_programs_are_read_once_and_the_rest_is_decided_without_the_network(self):
        data = pack({"switch/x/x.nro": GAME, "switch/x/a.bin": b"1" * 200})
        with Server({"/x.zip": data}) as s:
            a = {"name": "x.zip", "url": s.url + "/x.zip", "size": len(data), "digest": None}
            facts = asset.gather(a)
            asked = len(s.seen)
            self.assertEqual(asset.look(a, facts)["data"], 200)
            self.assertEqual(len(s.seen), asked)

    def test_only_a_few_programs_of_a_big_collection_are_read(self):
        got = self.look("x.zip", pack(dict({"switch/x/x.nro": GAME}, **{"switch/x/extra/%02d.nro" % i: GAME for i in range(30)})))
        self.assertEqual((got["programs"][0]["path"], len(got["programs"])), ("switch/x/x.nro", asset.MANY))

    def test_text_the_program_reads_is_a_part_of_the_port(self):
        """Без client.txt рядом Horizon запускает сервер вместо игры; а описания и лицензии для выбора файла ничего не значат."""
        def extra(*names):
            return self.look("x.zip", pack(dict({"switch/x/x.nro": GAME}, **{"switch/x/" + n: b"1" for n in names})))["extra"]
        for name in ("client.txt", "config.txt", "defjamx_env.txt", "env.txt", "switch_args.txt", "gamecontrollerdb.txt", "pipeline_list_release.txt", "Settings.txt"):
            self.assertEqual(extra(name), 1, name)
        self.assertEqual(extra("readme.txt", "LICENSE.txt", "config.example.txt", "put_your_apk_here.txt", "how-to.txt", "client-license.txt"), 0)

    def test_big_archive_is_read_by_pieces(self):
        data = pack({"switch/x/x.nro": GAME, "switch/x/big.dat": bytes(range(256)) * 40000}, zipfile.ZIP_STORED)
        got = self.look("x.zip", data, digest="sha256:" + "ab" * 32, small=1 << 20)
        self.assertEqual(got["programs"][0]["name"], "OpenTTD")
        self.assertTrue(all("Range" in h for _, h in self.server.seen))


class Launcher(unittest.TestCase):
    """Ярлык порта на главном экране — пакет в самом архиве. HOME берёт из архива только его, поэтому сканер говорит, где он там лежит."""

    def found(self, files, method=zipfile.ZIP_DEFLATED, **k):
        self.data = pack(dict({"switch/x/x.nro": GAME}, **files), method)
        with Server({"/x.zip": self.data}) as s:
            self.server = s
            return asset.gather({"name": "x.zip", "url": s.url + "/x.zip", "size": len(self.data), "digest": None}, **k)["launchers"]

    def test_where_it_lies(self):
        body = launcher()
        for method in (zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED):
            (x,) = self.found({"Game forwarder.nsp": body}, method)
            self.assertEqual((x["path"], x["size"], x["sha256"]), ("Game forwarder.nsp", len(body), hashlib.sha256(body).hexdigest()))
            raw = self.data[x["at"]:x["at"] + x.get("packed", x["size"])]
            self.assertEqual(zlib.decompress(raw, -15) if "packed" in x else raw, body)
            self.assertEqual(("packed" in x, x.get("crc")), (True, zlib.crc32(body)) if method == zipfile.ZIP_DEFLATED else (False, None))

    def test_only_its_own_piece_is_read_from_a_big_archive(self):
        self.assertEqual(len(self.found({"big.bin": bytes(range(256)) * 40000, "x.nsp": launcher()}, zipfile.ZIP_STORED, small=1 << 20)), 1)
        self.assertTrue(all("Range" in h for _, h in self.server.seen))

    def test_what_is_not_a_launcher(self):
        """Подмена кода программы, модуль системы, сама игра пакетом и что угодно под видом пакета."""
        code = nsp({"main": b"1" * 900, "main.npdm": b"2" * 90})
        for name, body in (("exefs.nsp", code), ("switch/x/mem.nsp", code), ("atmosphere/contents/0100000000001000/x.nsp", launcher()), ("x.nsp", b"nothing" * 100), ("x.nsp", nsp({"01.nca": b"1", "03.cnmt.nca": b"1"})),
                           ("game.nsp", nsp({"01.nca": bytes(range(256)) * 5000, "02.nca": b"1", "03.cnmt.nca": b"1"})), ("x.nsz", launcher()), ("x.nsp", b"")):
            self.assertEqual([x for x in self.found({name: body}) if not x.get("fake")], [], name)

    def test_no_package_no_words_about_it(self):
        self.assertEqual(self.found({"switch/x/a.bin": b"1"}), [])

    def test_package_beside_the_archive(self):
        def said(name, body):
            with Server({"/" + name: body}) as s:
                a = {"name": name, "url": s.url + "/" + name, "size": len(body), "digest": None}
                return asset.look(a, asset.gather(a))["launcher"]
        self.assertEqual([said("x.nsp", launcher()), said("x.nsp", nsp({"main": b"1", "main.npdm": b"2"})), said("x.nsp", nsp({"01.nca": bytes(range(256)) * 5000, "02.nca": b"1", "03.cnmt.nca": b"1"}))], [True, False, False])


class Names(unittest.TestCase):
    """HOME кладёт на карту только такие имена, какие карта примет буква в букву."""

    def odd(self, *names):
        return asset.names_odd(list(names))

    def test_good_names(self):
        self.assertEqual(self.odd("switch/a/a.nro", "switch/a/Музыка [1].ogg"), "")

    def test_names_a_card_does_not_take(self):
        for name in ("switch\\a.nro", "switch/a:b.txt", "switch/../x", "switch/a./b", "switch/a /b", "switch//b", "switch/a\x01"):
            self.assertTrue(self.odd(name), name)

    def test_same_name_in_other_letters(self):
        self.assertTrue(self.odd("switch/A.txt", "switch/a.TXT"))

    def test_file_where_a_folder_must_be(self):
        self.assertTrue(self.odd("switch/a", "switch/a/b.txt"))


class Layout(unittest.TestCase):
    """(откуда в архиве, куда на карте, программа на карте)"""

    def at(self, *names):
        got = asset.layout(list(names))
        return got["from"], got["to"], got["binary"]

    def test_ready_card_layout(self):
        self.assertEqual(self.at("switch/a/a.nro", "switch/a/x.dat"), ("switch/", "switch/", "switch/a/a.nro"))

    def test_card_layout_inside_a_folder(self):
        self.assertEqual(self.at("Game v1/SD/switch/a/a.nro", "Game v1/readme.txt"), ("Game v1/SD/switch/", "switch/", "switch/a/a.nro"))

    def test_capital_letter_in_switch(self):
        self.assertEqual(self.at("Switch/a.nro"), ("Switch/", "switch/", "switch/a.nro"))

    def test_folder_of_the_program(self):
        self.assertEqual(self.at("openttd/openttd.nro", "openttd/data/a.grf"), ("openttd/", "switch/openttd/", "switch/openttd/openttd.nro"))

    def test_program_and_data_side_by_side(self):
        self.assertEqual(self.at("fheroes2.nro", "data/a.agg"), ("", "switch/fheroes2/", "switch/fheroes2/fheroes2.nro"))

    def test_program_named_like_its_folder_is_the_main_one(self):
        self.assertEqual(self.at("switch/x/setup.nro", "switch/x/x.nro")[2], "switch/x/x.nro")

    def test_program_in_its_own_folder_is_better_than_a_starter_beside_the_folders(self):
        self.assertEqual(self.at("switch/rex-start.nro", "switch/proto-nx/proto.nro", "switch/proto-nx/a.toml")[2], "switch/proto-nx/proto.nro")
        self.assertEqual(self.at("switch/mkxp.nro", "switch/mkxp/helper.nro", "switch/mkxp/a.rb")[2], "switch/mkxp.nro")
        self.assertEqual(self.at("switch/game.nro", "switch/other/tools/helper.nro")[2], "switch/game.nro")

    def test_rubbish_is_not_the_program(self):
        self.assertEqual(self.at("__MACOSX/switch/a/._a.nro", "switch/a/a.nro")[2], "switch/a/a.nro")

    def test_folder_with_a_common_name_is_not_the_name_of_the_program(self):
        self.assertEqual(self.at("Release/game.nro", "Release/data.bin"), ("Release/", "switch/game/", "switch/game/game.nro"))
        self.assertEqual(self.at("game-1.2-switch/game.nro"), ("game-1.2-switch/", "switch/game/", "switch/game/game.nro"))

    def test_counts_what_would_be_left_out(self):
        got = asset.layout(["switch/a/a.nro", "xash3d/valve/x.pak", "readme.txt", "LICENSE"])
        self.assertEqual(got["left"], ["xash3d/valve/x.pak"])


class Folders(unittest.TestCase):
    """Папки карты, которые называет главная программа файла."""

    def test_bare_program_and_a_packed_one(self):
        game = nro({0: ("Game", "Author")}, strings=b"\0sdmc:/switch/valve/a.cfg\0")
        for name, data in (("game.nro", game), ("game.zip", pack({"readme.txt": b"hi", "switch/game/game.nro": game}))):
            with Server({"/" + name: data}) as s:
                f = {"name": name, "url": s.url + "/" + name, "size": len(data), "digest": None}
                got = asset.look(f, asset.gather(f))
                self.assertEqual(asset.folders(got), {"valve": 1}, name)


if __name__ == "__main__":
    unittest.main()
