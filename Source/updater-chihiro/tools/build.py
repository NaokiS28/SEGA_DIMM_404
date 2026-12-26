#!/usr/bin/env python3
"""build.py - make the Chihiro DIMM updater images from Sega's GDX-0024A and a DIMM firmware.

Only data changes. Every program (XBE) stays byte for byte Sega's, because the Chihiro checks Sega's
signature and won't start a changed one.

Changes, and nothing else (checked at the end by comparing with the input):
  boot.id              starts \\FactoryCheckT.xbe (Sega's MASTER MODE) instead of \\FactoryCheckU.xbe.
                       U refuses every media board that isn't Type 3.
  Media/main.0317      the new main half, renamed main.0404 (same size, same place)
  Media/versions.ini   only the [Dimm] section, with the new version and name. Without the others the
                       BOOT and NETWORK updates have no version or file to offer.

Usage: build.py --sega FACTORYCHECKXB.bin --firmware FW.bin --out image.bin     (FW: 1 MB half or 2 MB flash)
"""

import argparse, hashlib, re, struct, sys, zlib
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fatx

SEGA = {"d6912516": "512 MB", "ddcafd09": "1 GB"}
MB = 0x100000


def crc(b):
    return zlib.crc32(b) ^ 0xFFFFFFFF


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sega", required=True)
    ap.add_argument("--firmware", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    src = open(a.sega, "rb").read()
    d = bytearray(src)
    m = hashlib.md5(src).hexdigest()
    if m[:8] not in SEGA:
        sys.exit("not one of Sega's two plain images: " + m)
    fw = open(a.firmware, "rb").read()
    if len(fw) == 2 * MB:
        fw = fw[MB:]
    assert len(fw) == MB, "firmware size"
    assert crc(fw) == 0, "firmware does not self-check; the DIMM would refuse it"
    hits = [
        x.start() for x in re.finditer(rb"\x00\x00..\x00\x80\x07\x00\x0a\x00", fw, re.S)
    ]
    assert len(hits) == 1, "version word"
    ver = fw[hits[0] + 3] << 8 | fw[hits[0] + 2]
    assert ver >> 8 == 4, hex(ver)
    cs, data, L = fatx.walk(src)
    F = {p: (o, ch, sz) for p, o, at, ch, sz in L}
    allowed = []

    def put(off, b):
        d[off : off + len(b)] = b
        allowed.append((off, off + len(b)))

    # boot.id: normal start and test start
    o, ch, sz = F["boot.id"]
    base = ch[0]
    old, new = b"\\FactoryCheckU.xbe\0", b"\\FactoryCheckT.xbe\0"
    for off in (0xA0, 0xC0):
        assert src[base + off : base + off + len(old)] == old
        put(base + off, new)
    # firmware
    o, ch, sz = F["Media/main.0317"]
    assert sz == MB and all(b - a_ == cs for a_, b in zip(ch, ch[1:]))
    assert src[o] == 9
    put(o + 2, b"main.%04X" % ver)
    put(ch[0], fw)
    # versions.ini
    ini = (
        b"; DIMM firmware %X.%02X\r\n\r\n[Dimm]\r\nVersion=0x%04X\r\nFilename=d:\\Media\\main.%04X\r\n"
        % (ver >> 8, ver & 255, ver, ver)
    )
    o, ch, sz = F["Media/versions.ini"]
    assert len(ini) <= sz <= cs
    put(ch[0], ini.ljust(sz, b"\0"))
    put(o + 48, struct.pack("<I", len(ini)))
    # checks
    ok = bytearray(d)
    for s, e in allowed:
        ok[s:e] = src[s:e]
    assert ok == src, "something else changed"
    G = {p: (ch, sz) for p, o, at, ch, sz in fatx.walk(bytes(d))[2]}
    rd = lambda im, f: b"".join(im[x : x + cs] for x in f[0])[: f[1]]
    for p, (o, ch, sz) in F.items():
        if ch and p.endswith(".xbe"):
            assert rd(d, G[p]) == rd(src, (ch, sz)), p
    assert rd(d, G["Media/main.%04X" % ver]) == fw
    open(a.out, "wb").write(d)
    print(
        "%s: DIMM %s, firmware %X.%02X (main half md5 %s), image md5 %s, CRC %08X"
        % (
            a.out,
            SEGA[m[:8]],
            ver >> 8,
            ver & 255,
            hashlib.md5(fw).hexdigest(),
            hashlib.md5(d).hexdigest(),
            crc(bytes(d)),
        )
    )


main()
