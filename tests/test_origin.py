"""Откуда игра родом — по словам автора."""
import unittest

from ports import origin
from tests.test_judge import card


class Platform(unittest.TestCase):
    def of(self, about="", readme="", repo="a/b"):
        return origin.platform(card(repo, about, readme=readme))

    def test_named_in_the_first_line(self):
        for about, want in (("Fallout 3 (Xbox 360) static recompilation for Nintendo Switch", "Xbox 360"), ("Research: static recompilation of the original Xbox Manhunt to Nintendo Switch", "Xbox"),
                            ("Illusion of Gaia (SNES) native port: Linux, Windows, macOS, Switch, Android, 3DS and PS Vita", "Super Nintendo"), ("Native port of The Wind Waker (GameCube)", "GameCube"),
                            ("Adventure Time Card Wars android 32-bit wrapper for Nintendo Switch", "Android"), ("Silent Hill 2 (PC) statically recompiled to run natively on the Nintendo Switch", "PC")):
            self.assertEqual(self.of(about), want, about)

    def test_named_in_the_readme(self):
        self.assertEqual(self.of("Port of Swordigo for Switch.", "# Swordigo\nA wrapper port of the Android version of **Swordigo** (v1.4.12) for the Nintendo Switch."), "Android")
        self.assertEqual(self.of("", "# Game\nIt loads the original ARM64 build and runs it.\n\n## Install\nTake `base.apk` from your own copy"), "Android")

    def test_where_else_it_runs_is_not_where_it_is_from(self):
        self.assertEqual(self.of("Port of Quake", "Runs on Windows, Linux, macOS, Android, Switch.\nYou need the files of the PC version."), "PC")

    def test_controller_is_not_a_console(self):
        self.assertEqual(self.of("A game for Switch", "Works with an Xbox controller, Xbox buttons are shown"), "")

    def test_two_equally_likely_answers_are_no_answer(self):
        """Чужая платформа хуже, чем никакая: HOME пишет её в вопросе о своей копии игры."""
        self.assertEqual(self.of("Animal Crossing for Switch", "Needs your N64 ROM.\nThe GameCube version is not supported yet."), "")
        self.assertEqual(self.of("Paper Mario for Switch", "Needs your N64 ROM.\nBased on the PC version by the same authors."), "Nintendo 64")

    def test_silence(self):
        self.assertEqual(self.of("A small game for Nintendo Switch"), "")


if __name__ == "__main__":
    unittest.main()
