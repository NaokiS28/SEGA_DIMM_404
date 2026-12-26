# Sega DIMM 4.04!

*"4.04???"* - As many of you know, DIMM firmware 4.01 was released by Sega to add CF reading support to replace the aging GD-ROM drives which were no longer being manufactured, but this was tied to a specific vendor of CF card as a way to keep users from making their own CF cards. 4.02 was a community patch which removed the vendor check, whilst 4.03 added CD-R booting support. However, these only worked on the NAOMI and NAOMI 2, so Triforce Type 1 and Chihiro Type 1 users were out of luck. 4.04 enables both **CF and CD-R booting** on both the Triforce Type 1 and Chihiro Type 1. By the way of CF cards being used in IDE mode, it does also allow using SSDs and HDDs, but not all drives or cards are usable, quite a few of my CF cards did not work so YMMV.

This patch is **only** beneficial for Triforce and Chihiros, and only the Type 1 models. There is no appreciable benefit to using 4.04 on a NAOMI. It does not apply to Type 3s at all.

*What prevented it?* - Sega, presumably. There is no technical reason why this couldn't have been done, but it is my assumption that the Type 1s were only a stopgap and only used in a few games, such that when they made the CF and CD-R firmware, they only tested and/or implemented it on the NAOMI side of the firmware. The DIMM firmware has two different boot paths depending on whether it is in a NAOMI or Triforce/Chihiro, and the boot process differs a little depending on the system it is in. This patch reuses most of Sega's NAOMI path code for loading on the Type 1s, plus a couple of patches for reliability.

Specifically:
* When the DIMM detects it is in the Triforce/Chihiro, it will now check for a CF card at boot. If none is detected, it will use the normal boot path.
* If there is a CF card, it will use the CF card branch with a flag to note it is in a Triforce/Chihiro - This is because the DIMM sends status updates to the NAOMI slightly differently.
* If there is no CF card, it will use the normal GD-ROM boot path. This has been patched to allow CD-R booting. Originally it wanted to see GCAMGD.BIN or XBAMGD.BIN at sector 548714 or higher, which is physically impossible on a CD as an 80 minute disc ends at around sector 360000 - This was a security measure by Sega to prevent burning of CDs. 4.03 removed the checks for the disc being a real GD-ROM, but not the check on the position of these files, so CD-R booting was impossible on the Type 1s.
* The load percentage is shown while loading from CF, the same as it is for a GD-ROM.
* It will report 4.04 on the system information screen.

Two of Sega's drive functions were also changed. These are used on the NAOMI too:
* **CF/IDE read (replaced):** Sega's version only checked that the drive had data ready before the first sector, and could wait forever if the drive stalled. It now checks before every sector, has a time limit and will try a failed read up to three times.
* **Drive check at boot (small change):** The drive's interrupt handler is now connected before the drive self-test is sent. On the Type 1s, the self-test could trigger an interrupt before anything was there to handle it.

## AI Disclaimer
AI was used throughout the process of this and has been used to implement the patches. I have inspected the code changes it made to make sure they were sane, and it has all been tested in custom builds of MAME (using USE_FULL_EMULATION) and Dolphin. I also tested it fully on my own hardware before making this release. It was specifically directed to make only small changes and to use only original Sega code within the firmware where possible - so most of the heavy lifting is Sega's original code. 

Every file in this repo has been reviewed by a human and/or tested on hardware before release. 

Needless to say, this wouldn't have been possible without the hard work of others before, including but not limited to **mathieulh**, **ElSemi**, **MetalliC**, **idc** and others who have put in significant work and time into DIMM firmware research and hacking. I do not claim the work as my own nor ask for the same credit because of the AI usage involved, but I felt the patch was worth sharing regardless.

## Applying firmware
> **⚠️ USE AT YOUR OWN RISK ⚠️**
> This was tested and it is working on my Triforce and Chihiro, however there are no guarantees that this will work for you. 
> Flashing your DIMM carries an inherent risk of bricking your DIMM board or making it unusable in a Triforce or Chihiro. You might be able to use a NAOMI to fix it, but it may require removal of the flash chip to repair.
> On a failed update, your DIMM will revert to the backup image. **This can result in you being locked out of booting options.** Sega's updaters do not update the backup image.

The patch is available in four forms:
* Full 2MB flash image (`TSOP_flash`) - It has 4.04 in the main image and 4.03 in the backup image. *Not recommended for most as requires desoldering the flash chip and flashing the firmware to it.*
* NAOMI update image (`Updater/NAOMI`) - Sega's original "Update for CF-BOX" updater, just with the 4.04 main image. Only patched to show the firmware version, the target version and the main firmware blob.
* Chihiro update image (`Updater/CHIHIRO`) - Uses Sega's signed "Update for CF-BOX" updater, required since the Chihiro will only boot Sega signed images. Flashes 4.04 to main image only, does not update other firmware versions. Patched to boot to FactoryCheckT.xbe instead of FactoryCheckU.xbe. There are separate files for 512MB and 1GB DIMMs and they are not interchangeable.
* Triforce update image (`Updater/TRIFORCE`) - Sega's original 3.17 "Triforce Updater" (GDT-0011), patched by 12 bytes to enable DIMM updating. Flashes 4.04 to main image only, does not update other firmware versions.

There is also `Tools` with `mkcard.py` for making CF/HDD images and `mkcdr.py` for making CD-R images of your games, and `Source` with the source of the patches and updaters. Before you flash anything, check your files against `HASHES.md`.

