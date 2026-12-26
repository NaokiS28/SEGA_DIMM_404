#!/usr/bin/env python3
"""Make a CD-R image that a Type 1 Triforce or Chihiro with DIMM firmware 4.04 can load a game from.

    python3 mkcdr.py FZERO.BIN                  writes FZERO.iso next to the game
    python3 mkcdr.py FZERO.BIN -o disc.iso

The game must be a plain (decrypted) image, for a zero-key PIC. If your PIC asks for another info file than
ABC.BIN, use --info NAME.BIN. The same disc layout is used for both systems. For NAOMI use NaoIso.
Needs Python 3.8 or newer and nothing else.

What the DIMM wants, and how this image does it (the layout is NaoIso's):
- The disc's header is at sector 45000, where a GD-ROM has it. Everything before it is empty.
- The info file (ABC.BIN) names the game and has two checksums: the first 16 MB and the whole game.
- A marker file must be there, GCAMGD.BIN on a Triforce and XBAMGD.BIN on a Chihiro, or you get Error 24.
  The DIMM checks its first 16 bytes and that the checksum over the whole file comes out as 0.
  Both are made here, so you don't need the files from a real disc.
"""
import argparse, os, re, struct, sys, time, zlib

SEC = 2048
HEADER = 45000                  # the DIMM reads the volume descriptor at 45000 + 16
COPY = 45150                    # NaoIso's second copy of the header. The addresses in both point here
FILES = COPY + 32
TAIL = 150                      # empty sectors after the last file
CDR80 = 359849                  # sectors on an 80 minute CD-R
MB16 = 1 << 24
MARKERS = {"GCAMGD.BIN": "462a042d1b4419597923380d59480515",
           "XBAMGD.BIN": "3f284337197668666a5e5e182c61451b"}
NAME = re.compile(r"[A-Z0-9_\-]{1,8}(\.[A-Z0-9_\-]{1,3})?")


def short(name):
    name = name.upper()
    if not NAME.fullmatch(name):
        sys.exit(f"'{name}' is not a short 8.3 name such as GAME.BIN. Rename it, or use --name")
    return name


