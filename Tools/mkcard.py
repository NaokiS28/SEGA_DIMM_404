#!/usr/bin/env python3
"""Make a CF card / hard disk image a Sega DIMM board (firmware with CF support) can boot a game from.

    python3 mkcard.py FZERO.BIN                      writes FZERO.img next to the game
    python3 mkcard.py FZERO.BIN -o card.img
    python3 mkcard.py FZERO.BIN --add GCAMGD.BIN     puts another file on the card too (the DIMM doesn't need it)
    python3 mkcard.py BOOT.iso                       takes the game out of a Sega-style CD-R image by itself
    python3 mkcard.py BOOT.BIN --pad 64              makes the game 64 MB long with a test pattern
    python3 mkcard.py --check card.img               tests an image the way the DIMM reads it, writes nothing

The game must be a plain (decrypted) image, for a zero-key PIC. ABC.BIN is made for you. If your PIC asks
for another name, use --info NAME.BIN. The script only writes an image file, never a drive.
Needs Python 3.8 or newer and nothing else.

What the DIMM wants, and how this image does it:
- FAT16, 8.3 names, an info file (ABC.BIN) with the game's name and two checksums.
- The game must start at sector 631 or lower. Here it starts at 608.
- The DIMM replaces what it read from sector 631 with sector 631 XOR sector K. K depends on the drive's serial
  number. Here every sector K can point at is empty, so 631 stays as it is and the image works on any drive.
  That space is marked as bad in the FAT, so a computer won't put its own files there.
- The DIMM looks up where the file goes on only once per 64 KB. So the game is split once, exactly after 64 KB.
"""
import argparse, os, re, struct, sys, zlib

SEC = 512
PART = 63                       # partition start
FATLEN = 256                    # always the biggest FAT16 table, so the data always starts at the same sector
ROOT = PART + 1 + 2 * FATLEN    # root folder, 512 entries
DATA = ROOT + 32                # 608: first sector of the game
HEAD = 128                      # sectors in the first piece of the game (64 KB)
FREE_END = 65568                # K is at most 0xFFFF + 0x20
KEYED = 631
MB16 = 1 << 24
NAME = re.compile(r"[A-Z0-9_\-]{1,8}(\.[A-Z0-9_\-]{1,3})?")


def short(name):
    name = name.upper()
    if not NAME.fullmatch(name):
        sys.exit(f"'{name}' is not a short 8.3 name such as GAME.BIN")
    return name


def fat_name(name):
    base, _, ext = name.partition(".")
    return (base.ljust(8) + ext.ljust(3)).encode()


def iso_game(path):
    """Sega CD-R image (addressed from sector 0, volume descriptor at 45016): name, offset and size of the game."""
    with open(path, "rb") as f:
        def rd(sector, n):
            f.seek(sector * 2048)
            return f.read(n)
        pvd = rd(45016, 2048)
        if pvd[1:6] != b"CD001":
            return None
        lba, _, size = struct.unpack_from("<3I", pvd, 158)
        d, i, files = rd(lba, size), 0, {}
        while i < len(d) and d[i]:
            files[d[i + 33:i + 33 + d[i + 32]].split(b";")[0]] = (
                struct.unpack_from("<I", d, i + 2)[0] * 2048, struct.unpack_from("<I", d, i + 10)[0])
            i += d[i]
        for off, n in files.values():
            if n == 256:                                    # the info file names the game
                f.seek(off)
                info = f.read(256)
                name = info[0xC0:0xE0].split(b"\0")[0]
                if name in files:
                    off, n = files[name]
                    f.seek(off)
                    crc = 0
                    for b in blocks(f.read, n):
                        crc = zlib.crc32(b, crc)
                    if crc ^ 0xFFFFFFFF != struct.unpack_from("<I", info, 12)[0]:
                        print("WARNING: the game in this disc image doesn't match its checksum. It may be encrypted.")
                    return name.decode("latin1"), off, n
    sys.exit("this is a disc image, but no info file with a game was found in it")


