#!/usr/bin/env python3
"""Build DIMM firmware 4.04 from the 4.03 flash image and the assembled code.

usage: build404.py <TSOP_FW_Dimm403.bin> <out.bin> [--no-read]

build.sh runs this in the folder with the assembled code. --no-read leaves out
ataread.s and keeps Sega's own sector read, for testing.

Only the main half of the flash is changed. Every change is checked first: the
bytes being replaced must be exactly what 4.03 has there.
"""
import hashlib
import struct
import sys
import zlib

MD5_403 = "1af4de36360186ea8f45612053cddce2"
HALF = 0x100000             # flash: 1 MB backup half, then 1 MB main half
RAM_BASE = 0x0C080000       # where the main half runs in RAM
NOP = b"\x09\x00"

# fmt: off  (keeps the tables below lined up)

# Parts of cfboot.s: file name, address, space there, what was there before.
#   'unused code'  Sega functions that nothing calls
#   'gap'          NOPs between two Sega functions
#   'freed'        end of the old DetectDevice, free because ours is shorter
CFBOOT_PARTS = [
    ("drive_task",     0x0C092720, 256, "unused code"),
    ("loader",         0x0C0930A0, 192, "unused code"),
    ("skip_notify",    0x0C091304,  28, "gap"),
    ("health",         0x0C09A400,  32, "gap"),
    ("skip_disc_type", 0x0C090AE4,  28, "gap"),
    ("skip_same_disc", 0x0C091BE4,  28, "gap"),
    ("skip_gd_part",   0x0C0A81F0,  48, "freed"),
]

# Sega functions replaced in place: file name, start, end (first byte after).
FUNCTIONS = [
    ("detect",  0x0C0A8160, 0x0C0A8220),
    ("ataread", 0x0C0A77C0, 0x0C0A78C0),
]

# Calls sent to our code. Sega's code keeps the address of each function it
# calls next to the call, so only that address changes.
#   address of the pointer, Sega's function, our function, who calls it
CALLS = [
    (0x0C0823A4, 0x0C082800, "StartDriveTask", "boot: Triforce/Chihiro boot task"),
    (0x0C094F5C, 0x0C0A8160, "ReportDevice",   "drive task: DetectDevice"),
    (0x0C094F70, 0x0C094F80, "SkipGdPart",     "drive task: GD-ROM half"),
    (0x0C095624, 0x0C0940A0, "SkipNotifyHost", "drive task, state 0: tell the NAOMI"),
    (0x0C095C20, 0x0C0940A0, "SkipNotifyHost", "drive task, load: tell the NAOMI"),
    (0x0C09C310, 0x0C091AC0, "WaitForDevice",  "loader step 0: start GD-ROM driver"),
    (0x0C09C33C, 0x0C091FA0, "WaitForGame",    "loader step 0: is the drive ready"),
    (0x0C09C9A0, 0x0C091D00, "StartLoad",      "loader step 4: go to start of file"),
    (0x0C09C9A8, 0x0C091D40, "ReadProgress",   "loader step 4: read 64 KB"),
    (0x0C09C8A4, 0x0C097040, "CfHealth",       "loader CRC step: drive health"),
    (0x0C09CB54, 0x0C097040, "CfHealth",       "loader done step: drive health"),
    (0x0C09CB64, 0x0C096CA0, "SkipDiscType",   "loader done step: CD-R check"),
    (0x0C09CB68, 0x0C096FA0, "SkipSameDisc",   "loader done step: second disc check"),
]

# Single values: address, old bytes, new bytes, why.
VALUES = [
    (0x0C096E35, b"\x8D", b"\xA0",
     "CD-R check: BT/S becomes BRA (always jump), so a CD-R is not refused with error 24"),
    (0x0C12979E, b"\x03\x04", b"\x04\x04",
     "version number 0x0403 becomes 0x0404"),
]
# fmt: on


def offset(address):
    """Position in the flash image of a RAM address in the main half."""
    return HALF + address - RAM_BASE


def read_file(name):
    with open(name, "rb") as f:
        return f.read()


def read_symbols():
    """Addresses of the functions in cfboot.s, from build.sh's symbol list."""
    symbols = {}
    with open("symbols.txt") as f:
        for line in f:
            value, _type, name = line.split()
            symbols[name] = int(value, 16)
    return symbols


def crc(data):
    """The boot code's CRC: CRC-32 without the final inversion. 0 = good."""
    return zlib.crc32(bytes(data)) ^ 0xFFFFFFFF


def replace(image, address, old, new, what):
    """Swap old for new, but only if old is really there."""
    start = offset(address)
    found = bytes(image[start:start + len(old)])
    assert len(old) == len(new), what
    assert found == old, f'{what}: expected {old.hex()} at {address:08X}, found {found.hex()}'
    image[start:start + len(new)] = new


def check_no_pointers(original, first, last, what):
    """Fail if 4.03 holds an address from first to last (inclusive) anywhere."""
    for position in range(HALF, 2 * HALF - 2, 2):
        value, = struct.unpack_from("<I", original, position)
        assert not first <= value <= last, f'{what}: {value:08X} is used at {position:X}'


def add_cfboot(image, original):
    for name, address, space, kind in CFBOOT_PARTS:
        code = read_file(name + ".bin")
        assert len(code) <= space, f'{name}: {len(code)} bytes, room for {space}'
        start = offset(address)
        if kind == "gap":
            assert original[start:start + space] == NOP * (space // 2), f'{name}: not a gap'
            check_no_pointers(original, address, address + space - 1, name)
        image[start:start + len(code)] = code


def replace_functions(image, original, names):
    for name, first, end in FUNCTIONS:
        if name not in names:
            continue
        code = read_file(name + ".bin")
        space = end - first
        assert len(code) <= space, f'{name}: {len(code)} bytes, room for {space}'
        # Sega's code may point to the start of the function, not into it
        check_no_pointers(original, first + 1, end - 1, name)
        image[offset(first):offset(end)] = code + NOP * ((space - len(code)) // 2)


def main():
    arguments = [a for a in sys.argv[1:] if a != "--no-read"]
    if len(arguments) != 2:
        sys.exit(__doc__)
    source, output = arguments

    original = read_file(source)
    assert hashlib.md5(original).hexdigest() == MD5_403, "give the 4.03 TSOP_FW_Dimm403.bin"
    image = bytearray(original)
    symbols = read_symbols()

    functions = ["detect"] if "--no-read" in sys.argv else ["detect", "ataread"]
    replace_functions(image, original, functions)

    # SkipGdPart goes behind the new DetectDevice, inside the old one's space
    detect_end = 0x0C0A8160 + len(read_file("detect.bin"))
    assert detect_end <= symbols["SkipGdPart"], "detect.s has grown into SkipGdPart"
    add_cfboot(image, original)

    for address, sega_function, our_function, what in CALLS:
        replace(image, address, struct.pack("<I", sega_function),
                struct.pack("<I", symbols[our_function]), what)
    for address, old, new, what in VALUES:
        replace(image, address, old, new, what)

    # The last 4 bytes of each half make the CRC of the whole half come out as 0
    image[-4:] = struct.pack("<I", crc(image[HALF:-4]))
    assert crc(image[HALF:]) == 0, "main half: bad CRC"
    assert crc(image[:HALF]) == 0, "backup half: bad CRC"

    with open(output, "wb") as f:
        f.write(image)
    print(output, hashlib.md5(image).hexdigest())


if __name__ == "__main__":
    main()
