r"""Генератор .lnk-ярлика з ВІДНОСНИМ шляхом до цілі (MS-SHLLINK, прапорець HasRelativePath).

Звичайні ярлики зберігають абсолютний шлях (напр. D:\\a\\... раннера або
C:\\Users\\...), тому після перенесення папки вони стають "пустими". Ярлик,
згенерований цим скриптом, містить лише відносний шлях — Windows резолвить
його відносно папки самого .lnk, тому архів із програмою можна розпакувати
будь-де і ярлик лишиться робочим.

Використання:
    python make_lnk.py <де_створити.lnk> <відносний_шлях_до_цілі> [робоча_папка] [іконка]

Приклад (у workflow, після складання dist):
    python .github\make_lnk.py dist\TravelSystem.lnk TravelSystemApp\View\TravelSystem.exe TravelSystemApp\View TravelSystemApp\View\TravelSystem.exe,0
"""

import os
import struct
import sys

# Консоль Windows (зокрема CI-ранер із cp1252) не вміє кирилицю в print —
# перемикаємо stdout/stderr у UTF-8, щоб не падати з UnicodeEncodeError.
for _s in (sys.stdout, sys.stderr):
    if _s is not None and hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

# LinkFlags (MS-SHLLINK 2.1.1)
HAS_RELATIVE_PATH = 0x08
HAS_WORKING_DIR = 0x10
HAS_ICON_LOCATION = 0x40

LINK_CLSID = bytes.fromhex("0114020000000000C000000000000046")
HEADER_SIZE = 0x4C
FILE_ATTRIBUTE_ARCHIVE = 0x20
SW_SHOWNORMAL = 1


def _string_data(s):
    """CountCharacters (2 байти) + UTF-16LE рядок."""
    return struct.pack("<H", len(s)) + s.encode("utf-16-le")


def make_lnk(lnk_path, rel_target, working_dir=None, icon=None):
    flags = HAS_RELATIVE_PATH
    parts = [_string_data(rel_target)]
    if working_dir:
        flags |= HAS_WORKING_DIR
        parts.insert(1, _string_data(working_dir))
    if icon:
        flags |= HAS_ICON_LOCATION
        parts.append(_string_data(icon))

    header = struct.pack(
        "<I", HEADER_SIZE
    ) + LINK_CLSID + struct.pack(
        "<IIQQQIIIH",  # LinkFlags, FileAttributes, CreationTime, AccessTime, WriteTime,
        flags,          # FileSize, IconIndex, ShowCommand, HotKey
        FILE_ATTRIBUTE_ARCHIVE,
        0, 0, 0,        # часи
        0,              # FileSize
        0,              # IconIndex
        SW_SHOWNORMAL,  # ShowCommand — звичайне вікно
        0,              # HotKey
    ) + b"\x00\x00" + b"\x00" * 8  # Reserved1(2) + Reserved2(4) + Reserved3(4)

    data = header + b"".join(parts)
    os.makedirs(os.path.dirname(os.path.abspath(lnk_path)), exist_ok=True)
    with open(lnk_path, "wb") as f:
        f.write(data)
    return data


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    lnk_path, rel_target = argv[1], argv[2]
    working_dir = argv[3] if len(argv) > 3 else os.path.dirname(rel_target) or None
    icon = argv[4] if len(argv) > 4 else rel_target + ",0"
    make_lnk(lnk_path, rel_target, working_dir, icon)
    print(f"OK: {lnk_path} -> {rel_target} (відносний шлях, робоча папка: {working_dir})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
