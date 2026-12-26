# DIMM 4.04 updater for Chihiro

These images run on a **Type 1 Chihiro** and write firmware 4.04 to its DIMM board.

Flashing can break the DIMM board. If the write fails or the power goes off during it, the board may not load games until its flash chip is rewritten in a chip programmer. Don't use them unless you can recover the chip or accept the risk.

A Chihiro only starts programs signed by Sega. So this is **Sega's own update program with different firmware in it**. That means:

- **There is no warning screen.** Pressing TEST on the update screen starts the write.
- It opens Sega's factory menu, `MASTER MODE`. **Only use `MEDIA FIRM UPDATE`.** Other lines can change the serial number, region, network address or seed of your Chihiro.

Use the file that matches the memory on **your** DIMM board, `FW_Dimm_404_512.bin` or `FW_Dimm_404_1GB.bin`. The other one won't work. It only works by **netboot**, so you need a Net-DIMM or you need to use a NAOMI to boot the updater.

**Type 3 boards are not supported.**

## Steps

You need a **zero-key PIC** on the DIMM board.

1. Check the files against `HASHES.md`.
2. Send either `FW_Dimm_404_512.bin` or `FW_Dimm_404_1GB.bin` with your usual Chihiro netboot tool.
3. `MASTER MODE` appears. The arrow is on `HOST`. **Don't press TEST yet.**
4. Press **SERVICE** to move the arrow down to `MEDIA FIRM UPDATE`, the last line of the left column. Check that the arrow is on that line, then press **TEST**.
5. Check the line `FIRM VERSION`. It must show your version, then `--> 4.04`. I
6. Press **TEST**. **The write starts at once. Don't switch off.**
7. Wait for `STATUS GOOD` and `CHECKING 100%`, then switch off.

If you go past the line, keep pressing SERVICE. The arrow goes through the right column and starts again at the top.

`UP TO DATE` means the board already has this version or a newer one. Nothing is written.

## Troubleshooting

| Screen | What to do |
|---|---|
| Sega's `SYSTEM MENU` instead of `MASTER MODE` | The program didn't start. Nothing was written. Check the file and the memory size |
| `NETWORK BOARD` instead of `DIMM BOARD` | You have a Type 3. Switch off, don't press TEST |
| `FAILED TO OPEN FILE IMAGE` or another file or memory error | Nothing was written. Switch off and load it again |
| `STATUS BAD` | **The main copy may be damaged.** The program has no way to try again. You may need a chip programmer |
| The percentage stops | **Don't switch off.** Keep waiting. If nothing changes for a long time, the flash chip may be stuck and may need a chip programmer |

## Changes

Every Sega program on it is unchanged. Three data files are different:

| File | Change |
|---|---|
| `boot.id` | Starts `FactoryCheckT.xbe` (`MASTER MODE`). Sega's normal start refuses Type 1 boards |
| `Media/main.0317` | Replaced by the new firmware `main.0404` |
| `Media/versions.ini` | Only lists the DIMM firmware to enforce updating the DIMM only |