def look(f, start, size):
    """Say what the game looks like and warn about anything the host wouldn't boot."""
    f.seek(start)
    h = f.read(0x440)
    if h[:7] == b"Naomi2 " or h[:6] == b"NAOMI ":
        print("  looks like a NAOMI 2 game" if h[:6] == b"Naomi2" else "  looks like a NAOMI game")
        return
    if h[0x1C:0x20] != b"\xC2\x33\x9F\x3D":
        print("  WARNING: this has no Triforce or NAOMI header. That's normal for a Chihiro game. For the others it")
        print("  isn't in the format the DIMM boots, or it is still encrypted.")
        return
    title = h[0x20:0x60].split(b"\0")[0].decode("ascii", "replace")
    print(f"  looks like a Triforce game: {title}")
    dol, fst, fstlen = struct.unpack_from(">3I", h, 0x420)
    if not 0x2440 <= dol < size or not 0 < fstlen < 1 << 24 or fst + fstlen > size:
        print("  WARNING: its program or file table lies outside the image")
        return
    f.seek(start + fst)
    t = f.read(fstlen)
    n = struct.unpack_from(">I", t, 8)[0]
    if n * 12 > fstlen:
        print("  WARNING: its file table is damaged")
        return
    found = False
    for i in range(1, n):
        w, off, ln = struct.unpack_from(">3I", t, i * 12)
        if w >> 24:
            continue
        name = t[n * 12 + (w & 0xFFFFFF):].split(b"\0")[0]
        if name.lower() == b"boot.id":
            f.seek(start + off)
            found = f.read(4) == b"BTID"
        if off + ln > size:
            print("  WARNING: the image is cut short,", name.decode("latin1"), "isn't all there")
    if not found:
        print("  WARNING: no valid boot.id in it. A Triforce won't start it (is it a GameCube game?)")


def blocks(read, size, step=1 << 20):
    while size:
        b = read(min(step, size))
        if not b:
            sys.exit("the file ended too early")
        size -= len(b)
        yield b


_base = []


def pattern(pos, n):
    """Test data. The big-endian word at address a is (i * 0x9E3779B1) ^ (block * 0x00010001), where block is a / 64 KB
    and i the word's number in that block. It looks random, but a word still tells which block it belongs to."""
    if not _base:
        _base.append(int.from_bytes(struct.pack(">16384I", *(i * 0x9E3779B1 & 0xFFFFFFFF for i in range(16384))), "big"))
        _base.append(int.from_bytes(b"\0\0\0\1" * 16384, "big"))
    out = [(_base[0] ^ _base[1] * (b * 0x10001)).to_bytes(65536, "big") for b in range(pos >> 16, (pos + n + 65535) >> 16)]
    return b"".join(out)[pos & 65535:][:n]


class Game:
    def __init__(self, a):
        self.f = open(a.game, "rb")
        iso = iso_game(a.game)
        self.name, self.start, self.real = iso or (os.path.basename(a.game), 0, os.path.getsize(a.game))
        self.size = max(self.real, a.pad * 1048576)
        print(f"{'found in the disc image: ' if iso else ''}{self.name}, {self.real} bytes"
              + (f", made {self.size} bytes long" if self.size > self.real else ""))
        look(self.f, self.start, self.real)
        self.f.seek(self.start)
        self.pos = 0

    def read(self, n):
        n = min(n, self.size - self.pos)
        b = self.f.read(max(0, min(n, self.real - self.pos)))
        if len(b) < n and self.pos + len(b) >= self.real:
            b += pattern(self.pos + len(b), n - len(b))
        self.pos += len(b)
        return b


