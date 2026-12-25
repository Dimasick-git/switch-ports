"""Что лежит внутри выпуска: программы, части системы и файлы чужих игр. Смотрим на имена и размеры — [(путь, размер)].

Файлы, зашитые в саму программу, приходят сюда как «switch/x/x.nro!romfs/data.win»: важны они так же.
"""
import re
from dataclasses import dataclass, field

MB = 1 << 20

# Свободные файлы с теми же именами или рядом с ними: демоверсии, замены с открытой лицензией, части самих портов
FREE = re.compile(r"""(?:^|[/!])(?:
    freedoom[12]?\.wad | freedm\.wad | doom1\.wad | prboom\S*\.wad | gzdoom\.pk3 | chex3?\.wad | hacx\.wad |
    (?:id1|baseq2)/pak0\.pak | soh\.(?:otr|o2r) | 2ship\.(?:otr|o2r) | starship\.o2r | spaghetti\.o2r | f3d\.o2r |
    (?:sprites|hud|menu)\.pck
)$""", re.X)

# Что чем узнаётся. Имена — строчными; размер — от какого считать файлом игры
GAME = [
    ("Unity", r"(?:^|/)(?:globalgamemanagers(?:\.assets)?|data\.unity3d|sharedassets\d+\.assets(?:\.ress)?|resources\.assets|level\d+|global-metadata\.dat)$", 0),
    ("Godot", r"\.pck$", 3 * MB),
    ("GameMaker", r"(?:^|/)(?:data\.win|game\.(?:win|droid|unx|ios))$", 0),
    ("Doom", r"(?:^|/)(?:doom|doom2|doomu|tnt|plutonia|heretic|hexen|hexdd|strife1|strife0|doom64|doom3|doom2f)\.(?:wad|pk4)$", 0),
    ("Quake", r"(?:^|/)(?:(?:id1|hipnotic|rogue|baseq2|xatrix)/pak\d+\.pak|baseq3/pak\d+\.pk3|base/assets\d+\.pk3|(?:base|d3xp)/pak00\d\.pk4)$", 0),
    ("Half-Life", r"(?:^|/)(?:valve|gearbox|bshift|cstrike|dmc|tfc)/(?:halflife\.wad|liblist\.gam|pak\d+\.pak|cstrike\.wad)$", 0),
    ("ROM", r"(?:\.(?:z64|n64|v64|nes|sfc|smc|gba|gbc|gb|nds|3ds|cia|iso|xci|xcz|chd|cso|gcm|wbfs|rvz|gdi|cdi|pbp|cue)|(?:^|/)(?:oot|oot-mq|mm|mk64|sf64)\.(?:otr|o2r))$", 0),
    ("ROM", r"\.(?:nsp|nsz)$", 48 * MB),              # меньше — ярлык самого порта: он ставит его на главный экран
    ("RSDK", r"(?:^|/)data\.rsdk$", 0),
    ("Android", r"\.(?:apk|obb|xapk|apks)$", 0),
    ("Build", r"(?:^|/)(?:duke3d|sw|redneck|rides|nam|ww2gi|napalm|duke)\.(?:grp|rts)$|(?:^|/)(?:blood|sounds)\.rff$|(?:^|/)stuff\.dat$", 0),
    ("GTA", r"(?:^|/)models/gta(?:3|_int)?\.(?:img|dir)$", 0),
    ("Fallout", r"(?:^|/)(?:master|critter)\.dat$", 0),
    ("Diablo", r"(?:^|/)(?:diabdat|hellfire|d2data|spawn)\.mpq$", 0),
    ("Heroes", r"(?:^|/)(?:heroes2|heroes2x)\.agg$|(?:^|/)h3(?:bitmap|sprite)\.lod$", 0),
    ("RenPy", r"\.rpa$", 3 * MB),
    ("RPG Maker", r"\.(?:rgssad|rgss2a|rgss3a)$", 0),
    ("XNA", r"\.xnb$", 0),
    ("Source", r"_dir\.vpk$|(?:^|/)pak01_\d+\.vpk$", 0),
    ("Bethesda", r"\.(?:bsa|esm)$", 0),
    ("Executable", r"\.(?:xex|xbe|rpx)$", 0),         # программа с другой приставки — сама игра или её обновление
    ("Pinball", r"(?:^|/)(?:pinball|cadet)\.dat$", 0),   # 3D Pinball из Windows
    ("Unreal", r"\.(?:upk|xxx|utx|unr|uax)$|(?:^|/)paks/\S+\.pak$", 0),
]
GAME = [(kind, re.compile(rule), least) for kind, rule, least in GAME]
MEDIA = re.compile(r"\.(?:ogg|oga|opus|mp3|wav|flac|m4a|aac|wma|midi?|adx|hca|acb|awb|at3|at9|xma|xwma|xwb|bank|fsb|fev|wem|bnk|b[rcf]stm|msf|vag|spc|vgm|nsf|xm|s3m|"
                   r"mp4|m4v|mkv|webm|ogv|avi|wmv|asf|mjpe?g|mpe?g|m2v|bik|bk2|smk|usm|sfd|pam|pss|thp|roq|cin|vmd|rpl|mov|flv)$")
SHAREWARE = re.compile(r"(?:^|/)spawn\.mpq$")       # пробная Diablo раздаётся свободно
SYSTEM = re.compile(r"^(?:.*/)?(?:atmosphere/|saltysd/|bootloader/|sxos/|reinx/)|(?:^|/)\.overlays/.*\.ovl$|^[^/]*\.ovl$|\.kip1?$")
RUBBISH = re.compile(r"(?:^|/)(?:__macosx/|\._|\.ds_store$|thumbs\.db$)")


@dataclass
class Found:
    kind: str
    example: str
    bytes: int = 0


@dataclass
class Inside:
    programs: list = field(default_factory=list)    # пути .nro
    system: list = field(default_factory=list)      # модули, оверлеи, части Atmosphère
    game: list = field(default_factory=list)        # [Found]: признаки файлов чужой игры
    media: int = 0                                  # байт музыки, голосов и видео
    bytes: int = 0


def look(files):
    out, kinds = Inside(), {}
    for path, size in files:
        path = path.replace("\\", "/")
        low = path.lower()
        if RUBBISH.search(low):
            continue
        out.bytes += size
        out.media += size * bool(MEDIA.search(low))
        if low.endswith(".nro"):
            out.programs.append(path)
        if SYSTEM.search(low):
            out.system.append(path)
        name = low.replace("!romfs/", "/")
        if FREE.search(name) or SHAREWARE.search(name):
            continue
        for kind, rule, least in GAME:
            if size >= least and rule.search(name):
                if kind == "ROM" and low.startswith("atmosphere/"):
                    continue                        # exefs.nsp модуля — не игра
                f = kinds.setdefault(kind, Found(kind, path))
                f.bytes += size
                break
    out.game = list(kinds.values())
    return out
