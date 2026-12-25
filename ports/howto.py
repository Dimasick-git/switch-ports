"""Что автор порта пишет об установке: нужны ли файлы своей копии игры, в какую папку их класть и его слова об этом — простым текстом для экрана консоли."""
import functools
import html
import re

from ports import pick

MOST = 1500                 # длиннее на экране не читают

ABOUT = re.compile(r"\binstall|\bset ?up\b|how to (?:play|use|run|get)|getting started|quick ?start|what you need|you(?:'ll| will)? need|requirement|(?:game|required) (?:files|data|assets|rom)|\bplaying (?:it|on)\b|\busage\b"
                   r"|установ|instal|como (?:jogar|usar)|cómo (?:jugar|usar)|安装|安裝|インストール|導入", re.I)
OTHER = re.compile(r"build|compil|develop|from source|windows|linux|mac ?os|steam ?deck|\bpc\b|uninstall|troubleshoot|\bfaq\b|\bai\b|сборк|собрать|编译|編譯|ビルド", re.I)
OWN = re.compile(r"(?:(?<!['’]s )|(?<=player['’]s )|(?<=user['’]s )|(?<=owner['’]s ))\bown(?:ed)? (?:[\w-]+ ){0,4}?(?:cop(?:y|ies)|rom|dump|dis[ck]|game|files|apk|iso|assets|data)\b|\blegal(?:ly)?\b(?! moves?\b)|legitimate|\bBYO\b|bring your own"
                 r"|\bno (?:[\w-]+ ){0,3}?(?:game|commercial|copyrighted|proprietary) (?:data|assets|files|roms?|content|code)\b(?! (?:is |are )?(?:required|needed|necessary))|no (?:data|assets|files|roms?) (?:is|are|included|provided|embedded)\b(?! (?:required|needed|necessary))|(?:does not|doesn't|do not) (?:include|contain|ship|distribute|come with)|(?:not|isn't|aren't) (?:included|provided|distributed)"
                 r"|you (?:must|need to|have to|should) (?:provide|supply|own|dump|extract)|\.(?:apk|obb|xapk|iso|xex|xbe|rpx)\b|original (?:disc|cartridge)|\b(?:from|need|own|requires?|loads?|copy) (?:the |your |an? )?original game\b|(?:need|require)s? (?:\w+ ){0,3}?(?:files|data|assets) (?:from|of)|(?:need|require)s? (?:to have )?(?:\w+ ){0,4}?version of the game|your (?:\w+ ){0,2}?rom\b|(?:plus|copy|put|place|add) (?:in )?(?:the|your) (?:\w+ )?game (?:data|files|assets|folder)"
                 r"|сво(?:я|ей|ю|их|ими|его) (?:\w+ ){0,2}?(?:копи|файл|игр|диск|образ)|файлы (?:игры|оригинал)|copia legal|(?:tu|su|sua) (?:propia |própria )?(?:copia|cópia)|自己的|自备|自備|正版"
                 # названы сами файлы: pak0.pak, DOOM.WAD
                 r"|\b(?:copy|put|place|add|move|drop) (?:[\w'’,`/.-]+ ){0,4}?`?[\w*.-]+\.(?:pak|pk[34]|i?wad|grp|mpq|bsa|esm|vpk|hog|rsdk)\b"
                 r"|\b(?:copy|put|place|add|move|drop) (?:your |the |any )?(?:[\w.-]+ ){0,4}?(?:i?wads?|roms?|data ?files)\b(?! (?:folder|director))|\b(?:source|provide|supply|obtain) (?:it |them |these )?yourself\b|\b(?:provide|supply|acquire|obtain) your (?:own )?(?:cop(?:y|ies)\b|[\w-]+\.\w{2,4}\b)"
                 r"|with (?:a|the) purchase of the game|from (?:your|a working) (?:[\w:'*-]+ ){1,8}?install(?:ation)?\b|without (?:the )?(?:assets|data|files) from the (?:official|original)|\b(?:need|get|extract|obtain) (?:the )?original (?:\S+ ){0,3}?(?:\(?x?\)?apk|assets|files|data|iso)\b|\bobtain (?:the )?game (?:data|files|assets)\b"
                 r"|\b(?:no|holds no) roms?\b[^.\n]{0,80}\b(?:included|committed|distributed|provided|bundled|data)\b"
                 # «файлов игры здесь нет» на других языках: одних слов «файлы игры» мало, их пишут и про свои
                 r"|(?:arquivos|dados|assets) (?:originais|d[oe]s? jogos?)\b[^.\n]{0,40}\b(?:n[aã]o|seus?|sua|legal|original)\b|(?:archivos|ficheros|datos|assets) (?:originales|del? (?:los )?(?:juegos?|original))\b[^.\n]{0,40}\b(?:no|tus?|legal|original)\b|\bn[aã]o? (?:incluye|inclui|cont[ié][eé]?ne?m?) (?:[\w]+ ){0,3}?(?:arquivos|archivos|datos|dados|assets|roms?)\b"
                 r"|\bdump (?:\w+ ){0,2}?d[eo] (?:tu|su|seu)\b|c[oó]pia original|propres? (?:fichiers|copie|dump|rom)|fichiers du jeu[^.\n]{0,40}\b(?:pas|votre|vos)\b|spieldateien[^.\n]{0,40}\b(?:nicht|eigenen?)\b|eigene (?:kopie|spieldateien)|file di gioco[^.\n]{0,40}\bnon\b|file (?:game|permainan)[^.\n]{0,20}\btidak\b"
                 r"|不(?:包含|含|提供|附带)[^。\n]{0,12}游戏(?:数据|文件|本体|资源)|游戏(?:数据|文件|本体|资源)[^。\n]{0,4}(?:复制到|放入|放到|拷贝到)|ゲーム(?:データ|ファイル)[^。\n]{0,10}含まれてい(?:ない|ません)", re.I)
