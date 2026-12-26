#!/usr/bin/env python3
"""build.py - put DIMM firmware 4.04 into Sega's own NAOMI updater (GDS-0042A, "GD-ROM CF-BOX FIRM 4.01").

No program code is changed. The only differences from Sega's file:
  0x000046 and every 0x20 up to 0x000126   the last digit of the title, 4.01 -> 4.04 (8 bytes)
  0x0007E5                                  the version it updates to, 4.01 -> 4.04 (1 byte)
  0x100000-0x1FFFFF                         the firmware (main half, 1 MB)

Usage: build.py --sega decrypted.BIN --firmware TSOP_FW_Dimm404.bin --out FW_Dimm_404.bin
       --firmware: the 2 MB flash image (its main half is used) or the 1 MB main half
"""

import argparse, hashlib, re, sys, zlib

MB = 0x100000
SEGA = "40b894330ad3b0384a5a5ea355bb2847"
TITLES = range(0x30, 0x130, 0x20)

ap = argparse.ArgumentParser()
for x in ("--sega", "--firmware", "--out"):
    ap.add_argument(x, required=True)
a = ap.parse_args()
sega = open(a.sega, "rb").read()
if hashlib.md5(sega).hexdigest() != SEGA:
    sys.exit("this is not Sega's decrypted GDS-0042A program")
fw = open(a.firmware, "rb").read()
if len(fw) == 2 * MB:
    fw = fw[MB:]
if len(fw) != MB or zlib.crc32(fw) != 0xFFFFFFFF:
    sys.exit("not a DIMM main half, or its checksum is wrong")
v = re.findall(rb"\x00\x00(..)\x00\x80\x07\x00\x0a\x00", fw, re.S)
if v != [b"\x04\x04"]:
    sys.exit("the firmware is not version 4.04")

out = bytearray(sega)
for t in TITLES:
    assert sega[t : t + 23] == b"GD-ROM CF-BOX FIRM 4.01"
    out[t + 22] = ord("4")
assert sega[0x7E0:0x7E8] == bytes(
    (0, 0, 0, 0, 4, 1, 0, 0)
)  # no forced update, target 4.01
assert sega[0x7F4:0x7FC] == bytes(
    (0, 0, 0x10, 0xA0, 0, 0, 0x10, 0)
)  # writes 1 MB at the main copy
out[0x7E5] = 4
out[MB:] = fw
open(a.out, "wb").write(out)

print("Every byte that differs from Sega's program (file offset: Sega -> new)")
for i in range(MB):
    if sega[i] != out[i]:
        print("0x%06X: %02X -> %02X" % (i, sega[i], out[i]))
n = sum(x != y for x, y in zip(sega[MB:], fw))
print(
    "0x100000-0x1FFFFF: the firmware. Sega 4.01 (md5 %s) -> 4.04 (md5 %s), %d bytes differ"
    % (hashlib.md5(sega[MB:]).hexdigest(), hashlib.md5(fw).hexdigest(), n)
)
