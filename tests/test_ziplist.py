import io
import unittest
import zipfile
from unittest import mock

from ports import ziplist
from tests.make import Bytes


def pack(files, comment=b"", method=zipfile.ZIP_DEFLATED):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", method) as z:
        for name, data in files.items():
            z.writestr(name, data)
        z.comment = comment
    return out.getvalue()


class ReadZip(unittest.TestCase):
    def read(self, data):
        return ziplist.read(Bytes(data), len(data))

    def test_lists_names_and_sizes(self):
        got = self.read(pack({"switch/a/a.nro": b"x" * 1000, "readme.txt": b"hi"}))
        self.assertEqual([(e.name, e.size) for e in got.entries], [("switch/a/a.nro", 1000), ("readme.txt", 2)])
        self.assertEqual(got.odd, "")

    def test_folders_are_not_files(self):
        got = self.read(pack({"switch/": b"", "switch/a.nro": b"1"}))
        self.assertEqual([e.name for e in got.entries], ["switch/a.nro"])

    def test_comment_with_a_false_end_mark(self):
        got = self.read(pack({"a.nro": b"1"}, comment=b"PK\x05\x06" + b"\0" * 30))
        self.assertEqual([e.name for e in got.entries], ["a.nro"])

    def test_not_an_archive(self):
        for data in (b"", b"<html>" * 100, b"Rar!\x1a\x07" + b"\0" * 100):
            with self.assertRaises(ziplist.NotZip):
                self.read(data)

    def test_cut_archive(self):
        with self.assertRaises(ziplist.NotZip):
            self.read(pack({"a.nro": b"1" * 100})[:-30])

    def test_zip64_is_read_but_marked_as_unreadable_on_the_console(self):
        with mock.patch.object(zipfile, "ZIP_FILECOUNT_LIMIT", 1):
            data = pack({"a.nro": b"1", "b.txt": b"2", "c.txt": b"3"})
        got = self.read(data)
        self.assertEqual([e.name for e in got.entries], ["a.nro", "b.txt", "c.txt"])
        self.assertEqual(got.odd, "zip64")

    def test_strange_packing_is_marked(self):
        got = self.read(pack({"a.nro": b"1" * 100}, method=zipfile.ZIP_LZMA))
        self.assertEqual(got.odd, "method 14")

    def test_encrypted_is_marked(self):
        data = bytearray(pack({"a.nro": b"1" * 100}))
        at = data.rindex(b"PK\x01\x02")
        data[at + 8] |= 1
        self.assertEqual(self.read(bytes(data)).odd, "encrypted")

    def test_russian_names(self):
        self.assertEqual(self.read(pack({"switch/игра.nro": b"1"})).entries[0].name, "switch/игра.nro")

    def test_reads_the_directory_only(self):
        data = pack({"switch/a/a.nro": bytes(range(256)) * 40000}, method=zipfile.ZIP_STORED)
        got = Bytes(data)
        ziplist.read(got, len(data))
        self.assertLess(got.taken, 0x20000)
        self.assertLessEqual(got.calls, 2)


class ReadOneFile(unittest.TestCase):
    def open(self, method):
        self.body = bytes(range(256)) * 2000
        data = pack({"z.txt": b"0" * 50, "a.nro": self.body}, method=method)
        self.far = Bytes(data)
        got = ziplist.read(self.far, len(data))
        return ziplist.File(self.far, next(e for e in got.entries if e.name == "a.nro"))

    def test_reads_a_piece_of_a_stored_file_directly(self):
        f = self.open(zipfile.ZIP_STORED)
        before = self.far.taken
        self.assertEqual(f(1000, 20), self.body[1000:1020])
        self.assertLess(self.far.taken - before, 1000)

    def test_unpacks_only_as_far_as_asked(self):
        f = self.open(zipfile.ZIP_DEFLATED)
        self.assertEqual(f(300, 20), self.body[300:320])
        self.assertEqual(f(0, 5), self.body[:5])
        self.assertEqual(f(400000, 100), self.body[400000:400100])
        self.assertEqual(len(f), len(self.body))

    def test_does_not_keep_what_was_passed(self):
        f = self.open(zipfile.ZIP_DEFLATED)
        f(500000, 100)
        self.assertLess(len(f.out), 300000)

    def test_can_go_back(self):
        f = self.open(zipfile.ZIP_DEFLATED)
        f(500000, 100)
        self.assertEqual(f(10, 10), self.body[10:20])


if __name__ == "__main__":
    unittest.main()
