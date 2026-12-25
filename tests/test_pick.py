"""Какие файлы выпуска стоит смотреть. Имена — из настоящих выпусков."""
import unittest

from ports import pick


class SwitchFiles(unittest.TestCase):
    def names(self, *files):
        return pick.switch_files(files)

    def test_takes_the_switch_archive_of_many(self):
        self.assertEqual(self.names("BlockamokRemix-v1.2-3ds.cia", "BlockamokRemix-v1.2-3dsx.zip", "BlockamokRemix-v1.2-android.apk", "BlockamokRemix-v1.2-gamecube.zip",
                                    "BlockamokRemix-v1.2-linux.zip", "BlockamokRemix-v1.2-psp.zip", "BlockamokRemix-v1.21-switch.zip"), ["BlockamokRemix-v1.21-switch.zip"])

    def test_arm64_of_switch_is_not_arm64_of_a_computer(self):
        self.assertEqual(self.names("SuperHaxagon-Switch-arm64.zip", "SuperHaxagon-SFML-macOS-arm64.zip", "SuperHaxagon-SDL2-PortMaster-arm64.zip", "net.awalter.SuperHaxagon-x86_64.zip"),
                         ["SuperHaxagon-Switch-arm64.zip"])

    def test_sums_and_signatures_are_not_archives(self):
        self.assertEqual(self.names("Taisei-1.4.6-switch-aarch64.zip.sha256sum", "Taisei-1.4.6-switch-aarch64.zip.sig", "Taisei-1.4.6-switch-aarch64.zip"), ["Taisei-1.4.6-switch-aarch64.zip"])

    def test_debug_build_goes_last(self):
        self.assertEqual(self.names("halo-switch-debug.zip", "halo-android-release.zip", "halo-switch-release.zip"), ["halo-switch-release.zip", "halo-switch-debug.zip"])

    def test_side_builds(self):
        side = ["GettingUpTest.nro", "Vietnamese.language.zip", "PES21NX-Prepare-v0.1.98.zip", "ArcanaSurvivors-emu.nro", "albw-switch-0.2.0-macos-arm64.zip", "BuckshotRouletteNX-crossplay-mod-1.0.1.zip",
                "chiikawa-volley-switch-v0.7.9-unlocked.nro", "Reloaded-NX-1.6.1-rc.2-Forwarder-HOME.zip", "nx-pop2-diagnostics.zip", "bo2-360-nx-release-1.1.0-switch+windows-build-kit.zip", "tombi-steam-patcher.zip"]
        main = ["GettingUp.nro", "AlienShooter.nro", "NFSMostWanted2012-Android-Switch.zip", "samurai_ii_android.nro", "SuperHaxagon-Switch-arm64.zip", "contest_nx.nro", "legacy-unbound-switch.zip", "ds2scholar-nx-1.10.0-home.zip"]
        self.assertEqual([[n for n in names if pick.side(n)] for names in (side, main)], [side, []])

    def test_variant_of_another_file(self):
        for name, others, is_so in (("JellyCar-OldMenus.nro", ["JellyCar.nro"], True), ("JellyCar.nro", ["JellyCar-OldMenus.nro"], False), ("DDLC-LOVE-Switch-LP1.1.0.nro", ["DDLC-LOVE-Switch.nro"], True), ("SwitchnameEngine-GL.nro", ["SwitchnameEngine.nro"], True),
                                    ("SwitchWaker-v1.0.2-switch.zip", ["SwitchWaker-v1.0.2.zip"], False), ("abspace_nx_nro.zip", ["abspace_nx.zip"], False), ("game-1.2.nro", ["game.nro"], False), ("hl2_nx-pal.zip", ["hl2_nx.nro"], False),
                                    ("cod1uo.nro", ["cod1.nro"], False)):
            self.assertEqual(pick.variant(name, others + [name]), is_so, name)

    def test_nx_in_the_name_of_the_game_does_not_make_a_linux_build_ours(self):
        self.assertEqual(self.names("NXSand-linux-v0.0.1.zip", "NXSand-windows-v0.0.1.zip", "NXSand-switch-v0.0.1.zip"), ["NXSand-switch-v0.0.1.zip"])

    def test_files_for_switch_2_are_left_out(self):
        self.assertEqual(self.names("Funkin.nro", "Funkin.nro.sha256", "Funkin-Switch2.nro", "Funkin-Switch2.nro.sha256"), ["Funkin.nro"])
        self.assertEqual(self.names("blur-nx-sw2.nro", "blur-nx.nro", "game_NS2.zip"), ["blur-nx.nro"])

    def test_single_archive_without_a_platform_is_worth_a_look(self):
        self.assertEqual(self.names("McOsu.zip"), ["McOsu.zip"])

    def test_nameless_archives_go_after_the_named_ones(self):
        self.assertEqual(self.names("prince.zip", "game-nx.zip", "game.nro"), ["game-nx.zip", "game.nro", "prince.zip"])

    def test_other_consoles_only(self):
        self.assertEqual(self.names("DDLC-LOVE-PSP.zip", "DDLC-LOVE.love", "DDLC-LOVE.vpk", "fheroes2_psv.zip"), [])

    def test_a_program_is_ours_whatever_its_name_says(self):
        self.assertEqual(self.names("samurai_ii_android.nro", "bouncemasters_nx.nro", "game-wiiu.nro"), ["samurai_ii_android.nro", "bouncemasters_nx.nro", "game-wiiu.nro"])
        self.assertEqual(self.names("bouncemasters-switch.zip", "game-ounce.zip"), ["bouncemasters-switch.zip"])

    def test_nro_packed_alone(self):
        self.assertEqual(self.names("SwitchFunkin.nro.zip"), ["SwitchFunkin.nro.zip"])

    def test_source_code_and_symbols(self):
        self.assertEqual(self.names("game-src.zip", "Source.Code.zip", "game-symbols.zip", "game.elf", "game.nro"), ["game.nro"])

    def test_short_platform_words_count_only_as_words(self):
        self.assertEqual(self.names("winter-macabre-iosevka.zip"), ["winter-macabre-iosevka.zip"])

    def test_archives_home_cannot_open_are_named_apart(self):
        self.assertEqual(self.names("100_Boxes_NX.rar", "DinoRunNX12.7z", "DinoRunNX12.zip"), ["DinoRunNX12.zip"])
        self.assertEqual(pick.closed_files(["100_Boxes_NX.rar", "game-windows.7z", "AvP_Gold.7z", "x.tar.gz"]), ["100_Boxes_NX.rar", "AvP_Gold.7z", "x.tar.gz"])

    def test_system_packages(self):
        self.assertEqual(self.names("IWBTGR-TributeEdition-Switch-01005666A1B70000.nsp", "IWBTGR-TributeEdition-Switch.zip"), ["IWBTGR-TributeEdition-Switch.zip"])
        self.assertEqual(pick.packages(["IWBTGR-Switch.nsp", "a.nsz", "b.nro"]), ["IWBTGR-Switch.nsp", "a.nsz"])


