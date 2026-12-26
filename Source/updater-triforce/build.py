#!/usr/bin/env python3
"""Put DIMM firmware 4.04 into Sega's Triforce Updater, GDT-0011.

usage: build.py --sega TRFBU.BIN.gcm --firmware TSOP_FW_Dimm404_2001.bin --out DIR

  --sega      Sega's disc image, decrypted
  --firmware  the 2 MB flash image with the 2001 backup half
  --out       folder to write FW_Dimm_404.gcm in

Sega's disc updates SegaBoot and never gets to its own DIMM update screen. The
changes make it go there, and give it 4.04 to write:

  main.dol       three addresses in the table of screens
  file table     the name main.0317 becomes main.0404
  main.0317      the firmware (1 MB)
  versions.ini   the version and file name in the [Dimm] part

No program instructions are changed. Each change first checks the bytes it
replaces, and at the end everything else is compared with Sega's image.
"""

import argparse
import hashlib
import os
import re
import struct
import sys
import zlib

MB = 0x100000
MD5_SEGA = "5134088e7495d64b10747368df400d5f"
MD5_FIRMWARE = "dfd7e22c83094ce778ed2fed8e214d66"

# GameCube disc header: where the program and the file table are
DISC_DOL_OFFSET = 0x420  # followed by the offset of the file table

# The program's table of screens (addresses in main.dol). An entry is three words:
#   the list of screens to show, the next entry, the next entry for the other answer
FIRST_ENTRY = 0x8005C7BC  # where the program starts: SegaBoot update, then the end
DIMM_ENTRY = 0x8005C75C  # DIMM update, then the end. Sega's program never gets here
END_ENTRY = 0x8005C7B0  # the end screen

# Lists of screens
BOOT_UPDATE_LIST = 0x8008EEC4
CHECK_LIST = 0x8008EE98
DIMM_LIST = 0x8008EEA0

# Screen numbers in those lists
SCREEN_CHECK = 0x6
SCREEN_DIMM_UPDATE = 0xA
SCREEN_END = 0xE

# address, Sega's value, new value, why
SCREEN_CHANGES = [
    # The DIMM screen reads the board type as soon as it opens. As the first screen
    # it does that too early and skips itself. The CHECK screen waits for the board.
    (
        FIRST_ENTRY,
        BOOT_UPDATE_LIST,
        CHECK_LIST,
        "first screen: CHECK (waits for the DIMM board) instead of BOOT UPDATE",
    ),
    (
        FIRST_ENTRY + 4,
        END_ENTRY,
        DIMM_ENTRY,
        "after it: DIMM update instead of the end screen",
    ),
    (
        FIRST_ENTRY + 8,
        END_ENTRY,
        DIMM_ENTRY,
        "the same for the check's other answer",
    ),
]


def md5(data):
    return hashlib.md5(data).hexdigest()


def read_file(name):
    with open(name, "rb") as f:
        return f.read()


def read_words(data, offset, count):
    """GameCube numbers are big-endian, 32 bits."""
    return struct.unpack_from(f">{count}I", data, offset)


class Patcher:
    """A copy of Sega's image that keeps a list of what was changed."""

    def __init__(self, original):
        self.original = original
        self.image = bytearray(original)
        self.changes = []  # offset, length

    def replace(self, offset, old, new, what):
        end = offset + len(old)
        if self.image[offset:end] != old or len(old) != len(new):
            sys.exit(f"{what}: unexpected bytes at {offset:#x}")
        self.image[offset:end] = new
        self.changes.append((offset, len(old)))

    def check_the_rest(self):
        """Put every listed change into the original. The result must be the image."""
        expected = bytearray(self.original)
        for offset, length in self.changes:
            expected[offset : offset + length] = self.image[offset : offset + length]
        assert expected == self.image, "something else changed"


def dol_sections(sega, dol):
    """main.dol's sections: (address in memory, size, offset in the disc image)."""
    header = read_words(sega, dol, 54)
    offsets, addresses, sizes = header[:18], header[18:36], header[36:54]
    return [
        (address, size, dol + offset)
        for offset, address, size in zip(offsets, addresses, sizes)
        if size
    ]


