#!/bin/bash
# Builds the 2 MB 4.04 flash image. Usage: ./build.sh TSOP_FW_Dimm403.bin OUT_2001_BACKUP.bin [OUT_403_BACKUP.bin]
# Needs binutils for SH4 (Debian/Ubuntu: apt install binutils-sh4-linux-gnu) and Python 3.
set -e
[ $# = 2 ] || [ $# = 3 ] || { sed -n 2,3p "$0"; exit 1; }
IN=$(realpath "$1"); OUT=$(realpath -m "$2"); OUT3=${3:+$(realpath -m "$3")}; S=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; cd "$T"
P=sh4-linux-gnu
$P-as -little -o stubs.o "$S/stubs.s"; $P-ld -EL -T "$S/link.ld" -o stubs.elf stubs.o
for s in a b c p1 p2 p4 p5; do $P-objcopy -O binary -j .$s stubs.elf $s.bin; done
$P-nm stubs.elf > syms.txt
for f in detect ataread; do $P-as -little -o $f.o "$S/$f.s"; $P-objcopy -O binary -j .text $f.o $f.bin; done
python3 "$S/build404.py" "$IN" "$OUT"
if [ -n "$OUT3" ]; then   # backup half = the main half of 4.03, main half = 4.04
  { tail -c 1048576 "$IN"; tail -c 1048576 "$OUT"; } > "$OUT3"; md5sum "$OUT3"
fi
