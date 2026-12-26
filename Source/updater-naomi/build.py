#!/usr/bin/env python3
"""Put DIMM firmware 4.04 into Sega's NAOMI updater, GDS-0042A ("GD-ROM CF-BOX FIRM 4.01").

usage: build.py --sega decrypted.BIN --firmware TSOP_FW_Dimm404.bin --out FW_Dimm_404.bin

  --sega      Sega's updater program, decrypted
  --firmware  the 2 MB flash image (its main half is used), or just the 1 MB main half
  --out       the updater to write

None of Sega's program code is changed. Three things are:

  0x000046-0x000126   the title, 4.01 becomes 4.04 (one digit in each of 8 copies)
  0x0007E5            the version it updates to, 4.01 becomes 4.04 (1 byte)
  0x100000-0x1FFFFF   the firmware (1 MB)
"""

import argparse
import hashlib
import re
import sys
import zlib

MB = 0x100000
MD5_SEGA = "40b894330ad3b0384a5a5ea355bb2847"

# The title is in the header 8 times, 32 bytes apart
TITLE = b"GD-ROM CF-BOX FIRM 4.01"
TITLE_OFFSETS = range(0x30, 0x130, 0x20)
TITLE_LAST_DIGIT = len(TITLE) - 1

# Settings the updater program reads. The offsets are where they are in the file.
SETTINGS_VERSION = 0x7E0
SETTINGS_VERSION_SEGA = bytes((0, 0, 0, 0, 4, 1, 0, 0))  # no forced update, 4.01
TARGET_MINOR = 0x7E5  # the 1 of 4.01
SETTINGS_WRITE = 0x7F4
SETTINGS_WRITE_SEGA = bytes((0, 0, 0x10, 0xA0, 0, 0, 0x10, 0))  # to A0100000, 1 MB

FIRMWARE = 0x100000  # to the end of the file

# The firmware's version number (2 bytes, low byte first) and the bytes around it
VERSION_PATTERN = rb"\x00\x00(..)\x00\x80\x07\x00\x0a\x00"
VERSION_404 = b"\x04\x04"


def md5(data):
    return hashlib.md5(data).hexdigest()


def read_file(name):
    with open(name, "rb") as f:
        return f.read()


def read_sega(name):
    sega = read_file(name)
    if md5(sega) != MD5_SEGA:
        sys.exit("this is not Sega's decrypted GDS-0042A program")
    return sega


def read_firmware(name):
    """The 1 MB main half, checked the way the DIMM does, and checked to be 4.04."""
    firmware = read_file(name)
    if len(firmware) == 2 * MB:
        firmware = firmware[MB:]  # backup half first, then the main half
    # The DIMM's CRC leaves out the final inversion, so its 0 is FFFFFFFF here
    if len(firmware) != MB or zlib.crc32(firmware) != 0xFFFFFFFF:
        sys.exit("not a DIMM main half, or its checksum is wrong")
    if re.findall(VERSION_PATTERN, firmware, re.S) != [VERSION_404]:
        sys.exit("the firmware is not version 4.04")
    return firmware


def expect(data, offset, wanted):
    """Stop if Sega's file doesn't have these bytes here."""
    found = data[offset : offset + len(wanted)]
    assert found == wanted, f"0x{offset:06X}: expected {wanted.hex()}, found {found.hex()}"


def build(sega, firmware):
    new = bytearray(sega)

    for offset in TITLE_OFFSETS:
        expect(sega, offset, TITLE)
        new[offset + TITLE_LAST_DIGIT] = ord("4")

    expect(sega, SETTINGS_VERSION, SETTINGS_VERSION_SEGA)
    new[TARGET_MINOR] = 4

    # Not changed, only checked: it must write the main half and nothing else
    expect(sega, SETTINGS_WRITE, SETTINGS_WRITE_SEGA)

    new[FIRMWARE:] = firmware
    return new


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--sega", required=True)
    parser.add_argument("--firmware", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    sega = read_sega(args.sega)
    firmware = read_firmware(args.firmware)
    new = build(sega, firmware)
    with open(args.out, "wb") as f:
        f.write(new)
    print(
        f"{args.out}: firmware 4.04 (main half md5 {md5(firmware)}), file md5 {md5(new)}"
    )


if __name__ == "__main__":
    main()