def disc_offset(sections, address):
    """Where in the disc image a memory address of main.dol is."""
    for start, size, offset in sections:
        if start <= address < start + size:
            return offset + address - start
    sys.exit(f"address {address:#x} is not in main.dol")


def read_file_table(sega, table):
    """Files on the disc: {name: (offset of the name, offset of the file, size)}."""
    # An entry is 12 bytes: folder flag and name offset, file offset, size.
    # Entry 0 is the root folder, and its size is the number of entries.
    count = read_words(sega, table + 8, 1)[0]
    names = table + 12 * count
    files = {}
    for i in range(1, count):
        flag_and_name, offset, size = read_words(sega, table + 12 * i, 3)
        name_start = names + (flag_and_name & 0xFFFFFF)
        name_end = sega.index(b"\0", name_start)
        files[sega[name_start:name_end].decode()] = (name_start, offset, size)
    return files


def change_screens(patcher, dol):
    """Make the program go to its DIMM update screen."""
    sega = patcher.original
    sections = dol_sections(sega, dol)

    # Sega's own lists must be what we think they are
    dimm_list = disc_offset(sections, DIMM_LIST)
    check_list = disc_offset(sections, CHECK_LIST)
    dimm_entry = disc_offset(sections, DIMM_ENTRY)
    assert read_words(sega, dimm_list, 2) == (SCREEN_DIMM_UPDATE, SCREEN_END)
    assert read_words(sega, check_list, 1) == (SCREEN_CHECK,)
    assert read_words(sega, dimm_entry, 1) == (DIMM_LIST,)

    for address, old, new, why in SCREEN_CHANGES:
        patcher.replace(
            disc_offset(sections, address),
            struct.pack(">I", old),
            struct.pack(">I", new),
            f"main.dol, word at 0x{address:08X}: {old:08X} to {new:08X}. {why}",
        )


def change_files(patcher, files, firmware):
    """Swap the firmware file, its name and its line in versions.ini."""
    sega = patcher.original

    name_offset, offset, size = files["main.0317"]
    assert size == MB
    patcher.replace(
        name_offset,
        b"main.0317",
        b"main.0404",
        "file table: name main.0317 to main.0404",
    )
    patcher.replace(
        offset,
        sega[offset : offset + MB],
        firmware,
        "main.0317 contents (1 MB) to the main half of 4.04",
    )

    _, offset, size = files["versions.ini"]
    section = re.search(
        rb"\[Dimm\]\r?\nVersion=0x0317\r?\nFilename=/main\.0317",
        sega[offset : offset + size],
    )
    old = section.group()
    patcher.replace(
        offset + section.start(),
        old,
        old.replace(b"0317", b"0404"),
        "versions.ini, [Dimm]: 0x0317 and /main.0317 to 0x0404 and /main.0404",
    )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--sega", required=True)
    parser.add_argument("--firmware", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    sega = read_file(args.sega)
    flash = read_file(args.firmware)
    if md5(sega) != MD5_SEGA:
        sys.exit(f"{args.sega}: not the expected GDT-0011 image")
    if md5(flash) != MD5_FIRMWARE:
        sys.exit(f"{args.firmware}: not the 4.04 release firmware")
    firmware = flash[MB:]  # backup half first, then the main half
    # The DIMM's CRC leaves out the final inversion, so its 0 is FFFFFFFF here
    if zlib.crc32(firmware) != 0xFFFFFFFF:
        sys.exit("main half fails the DIMM checksum")

    dol, file_table = read_words(sega, DISC_DOL_OFFSET, 2)
    files = read_file_table(sega, file_table)

    patcher = Patcher(sega)
    change_screens(patcher, dol)
    change_files(patcher, files, firmware)
    patcher.check_the_rest()

    os.makedirs(args.out, exist_ok=True)
    out = os.path.join(args.out, "FW_Dimm_404.gcm")
    with open(out, "wb") as f:
        f.write(patcher.image)
    print(
        f"{out}: firmware 4.04 (main half md5 {md5(firmware)}),"
        f" image md5 {md5(patcher.image)}"
    )


if __name__ == "__main__":
    main()
