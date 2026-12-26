#!/usr/bin/env python3
"""build.py --sega TRFBU.BIN.gcm --firmware 4.04.bin --out DIR
Patch Sega's Triforce Updater (GDT-0011, decrypted disc image) in place so it updates a Type 1 DIMM board to 4.04.
Every edit checks the old bytes first, and the end result is compared with the original: only the listed bytes may differ.
Writes DIR/FW_Dimm_404.gcm and DIR/changes.txt. Nothing is written to a drive."""

import argparse, hashlib, os, re, struct, sys, zlib

ap = argparse.ArgumentParser()
[ap.add_argument(x, required=True) for x in ("--sega", "--firmware", "--out")]
a = ap.parse_args()
MB = 1 << 20
md5 = lambda d: hashlib.md5(d).hexdigest()
o = open(a.sega, "rb").read()
g = bytearray(o)
fw = open(a.firmware, "rb").read()
if md5(o) != "5134088e7495d64b10747368df400d5f":
    sys.exit(f"{a.sega}: not the expected GDT-0011 image")
if md5(fw) != "dfd7e22c83094ce778ed2fed8e214d66" or len(fw) != 2 * MB:
    sys.exit(f"{a.firmware}: not the 4.04 release firmware")
new = fw[MB:]
if zlib.crc32(new) != 0xFFFFFFFF:
    sys.exit("main half fails the DIMM checksum")
dol, fst = struct.unpack_from(">2I", o, 0x420)
log = []


def put(off, old, new_, what):
    if bytes(g[off : off + len(old)]) != old or len(old) != len(new_):
        sys.exit(f"{what}: unexpected bytes at {off:#x}")
    g[off : off + len(old)] = new_
    log.append((off, len(old), what))


# 1. start entry {screen list, next entry, next entry}: CHECK, then Sega's own {DIMM update, end screen}
VA = 0x8005C7BC
h = struct.unpack_from(">54I", o, dol)
i = next(i for i in range(18) if h[36 + i] and h[18 + i] <= VA < h[18 + i] + h[36 + i])
sect = lambda v: next(
    dol + h[k] + v - h[18 + k]
    for k in range(18)
    if h[36 + k] and h[18 + k] <= v < h[18 + k] + h[36 + k]
)
assert struct.unpack_from(">2I", o, sect(0x8008EEA0)) == (
    0xA,
    0xE,
)  # 0xA DIMM update, 0xE end screen
assert (
    struct.unpack_from(">I", o, sect(0x8008EE98))[0] == 6
    and struct.unpack_from(">I", o, sect(0x8005C75C))[0] == 0x8008EEA0
)
for v, x, y, w in (
    (
        VA,
        0x8008EEC4,
        0x8008EE98,
        "first screen: CHECK (waits for the DIMM board) instead of BOOT UPDATE",
    ),
    (VA + 4, 0x8005C7B0, 0x8005C75C, "after it: DIMM update instead of the end screen"),
    (VA + 8, 0x8005C7B0, 0x8005C75C, "the same for the check's other answer"),
):
    put(
        sect(v),
        struct.pack(">I", x),
        struct.pack(">I", y),
        f"main.dol, word at 0x{v:08X}: {x:08X} to {y:08X}. {w}",
    )
# 2. file table: find main.0317 and versions.ini
n = struct.unpack_from(">I", o, fst + 8)[0]
names = fst + 12 * n
F = {}
for k in range(1, n):
    t, off, ln = struct.unpack_from(">3I", o, fst + 12 * k)
    p = names + (t & 0xFFFFFF)
    e = o.index(b"\0", p)
    F[o[p:e].decode()] = (p, off, ln)
p, off, ln = F["main.0317"]
assert ln == MB
put(p, b"main.0317", b"main.0404", "file table: name main.0317 to main.0404")
put(off, o[off : off + MB], new, "main.0317 contents (1 MB) to the main half of 4.04")
_, off, ln = F["versions.ini"]
ini = o[off : off + ln]
old = re.search(rb"\[Dimm\]\r?\nVersion=0x0317\r?\nFilename=/main\.0317", ini).group()
put(
    off + ini.index(old),
    old,
    old.replace(b"0317", b"0404"),
    "versions.ini, [Dimm]: 0x0317 and /main.0317 to 0x0404 and /main.0404",
)
# 3. nothing else differs
m = bytearray(o)
for off, ln, _ in log:
    m[off : off + ln] = g[off : off + ln]
assert m == g and len(g) == len(o)
os.makedirs(a.out, exist_ok=True)
open(f"{a.out}/FW_Dimm_404.gcm", "wb").write(g)
t = f'from {md5(o)} ({len(o)} bytes)\nto   {md5(g)}\nsha256 {hashlib.sha256(g).hexdigest()}\nnew firmware half md5 {md5(new)}, old {md5(o[F["main.0317"][1]:][:MB])}\n\noffset     length   change\n'
t += "".join(f"0x{x:06X}   {l:<8} {w}\n" for x, l, w in log)
open(f"{a.out}/changes.txt", "w").write(t)
print(t, end="")
