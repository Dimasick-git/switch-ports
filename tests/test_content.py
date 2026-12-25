"""Что лежит внутри выпуска: только порт или вместе с ним файлы чужой игры."""
import unittest

from ports import content

MB = 1 << 20


def look(*files):
    return content.look([(f, MB) if isinstance(f, str) else f for f in files])


class GameFiles(unittest.TestCase):
    def found(self, *files):
        return [x.kind for x in look(*files).game]

    def test_port_alone_has_no_game_files(self):
        self.assertEqual(self.found("switch/openttd/openttd.nro", "switch/openttd/readme.txt", "switch/openttd/baseset/opengfx.tar"), [])

    def test_unity(self):
        self.assertEqual(self.found("switch/ultrakill/assets/bin/Data/globalgamemanagers", "switch/ultrakill/assets/bin/Data/level0"), ["Unity"])

    def test_godot(self):
        self.assertEqual(self.found(("switch/lucid/lucid.pck", 700 * MB)), ["Godot"])

    def test_small_godot_pack_is_the_engine_test_scene(self):
        self.assertEqual(self.found(("switch/godot/hello.pck", 40000)), [])

    def test_game_maker(self):
        for name in ("data.win", "game.droid", "game.unx", "GAME.WIN"):
            self.assertEqual(self.found("switch/am2r/" + name), ["GameMaker"], name)

    def test_paid_doom_but_not_the_free_ones(self):
        self.assertEqual(self.found("switch/doom/DOOM2.WAD"), ["Doom"])
        self.assertEqual(self.found("switch/doom/freedoom1.wad", "switch/doom/prboom.wad", "switch/doom/doom1.wad"), [])

    def test_quake_shareware_is_free_and_the_registered_pack_is_not(self):
        self.assertEqual(self.found("switch/nzp/id1/pak0.pak"), [])
        self.assertEqual(self.found("switch/quake/id1/pak1.pak"), ["Quake"])

    def test_console_roms(self):
        for name in ("baserom.us.z64", "game.sfc", "pokemon.gba", "Game.XCI", "disc.iso"):
            self.assertEqual(self.found("switch/x/" + name), ["ROM"], name)

    def test_small_package_is_the_shortcut_of_the_port_itself(self):
        self.assertEqual(self.found(("a5_nx.nro!romfs/a5_nx.nsp", 3 << 20)), [])
        self.assertEqual(self.found(("switch/x/Game.NSP", 300 << 20)), ["ROM"])

    def test_assets_pulled_out_of_a_console_rom(self):
        for name in ("oot.otr", "oot.o2r", "mm.o2r", "sf64.o2r"):
            self.assertEqual(self.found("switch/soh/" + name), ["ROM"], name)

    def test_own_assets_of_these_ports_are_free(self):
        self.assertEqual(self.found("switch/soh/soh.otr", "switch/soh/soh.o2r", "switch/2s2h/2ship.o2r", "switch/f3d/f3d.o2r"), [])

    def test_program_of_another_console_is_a_part_of_the_game(self):
        for name in ("Update/game.xex", "default.xbe", "code/game.rpx"):
            self.assertEqual(self.found("switch/x/" + name), ["Executable"], name)

    def test_sonic(self):
        self.assertEqual(self.found("switch/sonicmania/Data.rsdk"), ["RSDK"])

    def test_android_game(self):
        self.assertEqual(self.found("switch/bully/com.rockstargames.bully.apk", "switch/bully/main.18.obb"), ["Android"])

    def test_build_engine(self):
        self.assertEqual(self.found("switch/eduke32/DUKE3D.GRP"), ["Build"])

    def test_gta(self):
        self.assertEqual(self.found("switch/re3/models/gta3.img"), ["GTA"])

    def test_pinball_of_windows(self):
        self.assertEqual(self.found("SpaceCadetPinball.nro!romfs/PINBALL.DAT", "SpaceCadetPinball.nro!romfs/SOUND1.WAV"), ["Pinball"])

    def test_files_packed_inside_the_program_count_too(self):
        self.assertEqual(self.found("switch/x/x.nro!romfs/data.win"), ["GameMaker"])

    def test_each_kind_is_named_once_with_an_example_and_size(self):
        got = look(("a/level0", 5 * MB), ("a/level1", 7 * MB), ("a/globalgamemanagers", MB)).game
        self.assertEqual([(x.kind, x.bytes) for x in got], [("Unity", 13 * MB)])
        self.assertIn("a/level0", got[0].example)


class Programs(unittest.TestCase):
    def test_finds_programs(self):
        self.assertEqual(look("switch/a/a.nro", "switch/a/b.txt").programs, ["switch/a/a.nro"])

    def test_system_parts(self):
        got = look("atmosphere/contents/0100000000000123/exefs.nsp", "switch/a.nro")
        self.assertEqual(got.system, ["atmosphere/contents/0100000000000123/exefs.nsp"])

    def test_overlay_is_a_system_part(self):
        self.assertEqual(look("switch/.overlays/a.ovl", "b.ovl").system, ["switch/.overlays/a.ovl", "b.ovl"])
        self.assertEqual(look("switch/opentyrian/data/dpmi16bi.ovl").system, [])

    def test_music_and_video(self):
        got = look(("switch/a/music/00.ogg", 5 * MB), ("switch/a/a.nro!romfs/Intro.BIK", 7 * MB), ("switch/a/notes.txt", MB), ("__MACOSX/a.ogg", MB))
        self.assertEqual(got.media, 12 * MB)

    def test_rubbish_of_macos_is_not_seen(self):
        self.assertEqual(look("__MACOSX/switch/._a.nro", "switch/.DS_Store").programs, [])


if __name__ == "__main__":
    unittest.main()
