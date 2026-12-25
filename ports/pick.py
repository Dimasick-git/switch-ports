"""Какой выпуск и какой его файл — для Switch. Здесь судим только по именам: что внутри, проверит inspect."""
import re

# чужие платформы — целыми словами имени: «win» — да, «winter» — нет
OTHER = set("""
win win32 win64 windows msvc mingw exe linux linux32 linux64 ubuntu debian fedora arch appimage flatpak deb rpm mac macos osx darwin macosx dmg
android apk ios ipa iphone web html html5 wasm emscripten browser vita vpk psvita psv psp ps1 ps2 ps3 ps4 ps5 psx playstation 3ds 3dsx cia nds dsi ds
wii wiiu gc ngc gamecube dreamcast xbox xb1 xbsx uwp amiga m68k miyoo retrofw rg350 rg351 gcw0 opendingux funkey opk rpi raspbian raspberry portmaster
trimui anbernic nspire playdate haiku freebsd openbsd os2 dos steamdeck saturn genesis n64 x86 x64 amd64 i386 i686
""".split())
JUNK = set("src source sources sourcecode symbols symbol elf nso map pdb sdk devkit headers docs doc documentation manual patch patches diff tools tool romfs shaders".split())
# рядом с настоящим файлом это побочный: проба, набор для компьютера, языковой пакет, правка
LATER = set("""debug dbg dev test profile sanitizer nightly diagnostic diagnostics check emu emulator unlocked demo prepare prep builder kit installer setup extractor patcher forwarder forwarders mod mods
language languages lang translation translations screenshot screenshots
chinese japanese korean russian ukrainian polish german french italian spanish portuguese turkish vietnamese thai arabic czech hungarian""".split())
COMPUTER = set("win win32 win64 windows linux linux32 linux64 ubuntu mac macos osx darwin x86 x64 amd64 i386 i686 pc steam".split())
SAME = set("switch nx nsw nro libnx homebrew release full final sd sdcard".split())       # такая прибавка к имени ничего не меняет
SWITCH2 = re.compile(r"switch[ ._-]?2(?!\d)|(?<![a-z])(?:n[sx]|sw)2(?![a-z0-9])|(?<![a-z])ounce(?![a-z])")
OURS = re.compile(r"switch|(?<![a-z])nsw(?![a-z])|(?<![a-z])(?:nx|nro)(?![a-z])|nx(?=[._ -]|$)|libnx|horizon")
SIDE = re.compile(r"\.(?:sha\d*|sha256sums?|sha512sums?|md5|sig|asc|minisig|txt|json|xml|zsync|torrent|blockmap)$")
CLOSED = re.compile(r"\.(?:7z|rar|tar|tgz|tbz2|txz|zst|(?:tar\.)?(?:gz|xz|bz2|zst|lz4))$")


def _words(name):
    return set(re.findall(r"[a-z0-9]+", name.lower()))


def foreign(name):
    """Собрано не для Switch: названа другая платформа, а Switch — нет."""
    low, words = name.lower(), _words(name)
    if SWITCH2.search(low):
        return True
    if re.search(r"\.nro(?:\.zip)?$", low):
        return False
    return bool(words & JUNK or words & OTHER and not re.search(r"switch|(?<![a-z])nsw(?![a-z])", low))


def side(name):
    """Побочный ли это файл: слова и в слитных именах, «GettingUpTest»."""
    words = _words(re.sub(r"(?<=[a-z0-9])(?=[A-Z][a-z])", " ", name))
    return bool(words & LATER or words & COMPUTER and not name.lower().endswith(".nro"))


def variant(name, names):
    """К имени другого файла того же вида что-то прибавлено: «Game-OldMenus.nro» при «Game.nro». Номер и слово о Switch не в счёт."""
    stem, kind = name.lower().rsplit(".", 1)
    for other in names:
        base, k = other.lower().rsplit(".", 1)
        more = stem[len(base):] if k == kind and stem.startswith(base) else ""
        if re.match(r"[^a-z0-9]", more) and any(w not in SAME and not re.fullmatch(r"(?:v|r|rc|b|beta|alpha|build)?\d+[a-z]?", w) for w in _words(more)):
            return True
    return False


def switch_files(names):
    """.nro и .zip, от самого подходящего к наименее."""
    out = []
    for i, name in enumerate(names):
        low = name.lower()
        if SIDE.search(low) or not low.endswith((".nro", ".zip")) or foreign(name):
            continue
        rank = 0 if low.endswith(".nro") or OURS.search(low) else 1
        out.append((rank + (2 if side(name) else 0), i, name))
    return [name for _, _, name in sorted(out)]


def named(names):
    """Говорит ли хоть один файл сам, что он для Switch."""
    return any(n.lower().endswith(".nro") or OURS.search(n.lower()) for n in switch_files(names))


def closed_files(names):
    """Архивы, которые HOME открыть не умеет, а внутри может быть порт."""
    return [n for n in names if CLOSED.search(n.lower()) and not foreign(n)]


def packages(names):
    """Пакеты системы: NSP и сжатый NSZ."""
    return [n for n in names if n.lower().endswith((".nsp", ".nsz")) and not foreign(n)]


def releases(all, pre=False):
    """Опубликованные, от новых к старым. Пробная версия уступает настоящей, если та не отстала от неё больше чем на полтора года."""
    live = sorted((r for r in all if not r["draft"] and r.get("date")), key=lambda r: r["date"], reverse=True)
    real = [r for r in live if not r["pre"]]
    if pre or not real or not live[0]["pre"] or _months(live[0]["date"]) - _months(real[0]["date"]) > 18:
        return live
    return real + [r for r in live if r["pre"]]


def _months(date):
    return int(date[:4]) * 12 + int(date[5:7])


def version(tag, inside, date):
    """Номер версии: из метки выпуска, а если в ней слова — из самой программы, а если и там нет — дата выпуска."""
    tag = tag.replace("_", "-")
    m = re.search(r"(?<!\d)(\d+(?:\.\d+)*)((?:pre|[a-z](?![a-z])\d*)?(?:-(?:r|nx|rc|beta|alpha|b|p|pre)?\.?\d+)*)", tag, re.I)
    if m:
        return m.group(1) + m.group(2)
    inside = re.sub(r"^v(?=\d)", "", inside.strip(), flags=re.I)
    if re.match(r"\d", inside):
        return inside
    y, mth, d = date[:10].split("-")
    return "%d.%d.%d" % (int(y), int(mth), int(d))
