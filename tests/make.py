"""Пробные файлы для проверок: программа .nro со всем содержимым и чтение кусками, как из сети."""
import struct


def nacp(names, version):
    """names — {номер языка: (название, автор)}; номера — как в NACP: 0 американский английский … 11 русский."""
    b = bytearray(0x4000)
    for lang, (name, author) in names.items():
        at = lang * 0x300
        n, a = name.encode(), author.encode()
        b[at:at + len(n)] = n
        b[at + 0x200:at + 0x200 + len(a)] = a
    v = version.encode()
    b[0x3060:0x3060 + len(v)] = v
    return bytes(b)


def romfs(files):
    """files — {«папка/файл»: данные}. Таблицы — как у build_romfs: записи папок и файлов подряд, у имён выравнивание 4."""
    dirs = {"": 0}
    order = [""]
    for path in files:
        parts = path.split("/")[:-1]
        for i in range(len(parts)):
            d = "/".join(parts[:i + 1])
            if d not in dirs:
                dirs[d] = None
                order.append(d)
    table = bytearray()
    for d in order:
        name = d.rsplit("/", 1)[-1].encode()
        dirs[d] = len(table)
        parent = dirs[d.rsplit("/", 1)[0]] if "/" in d else 0
        table += struct.pack("<IIIIII", parent, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF, len(name)) + name + b"\0" * (-len(name) % 4)
    names, data = bytearray(), bytearray()
    for path, body in files.items():
        d, _, f = path.rpartition("/")
        n = f.encode()
        data += b"\0" * (-len(data) % 16)
        names += struct.pack("<IIQQII", dirs[d], 0xFFFFFFFF, len(data), len(body), 0xFFFFFFFF, len(n)) + n + b"\0" * (-len(n) % 4)
        data += body
    at = 0x50
    dir_at, file_at = at, at + len(table)
    data_at = file_at + len(names)
    data_at += -data_at % 16
    head = struct.pack("<10Q", 0x50, at, 0, dir_at, len(table), at, 0, file_at, len(names), data_at)
    return head + bytes(table) + bytes(names) + b"\0" * (data_at - file_at - len(names)) + bytes(data)


def nro(names=None, version="1.0.0", icon=b"\xff\xd8\xff\xe0icon", files=None, code=0x3000, assets=True, console=0, strings=b"", plugin=False):
    """console — для какой консоли собрано: 0 — не сказано, 1 и 2 — первая и вторая Switch. strings — что лежит среди констант. plugin — плагин к игре: MOD0 есть, а записей libnx за ним нет."""
    body = bytearray(code)
    body[0x10:0x20] = b"NRO0" + struct.pack("<III", 0, code, 0)
    body[0x28:0x30] = struct.pack("<II", 0x2000, len(strings))
    body[0x2000:0x2000 + len(strings)] = strings
    if console or plugin:
        body[4:8] = struct.pack("<I", 0x1000)
        body[0x1000:0x1004] = b"MOD0"
    if console:
        body[0x101C:0x1040] = struct.pack("<4sII", b"LNY0", 7, 7) + struct.pack("<4sII", b"LNY1", 1, 0) + struct.pack("<4sII", b"OUN0", console, 0)
    if not assets:
        return bytes(body)
    n = nacp(names or {0: ("Test Game", "Someone")}, version)
    fs = romfs(files) if files else b""
    icon_at = 0x38
    nacp_at = icon_at + len(icon)
    fs_at = nacp_at + len(n)
    head = b"ASET" + struct.pack("<I", 0) + struct.pack("<6Q", icon_at if icon else 0, len(icon), nacp_at, len(n), fs_at if fs else 0, len(fs))
    return bytes(body) + head + icon + n + fs


def nsp(files):
    """Пакет системы: оглавление PFS0 и файлы подряд."""
    names, table, data = b"", b"", b""
    for name, body in files.items():
        table += struct.pack("<QQII", len(data), len(body), len(names), 0)
        names += name.encode() + b"\0"
        data += body
    return b"PFS0" + struct.pack("<III", len(files), len(names), 0) + table + names + data


def launcher(fill=b"1"):
    """Ярлык порта: маленький пакет, который система ставит на главный экран, — программа, картинка с названием и описание."""
    return nsp({"01.nca": fill * 900, "02.nca": fill * 700, "03.cnmt.nca": fill * 90, "04.tik": b"t" * 20})


class Bytes:
    """Файл «из сети»: отдаёт куски и помнит, сколько раз и сколько байт просили."""

    def __init__(self, data):
        self.data, self.calls, self.taken = data, 0, 0

    def __len__(self):
        return len(self.data)

    def __call__(self, at, n):
        self.calls += 1
        part = self.data[at:at + n]
        self.taken += len(part)
        return part
