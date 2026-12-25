"""Оглавление архива zip и чтение одного файла из него — кусками, без скачивания целиком: read(откуда, сколько) -> bytes.

HOME раскладывает архив сама и читает не всякий: без zip64, без шифра, только «без сжатия» и deflate. Такой архив здесь
читается, но помечается: Zip.odd говорит, что именно в нём не так.
"""
import struct
import zlib
from dataclasses import dataclass, field

MAX_DIRECTORY = 64 << 20
END, END64, FIND64, CENTRAL, LOCAL = b"PK\x05\x06", b"PK\x06\x06", b"PK\x06\x07", b"PK\x01\x02", b"PK\x03\x04"


class NotZip(Exception):
    """Это не zip или он обрезан."""


@dataclass
class Entry:
    name: str
    size: int
    packed: int
    method: int
    crc: int
    at: int


@dataclass
class Zip:
    entries: list = field(default_factory=list)     # только файлы, без папок
    odd: str = ""                                   # пусто — HOME такой архив разложит


def read(read_at, size):
    if size < 22:
        raise NotZip("слишком мал")
    tail_n = min(size, 0x10000 + 22 + 20 + 56)
    tail = read_at(size - tail_n, tail_n)
    if len(tail) != tail_n:
        raise NotZip("не прочитан конец")
    # подпись конца может попасться и внутри комментария: верим той записи, чей комментарий кончается ровно с файлом
    at = tail.rfind(END)
    while at >= 0 and (at + 22 > tail_n or at + 22 + struct.unpack_from("<H", tail, at + 20)[0] != tail_n):
        at = tail.rfind(END, 0, at)
    if at < 0:
        raise NotZip("нет конца оглавления")
    count, dir_n, dir_at = struct.unpack_from("<HII", tail, at + 10)
    out = Zip()
    if at >= 20 and tail[at - 20:at - 16] == FIND64:
        out.odd = "zip64"
        where = struct.unpack_from("<Q", tail, at - 12)[0]
        rec = read_at(where, 56)
        if rec[:4] != END64 or len(rec) < 56:
            raise NotZip("негодная запись zip64")
        count, dir_n, dir_at = struct.unpack_from("<QQQ", rec, 32)
    if dir_at + dir_n > size or dir_n > MAX_DIRECTORY:
        raise NotZip("оглавление выходит за конец файла")
    from_tail = dir_at - (size - tail_n)
    d = tail[from_tail:from_tail + dir_n] if from_tail >= 0 else read_at(dir_at, dir_n)
    if len(d) != dir_n:
        raise NotZip("оглавление прочитано не целиком")
    p = 0
    for _ in range(count):
        if d[p:p + 4] != CENTRAL or p + 46 > dir_n:
            raise NotZip("негодное оглавление")
        flags, method = struct.unpack_from("<HH", d, p + 8)
        crc, packed, full, name_n, extra_n, note_n = struct.unpack_from("<IIIHHH", d, p + 16)
        head = struct.unpack_from("<I", d, p + 42)[0]
        raw = d[p + 46:p + 46 + name_n]
        extra = d[p + 46 + name_n:p + 46 + name_n + extra_n]
        p += 46 + name_n + extra_n + note_n
        if p > dir_n:
            raise NotZip("негодное оглавление")
        full, packed, head = _long(extra, full, packed, head)
        name = _name(raw, flags)
        if flags & 1:
            out.odd = out.odd or "encrypted"
        elif method not in (0, 8):
            out.odd = out.odd or "method %d" % method
        if not name.endswith("/"):
            out.entries.append(Entry(name, full, packed, method, crc, head))
    return out


def _name(raw, flags):
    try:                    # бит 11 — UTF-8; многие пишут UTF-8 и без него
        name = raw.decode("utf-8")
    except UnicodeDecodeError:
        name = raw.decode("cp437")
    return name.replace("\\", "/")          # старые программы Windows пишут папки через обратную черту


def _long(extra, *sizes):
    """Размеры больше 4 ГБ лежат в дополнении 1, в том же порядке и только те, что не поместились."""
    sizes = list(sizes)
    p = 0
    while p + 4 <= len(extra):
        kind, n = struct.unpack_from("<HH", extra, p)
        if kind == 1:
            q = p + 4
            for i, v in enumerate(sizes):
                if v == 0xFFFFFFFF and q + 8 <= p + 4 + n:
                    sizes[i] = struct.unpack_from("<Q", extra, q)[0]
                    q += 8
        p += 4 + n
    return sizes


class File:
    """Один файл архива как отдельный: f(откуда, сколько). Сжатый распаковывается подряд; пройденное не хранится, а чтобы
    вернуться назад, начинаем сначала."""

    STEP = 256 << 10

    def __init__(self, read_at, entry):
        self.read, self.e = read_at, entry
        head = read_at(entry.at, 30)
        if head[:4] != LOCAL or len(head) < 30:
            raise NotZip("негодный заголовок файла")
        if entry.method not in (0, 8):
            raise NotZip("незнакомое сжатие")
        name_n, extra_n = struct.unpack_from("<HH", head, 26)
        self.start = entry.at + 30 + name_n + extra_n
        self._again()

    def _again(self):
        self.taken, self.base, self.out, self.z = 0, 0, bytearray(), zlib.decompressobj(-15)

    def __len__(self):
        return self.e.size

    def __call__(self, at, n):
        n = max(0, min(n, self.e.size - at))
        if not self.e.method:
            return self.read(self.start + at, n)
        if at < self.base:
            self._again()
        while self.base + len(self.out) < at + n and self.taken < self.e.packed:
            part = self.read(self.start + self.taken, min(self.STEP, self.e.packed - self.taken))
            if not part:
                break
            self.taken += len(part)
            while part:
                try:                            # не больше четверти мегабайта за раз: «бомбе» память не отдаём
                    self.out += self.z.decompress(part, self.STEP)
                except zlib.error as x:
                    raise NotZip("файл в архиве битый: %s" % x)
                part = self.z.unconsumed_tail
                self._drop(at)
        self._drop(at)
        return bytes(self.out[at - self.base:at - self.base + n])

    def _drop(self, at):
        k = min(at - self.base, len(self.out))
        if k > 0:
            del self.out[:k]
            self.base += k