MUST = re.compile(r"\b(?:roms?|i?wads?|data ?files?|game (?:files|data|assets)|original (?:game|data|assets|files))\b[^.\n]{0,70}?\b(?:is|are) (?:still |also )?(?:required|needed)\b", re.I)
HIDDEN = re.compile("[\uFEFF\u200B-\u200F\u2060-\u2064\u00AD]")          # невидимые знаки: из-за них и заголовок не заголовок
PICTURES = re.compile("[\uFEFF\u200B-\u200F\u2060-\u2064\u00AD\U0001F000-\U0001FAFF\u2300-\u23FF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3\uE000-\uF8FF]+|https://github\\.com/user-attachments/\\S+")          # и ссылка на снимок, приложенный к странице
DATA = re.compile(r"(?:^|/)(?:saves?|data|logs?|assets|romfs|mods?|roms?|game\w*|files|config|cache|textures?|shaders?|music|bgm|dlc|content|resources?|patch|replays)/", re.I)      # папки с файлами, а не сам порт
HEAD = re.compile(r"^ {0,3}(#{1,6})\s*(.+?)\s*#*\s*$|^\s*<h([1-6])[^>]*>(.*?)</h\3>\s*$", re.I)
MARKS = re.compile(r"[`!\[<*_~\\&]")
SHARE = re.compile(r"\b(?:archive\.org|internet archive|rutracker|torrents?|magnet:|mega(?:\.co)?\.nz|mediafire|1fichier|gofile|pixeldrain|drive\.google|dropbox\.com|yadi\.sk|disk\.yandex|romsfun|romspure|vimm|cdromance|coolrom|emuparadise|nsw2u|apk(?:pure|mirror|combo|mody|done)|reddit\.com/r/\w+/(?:comments|s))(?!\w)|рутрекер|торрент", re.I)
LINK = re.compile(r"(?:https?|ftp)://[^\s)>\]\"'»]+", re.I)
PACKED = re.compile(r"\.(?:zip|7z|rar|iso|chd|cso|rvz|x?apks?|obb|[nzv]64|nds|3ds|cia|gb[ac]?|nes|sfc|smc|bin|pak|wad|exe|msi|tar|t?gz|xz|zst)(?:[?#].*)?$", re.I)
RELEASE = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/(?:releases/download|archive)/", re.I)
IDLE = re.compile(r"\baffiliat|\btrademarks?\b|\bendorsed (?:by|or)\b|\blicen[cs]ed under\b|\brights (?:reserved|belong)\b|\bcopyright of\b", re.I)          # чьи права — игроку на экране незачем
PAGE = re.compile(r"https?://([\w-]+)(\.github\.io)(/[^\s)>\]\"'»*`]*)?", re.I)
MAKER = re.compile(r"\binstall(?:er|ation)?\b|\b(?:web)?(?:installer|builder)\b|\bgenerator\b", re.I)              # страница, что собирает файлы для карты из своей копии игры
GUIDE = re.compile(r"\b(?:guide|manual|docs|documentation|play)\b|\.html?$", re.I)
NOTE = re.compile(r"^ {0,3}\[[^\]]+\]:\s")             # «[ci]: https://…» и «[comment]: <> (…)» на странице не видны
ITEM = re.compile(r"^(\s*)(?:[-*+]|(\d+[.)]))\s+(.*)$")


