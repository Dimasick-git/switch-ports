"""Порт это или нет, и можно ли ему в список. Ответ: yes — в список, no — мимо, ask — решит человек (review.json)."""
import re

from ports import howto

MB = 1 << 20
SURE = 3                            # с таким перевесом слов новый репозиторий попадает в список сам
QUIET, LOUD = 40 * MB, 256 * MB     # столько посторонних данных терпим, если автор молчит о своей копии и если просит её
SILENT = {"concept", "legacy", "misc", "_misc", "demo", "n/a", ""}      # полки магазина, по которым не понять, игра ли это
MUSIC = 16 * MB                     # больше музыки и видео у самих портов не бывает: это уже музыка игры


def _rx(words, anywhere=None):
    """words — целыми словами, anywhere — где угодно: в китайском слова не разделяют."""
    return re.compile(r"\b(?:%s)\b" % words + ("|" + anywhere if anywhere else ""), re.I)


NOT_EMULATOR = re.compile(r"\b(?:not?|not an?|without|isn't an?|no more|instead of|rather than)\s+(?:[\w-]+ ){0,2}?emulat\w+", re.I)
EMULATOR = _rx(r"emulat(?:or|ors|ion|es)|emulador(?:es)?|emulaci[oó]n|emula[cç][aã]o|plays? (?:your (?:own )?)?(?:nintendo )?(?:(?:3ds|ds|wii u|wii|n64|gba|psp|ps[123]|xbox)(?:,| and| &)? ?)+games|emu|libretro|retroarch|ppsspp|mgba|melonds|citra|dolphin-emu|(?:nether|aether|arm|pc)sx2|pcsx\w*|drastic(?:ds)?|mame|fbneo|dosbox", "模拟器")
# (вес, слова). Весомее то, что почти не бывает у другой стороны
TOOL = [(9, _rx(r"moonlight|(?:cloud|remote) (?:gaming|play)|xcloud|geforce ?now|jellyfin|youtube|iptv|(?:media|video|music|audio|anime) player|media center|spotify|stremio|tmdb|m3u8?|llama\.cpp|llms?|nextcloud|(?:chiptune|mp3) player|reproductor|midi files?|lan ?play|ldn (?:\w+ )?(?:relay|host)|stick drift|mod (?:manager|loader)|companion(?= (?:app|for|to)\b)", "哔哩哔哩")),       # у игр таких слов не бывает
        (3, _rx(r"sys-?modules?|system modules?|overlays?|tesla|payloads?|bootloader|firmware|cfw|hekate|(?:save|file|title|theme|homebrew|cheat|backup|app|package|dns|kip|amiibo|account)s? (?:manager|editor|explorer|installer|browser|manager)|installer|"
                r"ftp|mtp|themes?|cheats?|nsp|xci|nca|tickets?|dump(?:er|s|ing)?|overclock\w*|sys-?clk|templates?|boilerplate|toolchain|hello ?world|bindings|framework|librar(?:y|ies)|wrapper library|sdk|debugger|profiler|"
                r"stream(?:ing|er)|twitch|plex|torrent|telegram|discord|mpv|e-?books?|reader|manga|comics?|pdf|calculator|save editor|jksv|checkpoint|updater|downloader|exploit|"
                r"skyline|exlaunch|pchtxt|randomi[sz]er|(?:\d+ ?fps|fps|co-?op|game|code) mod|(?:fan )?translation|locali[sz]ation|tradu[cç][aã]o|traducci[oó]n|home assistant|parental controls?|activity log|play ?time|play activity|(?<=\. )player for|stream your|re-?mapper|training mode|modpack|savefiles?|pel[ií]culas|tv (?:ao|en) vivo|live tv")),
        (2, _rx(r"manager|clients?|cliente|server|tools?|toolbox|toolkit|utilit(?:y|ies)|examples?|samples?|tutorial|tests?|launcher|hbmenu|menu|store|shop|browser|terminal|ssh|shell|keyboard|controllers?|gamepad|joy-?cons?|wallpapers?|screenshots?|album|mods?|patch(?:es|er)|plugin|api|benchmark|script|docker|guide|awesome|list of|collection of|saves?|editor|viewer|parser|format|compiler|decompiler", "客户端|启动器|管理器"))]