class Named(unittest.TestCase):
    def test_file_that_says_it_is_for_switch(self):
        for names in (["game.apk", "devilutionx-switch.nro"], ["Taisei-1.4.6-switch-aarch64.zip", "Taisei-1.4.6.exe"], ["isle.nro"], ["Game-NX-1.0.zip"]):
            self.assertTrue(pick.named(names), names)

    def test_files_that_do_not(self):
        for names in ([], ["Release.zip"], ["game-windows64.zip"], ["game-lnx.tar.gz"], ["unknown-horizons-2017.2.tar.xz"], ["game-switch2.zip"], ["Game-switch.zip.sha256sum"]):
            self.assertFalse(pick.named(names), names)


class Releases(unittest.TestCase):
    def release(self, tag, date, pre=False, draft=False, files=("a.nro",)):
        return {"tag": tag, "date": date, "pre": pre, "draft": draft, "files": [{"name": f} for f in files]}

    def order(self, *all):
        return [r["tag"] for r in pick.releases(all)]

    def test_newest_first(self):
        self.assertEqual(self.order(self.release("1", "2024-01-01"), self.release("2", "2025-01-01")), ["2", "1"])

    def test_drafts_do_not_exist(self):
        self.assertEqual(self.order(self.release("1", "2024-01-01"), self.release("2", "2025-01-01", draft=True)), ["1"])

    def test_trial_versions_go_after_the_real_ones(self):
        self.assertEqual(self.order(self.release("2-beta", "2025-01-01", pre=True), self.release("1", "2024-06-01")), ["1", "2-beta"])

    def test_trial_version_wins_when_the_real_one_is_long_dead(self):
        self.assertEqual(self.order(self.release("2-beta", "2026-01-01", pre=True), self.release("1", "2019-06-01")), ["2-beta", "1"])


class Versions(unittest.TestCase):
    def test_takes_the_number_out_of_a_tag(self):
        for tag, want in (("v1.2.0", "1.2.0"), ("1.08switchgit-vita/switch-rsn8887", "1.08"), ("simon-nx_0.3.2", "0.3.2"), ("v2.2.15-r4-switch", "2.2.15-r4"), ("switch-1.0", "1.0"),
                          ("release_1", "1"), ("nx4.11pre-2", "4.11pre-2"), ("build-144", "144"), ("v33.14", "33.14"), ("0.46.0-nx4", "0.46.0-nx4")):
            self.assertEqual(pick.version(tag, "", "2026-01-15"), want, tag)

    def test_words_instead_of_a_number_take_the_date(self):
        for tag in ("nightly", "latest", "SealedBite", "mrow", ""):
            self.assertEqual(pick.version(tag, "", "2026-01-15"), "2026.1.15", tag)

    def test_words_instead_of_a_number_prefer_the_version_of_the_program(self):
        self.assertEqual(pick.version("SealedBite", "1.3", "2026-01-15"), "1.3")


if __name__ == "__main__":
    unittest.main()
