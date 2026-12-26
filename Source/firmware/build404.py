#!/usr/bin/env python3
"""Build DIMM firmware 4.04 (CF/HDD boot on Triforce/Chihiro) from the public 4.03 chip image + assembled stubs.
usage: build404.py <TSOP_FW_Dimm403.bin> <out.bin>   (build.sh runs it in the folder with the assembled code)"""
import struct, sys, zlib, hashlib
src, out = sys.argv[1:3]
img = bytearray(open(src, 'rb').read()); assert len(img) == 0x200000
HI = 0x100000; BASE = 0x0C080000
def off(a): return HI + a - BASE
assert hashlib.md5(img).hexdigest() == '1af4de36360186ea8f45612053cddce2', 'give the 4.03 TSOP_FW_Dimm403.bin'
assert img[off(0x0C096E35)] == 0x8D
img[off(0x0C096E35)] = 0xA0     # IsCdr: BT/S -> BRA, a CD-R is not refused with error 24
syms = {}
for line in open('syms.txt'):
    v, t, n = line.split(); syms[n] = int(v, 16)
# where each stub section goes, and how big the free space there is
SECT = {'a': (0x0C092720, 0x100, 'dead'), 'b': (0x0C0930A0, 0xC0, 'dead'),
        'p1': (0x0C091304, 28, 'pad'), 'p2': (0x0C09A400, 32, 'pad'),
        'p4': (0x0C090AE4, 28, 'pad'), 'p5': (0x0C091BE4, 28, 'pad')}
for s, (addr, size, kind) in SECT.items():
    data = open(s + '.bin', 'rb').read(); assert len(data) <= size, (s, len(data))
    if kind == 'pad':  # must be NOP padding only, and nothing may point into it
        assert img[off(addr):off(addr)+size] == b'\x09\x00' * (size // 2), s
    hi = bytes(img[HI:])
    for a in range(addr, addr + size, 2):
        assert hi.find(struct.pack('<I', a)) < 0 or kind == 'dead', (s, hex(a))
    img[off(addr):off(addr)+len(data)] = data
def lit(a, old, new):
    cur = struct.unpack('<I', img[off(a):off(a)+4])[0]
    assert cur == old, (hex(a), hex(cur))
    img[off(a):off(a)+4] = struct.pack('<I', new)
lit(0x0C0823A4, 0x0C082800, syms['S_boot'])     # Triforce/Chihiro boot task entry
lit(0x0C094F5C, 0x0C0A8160, syms['S_detect'])   # drive task: DetectDevice call
lit(0x0C094F70, 0x0C094F80, syms['S_gdmain'])   # drive task: ngsGdMain call
lit(0x0C09C310, 0x0C091AC0, syms['S_gdinit'])   # Triforce loader step 0: GD driver init call
lit(0x0C09C33C, 0x0C091FA0, syms['S_ready'])    # Triforce loader step 0: IdeReady call
lit(0x0C09C9A0, 0x0C091D00, syms['H_start'])    # loader load step: back to the start of the file
lit(0x0C09C9A8, 0x0C091D40, syms['H_read'])     # loader load step: read 64 KB
lit(0x0C095624, 0x0C0940A0, syms['H_notify'])   # ngs state 0: NAOMI-host notify call
lit(0x0C095C20, 0x0C0940A0, syms['H_notify'])   # ngs load step: NAOMI-host notify call
lit(0x0C09C8A4, 0x0C097040, syms['H_health'])   # loader CRC step: GD health check
lit(0x0C09CB54, 0x0C097040, syms['H_health'])   # loader done step: GD health check
lit(0x0C09CB64, 0x0C096CA0, syms['H_iscdr'])    # loader done step: IsCdr
lit(0x0C09CB68, 0x0C096FA0, syms['H_6fa0'])     # loader done step: second disc check
assert img[off(0x0C12979E):off(0x0C12979E)+2] == b'\x03\x04'
img[off(0x0C12979E):off(0x0C12979E)+2] = b'\x04\x04'   # version word 0x0403 -> 0x0404
# separate change: AtaReadData rewritten in place (ataread.s)
if '--no-read' not in sys.argv:
    r = open('ataread.bin', 'rb').read(); A, E = 0x0C0A77C0, 0x0C0A78C0; assert len(r) <= E - A, len(r)
    for i in range(HI, HI + 0x100000, 2):
        assert not A < struct.unpack_from('<I', img, i)[0] < E if i + 4 <= HI + 0x100000 else True, hex(i)
    img[off(A):off(E)] = r + b'\x09\x00' * ((E - A - len(r)) // 2)
# DetectDevice rewritten in place (detect.s): interrupt-safe drive check
d = open('detect.bin', 'rb').read(); A, E = 0x0C0A8160, 0x0C0A8220; assert len(d) <= E - A
for i in range(HI, HI + 0x100000, 4):
    v = struct.unpack_from('<I', img, i)[0]; assert not A < v < E or i == off(0x0C094F70), hex(v)
img[off(A):off(E)] = d + b'\x09\x00' * ((E - A - len(d)) // 2)
C = 0x0C0A81F0; c = open('c.bin', 'rb').read(); assert A + len(d) <= C and C + len(c) <= E and syms['S_gdmain'] == C
img[off(C):off(C)+len(c)] = c   # S_gdmain, behind the drive check
# CRC trailer: CRC-32 seed FFFFFFFF, no final xor, little-endian at the end; whole hi half CRCs to 0
raw = zlib.crc32(bytes(img[HI:HI+0xFFFFC])) ^ 0xFFFFFFFF
img[HI+0xFFFFC:HI+0x100000] = struct.pack('<I', raw)
assert zlib.crc32(bytes(img[HI:])) ^ 0xFFFFFFFF == 0
assert zlib.crc32(bytes(img[:HI])) ^ 0xFFFFFFFF == 0
open(out, 'wb').write(img)
print(out, hashlib.md5(img).hexdigest())
