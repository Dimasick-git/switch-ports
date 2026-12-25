"""В какой папке карты живёт порт."""
import unittest

from ports import home


def how(folder="", sure=False):
    return {"folder": folder, "sure": sure}


class Choose(unittest.TestCase):
    def choose(self, how, lies="", was="", said=None, names=("hl2_nx", "Half-Life 2")):
        return home.choose(how, lies, was, said, names)

    def test_word_of_the_author(self):
        self.assertEqual(self.choose(how("switch/hl2/")), "switch/hl2/")
        self.assertEqual(self.choose(how("switch/hl2/"), said={}), "switch/hl2/")
        self.assertEqual(self.choose(how("switch/hl2/"), said={"saves": 9, "HL2": 1}), "switch/hl2/")

    def test_nobody_knows(self):
        self.assertEqual([self.choose(how(), said=s) for s in (None, {})], ["switch/hl2_nx/", "switch/hl2_nx/"])

    def test_program_knows_better_than_silence_or_a_guess(self):
        self.assertEqual(self.choose(how(), said={"valve": 2}), "switch/valve/")
        self.assertEqual(self.choose(how("switch/windows/"), said={"valve": 2}), "switch/valve/")
        self.assertEqual(self.choose(how("switch/hl2_nx/", True), said={"valve": 2}), "switch/hl2_nx/")

    def test_of_many_the_one_alike_and_then_the_frequent(self):
        self.assertEqual(self.choose(how(), said={"banjo-nx": 7, "hl2": 1}), "switch/hl2/")
        self.assertEqual(self.choose(how(), said={"one": 1, "two": 3}), "switch/two/")

    def test_one_stray_mention_is_not_an_answer(self):
        """Кусок чужого порта, взятый за основу: его папку программа называет один раз."""
        self.assertEqual(self.choose(how("switch/mgr/"), said={"masseffect-nx": 1}), "switch/mgr/")
        self.assertEqual(self.choose(how(), said={"fnv-game-link": 1}), "switch/hl2_nx/")
        self.assertEqual(self.choose(how(), said={"hl2": 1, "banjo-nx": 1}), "switch/hl2/")
        self.assertEqual(self.choose(how("switch/new/"), "switch/valve/", said={"valve": 1}), "switch/valve/")

    def test_some_names_are_never_a_home(self):
        for said in ({"patches": 89}, {"nfsu-saves": 2}, {"Chest": 3}, {"Clocks": 4, "hl2_shaders": 2}):
            self.assertEqual(self.choose(how(), said=said), "switch/hl2_nx/", said)
            self.assertEqual(self.choose(how("switch/hl2/"), said=said), "switch/hl2/", said)
            self.assertEqual(self.choose(how(), "switch/", said=said), "switch/", said)

    def test_folder_already_given_stays(self):
        self.assertEqual(self.choose(how("switch/new/", True), was="switch/old/", said={}), "switch/old/")
        self.assertEqual(self.choose(how("switch/new/", True), was="switch/old/", said={"new": 1}), "switch/new/")
        self.assertEqual(self.choose(how(), was="switch/old/", said={"old": 1, "hl2": 5}), "switch/old/")

    def test_ready_archive_is_right_about_the_program(self):
        for want, told, said in (("switch/descent1/", how("switch/d1x/", True), {"descent1": 3, "d1x": 1}), ("switch/opencmr2/", how("switch/opencmr2/"), {"opencmr2": 2, "wine": 1}), ("switch/vitasim/", how(), {"vitasim": 9}),
                                 ("switch/descent1/", how("switch/d1x/", True), {}), ("switch/d1x/", how("switch/d1x/"), {}), ("switch/descent1/", how(), {}), ("switch/d1x/", how("switch/d1x/"), None), ("switch/descent1/", how(), None)):
            self.assertEqual(self.choose(told, "switch/descent1/", said=said), want, (told, said))

    def test_program_lying_right_in_switch(self):
        self.assertEqual(self.choose(how("switch/pt/", True), "switch/", said={"pt": 5}), "switch/pt/")
        self.assertEqual(self.choose(how("switch/pt/", True), "switch/", said={}), "switch/pt/")
        self.assertEqual(self.choose(how(), "switch/", said={"pt": 5}), "switch/pt/")
        self.assertEqual(self.choose(how(), "switch/", said={}), "switch/")


class Doubt(unittest.TestCase):
    """Когда нужно спросить саму программу: это стоит скачивания."""

    def test_all_agree(self):
        self.assertFalse(home.doubt(how("switch/x/", True), "", ""))
        self.assertFalse(home.doubt(how("switch/x/", True), "", "switch/X/"))
        self.assertFalse(home.doubt(how("switch/x/"), "switch/X/", ""))

    def test_silence_or_dispute(self):
        self.assertTrue(home.doubt(how(), "", ""))
        self.assertTrue(home.doubt(how("switch/x/"), "", ""))
        self.assertTrue(home.doubt(how("switch/x/", True), "", "switch/y/"))
        self.assertTrue(home.doubt(how(), "switch/x/", ""))
        self.assertTrue(home.doubt(how("switch/x/", True), "switch/y/", ""))


if __name__ == "__main__":
    unittest.main()