A_GAME = re.compile(r"\ban? (?:(?!(?:for|of|to|that|which|with|and|on|in|as|from|your)\b)[\w'’-]+ ){1,5}?(?:mini-?)?game\b(?! (?:mod|launcher|manager|engine|client|server|save|file|data)s?\b)", re.I)        # «a fan-made rhythm game»
GAME = [(4, _rx(r"(?:static(?:ally)? )?recomp\w*|decomp(?:ilation|iled)?|re-?implement\w*|source port|game port|port of the game|visual novel|fan ?game|remake|(?:game )?clone|native(?:ly)? (?:[\w-]+ ){0,3}?port|port of")),
        (2, _rx(r"port(?:ed|s|ing)?|rogue-?li[kt]es?|flappy(?: bird)?|tic[- ]?tac[- ]?toe|(?:falling[- ])?sand (?:game|simulation)|total conversion|(?:hack and|hack-and-) ?slash|platformer|shooter|shmup|bullet hell|danmaku|puzzle|arcade|rpg|jrpg|pinball|tetris|snake|pong|chess|sudoku|minesweeper|2048|solitaire|solitario|mahjong|asteroids|breakout|arkanoid|bomberman|pac-?man|doom|quake|wolfenstein|duke nukem|half-life|hexen|heretic|"
                r"mario|zelda|sonic|pok[eé]mon|metroid|kirby|donkey kong|mega ?man|castlevania|final fantasy|minecraft|terraria|diablo|fallout|warcraft|starcraft|heroes|touhou|gta|grand theft auto|tomb raider|resident evil|silent hill|friday night funkin\w*|undertale|celeste|"
                r"racing|racer|kart|adventure|strategy|tower defen[cs]e|game jam|playable|gameplay|multiplayer|single-?player|open-?source engine|game engine", "贪吃蛇|坦克大战|俄罗斯方块")),
        (1, _rx(r"games?|engine|play|levels?|player|homebrew game", "游戏"))]
OWN_WORK = re.compile(r"shader|pipeline|[_.-]cache|\.(?:dksh|dkcache|spv|glsl|nvph|bdkz|eotd|lospv|lodk|rtz)$", re.I)      # заготовленные шейдеры и наборы текстур делает сам порт
WHOLE = re.compile(r"\b(?:full|complete|entire|whole) game (?:is )?(?:included|inside|bundled)|\bincludes? (?:all|the) (?:original )?(?:game )?(?:files|assets|data)\b|\b(?:game|all) (?:files|assets|data) (?:are |is )?(?:already )?(?:included|bundled|embedded)|\beverything (?:is |you need is )?included|игра (?:уже )?(?:полностью|целиком) внутри|полная игра внутри", re.I)
NEEDLESS = re.compile(r"\bno (?:roms?|apk|iso|game files|assets|extra files) (?:is |are )?(?:needed|required|necessary)|файлы (?:игры )?не нужны", re.I)
# «файлов игры здесь нет»: и то, о чём речь, и отказ — в одном предложении
GOODS = re.compile(r"\b(?:roms?|isos?|disc images?|apks?|obbs?)\b|\b(?:game|original|copyrighted|commercial|proprietary)\b.*\b(?:files?|assets?|data|content|code)\b|\b(?:files?|assets?|data|content|code)\b.*\bgame\b", re.I)
REFUSED = re.compile(r"(?:\b(?:no|not|none|never|without|nothing|neither|nor)\b|n't\b)(?:(?!\b(?:needed|required|necessary|everything|but)\b).)*\b(?:includ|contain|bundl|ship|distribut|provid|suppl)\w*|\b(?:includes?|contains?|bundles?|ships?|distributes?|provides?|comes?|has|have)(?: with)? (?:no|none|zero)\b", re.I)
NOT = re.compile(r"\b(?:no|not|never|without|none|neither|nor|cannot|isn't|aren't|don't|doesn't)\b|n't\b|\bне\b", re.I)


