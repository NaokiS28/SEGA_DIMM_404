# DIMM 4.04 updater for NAOMI

These images run on both NAOMI and NAOMI 2. You can use either **netbooting** or **CF/HDD booting** to load these firmware files.

Flashing can break the DIMM board. If the write fails or the power goes off during it, the board may not load games until its flash chip is rewritten in a chip programmer. Don't use them unless you can recover the chip or accept the risk.

**Don't use this on firmware older than 2.17.** Those versions have a flash bug that can brick the DIMM.

## Steps

You need a **zero-key PIC** on the DIMM board.

1. Check the files against `HASHES.md`.
2. Boot the program:
   - **CF/HDD** (4.01 or newer): Write `FW_Dimm_404_CF_HDD.img` to the whole card or drive with balenaEtcher or `dd`. **Everything on it will be erased.**
   - **Netboot** (Net-DIMM only): Send `FW_Dimm_404.bin` with your usual netbooting tool.
3. `DIMM FIRMWARE UPDATE` appears.
4. Check that `NOW PROGRAM VER` shows your version and `UPDATING TO` shows 4.04.
5. Press **TEST**. **The write starts at once. Don't switch off.**
6. Wait for `SUCCESSFULLY DONE`, then switch off.
7. Boot the updater again. It should say `DIMM FIRMWARE IS UP-TO-DATE`.

## Troubleshooting

| Screen | What to do |
|---|---|
| `DIMM FIRMWARE IS UP-TO-DATE` | The board already has 4.04. Nothing is written |
| `DIMM FIRMWARE VERSION IS TOO OLD OR IT'S NOT SUPPORTED VERSION` | This updater can't update your version |
| `FAILED TO READ DIMM FIRMWARE VERSION` | Switch off, check the DIMM board is seated properly and try again |
| `ABORTED (ERROR OCCURRED)` | The main image may be damaged. Switch off and boot the updater again to check the version. If it won't boot, you may need a chip programmer |

## Changes

This is Sega's own updater (GDS-0042A) with 4.04 in it. None of Sega's code is changed.

- Title and target version changed from 4.01 to 4.04
- Sega's 4.01 firmware replaced with 4.04

Only the main image is written, not the backup. Every changed byte is listed in `Source/updater-naomi/DIFF.txt`.