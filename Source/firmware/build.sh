#!/bin/bash
# Builds the 2 MB flash image of DIMM firmware 4.04.
#
# Usage: ./build.sh TSOP_FW_Dimm403.bin OUT_2001_BACKUP.bin [OUT_403_BACKUP.bin]
#
#   TSOP_FW_Dimm403.bin  the 4.03 flash image to start from
#   OUT_2001_BACKUP.bin  4.04 in the main half, backup half left as it was
#   OUT_403_BACKUP.bin   4.04 in the main half, 4.03 in the backup half
#
# Needs Python 3 and binutils for SH-4
# (Debian/Ubuntu: apt install binutils-sh4-linux-gnu).
set -e

if [ $# -lt 2 ] || [ $# -gt 3 ]; then
    sed -n '2,11s/^# \{0,1\}//p' "$0"
    exit 1
fi

SOURCE=$(cd "$(dirname "$0")" && pwd)
IN=$(realpath "$1")
OUT_2001=$(realpath -m "$2")
OUT_403=${3:+$(realpath -m "$3")}

AS="sh4-linux-gnu-as -little -I $SOURCE"
LD="sh4-linux-gnu-ld -EL"
OBJCOPY="sh4-linux-gnu-objcopy -O binary"
NM=sh4-linux-gnu-nm
HALF=1048576        # the flash holds two 1 MB halves: backup first, then main

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

# cfboot.s: one file of machine code for each section in link.ld
$AS -o cfboot.o "$SOURCE/cfboot.s"
$LD -T "$SOURCE/link.ld" -o cfboot.elf cfboot.o
for section in drive_task loader skip_gd_part skip_notify health skip_disc_type skip_same_disc; do
    $OBJCOPY -j .$section cfboot.elf $section.bin
done
$NM cfboot.elf > symbols.txt     # build404.py looks up the function addresses here

# detect.s and ataread.s: each replaces one Sega function
for name in detect ataread; do
    $AS -o $name.o "$SOURCE/$name.s"
    $OBJCOPY -j .text $name.o $name.bin
done

python3 "$SOURCE/build404.py" "$IN" "$OUT_2001"

if [ -n "$OUT_403" ]; then
    { tail -c $HALF "$IN"; tail -c $HALF "$OUT_2001"; } > "$OUT_403"
    md5sum "$OUT_403"
fi
