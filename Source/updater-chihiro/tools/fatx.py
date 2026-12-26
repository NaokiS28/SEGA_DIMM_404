#!/usr/bin/env python3
"""fatx.py - list/extract the FATX volume inside a plain Chihiro image."""

import struct, sys, os


def walk(d, fat=None):
    # the FAT is sized for the whole DIMM (minus 16 MB), not for the file: 512 MB -> 0x10000, 1 GB -> 0x20000
    if fat is None:
        fat = next(
            f
            for f in (0x4000, 0x8000, 0x10000, 0x20000, 0x40000)
            if b"boot.id" in d[0x1000 + f : 0x1000 + f + 0x40]
        )
    assert d[:4] == b"FATX"
    spc, root = struct.unpack_from("<II", d, 8)
    cs = spc * 512
    n = len(d) // cs
    w = 2 if n < 0xFFF0 else 4
    data = 0x1000 + fat

    def chain(c):
        r = []
        while 0 < c < (0xFFF0 if w == 2 else 0xFFFFFFF0) and len(r) <= n:
            r.append(data + (c - 1) * cs)
            c = struct.unpack_from("<H" if w == 2 else "<I", d, 0x1000 + c * w)[0]
        return r

    def dirs(c, path):
        for b in chain(c):
            for o in range(b, b + cs, 64):
                l = d[o]
                if l in (0, 0xFF):
                    return
                if l == 0xE5:
                    continue
                nm = d[o + 2 : o + 2 + l].decode("latin1")
                at = d[o + 1]
                fc, sz = struct.unpack_from("<II", d, o + 44)
                if at & 0x10:
                    yield path + nm + "/", o, at, None, 0
                    yield from dirs(fc, path + nm + "/")
                else:
                    yield path + nm, o, at, chain(fc), sz

    return cs, data, list(dirs(root, ""))


if __name__ == "__main__":
    d = open(sys.argv[1], "rb").read()
    cs, data, L = walk(d)
    print("cluster 0x%X data 0x%X size 0x%X" % (cs, data, len(d)))
    for p, o, at, ch, sz in L:
        contig = ch is None or all(b - a == cs for a, b in zip(ch, ch[1:]))
        print(
            "%-44s dir@%06X attr %02X size %8d at %s%s"
            % (p, o, at, sz, hex(ch[0]) if ch else "-", "" if contig else " FRAGMENTED")
        )
        if len(sys.argv) > 2:
            q = os.path.join(sys.argv[2], p.replace("..", "_"))
            if ch is None:
                os.makedirs(q, exist_ok=True)
            else:
                os.makedirs(os.path.dirname(q) or ".", exist_ok=True)
                open(q, "wb").write(b"".join(d[a : a + cs] for a in ch)[:sz])