def _words(card, name):
    repo = card["repo"].split("/")[1]
    about = card["about"] if len(re.findall(r"\w{2,}", card["about"])) > 3 else card["about"] + " . " + howto.lead(card.get("readme") or "")
    return " . ".join([repo, _split(repo), about, name, " ".join(t.replace("-", " ") for t in card["topics"])])


def _split(repo):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z][A-Za-z])|(?<=[a-z])(?=NX\b)|[-_.]", " ", repo)


COMMON = set("switch game games home music player video menu store shop black light dark mirror space world city port ports tetris snake chess pong editor browser online".split())


def titles(names):
    """Названия известных игр — чтобы узнавать их в именах новых репозиториев. Годится и часть до двоеточия, а после него — если слов хотя бы два: «Blacklist» и «Portable» ещё не игра."""
    out = set()
    for n in names:
        parts = re.split(r"\s*:\s+|\s+[-–—]\s+", n)
        for i, part in enumerate([n] + parts):
            words = re.sub(r"^(?:the|an?)\s+", "", re.sub(r"[^\w ]+", "", part.lower())).split()
            if len("".join(words)) > 3 and (len(words) > 1 or i < 2 and words[0] not in COMMON):
                out.add("".join(words))
    return frozenset(out)


def _named(known, *names):
    """Стоит ли в имени название известной игры — целыми словами."""
    for n in names:
        words = re.findall(r"[^\W_]+", _split(n).lower())
        if any("".join(words[i:j]) in known for i in range(len(words)) for j in range(i + 1, min(i + 9, len(words)) + 1)):
            return True
    return False


def what(card, name=""):
    """game, tool, emulator или пусто, если слов мало. name — как программа называет себя сама."""
    return _weigh(card, name)[0]


def worth(card):
    """Стоит ли вскрывать выпуски: заведомых утилит и эмуляторов — не стоит."""
    kind, sure = _weigh(card, "")
    return kind not in ("tool", "emulator") or sure < SURE


def _weigh(card, name, signs=0, maker=False):
    """(вид, перевес): насколько слов одной стороны больше, чем другой. signs — сколько ещё примет игры, кроме слов, maker — известны другие порты этого автора."""
    text = NOT_EMULATOR.sub(" ", _words(card, name))
    if EMULATOR.search(text) and not GAME[0][1].search(re.sub(r"\bport of\b", " ", text, flags=re.I)):
        return "emulator", 9
    tool, game = (sum(w * min(len({m.lower() for m in rx.findall(text)}), 2) for w, rx in side) for side in (TOOL, GAME))
    game += SURE * signs + (bool(A_GAME.search(text)) and 2)
    if howto.told(card)["own"]:
        game = game + SURE if game > 1 or maker and not tool else SURE - 1            # файлы своей копии просят и порты, и правки к играм: одного этого мало
    return ("game", game - tool) if game > tool else ("tool", tool - game) if tool else ("", 0)


def whole(text):
    """Слова автора о том, что игра лежит в выпуске целиком. «No game files are included» — это о другом."""
    text = re.sub(r"(?m)^[ \t]*(?:>[ \t]?)+", "", text)
    text = re.sub(r"(?<!\w)(?:__?|\*{1,3})(?=\w)|(?<=[\w.!?,])(?:__?|\*{1,3})(?!\w)", "", text)           # «_No game assets_» — выделение, а не часть слова
    text = re.sub(r"(?<!\n)\n(?!\s*(?:\n|[-*#|]))", " ", text)           # перенос строки — ещё не конец предложения
    if any(GOODS.search(s) and REFUSED.search(s) for s in re.split(r"[.!?](?=\s)|\n", text)):
        return ""                                                       # прямой отказ весомее: «No ISO is needed» рядом с ним — об обновлении
    for m in WHOLE.finditer(text):
        if not NOT.search(re.split(r"[.!?](?=\s)|\n", text[max(0, m.start() - 400):m.start()])[-1]):
            return m[0]
    m = NEEDLESS.search(text)
    return m[0] if m else ""


