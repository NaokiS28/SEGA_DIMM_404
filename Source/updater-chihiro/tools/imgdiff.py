#!/usr/bin/env python3
"""imgdiff.py SEGA.bin NEW.bin - file-by-file differences between two Chihiro images, for review"""

import sys, os, hashlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fatx

a, b = (open(p, "rb").read() for p in sys.argv[1:3])
assert len(a) == len(b)


def files(d):
    cs, data, L = fatx.walk(d)
    return cs, [
        (p, o, b"".join(d[x : x + cs] for x in ch)[:sz] if ch else b"", ch, sz)
        for p, o, at, ch, sz in L
    ]


cs, A = files(a)
_, B = files(b)
cover = bytearray(len(a))
left = {}
print("%-34s %-34s %s" % ("Sega", "new", "result"))
for x, y in zip(A, B):
    same = x[2] == y[2] and x[0] == y[0]
    print(
        "%-34s %-34s %s"
        % (
            x[0],
            y[0],
            (
                "same"
                if same
                else "CHANGED  %d -> %d bytes, md5 %s -> %s"
                % (
                    x[4],
                    y[4],
                    hashlib.md5(x[2]).hexdigest()[:8],
                    hashlib.md5(y[2]).hexdigest()[:8],
                )
            ),
        )
    )
    if not same and len(x[2]) < 4096:
        print("   --- Sega")
        print(
            "   "
            + x[2]
            .decode("shift_jis", "replace")
            .replace("\r", "")
            .replace("\n", "\n   ")
            if x[0].endswith("ini")
            else "   " + repr(x[2][0xA0:0xE0])
        )
        print("   +++ new")
        print(
            "   "
            + y[2]
            .decode("shift_jis", "replace")
            .replace("\r", "")
            .replace("\n", "\n   ")
            if x[0].endswith("ini")
            else "   " + repr(y[2][0xA0:0xE0])
        )
runs = []
i = 0
for k in range(0, len(a), 512):
    if a[k : k + 512] != b[k : k + 512]:
        if runs and runs[-1][1] == k:
            runs[-1][1] = k + 512
        else:
            runs.append([k, k + 512])
print("\nChanged sectors (all):", ", ".join("0x%X-0x%X" % (s, e - 1) for s, e in runs))