def make(a):
    g = Game(a)
    size = g.size
    name, info_name = short(a.name or g.name), short(a.info)
    if size < HEAD * SEC:
        sys.exit("the game image is too small, it must be at least 64 KB")
    extra = [(short(os.path.basename(p)), p) for p in a.add]
    names = [name, info_name] + [n for n, _ in extra]
    if len(set(names)) != len(names):
        sys.exit("two files have the same name on the card")
    out = a.out or os.path.splitext(a.game)[0] + ".img"
    if any(os.path.exists(out) and os.path.samefile(out, p) for p in [a.game] + a.add):
        sys.exit("the output would overwrite an input file")
    if os.path.exists(out) and not a.force:
        sys.exit(f"{out} exists already. Use --force to overwrite it, or -o for another name")

    # cluster size: the smallest that fits FAT16
    others = [256] + [os.path.getsize(p) for _, p in extra]
    for spc in (8, 16, 32, 64):
        first = -(-(FREE_END - DATA) // spc) + 2                # first cluster behind the empty space
        used = lambda n: -(-n // (spc * SEC))
        end = first + used(size - HEAD * SEC) + sum(map(used, others))
        if a.size:
            clusters = (a.size * 1000000 // SEC - DATA) // spc
            if clusters + 2 < end:
                sys.exit(f"doesn't fit in {a.size} MB")
        else:
            clusters = end - 2 + 16
        if clusters <= 65524:
            break
    else:
        sys.exit("too big for FAT16 (2 GB)")
    lba = lambda c: DATA + (c - 2) * spc
    total = clusters * spc + DATA - PART
    table = [0xFFF8, 0xFFFF] + [0] * (FATLEN * 256 - 2)
    head = HEAD // spc
    for c in range(2 + head, first):
        table[c] = 0xFFF7                                       # bad: keeps the empty space empty
    entries = b""
    nxt = first

    def entry(n, start, length):
        stamp = (2026 - 1980) << 9 | 12 << 5 | 24
        return fat_name(n) + struct.pack("<BBBHHHHHHHI", 0x20, 0, 0, 0, stamp, stamp, 0, 0, stamp, start, length)

    def chain(cl):
        for x, y in zip(cl, cl[1:] + [0xFFFF]):
            table[x] = y

    part = out + ".part"
    with open(part, "wb") as o:
        o.truncate((PART + total) * SEC)
        cl = list(range(2, 2 + head)) + list(range(nxt, nxt + used(size - HEAD * SEC)))
        nxt = first + len(cl) - head
        chain(cl)
        entries += entry(name, 2, size)
        crc = 0
        crc16 = None
        o.seek(DATA * SEC)
        done = 0
        while done < size:
            if done == HEAD * SEC:
                o.seek(lba(first) * SEC)
            # stop at 64 KB (the split) and at 16 MB (the first checksum)
            stop = HEAD * SEC if done < HEAD * SEC else MB16 if done < MB16 else size
            b = g.read(min(stop - done, 1 << 20))
            if not b:
                sys.exit("the game image ended too early")
            crc = zlib.crc32(b, crc)
            o.write(b)
            done += len(b)
            if done == MB16:
                crc16 = crc
        crc16 = crc if crc16 is None else crc16
        info = bytearray(256)
        struct.pack_into("<2I", info, 8, crc16 ^ 0xFFFFFFFF, crc ^ 0xFFFFFFFF)
        info[0x13] = 0xFF
        info[0xA0] = 0x5C
        info[0xC0:0xC0 + len(name)] = name.encode()
        for n, p in [(info_name, None)] + extra:
            data = bytes(info) if p is None else open(p, "rb").read()
            k = used(len(data))
            entries += entry(n, nxt if k else 0, len(data))
            if k:
                chain(list(range(nxt, nxt + k)))
                o.seek(lba(nxt) * SEC)
                o.write(data)
            nxt += k

        def chs(s):
            c, h, s = s // 16065, s // 63 % 255, s % 63 + 1
            return bytes((254, 255, 255)) if c > 1023 else bytes((h, s | c >> 2 & 0xC0, c & 255))
        mbr = bytearray(SEC)
        mbr[0x1BE:0x1CE] = b"\0" + chs(PART) + b"\x06" + chs(PART + total - 1) + struct.pack("<2I", PART, total)
        mbr[510:] = b"\x55\xAA"
        boot = bytearray(SEC)
        boot[:11] = b"\xEB\x3C\x90MSDOS5.0"
        struct.pack_into("<HBHBHHBHHHII", boot, 11, SEC, spc, 1, 2, 512, total if total < 65536 else 0, 0xF8,
                         FATLEN, 63, 255, PART, 0 if total < 65536 else total)
        boot[36:62] = b"\x80\0\x29" + struct.pack("<I", crc) + b"NO NAME    FAT16   "
        boot[510:] = b"\x55\xAA"
        o.seek(0)
        o.write(mbr)
        o.seek(PART * SEC)
        o.write(boot + struct.pack("<%dH" % len(table), *table) * 2 + entries)
    if not check(part, info_name, None):
        sys.exit(f"the image didn't pass its own test, left as {part}")
    os.replace(part, out)
    print(f"wrote {out}, {(PART + total) * SEC} bytes. The card must be at least that big.")


def check(path, info_name, word):
    """Read the image like the DIMM does."""
    f = open(path, "rb")
    print("checking the card image:")

    def rd(l, n=1):
        f.seek(l * SEC)
        return f.read(n * SEC)
    bad = []
    m = rd(0)
    p = 0 if m[0x36:0x3B] == b"FAT16" else next(
        (struct.unpack_from("<I", m, i + 8)[0] for i in (0x1BE, 0x1CE, 0x1DE, 0x1EE) if m[i + 4] in (6, 14)), None)
    if p is None or rd(p)[0x36:0x3B] != b"FAT16":
        print("FAIL: no FAT16 partition")
        return False
    b = rd(p)
    spc, rsv, nf, nroot = struct.unpack_from("<BHBH", b, 13)
    spf = struct.unpack_from("<H", b, 22)[0]
    root = p + rsv + nf * spf
    data = root + nroot * 32 // SEC
    table = struct.unpack("<%dH" % (spf * 256), rd(p + rsv, spf))
    d = rd(root, data - root)
    files = {}
    for i in range(0, len(d), 32):
        if d[i] == 0:
            break
        if d[i] != 0xE5 and not d[i + 11] & 0x18:
            files[bytes(d[i:i + 11])] = struct.unpack_from("<HI", d, i + 26)

    def read(entry):                    # 64 KB at a time, straight on, like the DIMM
        c, left = entry
        while left > 0:
            yield rd(data + (c - 2) * spc, HEAD)[:left]
            left -= HEAD * SEC
            for _ in range(HEAD // spc):
                if left > 0:
                    c = table[c]
            if left > 0 and not 2 <= c < 0xFFF0:
                yield b""
                return
    e = files.get(fat_name(info_name))
    if not e or e[1] != 256:
        print(f"FAIL: {info_name} is missing or not 256 bytes")
        return False
    info = b"".join(read(e))
    game = (info[0xA0:0xC0].split(b"\0")[0] + info[0xC0:0xE0].split(b"\0")[0]).decode("latin1").strip("\\")
    if "\\" in game:
        print("this check can't look in folders:", game)
        return False
    g = files.get(fat_name(game))
    if not g:
        print(f"FAIL: {info_name} names {game}, which isn't on the card")
        return False
    start = data + (g[0] - 2) * spc
    if start > KEYED:
        print(f"FAIL: {game} starts at sector {start}, the limit is {KEYED} (Error 26)")
        return False
    if word is None:                    # any drive
        if rd(736, FREE_END - 736).strip(b"\0") or rd(32).strip(b"\0"):
            bad.append("the key sectors aren't empty, so this image is for one drive only. Give --word18")
        key = bytes(SEC)
    else:
        key = rd(word + 0x20)
    fixed = bytes(x ^ y for x, y in zip(rd(KEYED), key))
    at = (KEYED - start) * SEC
    crc = done = 0
    crc16 = None
    for b in read(g):
        if done <= at < done + len(b):
            b = b[:at - done] + fixed + b[at - done + SEC:]
        done += len(b)
        crc = zlib.crc32(b, crc)
        if done == MB16:
            crc16 = crc
    crc16 = crc if crc16 is None else crc16
    want = struct.unpack_from("<2I", info, 8)
    got = (crc16 ^ 0xFFFFFFFF, crc ^ 0xFFFFFFFF)
    if done != g[1]:
        bad.append("the game file is cut short")
    for t, x, y in zip(("first 16 MB", "whole game "), want, got):
        print(f"{t}  {info_name} {x:08X}  card {y:08X}  {'ok' if x == y else 'WRONG (Error 21)'}")
        if x != y:
            bad.append(f"checksum of the {t.strip()}")
    print(f"{game} starts at sector {start}")
    print("PASS: the DIMM should accept this image" if not bad else "FAIL: " + "; ".join(bad))
    return not bad


p = argparse.ArgumentParser(description="Make or check a CF/HDD image for a Sega DIMM board")
p.add_argument("game", nargs="?", help="plain game image")
p.add_argument("-o", "--out", help="image file to write, default: the game's name with .img")
p.add_argument("--name", help="game's name on the card, if the file name isn't a short one")
p.add_argument("--info", default="ABC.BIN", help="info file name your PIC asks for (default ABC.BIN)")
p.add_argument("--add", action="append", default=[], metavar="FILE", help="another file for the card")
p.add_argument("--size", type=int, metavar="MB", help="card size in MB (default: as small as possible)")
p.add_argument("--pad", type=int, default=0, metavar="MB", help="make the game at least this long, for load tests")
p.add_argument("--force", action="store_true", help="overwrite an existing image file")
p.add_argument("--check", metavar="IMG", help="test an existing image")
p.add_argument("--word18", type=lambda s: int(s, 0), help="with --check, for an image keyed to one drive: its IDENTIFY word 18")
a = p.parse_args()
if a.check:
    sys.exit(not check(a.check, short(a.info), a.word18))
if not a.game:
    p.error("give a game image, or --check IMAGE")
make(a)