def asks(text, mine=()):
    """Просит ли автор файлы своей копии игры — или говорит, что в выпуске их нет. mine — с какими расширениями он сам выкладывает файлы: «game-1.0.apk» тогда его собственный."""
    if any(m[0].lower() not in mine for m in OWN.finditer(text)):
        return True
    return any(not re.search(r"\b(?:no|not|without|never)\b", text[text.rfind(". ", 0, m.start()) + 1:m.end()], re.I) for m in MUST.finditer(text))


def told(card, notes=""):
    """Всё то же, что read, но если в описании о своих файлах ни слова — спрашиваем слова о выпуске и строку под названием репозитория."""
    mine = frozenset("." + f["name"].lower().rsplit(".", 1)[-1] for r in card.get("releases", []) for f in r["files"])
    got, said = read(card.get("readme") or "", mine), read(notes, mine)
    if got["own"] or not said["own"]:
        out = dict(got, own=got["own"] or asks(card["about"], mine))
    else:
        out = dict(said, **{k: got[k] for k in ("folder", "sure") if got["folder"]})
    if not out["folder"]:
        out.update(folder=said["folder"], sure=said["sure"])
    page = maker(card) if out["own"] else ""
    if page and page.lower() not in out["text"].lower():
        say = "Откройте на компьютере %s: эта страница автора делает файлы для карты." if re.search("[а-яё]{3}", out["text"], re.I) else "On a computer open %s: this page of the author makes the files for the card."
        out["text"] = _cut(say % page + "\n\n" + out["text"])
    return out


def maker(card):
    """Страница этого же автора, которая из своей копии игры делает файлы для карты: «имя.github.io/порт-installer» или пусто."""
    text, owner = card.get("readme") or "", card.get("repo", "").split("/")[0].lower()
    for m in PAGE.finditer(text):
        address = _address(m)
        before, after = text[max(0, m.start() - 60):m.start()], text[m.end():m.end() + 80]
        link = re.search(r"\[((?:!\[[^\]]*\]\([^)]*\)|[^\[\]])*)\]\(\s*<?$", text[max(0, m.start() - 300):m.start()])
        words = link[1] if link else re.split(r"</a>", after, flags=re.I)[0] if re.search(r"href=[\"']?$", before, re.I) else before.split("\n")[-1]
        if m[1].lower() == owner and (MAKER.search(words) or "install" in address.lower()) and not GUIDE.search(words) and not GUIDE.search(address):
            return address
    return ""