def sectors(n):
    return -(-n // SEC)


def both(fmt, v):
    return struct.pack("<" + fmt, v) + struct.pack(">" + fmt, v)


def marker(first):
    d = bytes.fromhex(first).ljust(SEC - 4, b"\0")
    return d + struct.pack("<I", zlib.crc32(d) ^ 0xFFFFFFFF)


def record(name, lba, size, folder=False):
    t = time.gmtime()
    r = both("I", lba) + both("I", size) + bytes((t[0] - 1900, *t[1:5], min(t[5], 59), 0, 2 if folder else 0, 0, 0))
    r += both("H", 1) + bytes((len(name),)) + name
    r += b"\0" * (len(r) % 2)
    return bytes((len(r) + 2, 0)) + r


def header(files, end):
    """32 sectors: 16 empty, volume descriptor, terminator, two path tables, root folder."""
    lpt, mpt, root = COPY + 18, COPY + 19, COPY + 20
    folder = record(b"\0", root, SEC, True) + record(b"\1", root, SEC, True)
    for name, (lba, size) in sorted(files.items()):
        folder += record(name.encode() + b";1", lba, size)
    now = time.strftime("%Y%m%d%H%M%S00", time.gmtime()).encode() + b"\0"
    v = bytearray(SEC)
    v[:7] = b"\1CD001\1"
    v[8:72] = b"SEGA SEGAKATANA".ljust(32) + b"DIMM_GAME".ljust(32)
    v[80:88] = both("I", end)
    v[120:132] = both("H", 1) + both("H", 1) + both("H", SEC)
    v[132:140] = both("I", 10)
    struct.pack_into("<I", v, 140, lpt)
    struct.pack_into(">I", v, 148, mpt)
    v[156:190] = record(b"\0", root, SEC, True)
    v[190:813] = b" " * 623
    v[813:882] = now * 2 + (b"0" * 16 + b"\0") * 2 + b"\1"
    path = b"".join(struct.pack(e + "BBIHH", 1, 0, root, 1, 0).ljust(SEC, b"\0") for e in "<>")
    return (bytes(16 * SEC) + v + b"\xFFCD001\1".ljust(SEC, b"\0") + path + folder.ljust(SEC, b"\0")).ljust(32 * SEC, b"\0")


def look(f, size):
    """Say what the game looks like."""
    f.seek(0)
    h = f.read(0x60)
    if h[:5] == b"NAOMI" or h[:6] == b"Naomi2":
        sys.exit("this is a NAOMI game. Use NaoIso for those")
    if h[0x1C:0x20] == b"\xC2\x33\x9F\x3D":
        print("looks like a Triforce game:", h[0x20:0x60].split(b"\0")[0].decode("ascii", "replace"))
    elif h[:4] == b"FATX":
        print("looks like a Chihiro game")
    else:
        print("WARNING: this doesn't look like a Triforce or Chihiro game. It may still be encrypted.")
    if size > 512 << 20:
        print("Note: this game needs a DIMM board with 1 GB of memory.")


def checksums(f, start, size):
    f.seek(start)
    crc = done = 0
    crc16 = None
    while done < size:
        b = f.read(min(1 << 20, size - done))
        if not b:
            sys.exit("the file ended too early")
        crc = zlib.crc32(b, crc)
        done += len(b)
        if done == MB16:
            crc16 = crc
        yield b
    crc16 = crc if crc16 is None else crc16
    yield crc16 ^ 0xFFFFFFFF, crc ^ 0xFFFFFFFF


def check(path, info_name):
    """Read the image back like the DIMM does."""
    with open(path, "rb") as f:
        def rd(lba, n):
            f.seek(lba * SEC)
            return f.read(n)
        v = rd(HEADER + 16, SEC)
        assert v[1:6] == b"CD001"
        lba, size = struct.unpack_from("<I4xI", v, 158)
        d, i, files = rd(lba, size), 0, {}
        while d[i]:
            files[d[i + 33:i + 33 + d[i + 32]].split(b";")[0].decode()] = struct.unpack_from("<I4xI", d, i + 2)
            i += d[i]
        for name, first in MARKERS.items():
            m = rd(*files[name])
            assert m[:16].hex() == first and zlib.crc32(m) == 0xFFFFFFFF
        info = rd(*files[info_name])
        lba, size = files[info[0xC0:0xE0].split(b"\0")[0].decode()]
        for got in checksums(f, lba * SEC, size):
            pass
        assert got == struct.unpack_from("<2I", info, 8)


p = argparse.ArgumentParser(description="Make a CD-R image of a game for a Type 1 Triforce or Chihiro")
p.add_argument("game", help="plain (decrypted) game image")
p.add_argument("-o", "--out", help="image file to write, default: the game's name with .iso")
p.add_argument("--name", help="game's name on the disc, if the file name isn't a short one")
p.add_argument("--info", default="ABC.BIN", help="info file name your PIC asks for (default ABC.BIN)")
p.add_argument("--force", action="store_true", help="overwrite an existing image file")
a = p.parse_args()

name, info_name = short(a.name or os.path.basename(a.game)), short(a.info)
if len({name, info_name, *MARKERS}) != 4:
    sys.exit("two files have the same name on the disc")
out = a.out or os.path.splitext(a.game)[0] + ".iso"
if os.path.exists(out):
    if os.path.samefile(out, a.game):
        sys.exit("the output would overwrite the game")
    if not a.force:
        sys.exit(f"{out} exists already. Use --force to overwrite it, or -o for another name")

with open(a.game, "rb") as g:
    size = os.path.getsize(a.game)
    look(g, size)
    files, lba = {}, FILES
    for n, s in [(info_name, 256)] + [(m, SEC) for m in MARKERS] + [(name, size)]:
        files[n] = (lba, s)
        lba += sectors(s)
    end = lba + TAIL
    if end > CDR80:
        sys.exit(f"too big: {(end - CDR80) * SEC / 1e6:.0f} MB more than fits on an 80 minute CD-R")
    part = out + ".part"
    with open(part, "wb") as o:
        o.truncate(end * SEC)
        o.seek(files[name][0] * SEC)
        for b in checksums(g, 0, size):
            if isinstance(b, bytes):
                o.write(b)
        info = bytearray(256)
        struct.pack_into("<2I", info, 8, *b)
        info[0x14] = 0xFF                       # skip the GD-ROM position check while the game runs
        info[0xA0] = 0x5C
        info[0xC0:0xC0 + len(name)] = name.encode()
        for n, d in [(info_name, info)] + [(m, marker(x)) for m, x in MARKERS.items()]:
            o.seek(files[n][0] * SEC)
            o.write(d)
        h = header(files, end)
        for at in (HEADER, COPY):
            o.seek(at * SEC)
            o.write(h)
check(part, info_name)
os.replace(part, out)
print(f"wrote {out}, {end} sectors ({end / 4500:.0f} minutes). Read back OK.")