Using the NAOMI updater is mostly for convenience, since this will also update **non-Net DIMMs** too. On Chihiro or Triforce, **you need to NetBoot**, so you need a Net-DIMM with firmware 3.12 or newer. Without one, use the NAOMI updater or the full flash image. On NAOMI, you can use any boot method supported by your current firmware revision to update the DIMM:
* Pre 2.17 - ⚠️  Do not use updaters! ⚠️  There is a flash bug and using the updater on this version can **brick** your DIMM.
* 2.17+ - Need to use a GD-ROM to update to at least 3.17.
* 3.xx - Can probably NetBoot the updater.
* 4.0x - Flash the updater to a CF card or NetBoot. 4.01 may refuse CF cards that aren't Sega's.

You also need a **zero-key PIC** on the DIMM board, whichever system you use.

Once booted, follow on-screen instructions to update the DIMM. **DO NOT POWER OFF** before confirmation the flashing is finished or you risk bricking your DIMM. After flashing, go into the test menu and under System Information (or DIMM test on NAOMI), you should see version 4.04.

### NAOMI updater
1. For CF or an IDE drive, write `FW_Dimm_404_CF_HDD.img` to the card or drive with an image writer such as balenaEtcher or `dd`. Copying the file onto the card doesn't work. It needs 64MB or more and **everything on it will be erased**. To NetBoot, send `FW_Dimm_404.bin` instead.
2. Boot it. `DIMM FIRMWARE UPDATE` appears. Check that `NOW PROGRAM VER` shows the version you expect and `UPDATING TO` shows 4.04.
3. Press TEST. **The write starts at once, with no other question.**
4. Wait for `SUCCESSFULLY DONE`, then switch off.
5. Boot the updater again. A green `DIMM FIRMWARE IS UP-TO-DATE` screen means 4.04 is running. You can now move the DIMM to your Triforce or Chihiro.

If it shows `ABORTED`, the main image may be damaged and there is no way to try again without a restart. The updater can't go back to 4.03 or write 4.04 a second time.

### Triforce and Chihiro updaters
The steps are in `Updater/TRIFORCE/README.md` and `Updater/CHIHIRO/README.md`. Read them first:
* Neither one has a warning screen. **Pressing TEST on the update screen starts the write.**
* The Chihiro one opens Sega's factory menu. **Only use `MEDIA FIRM UPDATE`**, as other lines can change your serial number, region or seed.

### Full flash image
Write `TSOP_flash/TSOP_FW_Dimm404.bin` to the 2MB flash chip. **Backup the original firmware first and keep that file.** If something does not work, you can flash this image back to return to your original firmware.

If the main image is ever damaged, the DIMM starts the 4.03 backup instead:
* On a NAOMI, 4.03 can still boot CF, IDE drives and GD-ROM, so you can run the NAOMI updater to put 4.04 back.
* On a Triforce or Chihiro, 4.03 can only boot from GD-ROM or NetBoot.

This is the only one of the four that gives you the 4.03 backup. The backup already on your board may be an old version with no CF support.

## Making a game card or drive
You can use either an encrypted image or a decrypted image, but it must fit in the DIMM's memory (usually 512MB) and security key PIC. If you are using a decrypted image, you need to have a 0-key PIC for netbooting. On the NAOMI you need the 0-key GD-ROM PIC.

You need Python 3.8 or newer:

    python3 Tools/mkcard.py GAME.BIN -o game.img
    python3 Tools/mkcard.py --check game.img

Then write `game.img` to the whole card or drive. **Copying the files by hand usually ends in Error 26**, because the DIMM needs the game at a fixed place near the start of the card.

* The drive must be set as master and be ready within a second or two of power-on.
* Big games take a while. From an old hard drive, 416MB took about 5 minutes from power-on.

## Making a game CD-R for Triforce or Chihiro
You need a Type 1 with 4.04, a GD-ROM drive, a standard security key PIC (or 0-key PIC if using decrypted images) and Python 3.8 or newer. The game must fit in the DIMM's memory and be no bigger than about 640MB, which is what fits on an 80 minute CD-R.

1. Make the disc image using the python script in `Tools`:

       python3 Tools/mkcdr.py GAME.BIN -o game.iso

2. Burn `game.iso` to a CD-R **as a disc image**, it must be a single session, written disc-at-once and closed.
3. Put the disc in the GD-ROM drive and power on.

Your PC will show the burned disc as empty or unreadable. That is normal, because the DIMM looks for everything 88MB into the disc, where a GD-ROM has it.

You don't need `GCAMGD.BIN` or `XBAMGD.BIN` from an original disc, the tool makes them. Don't use NaoIso for these two systems. It leaves one of the checksums wrong when it decrypts a game over 16MB, so you get Error 21.

For NAOMI CD-Rs, use NaoIso from the 4.03 release: https://github.com/mathieulh/SEGA_DIMM_CD-R

## Troubleshooting

When booting into Segaboot (the graphical boot loader, or "BIOS"), you might see the following error messages.

| Error | Cause |
|--|--|
| Error 21 | Multiple reasons including wrong game, wrong boot file, bad layout or just a transfer error. Check your setup and files. If it only happens with big games, try another drive, card or cable. |
| Error 26 | Key chip related usually. Either you have the wrong keychip or the file the keychip tells the DIMM to look for is wrong. Can also be caused by bad disc layout. |
| Error 27 | The game is too big for your DIMM's memory, or the game file is missing from the card. |
| Error 24 | GD-ROM/CD-R only. The disc wasn't found, couldn't be read or was refused. Check your disc and GD-ROM drive. |
| Error 25 | Either your drive is incompatible, not working or your connection from the DIMM board is bad. Can also be caused by a bad filesystem or drive layout. Check your setup. |
| Error 22 | Hopefully you don't see this. Means your DIMM is probably bricked if it was working before the update. Could also be an issue with the connection to the mainboard, especially if you removed the DIMM to flash it on a NAOMI, for example. |