@functools.lru_cache(maxsize=None)          # об одном описании спрашивают по нескольку раз, а разбор долгий
def read(text, mine=frozenset()):
    """{own: нужны ли свои файлы игры, folder: «switch/папка/» или пусто, sure: в этой папке автор показал саму программу, text: слова автора}"""
    parts = _sections(text)
    body = "\n\n".join(_plain(p) for p in _chosen(parts))
    everything = [b for i, (title, _, lines) in enumerate(parts) if i < 2 or not OTHER.search(title) for b in _plain(lines).split("\n") if b.strip()]       # первый заголовок — название всей страницы
    own = [b for b in everything if asks(b, mine)]
    if not body:
        body = "\n".join(dict.fromkeys([b for b in everything if asks(b, mine) or re.search(r"/switch/[\w.+-]+/", b)][:6]))
    elif own and not asks(body, mine):
        body = own[0] + "\n\n" + body
    folder, sure = _folder(body)
    if not folder:
        folder, sure = _folder("\n".join(everything))
    return {"own": bool(own), "folder": folder, "sure": sure, "text": _cut(_without(clean(_ours(body)), lambda s: IDLE.search(s) and not asks(s)))}


def _ours(text):
    """Без слов о Switch 2: HOME живёт на первой. Строка, что с них начинается, уходит целиком, а «Switch 1 или Switch 2» остаётся."""
    def other(s):
        return (pick.SWITCH2.search(s.lower()) or "kaihen" in s.lower()) and not re.search(r"(?:switch|nx|ns)[ _-]?1\b", s, re.I)
    out = []
    for line in text.split("\n"):
        parts = re.split(r"(?<=[^\d\s][.!?])\s+(?=\S)", line)
        kept = [p for p in parts if not other(p)]
        if len(kept) == len(parts):
            out.append(line)
        elif kept and kept[0] is parts[0]:
            out.append(" ".join(kept))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))


def clean(text):
    """Те же слова, но без дорог к файлам самой игры: предложение, где названа раздача или стоит ссылка прямо на архив, выбрасываем целиком. Страницы автора и магазинов остаются."""
    return _without(text, lambda s: SHARE.search(s) or any(PACKED.search(u.rstrip(".,;:")) and not RELEASE.match(u) for u in LINK.findall(s)))


def _without(text, bad):
    """Текст без предложений, о которых bad говорит «да»; строка, от которой ничего не осталось, уходит вместе с ними."""
    out = []
    for line in text.split("\n"):
        parts = re.split(r"(?<=[^\d\s][.!?])\s+(?=\S)", line)
        kept = [p for p in parts if not bad(p)]
        if len(kept) == len(parts):
            out.append(line)
        elif kept:
            out.append(" ".join(kept))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip("\n")


def lead(text, most=400):
    """Первые слова описания: обычно автор сразу говорит, что это."""
    return " ".join(" ".join([title, _plain(lines)]) for title, _, lines in _sections(text[:6000])[:2]).strip()[:most]


def about(text, most=200):
    """Чем автор представляет порт: первый настоящий абзац до разделов, целыми предложениями."""
    for title, deep, lines in _sections(text[:6000])[:2]:
        for line in _plain(lines).split("\n") if deep < 2 else []:
            line = line.lstrip("• ")
            if len(re.findall(r"[^\W\d_]{2,}", line)) > 4:
                return line if len(line) <= most else line[:line.rfind(". ", 0, most) + 1] or line[:line.rfind(" ", 0, most - 1)] + "…"
    return ""


def _sections(text):
    """[(заголовок, глубина, строки)] — от заголовка до заголовка."""
    out, code = [("", 0, [])], False
    text = re.sub(r"(?m)^(?=.*\w)(?![ \t]*(?:[-*+>|]|\d+\.) )(\S.{0,80})\n(=|-)\2{2,}[ \t]*$", lambda m: ("# " if m[2] == "=" else "## ") + m[1], HIDDEN.sub("", text).replace("\r", ""))
    for line in re.sub(r"<!--.*?-->", "", text, flags=re.S).split("\n"):
        if re.match(r"\s*(?:```|~~~)", line):
            code = not code
        m = None if code else HEAD.match(line)
        if m:
            out.append((_inline(m[2] or m[4] or ""), len(m[1] or "") or int(m[3]), []))
        else:
            out[-1][2].append(line)
    return out


