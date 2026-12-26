# DIMM 4.04 updater for Triforce

This is Sega's own Triforce Updater (GDT-0011) with firmware 4.04 in it. It runs on a **Type 1 Triforce** and only updates the DIMM board. `CHANGES.md` lists everything that differs from Sega's disc.

Flashing can break the DIMM board. If the write fails or the power goes off during it, the board may not load games until its flash chip is rewritten in a chip programmer. Don't use it unless you can recover the chip or accept the risk. It only works by **netboot**, so you need a Net-DIMM or you need to use a NAOMI to boot the updater.

**Do not use on a Type 3 board.** 

## Steps

You need a **zero-key PIC** on the DIMM board.

1. Check the file against `HASHES.md`.
2. Send `FW_Dimm_404.gcm` with your usual Triforce netboot tool.
3. The screen shows `NAOMI DIMM FIRM UPDATE`. That is Sega's name for it and is correct on a Triforce. Check that `NOW` shows the version you expect and `UPDATE` shows 4.04.
4. **The next press of TEST starts writing immediately.** If you don't want to go on, switch off now.
5. Press TEST. **Don't switch off while it writes.**
6. Wait for `STATUS GOOD` and `COMPLETED`. After a few seconds it says `PLEASE TURN OFF THE POWER`. Switch off.

## Troubleshooting

| Screen | What it means |
|---|---|
| `CHECK` stays on screen | The DIMM board isn't answering. Nothing was written. Switch off |
| `COMPLETED` without a percentage first | Nothing was written. The board already has 4.04 or newer, or isn't a Type 1 |
| `FAILED` | The main copy may be damaged. There is no way to try again from this screen. Switching off may leave a board that needs a chip programmer |

This program can't go back to 4.03. Use a chip programmer for that.

## Changes to Sega's disc

Original: Sega Triforce Updater GDT-0011, `TRFBU.BIN` decrypted, MD5 `5134088e7495d64b10747368df400d5f`.
Changed file: `FW_Dimm_404.gcm`, MD5 `22ce5a1a702493aafbc904791d02e536`. The build script checks that every other byte is the same.

| Offset in the file | Bytes | What | Sega | Here |
|---|---|---|---|---|
| `0x0717BC` | 4 | `main.dol`, address `0x8005C7BC`: first screen | `8008EEC4` (SegaBoot update) | `8008EE98` (Sega's "CHECK" screen) |
| `0x0717C0` | 4 | `main.dol`, address `0x8005C7C0`: what follows it | `8005C7B0` (end screen) | `8005C75C` (Sega's DIMM update, then end screen) |
| `0x0717C4` | 4 | `main.dol`, address `0x8005C7C4`: the same for the check's other answer | `8005C7B0` | `8005C75C` |
| `0x079851` | 9 | File table: file name | `main.0317` | `main.0404` |
| `0x0C483C` | 1,048,576 | The DIMM firmware file | 3.17, MD5 `5683f7223f8c4c603addce81d8902cb2` | 4.04 main half, MD5 `1ce43c9e72b6a18f02fbd33884bcd28e` |
| `0x6EDE89` | 43 | `versions.ini`, `[Dimm]` part | `0x0317`, `/main.0317` | `0x0404`, `/main.0404` |

The three addresses are data: a table that says which screen comes next. No program instructions are changed and no code is added.

Why "CHECK" comes first: the DIMM screen reads the board type as soon as it opens. Opened first, it does that too early and skips itself. The CHECK screen waits until the DIMM board is ready.

Sega's SegaBoot, base board and network files are still on the disc, but the program no longer goes to their screens.
