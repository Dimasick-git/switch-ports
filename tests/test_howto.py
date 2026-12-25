"""Что автор порта пишет об установке: нужны ли файлы своей копии игры, куда их класть и его собственные слова об этом."""
import unittest

from ports import howto

HL2 = """<div align=center>
<img src="extras/banner.png" alt="Banner" width="25%">
</div>
<h1 align=center>Half-Life 2 - Nintendo Switch port</h1>

This is a wrapper/port of the Android version of Half-Life 2. <br/>

### How to install

You're going to need:
* the Source Engine `.apk` [HERE](https://example.com/) and Half-Life 2 Files (from a legally
 obtained copy of the game)

To install, create `/switch/hl2_nx/` on your SD card and lay it out like this:

```
/switch/hl2_nx/
  hl2_nx.nro
  lib/    <- all 27 .so files
```

### Notes

Overclock it.

### How to build

You're going to need devkitA64. Install it with pacman.
"""

FZERO = """# F-Zero for Nintendo Switch
![badge](https://img.shields.io/x)
## Features
- **BYO ROM**: The `.nro` has no copyrighted game assets embedded. Place your own ROM (`fzero.sfc`) in `sdmc:/switch/fzero/`.
- **SRAM**: saves
## Controls
| Button | Action |
| :--- | :--- |
| A | Accelerate |
"""


