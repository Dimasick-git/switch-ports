"""Порт это или нет, и можно ли ему в список."""
import unittest

from ports import judge


def card(repo="a/some-nx", about="", topics=(), readme="", **k):
    return dict({"repo": repo, "about": about, "topics": list(topics), "readme": readme, "archived": False, "fork": False, "parent": "", "stars": 1}, **k)


def looked(name="Some", **k):
    f = dict({"name": "a.zip", "size": 9 << 20, "kind": "zip", "count": 3, "extra": 2, "bytes": 9 << 20, "data": 1 << 20, "game": [], "system": [], "left": [], "odd": "",
              "programs": [{"path": "a.nro", "name": name, "author": "", "version": "1", "icon": "", "size": 8 << 20}]}, **k)
    return {"tag": "1", "date": "2025-01-01", "pre": False, "notes": "", "files": [f], "others": [], "package": [], "closed": []}


HUB = {"kind": "native", "state": "playable", "platform": "PC", "title": "Some Game"}


class What(unittest.TestCase):
    """Угадать по словам, порт игры это или что-то другое."""

    def what(self, repo, about, name="", topics=(), readme=""):
        return judge.what(card(repo, about, topics, readme), name)

    def test_ports(self):
        for repo, about in (("NaGaa95/hl2_nx", "Port of Half Life 2 for Switch."), ("x/openjazz-switch", "Free re-implementation of Jazz Jackrabbit for the Nintendo Switch"), ("x/F3NX", "Fallout 3 (Xbox 360) static recompilation for Nintendo Switch"),
                            ("x/pinballnx", "A pinball game for Nintendo Switch homebrew"), ("x/TetrisNX", "Tetris clone for Switch"), ("x/sm64-switch", "Super Mario 64 decomp port to Switch")):
            self.assertEqual(self.what(repo, about), "game", repo)

    def test_emulators(self):
        for repo, about in (("x/mgba-switch", "Game Boy Advance emulator, Switch port"), ("x/RetroArch-nx", "Libretro frontend for Switch"), ("x/melonDS-switch", "DS emulator, sorta. Port to the Switch"),
                            ("x/NetherSX2_nx", "Port of NetherSX2 for Switch."), ("x/DrasticDS_nx", "Port of Drastic DS for Switch."), ("x/system22-nx", "An optimized Nintendo Switch port of MAME System 22")):
            self.assertEqual(self.what(repo, about), "emulator", repo)

    def test_tools(self):
        for repo, about in (("x/JKSV", "Save manager for Nintendo Switch"), ("x/ftpd", "FTP server for 3DS/Switch"), ("x/NXThemes", "Theme installer for the Nintendo Switch"), ("x/sys-con", "A sysmodule that adds controller support"), ("x/Moonlight-Switch", "Moonlight port for Nintendo Switch, game streaming client"),
                            ("x/nxdumptool", "Generates XCI/NSP/HFS0/ExeFS/RomFS/Certificate/Ticket dumps from Switch gamecards"), ("x/libnx-template", "Example project for Switch homebrew games"),
                            ("x/PMD-DX-60FPS", "60 FPS mod for Pokémon Mystery Dungeon: Rescue Team DX"), ("x/SMOO-Plus", "Super Mario Odyssey Online: co-op mod with exlaunch"), ("x/pokemon-ptbr", "Fan translation of Pokemon for Switch"), ("x/smash-plugin", "Skyline plugin for Super Smash Bros")):
            self.assertEqual(self.what(repo, about), "tool", repo)

    def test_words_that_no_game_has(self):
        for repo, about, topics in (("x/Moonlight-Switch-Autoconnect", "Moonlight port for Nintendo Switch, add autoconnect feat", ("game", "port")), ("x/NXCloud", "Xbox Cloud Gaming (xCloud) client for the Nintendo Switch: launcher, friends and messages, and a native WebRTC port", ()),
                                    ("x/AnikkuNX", "An Anikku-inspired multisource anime player for Switch console", ("games",)), ("x/SwitchWave", "Hardware-accelerated media player for the Nintendo Switch - a native port", ()),
                                    ("x/TarkovHideout-NX", "An offline Escape From Tarkov companion for Nintendo Switch homebrew, native port", ()), ("x/smomodmanager", "Switch homebrew app for turning Super Mario Odyssey mods on and off, mod manager", ())):
            self.assertEqual(self.what(repo, about, topics=topics), "tool", repo)
        for repo, about in (("x/moonlighter-nx", "Moonlighter port for Nintendo Switch"), ("x/portal-nx", "Native port of Portal: Companion Cube edition")):
            self.assertEqual(self.what(repo, about), "game", repo)

    def test_apps_that_talk_about_play_and_games(self):
        for repo, about in (("x/90spot", "Spotify player for Nintendo Switch"), ("x/xplayer", "Player for Nintendo switch"), ("x/Mplayer_switch", "Reproductor MP3 para NS"), ("x/osp2", "Yet another chiptune player."), ("x/nx-midi", "Play MIDI files on your Nintendo Switch!"),
                            ("x/Xuper-TV", "Cliente homebrew nativo para Nintendo Switch: TV, peliculas, series, favoritos e interfaz visual"), ("x/nx-media-hub", "Homebrew para Nintendo Switch: catálogo TMDB, addons Stremio, TV ao vivo (M3U) e player libmpv"), ("x/bilipocket", "Nintendo Switch 上的第三方哔哩哔哩客户端，原生应用"),
                            ("x/llama-switch", "llama.cpp ported to Nintendo Switch homebrew (libnx): local LLM chat app"), ("x/LANHelper", "Generate a random IP address to join Nintendo Switch LAN Play rooms"), ("x/ldn-relay", "Experimental Nintendo Switch LDN UDP relay over Bluetooth LE"),
                            ("x/Tico-GC-Remapper", "Simple button Remapper for Tico GC Games"), ("x/DoublesTrainingModpack", "A fork of UltimateTrainingModpack for doubles practice"), ("x/UTM-Crash-Fix", "An application to drastically improve the training mode in Super Smash Bros. Ultimate."),
                            ("x/SkyNX", "Stream your PC games to your Nintendo Switch without Android!"), ("x/totk-unexplored", "Easily view the unexplored korok seeds and locations in your TotK savefile on your Switch"), ("x/DriftDenialNX", "Eliminates Nintendo Switch stick drift through software")):
            self.assertEqual(self.what(repo, about), "tool", repo)
        for repo, about in (("x/XboxNX", "Emulador de Xbox original para Nintendo Switch. Es nativo"), ("x/toronja-loader", "Play your own Nintendo 3DS games on the Switch and Switch 2 straight from their files"), ("x/dual-screen", "Dualscreen plays Nintendo DS, 3DS and Wii U games the way they were meant to be played")):
            self.assertEqual(self.what(repo, about), "emulator", repo)
        for repo, about in (("x/Mahjoli", "Mahjong solitario para Nintendo Switch (homebrew .nro): saga infinita"), ("x/AsteroidsYo", "Asteroids for the Switch"), ("x/switch-snake", "一个使用 nx.js 开发的 Nintendo Switch Homebrew 贪吃蛇游戏"), ("x/two-nx", "Two-player tank battle, a port of the DS game"), ("x/mega-nx", "Native port of Mega Man X for the Switch, from the 3DS game")):
            self.assertEqual(self.what(repo, about), "game", repo)

    def test_port_that_says_it_is_not_an_emulator(self):
        for about in ("The Godfather (Xbox, 2006) on the Nintendo Switch: statically recompiled, not emulated", "Buffy native port, no emulator", "A static recompilation of the Sega 32X game. Not an emulator"):
            self.assertEqual(self.what("x/some-nx", about), "game", about)

    def test_worth_a_look_inside(self):
        for about, worth in (("Port of a game", True), ("", True), ("Some server", True), ("Save manager and file browser", False), ("Game Boy emulator", False)):
            self.assertEqual(judge.worth(card("x/abc", about)), worth, about)

    def test_own_copy_of_the_game_is_asked_only_by_ports(self):
        needs = "## Install\nCopy the files of your own copy of the game to /switch/abc/"
        self.assertEqual(self.what("x/abc_nx", "Sandstorm (2009) for Switch", readme=needs), "game")
        self.assertEqual(self.what("x/abc", "Save manager and file browser", readme=needs), "tool")
        self.assertEqual(judge.decide(card("x/abc_nx", "Sandstorm", readme=needs), looked(), None, [], {})[0], "ask")

    def test_own_copy_alone_is_not_enough(self):
        needs = "## Install\nCopy the files of your own copy of the game to /switch/abc/"
        self.assertEqual(judge.decide(card("x/abc", "Restores original moves", readme=needs), looked(), None, [], {})[0], "ask")
        self.assertEqual(judge.decide(card("x/abc", "Angry Birds Rio for Switch. Port", readme=needs), looked(), None, [], {})[0], "yes")

    def test_own_copy_named_in_the_short_description(self):
        self.assertEqual(self.what("x/skate-switch", "Skate on Nintendo Switch. Bring your own Xbox 360 copy; no game data included."), "game")

    def test_a_game_of_some_kind(self):
        for about in ("A fan-made rhythm game for Nintendo Switch", "A Guitar Hero like game for the Nintendo Switch", "Unofficial native Nintendo Switch port of it"):
            self.assertEqual(judge.decide(card("x/abc", about), looked(), None, [], {})[0], "yes", about)
        for about in ("Mods for the game", "A save manager for Nintendo Switch games", "An offline companion for the game"):
            self.assertNotEqual(judge.decide(card("x/abc", about), looked(), None, [], {})[0], "yes", about)

    def test_first_words_of_the_readme_when_the_description_is_empty(self):
        readme = "# abc-nx\n\n![shot](a.png)\n\nPort *Sengoku Basara 3* ke Nintendo Switch lewat **static recompilation**.\n\n## Install\nLaunch from hbmenu"
        for about in ("", "-", "abc-nx"):
            self.assertEqual(judge.decide(card("x/abc-nx", about, readme=readme), looked(), None, [], {})[0], "yes", about)
        self.assertEqual(self.what("x/abc", "", readme="# abc\nA Pokemon save editor and file browser"), "tool")

    def test_small_games(self):
        for repo, about in (("x/switch-flappy", "Flappy bird for the Nintendo Switch"), ("x/tictactoenx", "Tic Tac Toe for the Nintendo Switch"), ("x/survivors", "Um roguelite para 1 a 4 jogadores")):
            self.assertEqual(self.what(repo, about), "game", repo)
        self.assertEqual(self.what("x/red-portal", "A PvE-extraction total conversion mod on DevilutionX", readme="## Install\nCopy the files of your own copy of the game"), "game")

    def test_firmware_it_runs_on_does_not_make_it_a_tool(self):
        self.assertEqual(self.what("x/car", "2D game with soft body physics. The port needs Atmosphere"), "game")

    def test_loader_of_an_android_game_is_not_a_tool(self):
        self.assertNotEqual(self.what("x/abc-nx", "Native Switch loader for Abc (Unity 6.3), loader only, BYO APK assets"), "tool")
        self.assertEqual(self.what("x/abc", "A mod loader for Pokemon Legends on Nintendo Switch"), "tool")

    def test_silence_is_silence(self):
        self.assertEqual(self.what("x/abc", ""), "")