def _content(card, got):
    """Похоже ли, что в выпуске лежит сама игра: чем именно, или пусто."""
    inside = [g for f in got["files"] for g in f["game"]]
    if inside:
        return "внутри файлы игры: " + ", ".join("%s (%s, %d МБ)" % (g["kind"], g["example"].rsplit("/", 1)[-1], g["bytes"] // MB) for g in inside)
    said = whole(card["readme"] + "\n" + card["about"] + "\n" + got["notes"])
    if said:
        return "автор пишет: «%s»" % said
    media = sum(f.get("media", 0) for f in got["files"])
    if media > MUSIC:
        return "%d МБ музыки и видео" % (media // MB)
    big = [(f, n) for one in got["files"] for f, n in one.get("big", [])]
    data = sum(f["data"] for f in got["files"]) - sum(n for f, n in big if OWN_WORK.search(f))
    if data > (LOUD if howto.told(card, got["notes"])["own"] else QUIET):
        return "%d МБ неизвестных данных: %s" % (data // MB, ", ".join(f.rsplit("/", 1)[-1] for f, n in big if not OWN_WORK.search(f))[:120])
    return ""


def decide(card, got, hub, store, rule, known=frozenset(), listed=False, maker=False):
    """(ответ, почему). hub — строка PortHub, store — пакеты Homebrew App Store из этого репозитория, rule — слово, вписанное рукой, known — названия известных игр (titles), listed — есть ли он в других списках портов, maker — известны ли другие порты этого автора.

    В правиле put — готовый ответ, free — игра внутри вся, и её можно раздавать: остальное решается как обычно."""
    if not got:
        return "no", "в выпусках нет файлов для Switch"
    if got["files"] and any(f["odd"] for f in got["files"]):
        return "no", "HOME не откроет архив: " + next(f["odd"] for f in got["files"] if f["odd"])
    if rule.get("put"):
        if got["files"] or rule["put"] == "no":
            return rule["put"], rule.get("why") or "решено вручную"
        return "no", "в выпуске только " + ", ".join((got["package"] + got["closed"])[:2])
    if not got["files"]:
        return "no", "в выпуске только " + ", ".join((got["package"] + got["closed"])[:2])
    if got["files"][0]["kind"] == "nsp":
        return "no", "в выпуске только пакет системы, внутрь не заглянуть: %s, %d МБ" % (got["files"][0]["name"], got["files"][0]["size"] // MB)
    if any(f.get("pc") for f in got["files"]):
        return "ask", "порт собирают на компьютере"
    cats = {p["category"] for p in store} - SILENT
    name = got["files"][0]["programs"][0]["name"]
    kind, sure = ("game", 9) if hub or "game" in cats else ("tool", 9) if cats else _weigh(card, name, listed + _named(known, card["repo"].split("/")[1], name), maker)
    if kind != "game":
        return "no", "не игра: " + kind if kind else "об игре ни слова"
    if not rule.get("free") and (why := _content(card, got)):
        return "ask", why
    system = [s for f in got["files"] for s in f["system"]]
    if system:
        return "ask", "части системы: " + ", ".join(system[:2])
    beside = [s for f in got["files"] for s in f.get("beside", [])]
    if beside:
        return "ask", "часть порта лежит мимо папки switch/: " + ", ".join(beside[:3])
    if sure < SURE:
        return "ask", "по словам не понять, игра ли это"
    return "yes", "PortHub" if hub else "Homebrew App Store" if cats else "другие списки портов" if listed else "порт по описанию"