class Howto(unittest.TestCase):
    def test_section_about_installing(self):
        got = howto.read(HL2)
        self.assertTrue(got["own"])
        self.assertEqual(got["folder"], "switch/hl2_nx/")
        self.assertIn("To install, create /switch/hl2_nx/ on your SD card", got["text"])
        self.assertIn("  lib/    <- all 27 .so files", got["text"])
        self.assertNotIn("devkitA64", got["text"])
        self.assertNotIn("Overclock", got["text"])

    def test_text_is_plain(self):
        text = howto.read(HL2)["text"]
        for mark in ("```", "**", "](", "<br", "`", "###"):
            self.assertNotIn(mark, text)
        self.assertIn("• the Source Engine .apk HERE and Half-Life 2 Files (from a legally obtained copy of the game)", text)

    def test_no_section_but_a_line_about_the_files(self):
        got = howto.read(FZERO)
        self.assertTrue(got["own"])
        self.assertEqual(got["folder"], "switch/fzero/")
        self.assertIn("Place your own ROM (fzero.sfc) in sdmc:/switch/fzero/.", got["text"])
        self.assertNotIn("Accelerate", got["text"])

    def test_free_game(self):
        got = howto.read("# Pong\nA free game for Switch.\n## Install\nCopy pong.nro to /switch/.\n")
        self.assertFalse(got["own"])
        self.assertEqual(got["text"], "Copy pong.nro to /switch/.")

    def test_subsections_stay_with_their_section_except_other_systems(self):
        got = howto.read("## Installation\nRead on.\n### Nintendo Switch\nPut the game files next to it.\n### Windows\nRun setup.exe.\n## FAQ\nNo.\n")
        self.assertIn("Put the game files next to it.", got["text"])
        self.assertNotIn("setup.exe", got["text"])

    def test_other_languages(self):
        for text in ("## Установка\nПоложите файлы своей копии игры в /switch/x/.", "## Instalación\nCopia los archivos de tu copia legal en /switch/x/.", "## Instalação\nColoque os arquivos da sua cópia em /switch/x/.", "## 安装\n将你自己的游戏文件放入 /switch/x/"):
            got = howto.read(text)
            self.assertTrue(got["text"], text)
            self.assertEqual(got["folder"], "switch/x/", text)
            self.assertTrue(got["own"], text)

    def test_cut_does_not_leave_a_heading_without_its_text(self):
        """Место кончилось сразу за «Как поставить:» — строка, под которой ничего нет, только сбивает с толку."""
        long = "Copy the files.\n" * 100
        room = howto.MOST - 20
        text = long[:room - room % 16] + "By hand:\n\n" + "Unpack the archive of the game and copy it to the card.\n" * 9
        self.assertEqual(howto._cut(text), long[:room - room % 16].rstrip() + "…")
        self.assertEqual(howto._cut("Need:\n" + "x" * 3000)[:5], "Need:")

    def test_long_text_is_cut_at_a_line(self):
        got = howto.read("## Install\n" + "\n".join("Line %d of the long story about installing." % i for i in range(200)))
        self.assertLessEqual(len(got["text"]), howto.MOST)
        self.assertTrue(got["text"].endswith("…"))

    def test_folder_shared_by_all_programs_is_not_a_folder_of_the_port(self):
        self.assertEqual(howto.read("## Install\nCopy to /switch/ and enjoy")["folder"], "")
        self.assertEqual(howto.read("## Install\nCopy `sdmc:/switch/My Game/data` here")["folder"], "switch/My Game/")

    def test_pictures_and_signs_a_console_has_no_letters_for(self):
        self.assertEqual(howto.read("## 📦 Install\n🚀 Copy it ✅ now 日本 «да»")["text"], "Copy it now 日本 «да»")
        self.assertEqual(howto.read("\ufeff## Install\n\ufeffCopy\u200b it\u2060 now")["text"], "Copy it now")        # невидимые знаки

    def test_underlined_headings(self):
        got = howto.read("Lara Croft GO\n=====\nIt contains no game code and no game assets.\n\nInstallation\n------------\nPut the folder into /switch/laracroftgo_nx/.\n\nControls\n--------\nA - go\n")
        self.assertEqual(got["text"], "It contains no game code and no game assets.\n\nPut the folder into /switch/laracroftgo_nx/.")
        self.assertEqual((got["own"], got["folder"]), (True, "switch/laracroftgo_nx/"))

    def test_more_words_about_own_files(self):
        for text in ("Нужна своя копия игры: файл PILOTS.EXE и папка MOVIES.", "You need files from the Total Party Kill Android v1.0.3.", "This port uses the PC assets, so you will need to have the PC version of the game installed.", "Then put your ROM into the data folder.", "Plus the game data, built from the game folder."):
            self.assertTrue(howto.read("## Install\n" + text)["own"], text)

    def test_phrases_real_authors_use(self):
        for text in ("doom.wad (or doom1.wad, doom2.wad) please source yourself", "Place your IWAD files (e.g. doom.wad, tnt.wad) into:", "Place your Doom IWAD files inside: sdmc:/switch/gzdoom/", "Arcade roms for Outrun Version B are required to run this engine.",
                     "Place OutRun Revision B ROMs in roms folder", "These files are included with a purchase of the game.", "No ROM bytes, extracted assets, or generated game code are committed.", "No ROM, graphics or music are included or distributed.", "Copy datafiles to `/switch/f2bgl/data/`.",
                     "You are required to acquire your own FTL.ipa to put on the SD card.", "The original datafiles from the Windows release (demo or CD) are required.", "Place Postal Data files in 'res' folder.", "Data files from the original game are required to play this game.",
                     "You need the original assets (GLB files) from Raptor v1.2.", "Place ROM dump in the roms folder", "Obtain game data and put everything in switch/rvgl except the dll files.", "Vous devez fournir votre propre dump légalement acquis.",
                     "Without assets from the official releases, this decompilation will not run.", "Copy Data.rsdk to /switch/s12013", "The original game is required to build or run this project.", "Simply provide your copy of the 1.0 North American version of the game in the main menu",
                     "You need the original (x)apk for 0.5.1 to use this port!", "Copy the data.zip file from your VVVVVV installation into the same folder.", "Copy all files and folders from a working *Windows RollerCoaster Tycoon 2* installation", "This is a fan project and holds no ROM data or affiliation.", "The game uses assets from original game archive (CLAW.REZ).", "It loads the original game binary, patches it and runs it.", "No maps are provided, extract them from the original game"):
            self.assertTrue(howto.read("## Install\n" + text)["own"], text)
        for text in ("Copy the game and the data folder to your switch folder.", "No game data is required.", "No additional ROM files are needed, everything is inside.", "The game downloads the assets on the first run.", "All original game mechanics and features are preserved", "Copy the folder with the program to the SD card.",
                     "Extract the contents of the zip to the root of your SD card.", "The original game was made by Bob in 1997.", "Much less memory usage than the original game", "Engine is in close parity with the original game's update.", "All credit for the original game goes to the developers.", "You can get the original soundtrack elsewhere.", "Every move is judged as you play, with legal moves, threats and premoves."):
            self.assertFalse(howto.read("## Install\n" + text)["own"], text)

    def test_heading_of_the_whole_page_names_the_pc_game(self):
        self.assertTrue(howto.read("# Silent Hill 4 (PC, GOG) on the Switch\nYou need your own copy of the game.\n\n## Building on Linux\nRun make.")["own"])
        self.assertFalse(howto.read("# Game\nHello.\n\n## Windows\nYou need your own copy of the game.")["own"])

    def test_page_that_makes_the_files_is_named_with_its_address(self):
        """Нажать на ссылку на экране консоли нельзя: адрес страницы-установщика пишем рядом с её названием."""
        def line(s):
            return howto.read("# X\n## How to install\n" + s + " Use your own disc.\n")["text"]
        self.assertEqual(line("Open the **[F.E.A.R. NX installer](https://infriker.github.io/fear-nx/)**."), "Open the F.E.A.R. NX installer (infriker.github.io/fear-nx). Use your own disc.")
        self.assertEqual(line("The [web builder](https://a.github.io/b/) does it."), "The web builder (a.github.io/b) does it. Use your own disc.")
        self.assertEqual(line("Visit the [installation](https://a.github.io/b-homepage/) page."), "Visit the installation (a.github.io/b-homepage) page. Use your own disc.")
        self.assertEqual(line('Go to <a href="https://a.github.io/b/"><b>Installer</b></a>.'), "Go to Installer (a.github.io/b). Use your own disc.")
        self.assertEqual(line("Open [a.github.io/b-installer](https://a.github.io/b-installer/)."), "Open a.github.io/b-installer. Use your own disc.")
        for same in ("Read the [guide](https://a.github.io/b/).", "Take the [installer](https://github.com/a/b/releases).", "[Play in your browser](https://a.github.io/b/)."):
            self.assertNotIn("(", line(same))

    def test_section_about_playing_on_the_console(self):
        t = howto.read("# x-nx\nNo game files here. You need your own copy.\n## Playing it on the Switch\n1. Open the web installer: **https://a.github.io/x-installer/**\n2. Give it your disc image.\n## Building\nmake\n")
        self.assertIn("1. Open the web installer: https://a.github.io/x-installer/\n2. Give it your disc image.", t["text"])

    def test_page_that_makes_the_files_named_only_at_the_top(self):
        """Автор дал ссылку на установщик под заголовком, а в словах об установке его не помянул."""
        top = '# X\n<p><a href="https://Me.github.io/x-installer/">web installer</a> · <a href="https://me.github.io/x/">documentation</a></p>\n'
        steps = "## Requirements\nYour own copy of the game: the disc image.\n"
        def told(readme, owner="me"):
            return howto.told({"repo": owner + "/x", "readme": readme, "about": "", "releases": []})["text"]
        self.assertEqual(told(top + steps), "On a computer open me.github.io/x-installer: this page of the author makes the files for the card.\n\nYour own copy of the game: the disc image.")
        self.assertEqual(told(top + "## Установка\nНужна своя копия игры: файл GAME.EXE.\n").split("\n")[0], "Откройте на компьютере me.github.io/x-installer: эта страница автора делает файлы для карты.")
        self.assertNotIn("github.io", told(top + steps, "other"))              # чужая страница
        self.assertEqual(told(top + "## Install\nOpen the [installer](https://me.github.io/x-installer/). Use your own copy of the game.\n").count("github.io"), 1)
        self.assertNotIn("github.io", told("# X\n[website](https://me.github.io/x/)\n" + steps))
        self.assertNotIn("github.io", told(top + "## Notes\nFree game, no files needed.\n"))        # своя копия не нужна — и собирать нечего
        self.assertLessEqual(len(told(top + "## Requirements\n" + "Your own copy of the game.\n" * 200)), howto.MOST)

    def test_words_in_the_release_and_in_the_description(self):
        def said(readme="", about="", notes=""):
            return howto.told({"readme": readme, "about": about}, notes)
        got = said("Port of a game.", notes="## Installation\nObtain the arcade roms and extract them into `switch/ball/roms`. Arcade roms are required.")
        self.assertTrue(got["own"])
        self.assertIn("arcade roms", got["text"])
        self.assertTrue(said("Port.", about="Launcher for fan games. Bring your own game files.")["own"])
        self.assertFalse(said("Port.", about="A game", notes="Fixed sound")["own"])
        first = said("## Install\nUse your own copy of the game, put it to /switch/a/.", notes="Copy your own ROM to /switch/b/.")
        self.assertIn("/switch/a/", first["text"])

    def test_somebodys_own_files_are_not_the_players(self):
        """«The menu's own files» — файлы самого порта, «the player's own copy» — копия игрока."""
        self.assertFalse(howto.read("## Install\nThe script writes the menu's own files beside it, copy everything.")["own"])
        self.assertTrue(howto.read("## Install\nIt runs from the player's own copy.")["own"])

    def test_own_package_of_the_author_is_not_the_players(self):
        """Порт выпускают и для Android: «game-1.0.apk» в описании — это его собственный файл, а не копия игрока."""
        def said(*files):
            return howto.told({"readme": "## Install\nAndroid: game-1.0.apk, install it. Switch: copy game.nro to the card.", "about": "", "releases": [{"files": [{"name": n} for n in files]}]})["own"]
        self.assertFalse(said("game.nro", "game-1.0.APK"))
        self.assertTrue(said("game.nro"))

    def test_words_about_own_files_in_other_languages(self):
        for text in ("If you have the full version, copy both `pak0.pak` and `pak1.pak` to `/switch/nxquake/id1/`.", "Copy your DOOM.WAD next to it", "Os arquivos dos jogos não estão incluídos: você copia os seus da Steam.", "Coloque o dump USA do seu cartucho em `switch/tmc/`.",
                     "Los archivos del juego no están incluidos.", "El port no incluye datos del juego original.", "Placez vos propres fichiers du jeu dans le dossier.", "Die Spieldateien sind nicht enthalten.", "I file di gioco non sono inclusi.", "本项目不包含任何游戏文件", "请将游戏数据复制到 switch/x/",
                     "ゲームデータは含まれていません", "File game tidak disertakan."):
            self.assertTrue(howto.read("## Install\n" + text)["own"], text)
        for text in ("Copia el archivo .nro a `/switch/`.", "Copie o arquivo do jogo `pong.nro` para a pasta switch.", "Extraia os arquivos do jogo no cartão.", "游戏数据保存在 switch/x/", "Copy x.nro to `/switch/`", "Alle Dateien sind enthalten."):
            self.assertFalse(howto.read("## Install\n" + text)["own"], text)

    def test_no_way_to_the_files_of_the_game(self):
        for text, want in (("You need the files of the game. You can easily find them on Internet Archive. Put them into game/.", "You need the files of the game. Put them into game/."), ("1. Obtain game data from: https://x.io/releases/full_original.zip\n2. Extract everything", "2. Extract everything"),
                           ("Download the textures here https://mega.nz/file/Jd#n and copy", ""), ("Get the ISO (archive.org/details/x) and copy it.\nThen start.", "Then start."), ("APK source posts:\n- https://www.reddit.com/r/Game/comments/1c9/game/\nThen start.", "APK source posts:\nThen start."), ("Take magnet:?xt=urn:btih:1 now.", ""), ("See the rutracker texts. New sound.", "New sound."),
                           ("Get it from https://drive.google.com/x", ""), ("Файлы лежат на рутрекере. Скопируйте папку.", "Скопируйте папку.")):
            self.assertEqual(howto.clean(text), want, text)
        for text in ("1. Open the installer page: https://stevensnd.github.io/Gears-NX/\n2. Choose your disc", "Changelog: https://github.com/a/b/compare/v1...v2", "Checker at https://ship.equipment/. Next step.", "The .apk is a free download: https://play.google.com/store/apps/details?id=com.x.y",
                     "Get port.zip from https://github.com/a/b/releases/download/v1/port.zip", "Copy game.iso to /switch/x/game.iso", "Torrential rain fixed. Mega Man works."):
            self.assertEqual(howto.clean(text), text)

    def test_words_of_the_author_come_clean(self):
        self.assertEqual(howto.read("## Install\nYou need your own copy. Or get it from archive.org.\nPut it into /switch/x/")["text"], "You need your own copy. Put it into /switch/x/")

    def test_notes_for_the_author_are_not_text(self):
        self.assertEqual(howto.about("[comment]: <> (Todo: Make Dark Mode Image)\n[ci]: https://a.b/c.svg\n\n# Port\nA native port of Some Game for the Switch."), "A native port of Some Game for the Switch.")

    def test_folder_where_the_program_lies_is_sure(self):
        for text, want in (("Copy it as `sdmc:/switch/smk/smk.nro`", ("switch/smk/", True)), ("Put your files into /switch/smk/", ("switch/smk/", False)), ("Copy smk.nro to `/switch/smk/`", ("switch/smk/", True)),
                           ("Place the NRO into /switch/smk/ on your SD card", ("switch/smk/", True)), ("```\n/switch/smk/\n  game/\n  smk.nro\n```", ("switch/smk/", True)),
                           ("Saves are in /switch/saves/.\n\nThe program is /switch/smk/smk.nro", ("switch/smk/", True)), ("1. Create a folder at `/switch/smk/`.\n2. Copy `smk.nro` into `/switch/smk/`.", ("switch/smk/", True)), ("Run switch/windows/build.ps1 first", ("", False)), ("", ("", False))):
            got = howto.read("## Install\n" + text)
            self.assertEqual((got["folder"], got["sure"]), want, text)

    def test_folder_inside_a_shared_one(self):
        for text, want in (("Create the folder `sd:/switch/touhou/touhou6/` on your SD card and copy `touhou6.nro` into it.\nKeep every port in `sd:/switch/touhou/`", "switch/touhou/touhou6/"),
                           ("Saves are in /switch/segarally/replays/\n/switch/segarally/gpt61sol/segarally.nro", "switch/segarally/gpt61sol/"),
                           ("Copy hl2.nro to /switch/hl2/ and the game to /switch/hl2/valve/", "switch/hl2/"), ("Copy your files to /switch/hl2/valve/", "switch/hl2/"),
                           ("Put blur-nx-sw2.nro into /switch/blur-nx-sw2/ and blur-nx.nro into /switch/blur-nx/", "switch/blur-nx/"), ("Put eot.nro and its files into /switch/eot/game_root/", "switch/eot/"),
                           ("```\nsdmc:/switch/hl2/\n  hl2.nro\n  valve/\n```\nLogs of hl2.nro are in /switch/hl2/logs/", "switch/hl2/")):
            self.assertEqual(howto.read("## Install\n" + text)["folder"], want, text)

    def test_folder_of_the_program_outweighs_the_first_one(self):
        got = howto.read("## Install\nRename the old `switch/NFSHP2/` folder.\n\n```\nsdmc:/switch/NFSHP2-Switch/\n  NFSHP2-Switch.nro\n```")
        self.assertEqual((got["folder"], got["sure"]), ("switch/NFSHP2-Switch/", True))

    def test_folder_inside_itself_is_a_warning(self):
        """«Не должно получиться /switch/a/a/a.nro: значит, папку скопировали дважды»."""
        self.assertEqual(howto.read("## Install\nCopy all of it to `sdmc:/switch/sts_nx/`.\nIt must not become `sdmc:/switch/sts_nx/sts_nx/sts_nx.nro`.")["folder"], "switch/sts_nx/")

    def test_folder_named_only_in_the_words_about_the_release(self):
        def told(readme, notes):
            t = howto.told({"readme": readme, "about": ""}, notes)
            return t["folder"], t["sure"]
        self.assertEqual(told("Bring your own copy of the game.", "Replace only `switch/horizon/horizon.nro` with the file below."), ("switch/horizon/", True))
        self.assertEqual(told("## Install\nPut your own ROM to /switch/a/.", "Replace `switch/b/b.nro`.")[0], "switch/a/")

    def test_two_folders_of_the_program_are_a_doubt(self):
        got = howto.read("## Install\nRename the old `switch/NFSHP2/` folder to `switch/NFSHP2-Switch/`, then replace its NRO.")
        self.assertFalse(got["sure"])
        got = howto.read("## Install\nCopy game.nro into /switch/hou/hou6/.\n\nThe NRO of every port may live in /switch/hou/")
        self.assertEqual((got["folder"], got["sure"]), ("switch/hou/hou6/", True))

    def test_folder_without_a_slash_at_the_end(self):
        for text, want in (("| Nintendo Switch | `sdmc:/switch/outrun2` (the NRO's folder) |", ("switch/outrun2/", True)), ("Files go to `sdmc:/switch/outrun2`", ("switch/outrun2/", False)), ("Copy it to sdmc:/switch/game.nro", ("", False)), ("Copy it to sd:/switch/Mega Man W/ here", ("switch/Mega Man W/", False)),
                           ("See `/switch/build` for details", ("", False)), ("sources are in `switch/shaders`", ("", False))):
            got = howto.read("## Install\n" + text)
            self.assertEqual((got["folder"], got["sure"]), want, text)

    def test_folders_of_the_source_code(self):
        self.assertEqual(howto.read("The game is in switch/ (it makes switch/game.nro) or in switch/ for example switch/a.nro, mac/b")["folder"], "")
        self.assertEqual(howto.read("See platform/switch/cmake/toolchain and docs/switch/src/main.c")["folder"], "")

    def test_words_about_rights_alone_are_left_out(self):
        """«Не связаны с …», «… — товарный знак …» занимают экран, а игроку не говорят ничего. Где рядом слова о самих файлах, предложение остаётся."""
        text = ("## Install\nYou need your own copy of the game: copy its files to `/switch/zuma/`. No affiliation with PopCap Games, Microsoft or Nintendo. \"Zuma\" is a trademark of PopCap Games; the icon is the game's artwork.\n\n"
                "Original code is licensed under the GNU GPL v3 or later.\n\nIt is not affiliated with K-D Lab or Nintendo, and it contains no game data.\n")
        self.assertEqual(howto.read(text)["text"], "You need your own copy of the game: copy its files to /switch/zuma/.\n\nIt is not affiliated with K-D Lab or Nintendo, and it contains no game data.")

    def test_link_to_a_picture_is_no_word(self):
        text = "## Install\nCopy the APK of your own game to `/switch/zombo/`. Your folder should look like this:\n\nhttps://github.com/user-attachments/assets/f302b914-aed2-475a-b779-7342fc934809\n\nThen start it.\n"
        self.assertEqual(howto.read(text)["text"], "Copy the APK of your own game to /switch/zombo/. Your folder should look like this:\n\nThen start it.")

    def test_lines_about_switch_2_are_left_out(self):
        """HOME живёт на первой Switch: что класть на вторую, её хозяину читать незачем."""
        text = ("## How to install\n1. Copy libgame.so from your own APK to `/switch/aom/`.\n2. Pick Switch 1 or Switch 2 on the page.\n\n"
                "**Nintendo Switch 2:** use `aom_nx2.nro` instead of `aom_nx.nro`.\n\n```\nsdmc:/switch/aom/\n  aom_nx.nro\n  aom_nx2.nro\n```\n- `aom-switch2.nro` for Switch 2, English\n")
        self.assertEqual(howto.read(text)["text"], "1. Copy libgame.so from your own APK to /switch/aom/.\n2. Pick Switch 1 or Switch 2 on the page.\n\nsdmc:/switch/aom/\n  aom_nx.nro")

    def test_nothing_to_read(self):
        self.assertEqual(howto.read(""), {"own": False, "folder": "", "sure": False, "text": ""})


if __name__ == "__main__":
    unittest.main()
