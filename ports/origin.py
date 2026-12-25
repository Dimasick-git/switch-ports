"""Откуда игра родом. PortHub знает это не о каждом порте — тогда судим по словам автора."""
import re

LOOK = 6000                 # столько первых знаков описания читаем
OFTEN = {"PC": 3, "Android": 2}                 # ПК поминают все: на нём собирают и запускают; Android — потому что порт есть и для него
SURE = 1.6                  # во столько раз первый ответ должен быть вернее второго. На 641 порте с известным ответом: верно 526, мимо 29, в остальных молчит
P = [("Xbox 360", r"xbox ?360|x360|xbla|xbox live arcade"), ("Xbox", r"(?:og ?)?xbox(?! ?(?:360|one|series|live|controllers?|buttons?|layout|pads?|glyphs?|ui|style|prompts?|icons?|[abxy]\b))"),
     ("Android", r"android(?! ?(?:tv|auto)\b)"), ("iOS", r"ios|iphone|ipad"), ("GameCube", r"game ?cube|ngc"), ("Wii U", r"wii ?u"), ("Wii", r"wii(?! ?u)"),
     ("Nintendo 64", r"nintendo ?64|n64"), ("Super Nintendo", r"super nintendo|super famicom|snes"), ("NES", r"nes|famicom"), ("Game Boy Advance", r"game ?boy advance|gba"), ("Game Boy Color", r"game ?boy colou?r|gbc"),
     ("Game Boy", r"game ?boy(?! ?(?:advance|colou?r))"), ("Nintendo 3DS", r"3ds"), ("Nintendo DS", r"nintendo ds|nds|dsiware"), ("PlayStation 2", r"playstation ?2|ps2"), ("PlayStation 3", r"playstation ?3|ps3"), ("PlayStation 4", r"playstation ?4|ps4"),
     ("PSP", r"psp|playstation portable"), ("PlayStation Vita", r"(?:ps ?|playstation )vita"), ("PlayStation 1", r"playstation(?: ?(?:1|one))?(?! ?(?:\d|vita|portable))|ps1|psx"),
     ("Dreamcast", r"dreamcast"), ("Sega Saturn", r"saturn"), ("Sega 32X", r"32x"), ("Sega Genesis", r"genesis|mega ?drive"), ("Arcade", r"arcade|model [23]|mame"), ("WEB", r"browser game|flash game|html5"),
     ("PC", r"pc|windows|win32|ms-?dos|dos|steam|gog")]
THING = r"(?:'s)? (?:[\w./-]+ ){0,2}?(?:versions?|releases?|editions?|builds?|cop(?:y|ies)|games?|originals?|dis[ck]s?|isos?|roms?|dumps?|titles?|binar(?:y|ies)|executables?|apks?|cartridges?|ports? of|wrappers?|static recomp\w*|recomp\w*)\b"
SIGN = [("Android", r"\.(?:apk|obb|xapk)\b|\b(?:apk|obb|il2cpp|armeabi(?:-v7a)?|arm64-v8a|so-loader|android32)\b"), ("Xbox 360", r"\.xex\b|\brexglue\b|\bxenon ?recomp\b"), ("Xbox", r"\.xbe\b|\bxbox ?recomp\b"),
        ("Nintendo 64", r"\.[zvn]64\b|\bn64(?: ?recomp|decomp)\b"), ("Super Nintendo", r"\.s[fm]c\b|\bsnes ?recomp\b"), ("Game Boy Advance", r"\.gba\b|\bpret/\b"), ("Nintendo DS", r"\.nds\b"), ("PC", r"\.exe\b|\bsteam\b|\bgog\b")]
RULES = [(name, w, re.compile(rx, re.I)) for name, p in P for w, rx in ((4, r"\((?:the )?(?:original )?(?:%s)\b[^)\n]{0,40}\)" % p), (4, r"\b(?:original|from the|of the|for the) (?:%s)\b%s" % (p, THING)), (3, r"\b(?:%s)\b%s" % (p, THING)), (1, r"\b(?:%s)\b" % p))]
RULES += [(name, 3, re.compile(rx, re.I)) for name, rx in SIGN]
AIMS = re.compile(r"\b(?:runs? on|for|to|supports?|builds? (?:for|on)|platforms?:?|available (?:for|on))\s+(?:(?:the )?(?:windows|linux|macos|mac|android|ios|pc|web|(?:nintendo )?switch|3ds|ps ?vita|vita|wii ?u|ps[345]|steam deck|freebsd|and|or|&)[\s,/]*){2,}|(?:\b(?:windows|linux|macos|mac|android|ios|(?:nintendo )?switch|3ds|ps vita|wii ?u)\b[\s,/&]+(?:and )?){2,}\b(?:windows|linux|macos|mac|android|ios|pc|(?:nintendo )?switch|3ds|ps vita|vita|wii ?u)\b", re.I)


def _text(card):
    return AIMS.sub(" ", re.sub(r"!\[[^\]]*\]\([^)]*\)|\]\([^)]*\)|<[^>]+>|https?://\S+", " ", card["readme"])[:LOOK])


def platform(card):
    """Платформа, чью копию игры берёт порт; пусто — не понять."""
    score = {}
    for text, times in ((AIMS.sub(" ", card["about"]), 3), (_text(card), 1)):
        for name, w, rx in RULES:
            n = min(len(rx.findall(text)), 4)
            if n:
                score[name] = score.get(name, 0) + times * w * n
    share = {name: n / OFTEN.get(name, 1) for name, n in score.items()}
    best, second = (sorted(share, key=share.get, reverse=True) + ["", ""])[:2]
    return best if best and score[best] >= 3 and share[best] >= SURE * share.get(second, 0) else ""