def _chosen(parts):
    """Разделы об установке вместе с их подразделами, кроме сборки и чужих систем."""
    inside = skip = 0
    for i, (title, deep, lines) in enumerate(parts):
        if skip and deep > skip:
            continue
        skip = 0
        if inside and deep <= inside:
            inside = 0
        if i > 1 and OTHER.search(title) and not re.search(r"switch", title, re.I):
            skip = deep
        elif inside:
            yield [title] + lines if title else lines
        elif deep and ABOUT.search(title):
            inside = deep
            yield lines


def _inline(s):
    if not MARKS.search(s):
        return re.sub(r"[ \t]+", " ", PICTURES.sub("", s)).strip()
    code = []
    s = re.sub(r"`+([^`]+)`+", lambda m: code.append(m[1]) or "\0%d\0" % (len(code) - 1), s)       # имена файлов не трогаем
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>", "", s)
    s = re.sub(r"\[([^\]]*)\]\(([^)]*)\)|\[([^\]]+)\]\[[^\]]*\]", lambda m: _named(m[1], m[2]) if m[1] else m[3] or "", s)
    s = re.sub(r"<(https?://[^>]+)>", r"\1", s)
    s = re.sub(r"<a\s[^>]*?href=[\"']?([^\"'\s>]+)[^>]*>(.*?)</a>", lambda m: _named(m[2], m[1]), s, flags=re.I)
    s = re.sub(r"</?[a-z][^>]*>", "", s, flags=re.I)
    s = re.sub(r"\*\*|__(?=\S)|(?<=\S)__|~~", "", s)
    s = re.sub(r"(?<![\w*])\*(\S[^*]*)\*(?![\w*])|(?<!\w)_(\S[^_]*)_(?!\w)", lambda m: m[1] or m[2], s)
    s = re.sub(r"\0(\d+)\0", lambda m: code[int(m[1])], html.unescape(re.sub(r"\\([\\`*_{}\[\]()#+.!|>-])", r"\1", s)))
    return re.sub(r"[ \t]+", " ", PICTURES.sub("", s)).strip()


def _address(m):
    return (m[1] + m[2]).lower() + (m[3] or "").rstrip(".,;:/_")


def _named(words, link):
    """Слова ссылки; у страницы-установщика — и её адрес: на экране консоли ссылку не нажать, а открыть её надо на компьютере."""
    page = PAGE.match(link.strip(" <"))
    if not page or not MAKER.search(words) or "github.io" in words.lower():
        return words
    marks = re.search(r"(?:</?\w[^>]*>|[*_\s])*$", words)[0]
    return "%s (%s)%s" % (words[:len(words) - len(marks)], _address(page), marks)


