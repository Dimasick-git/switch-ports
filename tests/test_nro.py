import unittest

from ports import nro
from tests.make import Bytes, nro as make


class ReadNro(unittest.TestCase):
    def read(self, data):
        return nro.read(Bytes(data), len(data))

    def test_takes_name_author_version_and_icon(self):
        got = self.read(make({0: ("OpenTTD", "OpenTTD Team")}, "14.1", b"\xff\xd8picture"))
        self.assertEqual((got.name, got.author, got.version, got.icon), ("OpenTTD", "OpenTTD Team", "14.1", b"\xff\xd8picture"))

    def test_other_file_is_not_a_program(self):
        with self.assertRaises(nro.NotNro):
            self.read(b"PK\x03\x04" + b"\0" * 0x4000)

    def test_page_instead_of_file_is_not_a_program(self):
        with self.assertRaises(nro.NotNro):
            self.read(b"<html>")

    def test_program_without_assets_has_no_name(self):
        got = self.read(make(assets=False))
        self.assertEqual((got.name, got.author, got.version, got.icon, got.files), ("", "", "", b"", []))

    def test_english_name_goes_first(self):
        got = self.read(make({2: ("ゲーム", "作者"), 0: ("Game", "Author")}))
        self.assertEqual((got.name, got.author), ("Game", "Author"))

    def test_any_language_when_there_is_no_english(self):
        got = self.read(make({11: ("Игра", "Автор")}))
        self.assertEqual((got.name, got.author), ("Игра", "Автор"))

    def test_lists_files_packed_inside(self):
        got = self.read(make(files={"game.pck": b"x" * 100, "music/a.ogg": b"y" * 5}))
        self.assertEqual(sorted(got.files), [("game.pck", 100), ("music/a.ogg", 5)])

    def test_program_for_the_second_switch_is_told_apart(self):
        self.assertEqual([self.read(make(console=n)).second for n in (0, 1, 2)], [False, False, True])

    def test_plugin_of_a_game_is_told_apart(self):
        """Плагин к игре — тоже .nro, но без хвоста ASET и без записей libnx за MOD0. У самых старых программ нет ни хвоста, ни MOD0."""
        self.assertEqual([self.read(make(assets=a, console=c, plugin=p)).plugin for a, c, p in ((False, 0, True), (False, 1, False), (False, 0, False), (True, 0, True))], [True, False, False, False])

    def test_cut_file_is_broken(self):
        data = make()
        with self.assertRaises(nro.NotNro):
            self.read(data[:0x3000 + 0x10])

    def test_header_promising_more_than_the_file_is_broken(self):
        data = bytearray(make(files={"a.bin": b"1"}))
        data[0x3000 + 0x38 - 8:0x3000 + 0x38] = b"\xff" * 8
        with self.assertRaises(nro.NotNro):
            self.read(bytes(data))

    def test_reads_only_what_it_needs(self):
        data = make(code=0x400000, files={"big.bin": b"z" * 0x300000})
        got = Bytes(data)
        nro.read(got, len(data))
        self.assertLess(got.taken, 0x20000)
        self.assertLessEqual(got.calls, 5)


class Folders(unittest.TestCase):
    """Где программа сама ищет свои файлы — видно по её строкам."""
    TEXT = (b"\0sdmc:/switch/hl2\0/switch/hl2/saves\0Put files in sdmc:/switch/hl2/data, please\0sdmc:/switch/debug.log\0C:/SDL2/src/joystick/switch/SDL_switch.c\0/switch/\0"
            b"sdmc:/switch/My Game/a.cfg\0romfs:/switch/icons/a.png\0sdmc:/switch/%s/x\0ERROR: switch/case opcode\0")

    def test_named_ones_and_how_often(self):
        data = make(strings=self.TEXT)
        self.assertEqual(nro.folders(Bytes(data), len(data)), {"hl2": 3, "My Game": 1})

    def test_pieces_do_not_split_a_name_or_count_it_twice(self):
        data = make(strings=b"\0" * 300 + self.TEXT * 3)
        for piece in range(210, 420, 7):
            self.assertEqual(nro.folders(Bytes(data), len(data), piece), {"hl2": 9, "My Game": 3}, piece)

    def test_only_the_constants_are_read(self):
        data = Bytes(make(strings=self.TEXT, code=9 << 20))
        nro.folders(data, len(data))
        self.assertLess(data.taken, 1000)

    def test_constants_past_the_end(self):
        data = bytearray(make(strings=self.TEXT))
        data[0x2C:0x30] = b"\xff\xff\xff\x7f"
        with self.assertRaises(nro.NotNro):
            nro.folders(Bytes(bytes(data)), len(data))


if __name__ == "__main__":
    unittest.main()
