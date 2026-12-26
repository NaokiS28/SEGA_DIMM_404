# Source

Sega's files are not included as separate inputs. You need your own copies.

## firmware
Builds `TSOP_FW_Dimm404.bin` from the 4.03 chip image (`TSOP_FW_Dimm403.bin`, MD5 `1af4de36360186ea8f45612053cddce2`).

    ./build.sh TSOP_FW_Dimm403.bin TSOP_FW_Dimm404_2001.bin TSOP_FW_Dimm404.bin

The first output has 4.04 in the main half and keeps the July 2001 backup half of the 4.03 image (MD5 `dfd7e22c83094ce778ed2fed8e214d66`). The second is the release image, with 4.03 in the backup half (MD5 `ac5c70d17c538268a5dc273313de2a8d`). The updaters only use the main half, which is the same in both.

- `stubs.s`: CF/IDE boot for Triforce and Chihiro, and the load percentage
- `detect.s`: drive check
- `ataread.s`: CF/IDE reading
- `build404.py`: puts the new code in, checks every pointer it replaces, redoes the checksum

## updater-naomi
Puts the new firmware into Sega's CF-BOX updater GDS-0042A (decrypted program, MD5 `40b894330ad3b0384a5a5ea355bb2847`). None of Sega's code is changed. `DIFF.txt` lists every changed byte.

    python3 updater-naomi/build.py --sega decrypted.BIN --firmware TSOP_FW_Dimm404.bin --out FW_Dimm_404.bin
    python3 ../Tools/mkcard.py FW_Dimm_404.bin --name FWDIMM.BIN --size 64 -o FW_Dimm_404_CF_HDD.img

## updater-triforce
Puts the new firmware into Sega's Triforce Updater GDT-0011 (`TRFBU.BIN`, decrypted, MD5 `5134088e7495d64b10747368df400d5f`). `Updater/TRIFORCE/CHANGES.md` lists every difference.

    python3 updater-triforce/build.py --sega TRFBU.BIN.gcm --firmware TSOP_FW_Dimm404_2001.bin --out out

## updater-chihiro
Puts the new firmware into Sega's updater from GDX-0024A. No Sega program is changed. `DIFF.txt` lists every difference.

| Sega file | MD5 starts with | For |
|---|---|---|
| `FACTORYCHECKXB-512.bin` | `d6912516` | 512 MB DIMM |
| the 1 GB version | `ddcafd09` | 1 GB DIMM |

    python3 updater-chihiro/tools/build.py --sega FACTORYCHECKXB-512.bin --firmware TSOP_FW_Dimm404.bin --out FW_Dimm_404.bin
    python3 ../Tools/mkcard.py FW_Dimm_404.bin --name FWDIMM.BIN --size 64 -o FW_Dimm_404_CF_HDD.img

Give it `TSOP_FW_Dimm403.bin` instead for the 4.03 files.

## What you need
Everything needs Python 3. On Debian/Ubuntu:

- firmware also needs the SH4 tools: `apt install binutils-sh4-linux-gnu`
