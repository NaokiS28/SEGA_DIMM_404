#!/usr/bin/env python3
"""Put a DIMM firmware into Sega's Chihiro updater, GDX-0024A.

usage: build.py --sega FACTORYCHECKXB-512.bin --firmware TSOP_FW_Dimm404.bin --out FW_Dimm_404.bin

  --sega      Sega's updater image, decrypted. There is one for 512 MB DIMMs and
              one for 1 GB
  --firmware  the 2 MB flash image (its main half is used), or just the 1 MB main half
  --out       the updater image to write

Only data is changed. Every program (.xbe) stays Sega's, byte for byte, because
the Chihiro checks Sega's signature and won't start a changed one.

  boot.id              starts FactoryCheckT.xbe instead of FactoryCheckU.xbe. U
                       refuses every media board that isn't Type 3. T is Sega's
                       MASTER MODE.
  Media/main.0317      the firmware, in the same place. The name gets the new
                       version, such as main.0404
  Media/versions.ini   only the [Dimm] part, with the new version and name. Without
                       the other parts, the BOOT and NETWORK updates have nothing
                       to offer.

At the end everything else is compared with Sega's image.
"""

import argparse
import hashlib
import re
import struct
import sys
import zlib

import fatx

MB = 0x100000

# Sega's two images, by the start of their MD5
SEGA_IMAGES = {"d6912516": "512 MB", "ddcafd09": "1 GB"}

# boot.id names the program to start twice: for a normal start and a test start
BOOT_ID_PROGRAMS = (0xA0, 0xC0)
OLD_PROGRAM = b"\\FactoryCheckU.xbe\0"
NEW_PROGRAM = b"\\FactoryCheckT.xbe\0"

OLD_FIRMWARE = "Media/main.0317"

# The firmware's version number (2 bytes, low byte first) and the bytes around it
VERSION_PATTERN = rb"\x00\x00(..)\x00\x80\x07\x00\x0a\x00"


def md5(data):
    return hashlib.md5(data).hexdigest()


def crc(data):
    """The DIMM's CRC: CRC-32 without the final inversion. 0 = good."""
    return zlib.crc32(data) ^ 0xFFFFFFFF


def read_file(name):
    with open(name, "rb") as f:
        return f.read()


def read_firmware(name):
    """The 1 MB main half and its version number, such as 0x0404."""
    firmware = read_file(name)
    if len(firmware) == 2 * MB:
        firmware = firmware[MB:]  # backup half first, then the main half
    assert len(firmware) == MB, "firmware size"
    assert crc(firmware) == 0, "firmware CRC is wrong, the DIMM would refuse it"

    versions = re.findall(VERSION_PATTERN, firmware, re.S)
    assert len(versions) == 1, "version number not found"
    version = int.from_bytes(versions[0], "little")
    assert version >> 8 == 4, f"not a 4.xx firmware: {version:04X}"
    return firmware, version


class Patcher:
    """A copy of Sega's image that keeps a list of what was written."""

    def __init__(self, original):
        self.original = original
        self.image = bytearray(original)
        self.changes = []  # start, end

    def write(self, offset, data):
        end = offset + len(data)
        self.image[offset:end] = data
        self.changes.append((offset, end))

    def check_the_rest(self):
        """Undo every listed change. The result must be Sega's image."""
        undone = bytearray(self.image)
        for start, end in self.changes:
            undone[start:end] = self.original[start:end]
        assert undone == self.original, "something else changed"


def change_boot_id(patcher, boot_id):
    start = boot_id.clusters[0]
    for offset in BOOT_ID_PROGRAMS:
        position = start + offset
        found = patcher.original[position : position + len(OLD_PROGRAM)]
        assert found == OLD_PROGRAM, "boot.id"
        patcher.write(position, NEW_PROGRAM)


def change_firmware(patcher, volume, file, firmware, new_name):
    assert file.size == MB and volume.in_one_piece(file)
    # The new name must be as long as the old one, as only the letters are replaced
    name_length = patcher.original[file.entry + fatx.ENTRY_NAME_LENGTH]
    assert name_length == len(new_name)
    patcher.write(file.entry + fatx.ENTRY_NAME, new_name.encode())
    patcher.write(file.clusters[0], firmware)


def change_versions_ini(patcher, volume, file, version, firmware_name):
    text = (
        f"; DIMM firmware {version >> 8:X}.{version & 0xFF:02X}\r\n"
        "\r\n"
        "[Dimm]\r\n"
        f"Version=0x{version:04X}\r\n"
        f"Filename=d:\\Media\\{firmware_name}\r\n"
    ).encode()
    assert len(text) <= file.size <= volume.cluster_size
    patcher.write(file.clusters[0], text.ljust(file.size, b"\0"))
    patcher.write(file.entry + fatx.ENTRY_FILE_SIZE, struct.pack("<I", len(text)))


def check_files(old_volume, image, firmware, firmware_path):
    """Read the new image like a Chihiro would: programs unchanged, firmware right."""
    new_volume = fatx.Volume(image)
    new_files = {file.path: file for file in new_volume.files}
    for file in old_volume.files:
        if file.path.endswith(".xbe"):
            new_data = new_volume.read(new_files[file.path])
            assert new_data == old_volume.read(file), file.path
    assert new_volume.read(new_files[firmware_path]) == firmware


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--sega", required=True)
    parser.add_argument("--firmware", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    sega = read_file(args.sega)
    dimm_size = SEGA_IMAGES.get(md5(sega)[:8])
    if dimm_size is None:
        sys.exit("not one of Sega's two plain images: " + md5(sega))
    firmware, version = read_firmware(args.firmware)
    firmware_name = f"main.{version:04X}"

    volume = fatx.Volume(sega)
    files = {file.path: file for file in volume.files}
    patcher = Patcher(sega)
    change_boot_id(patcher, files["boot.id"])
    change_firmware(patcher, volume, files[OLD_FIRMWARE], firmware, firmware_name)
    change_versions_ini(
        patcher, volume, files["Media/versions.ini"], version, firmware_name
    )
    patcher.check_the_rest()

    image = bytes(patcher.image)
    check_files(volume, image, firmware, "Media/" + firmware_name)
    with open(args.out, "wb") as f:
        f.write(image)
    print(
        f"{args.out}: DIMM {dimm_size},"
        f" firmware {version >> 8:X}.{version & 0xFF:02X} (main half md5 {md5(firmware)}),"
        f" image md5 {md5(image)}, CRC {crc(image):08X}"
    )


if __name__ == "__main__":
    main()