def _plain(lines):
    """Разметка -> простой текст: абзацы одной строкой, списки точками, примеры папок — как есть."""
    out, code, glue = [], False, False
    for line in lines:
        if re.match(r"\s*(?:>\s*)*(?:```|~~~)", line):
            code, glue = not code, False
            continue
        if code:
            out.append(PICTURES.sub("", re.sub(r"^(?:\s*>)+ ?", "", line)).rstrip())
            continue
        line = re.sub(r"^(?:\s*>)+ ?", "", line)
        if NOTE.match(line) or re.match(r"\s*\[![A-Z]+\]\s*$|\s*(?:[-*_]\s*){3,}$|\s*\|?[\s:|-]+\|[\s:|-]*$", line):
            glue = False
            continue
        for k, piece in enumerate(re.split(r"<br\s*/?>", line, flags=re.I)):
            m = ITEM.match(piece)
            head = HEAD.match(piece)
            table = re.match(r"\s*\|(.+)\|\s*$", piece)
            if m and not k:
                out.append("  " * min(len(m[1].expandtabs(4)) // 2, 3) + (m[2] + " " if m[2] else "• ") + _inline(re.sub(r"^\[[ xX]\]\s*", "", m[3])))
                glue = True
            elif head:
                out.append(_inline(head[2] or head[4] or ""))
                glue = False
            elif table:
                out.append(" — ".join(filter(None, map(_inline, table[1].split("|")))))
                glue = False
            else:
                s = _inline(piece)
                if not s:
                    if not piece.strip() and not k:
                        out.append("")
                    glue = False
                elif glue and not k:
                    out[-1] += " " + s
                else:
                    out.append(s)
                    glue = True
        if re.search(r"<br\s*/?>\s*$|  $|\\$", line):
            glue = False
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip("\n")


def _folder(text):
    """Папка порта на карте и видно ли, что программа лежит в ней. Важнее всего путь до самого файла .nro, потом папка, рядом с которой он назван, потом первая внутри /switch/."""
    word, spots = r"[\w.+'&!-]+", []
    name = r"%s(?: (?:[A-Z0-9]%s?|of|the|and|de|la))*" % (word, word[:-1] + "*")
    for m in re.finditer(r"(?:^|[\s:(\"'«])/?switch/(%s)/|(?<![\w-])sd(?:mc)?:/switch/(?!%s/)(%s)(?=[\s)\"'»,;:]|$)" % (name, name, word), text, re.M):
        own, rest = m[1] or m[2].rstrip("."), text[m.end():] if m[1] else ""
        if m[2] and re.search(r"\.\w{1,5}$", own) or pick.SWITCH2.search(own.lower()) or re.search(r"\.nro$|^(?:cmake|src|source|include|build|docs|tools|scripts|patches|your[_-].*|\.*)$", own, re.I) or re.match(r"[\w./-]*\.(?:sh|ps1|py|bat|cmd|c|cc|cpp|h|hpp|cmake|mk|md|patch|diff)\b", rest):
            continue                                    # «platform/switch/cmake/» — это исходники, а не карта
        if rest.lower().startswith(own.lower() + "/"):
            continue                                    # «не должно получиться switch/x/x/»
        deep = re.match(r"((?:[\w.+-]+/)*)[\w.+-]+(?: [\w.+-]+)*\.nro\b", rest)
        if deep:
            return "switch/%s/%s" % (own, deep[1]), True
        spots.append(("switch/%s/" % own, re.match(r"(?:[\w.+-]+/)*", rest)[0], m))
    near = [(folder, deep) for folder, deep, m in spots if _program_near(text, m)]
    if not near:
        return spots[0][0] if spots else "", False
    folder, deep = near[0]
    return folder + ("" if DATA.search(deep) else deep), all(f == folder for f, _ in near)          # названы две — пусть решит сама программа


def _program_near(text, m):
    """Программа названа в той же строке или среди четырёх под ней: так рисуют папку с файлами."""
    near = text[text.rfind("\n", 0, m.end() - 1) + 1:].split("\n")[:5]
    under = "\n".join(near[1:]).split("switch/")[0]                              # дальше речь уже о другой папке
    return bool(re.search(r"\bnro\b", near[0], re.I) or re.search(r"^[\s│├└─|`+*•-]*[\w.+-]+\.nro\b", under, re.M))


def _cut(text):
    text = text.strip()
    if len(text) <= MOST:
        return text
    text = text[:text.rfind("\n", 0, MOST - 1) if "\n" in text[MOST // 2:MOST - 1] else MOST - 1].rstrip()
    while text.endswith(":") and "\n" in text:                                  # заголовок, а под ним уже ничего
        text = text[:text.rfind("\n")].rstrip()
    return text + "…"
