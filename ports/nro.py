"""Программа Switch — файл .nro: название, автор, версия, значок и список файлов, зашитых внутрь (romfs).

Файл читается кусками: read(откуда, сколько) -> bytes. Скачивать его целиком не нужно.
"""
import re
import struct
from dataclasses import dataclass, field

AHEAD = 64 << 10            # читаем с запасом: значок и NACP обычно лежат сразу за заголовком
MAX_ICON = 4 << 20
MAX_TABLE = 16 << 20        # таблицы romfs: столько не бывает и у десятков тысяч файлов

FOLDER = re.compile(rb"(?:(?<=\0)|(?<=sdmc:))/?switch/([\w.+'&!-]+(?: [\w.+'&!-]+)*)([/\0])", re.I)       # с начала строки или после «sdmc:»
LONGEST = 200               # путь длиннее на карте не встретится


class NotNro(Exception):
    """Это не программа Switch или она обрезана."""


@dataclass
class Nro:
    name: str = ""
    author: str = ""
    version: str = ""
    icon: bytes = b""
    second: bool = False                            # собрано только для Switch 2
    plugin: bool = False                            # плагин к чужой игре: расширение то же, а запустить его нельзя
    files: list = field(default_factory=list)       # [(«папка/файл», размер)]


class _Window:
    """Куски файла с запасом вперёд; выход за край — битый файл."""

    def __init__(self, read, size):
        self.read, self.size = read, size
        self.at, self.data = 0, b""

    def get(self, at, n, ahead=AHEAD):
        if at < 0 or n < 0 or at + n > self.size:
            raise NotNro("обрывается раньше, чем обещает заголовок")
        if not (self.at <= at and at + n <= self.at + len(self.data)):
            want = min(max(n, ahead), self.size - at)
            self.at, self.data = at, self.read(at, want)
            if len(self.data) < n:
                raise NotNro("прочитан не весь кусок")
        return self.data[at - self.at:at - self.at + n]


def read(read_at, size):
    w = _Window(read_at, size)
    head = w.get(0, 0x20, 0)
    if head[0x10:0x14] != b"NRO0":
        raise NotNro("нет сигнатуры NRO0")
    code = struct.unpack_from("<I", head, 0x18)[0]
    if code < 0x80 or code > size:
        raise NotNro("размер кода больше файла")
    mod = struct.unpack_from("<I", head, 4)[0]
    marks = _marks(w, mod, size)
    out = Nro(second=marks.get(b"OUN0") == 2)
    if 0 < size - code < 0x38:
        raise NotNro("обрывается на заголовке ASET")
    magic, _, *part = struct.unpack("<4sI6Q", w.get(code, 0x38)) if size > code else (b"", 0)
    if magic != b"ASET":
        out.plugin = bool(mod) and not marks            # у самых старых программ нет и MOD0
        return out
    icon_at, icon_n, nacp_at, nacp_n, fs_at, fs_n = part
    for at, n in ((icon_at, icon_n), (nacp_at, nacp_n), (fs_at, fs_n)):
        if n and code + at + n > size:
            raise NotNro("раздел ASET выходит за конец файла")
    if 0 < icon_n <= MAX_ICON:
        out.icon = w.get(code + icon_at, icon_n)
    if nacp_n >= 0x3070:
        out.name, out.author, out.version = _nacp(w.get(code + nacp_at, 0x3070))
    if fs_n >= 0x50:
        out.files = _romfs(w, code + fs_at, fs_n)
    return out


def folders(read_at, size, piece=1 << 20):
    """{папка внутри /switch/: сколько раз её называет сама программа}. Там она и ищет свои файлы. Читаем одни константы: строки лежат в них."""
    head = read_at(0, 0x30)
    if head[0x10:0x14] != b"NRO0" or len(head) < 0x30:
        raise NotNro("нет сигнатуры NRO0")
    at, left = struct.unpack_from("<II", head, 0x28)
    if at + left > size:
        raise NotNro("константы выходят за конец файла")
    out, old = {}, b"\0"
    while left:
        part = read_at(at, min(piece, left))
        if not part:
            raise NotNro("прочитан не весь кусок")
        b = old + part
        for m in FOLDER.finditer(b):
            if m.end() > len(old) and (m[2] == b"/" or not re.search(rb"\.\w{1,5}$", m[1])):        # что кончилось раньше, уже посчитано
                name = m[1].decode()
                out[name] = out.get(name, 0) + 1
        at, left, old = at + len(part), left - len(part), b[-LONGEST:]
    return out


def _marks(w, at, size):
    """{запись: число} — что libnx пишет сразу за MOD0, по 12 байт: LNY? — о себе, OUN0 — для какой консоли собрано."""
    out = {}
    if not at or at + 0x1C > size:
        return out
    b = w.get(at, min(0x1C + 8 * 12, size - at), 0)
    for i in range(0x1C, len(b) - 11, 12) if b[:4] == b"MOD0" else ():
        if b[i:i + 3] != b"LNY" and b[i:i + 4] != b"OUN0":
            break
        out[b[i:i + 4]] = struct.unpack_from("<I", b, i + 4)[0]
    return out


def _text(raw):
    return raw.split(b"\0", 1)[0].decode("utf-8", "replace").strip()


def _nacp(b):
    names = [(_text(b[i:i + 0x200]), _text(b[i + 0x200:i + 0x300])) for i in range(0, 16 * 0x300, 0x300)]
    name, author = next((x for x in names if x[0]), ("", ""))       # 0 — американский английский, 1 — британский
    return name, author, _text(b[0x3060:0x3070])


def _romfs(w, base, size):
    h = struct.unpack("<10Q", w.get(base, 0x50))
    dir_at, dir_n, file_at, file_n = h[3], h[4], h[7], h[8]
    if h[0] != 0x50 or dir_at + dir_n > size or file_at + file_n > size or max(dir_n, file_n) > MAX_TABLE:
        raise NotNro("негодный заголовок romfs")
    dirs, files = w.get(base + dir_at, dir_n), w.get(base + file_at, file_n)
    known = {}

    def folder(at, deep=0):
        if at in known:
            return known[at]
        if at + 24 > len(dirs) or deep > 64:
            raise NotNro("негодная папка в romfs")
        parent, n = struct.unpack_from("<I", dirs, at)[0], struct.unpack_from("<I", dirs, at + 20)[0]
        name = dirs[at + 24:at + 24 + n].decode("utf-8", "replace")
        known[at] = "" if at == 0 else folder(parent, deep + 1) + name + "/"
        return known[at]

    out, at = [], 0
    while at + 32 <= len(files):
        parent, _, _, body, _, n = struct.unpack_from("<IIQQII", files, at)
        if at + 32 + n > len(files):
            raise NotNro("негодный файл в romfs")
        out.append((folder(parent) + files[at + 32:at + 32 + n].decode("utf-8", "replace"), body))
        at += 32 + (n + 3 & ~3)
    return out