class Decide(unittest.TestCase):
    def put(self, *a, **k):
        return judge.decide(*a, **k)[0]

    def test_known_port(self):
        self.assertEqual(self.put(card(), looked(), HUB, [], {}), "yes")

    def test_game_of_the_store(self):
        self.assertEqual(self.put(card(), looked(), None, [{"name": "a", "category": "game", "title": "A"}], {}), "yes")

    def test_tool_of_the_store(self):
        self.assertEqual(self.put(card(about="Port of a game"), looked(), None, [{"name": "a", "category": "tool", "title": "A"}], {}), "no")

    def test_shelf_of_the_store_that_says_nothing(self):
        """concept, legacy и прочее — не о том, игра ли это: решают слова."""
        for shelf in ("concept", "legacy", "_misc"):
            self.assertEqual(self.put(card(about="Native port of a puzzle game"), looked(), None, [{"name": "a", "category": shelf, "title": "A"}], {}), "yes", shelf)
            self.assertEqual(self.put(card(about="File manager"), looked(), None, [{"name": "a", "category": shelf, "title": "A"}], {}), "no", shelf)

    def test_files_of_the_game_inside(self):
        put, why = judge.decide(card(), looked(game=[{"kind": "Unity", "example": "data.unity3d", "bytes": 300 << 20}]), HUB, [], {})
        self.assertEqual(put, "ask")
        self.assertIn("Unity", why)

    def test_much_data_and_not_a_word_about_the_own_copy(self):
        self.assertEqual(self.put(card(), looked(data=400 << 20), HUB, [], {}), "ask")

    def test_much_data_of_a_port_that_asks_for_the_own_copy(self):
        self.assertEqual(self.put(card(readme="## Install\nCopy the files of your own copy of the game"), looked(data=30 << 20), HUB, [], {}), "yes")
        self.assertEqual(self.put(card(readme="## Install\nCopy the files of your own copy of the game"), looked(data=700 << 20), HUB, [], {}), "ask")

    def test_much_music_and_video(self):
        needs = card(readme="You need your own copy of the game")
        put, why = judge.decide(needs, looked(media=163 << 20, data=163 << 20), HUB, [], {})
        self.assertEqual((put, "163 МБ" in why, "музык" in why), ("ask", True, True))
        self.assertEqual(judge.decide(needs, looked(media=5 << 20), HUB, [], {})[0], "yes")
        self.assertEqual(judge.decide(needs, looked(media=30 << 20), HUB, [], {"free": True})[0], "yes")

    def test_prepared_shaders_are_the_work_of_the_port(self):
        got = looked(data=900 << 20, big=[["switch/x/deko3d_shaders.bin", 700 << 20], ["cache/pipeline_cache_vk.bin", 180 << 20], ["switch/x/a.dat", 20 << 20]])
        self.assertEqual(self.put(card(), got, HUB, [], {}), "yes")
        got = looked(data=900 << 20, big=[["switch/x/movies.dat", 700 << 20], ["switch/x/shaders.bin", 200 << 20]])
        put, why = judge.decide(card(), got, HUB, [], {})
        self.assertEqual(put, "ask")
        self.assertIn("movies.dat", why)

    def test_words_that_the_whole_game_is_inside(self):
        for words in ("Full game included, just install and play", "Includes all game files", "No ROM needed, everything is included", "Игра полностью внутри, файлы не нужны"):
            self.assertEqual(self.put(card(readme=words), looked(), HUB, [], {}), "ask", words)

    def test_words_that_the_game_is_not_inside(self):
        for words in ("No game code, no APK and no\ngame data are included.", "This repository does not include the game files", "The game files are not included", "None of the game data is included here",
                      "No APK, `libspiderman.so`, levels, music, sound effects, textures or other runtime game data are included.",
                      "**no original game assets, disc images, ROMs,\noriginal game executables, videos, music, voice clips, textures, models,\nlevels, or other copyrighted PlayStation game data are included or distributed**",
                      "> **You need your own copy of NBA Street V3.** No disc image or\n> game data is included: the installer reads your copy"):
            self.assertEqual(self.put(card(readme=words), looked(), HUB, [], {}), "yes", words)

    def test_free_game_whole(self):
        """«free» в правиле — игра внутри вся, и так можно. Остальное решается как обычно: форк старее исходного всё равно не нужен."""
        for got in (looked(data=300 << 20, big=[["a/data.pak", 290 << 20]]), looked(media=99 << 20), looked(game=[{"kind": "Godot", "example": "a.pck", "bytes": 99 << 20}])):
            self.assertEqual(self.put(card("x/abc", "Port of a game"), got, None, [], {}), "ask")
            self.assertEqual(self.put(card("x/abc", "Port of a game"), got, None, [], {"free": True}), "yes")
        self.assertEqual(self.put(card("x/abc", "Port of a game", readme="All game files are included."), looked(), None, [], {"free": True}), "yes")
        self.assertEqual(self.put(card("x/abc", "Save manager and file browser"), looked(), None, [], {"free": True}), "no")

    def test_refusal_with_the_verb_first(self):
        for text in ("This project contains no game files.\n\nThe update keeps your files. No APK is needed.", "The repository includes no ROM. No ROM is needed to build it.", "It ships with no original assets. No assets are needed for the build."):
            self.assertEqual(judge.whole(text), "", text)
        self.assertEqual(judge.whole("The archive contains everything. No ROM is needed."), "No ROM is needed")

    def test_underlined_refusal(self):
        for text in ("Better sound. _No game assets are included in this release, provide your own ROMs_", "**No** game files are included.", "__None__ of the game assets are included"):
            self.assertEqual(judge.whole(text), "", text)
        self.assertEqual(judge.whole("*All game files are included*"), "game files are included")

    def test_plain_refusal_outweighs_a_word_about_something_else(self):
        for readme, notes in (("Bring your own disc image. Game files are not included.", "Replace only the program. No ISO is needed for this update."),
                              ("> **No game data is included.** This repository and its releases contain no\n> ROM, no graphics", "No ROM is needed to run the tests."),
                              ("This project does not contain any copyrighted assets of the game", "Everything is included in one archive now")):
            self.assertEqual(self.put(card(readme=readme), dict(looked(), notes=notes), HUB, [], {}), "yes", readme)

    def test_to_own_the_game_is_not_a_refusal(self):
        self.assertEqual(self.put(card(readme="You must own the game. Full game included, just install."), looked(), HUB, [], {}), "ask")

    def test_package_of_the_system_only_with_a_word(self):
        got = looked(kind="nsp", name_of_file="x.nsp")
        put, why = judge.decide(card(), got, HUB, [], {})
        self.assertEqual(put, "no")
        self.assertIn("пакет", why)
        self.assertEqual(self.put(card(), got, HUB, [], {"put": "yes"}), "yes")

    def test_part_of_the_port_lies_where_home_does_not_put_files(self):
        got = looked(beside=["mono"])
        self.assertEqual([self.put(card(), got, HUB, [], rule) for rule in ({}, {"put": "yes"})], ["ask", "yes"])
        self.assertIn("mono", judge.decide(card(), got, HUB, [], {})[1])

    def test_builder_for_a_computer(self):
        put, why = judge.decide(card(), looked(pc=True), HUB, [], {})
        self.assertEqual(put, "ask")
        self.assertIn("компьютер", why)

    def test_archive_home_cannot_open(self):
        self.assertEqual(self.put(card(), looked(odd="zip64"), HUB, [], {}), "no")

    def test_parts_of_the_system_inside(self):
        self.assertEqual(self.put(card(), looked(system=["atmosphere/contents/x/exefs.nsp"]), HUB, [], {}), "ask")

    def test_nothing_to_install(self):
        self.assertEqual(self.put(card(), None, HUB, [], {}), "no")
        self.assertEqual(self.put(card(), dict(looked(), files=[], package=["a.nsp"]), HUB, [], {}), "no")
        self.assertEqual(self.put(card(), dict(looked(), files=[], closed=["a.7z"]), HUB, [], {}), "no")

    def test_word_by_hand_is_the_last(self):
        self.assertEqual(self.put(card(), looked(), HUB, [], {"put": "no", "why": "чужая игра внутри"}), "no")
        self.assertEqual(self.put(card(about="Save manager"), looked(data=900 << 20), None, [], {"put": "yes"}), "yes")

    def test_word_by_hand_does_not_help_a_file_that_is_not_there(self):
        self.assertEqual(self.put(card(), None, HUB, [], {"put": "yes"}), "no")
        self.assertEqual(self.put(card(), looked(odd="zip64"), HUB, [], {"put": "yes"}), "no")

    def test_new_repository_judged_by_words(self):
        self.assertEqual(self.put(card("x/doom3-switch", "Doom 3 port for Nintendo Switch"), looked(), None, [], {}), "yes")
        self.assertEqual(self.put(card("x/ftpd", "FTP server for Switch"), looked(), None, [], {}), "no")
        self.assertEqual(self.put(card("x/abc", ""), looked(), None, [], {}), "no")
        self.assertEqual(self.put(card("x/abc", "Color management on the Switch"), looked(), None, [], {}), "no")
        self.assertEqual(self.put(card("x/abc", "view Pokemon, Raid seeds"), looked(), None, [], {}), "ask")

    def test_named_as_a_known_game(self):
        known = judge.titles(["RVGL", "Skate 3", "The Lord of the Rings: The Return of the King", "Zip", "Black", "Splinter Cell: Blacklist"])
        for repo, name, put in (("x/rvgl-for-switch", "", "yes"), ("x/abc", "Skate 3", "yes"), ("x/ReturnOfTheKing-nx", "", "yes"), ("x/smash_random_blacklist", "Blacklist", "no"), ("x/skate-nx", "", "no")):
            self.assertEqual(self.put(card(repo, ""), looked(name), None, [], {}, known=known), put, repo)
        self.assertEqual(self.put(card("x/skate3-saves", "Save manager for Skate 3"), looked("Skate 3 Saves"), None, [], {}, known=known), "no")

    def test_listed_by_others(self):
        self.assertEqual(self.put(card("x/abc", ""), looked(), None, [], {}, listed=True), "yes")
        self.assertEqual(self.put(card("x/abc", "Save manager and file browser"), looked(), None, [], {}, listed=True), "no")
        self.assertEqual(self.put(card("x/abc", "Port of the GBA emulator"), looked(), None, [], {}, listed=True), "no")


if __name__ == "__main__":
    unittest.main()
