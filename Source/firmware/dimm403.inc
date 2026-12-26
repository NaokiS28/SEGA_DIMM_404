/*
 * Names shared by the 4.04 source files: the drive's registers, and the parts
 * of Sega's 4.03 firmware that the new code uses.
 *
 * Every 0x0C...... address is in the main half of the 4.03 image, as it runs
 * in RAM: file offset = address - 0x0C080000 + 0x100000.
 *
 * Four names are Sega's own, taken from messages in the firmware: ngs,
 * ngsGdMain, naoSetDimmSysInfo and IsCdr. The others are ours, from reading
 * the code.
 */

! ---- Drive registers (standard ATA) ----------------------------------------
        .equ ATA_DATA,          0xB80001C0      ! 16 bits wide, the others are 8
        .equ ATA_SECTOR_COUNT,  0xB80001C8
        .equ ATA_SECTOR_NUMBER, 0xB80001CC
        .equ ATA_CYL_LOW,       0xB80001D0
        .equ ATA_CYL_HIGH,      0xB80001D4
        .equ ATA_STATUS,        0xB80001DC      ! reading it clears the drive's interrupt
        .equ ATA_ALT_STATUS,    0xB80003C8      ! same bits, leaves the interrupt alone

! ---- Bits in the status register -------------------------------------------
        .equ ST_BSY,            0x80            ! busy: the other bits mean nothing yet
        .equ ST_DF,             0x20            ! drive fault
        .equ ST_DRQ,            0x08            ! a sector of data is ready
        .equ ST_ERR,            0x01            ! the command failed

! ---- Operating system ------------------------------------------------------
        .equ TaskSpawn,         0x0C0F8460      ! VxWorks taskSpawn
        .equ TaskDelay,         0x0C086240      ! (ticks) let other tasks run
        .equ SemCreate,         0x0C086200      ! (address to store the semaphore)
        .equ SetInterrupt,      0x0C0A9060      ! (vector, handler, argument)
        .equ Printf,            0x0C0DFF80
        .equ TICK_COUNT,        0x0C161498      ! system tick counter, 32 bits.
                                                ! About 1000 a second in MAME, not
                                                ! measured on a board

! ---- Set at power-on -------------------------------------------------------
        .equ HOST_TYPE,         0x0C129DA8      ! 0 NAOMI, 1 Triforce, 2 Chihiro
        .equ FEATURE_FLAGS,     0x0C1298A8
        .equ FEATURE_ETHERNET,  0x01
        .equ FEATURE_DRIVE_TASK, 0x02           ! a NAOMI only starts the drive task
                                                ! if this is set. Name inferred

! ---- Drive -----------------------------------------------------------------
        .equ SendCommand,       0x0C0A7700      ! (7 command bytes, limit in ticks)
                                                ! 0 ok, 2 timed out, 3 drive refused it
        .equ DetectDevice,      0x0C0A8160      ! 1 = CF/IDE drive, 0 = anything else
        .equ DriveInterrupt,    0x0C092AE0      ! the drive's interrupt handler

! ---- "ngs" drive task: NAOMI's CF loader -----------------------------------
        .equ NgsTask,           0x0C094E80
        .equ ngsGdMain,         0x0C094F80      ! its GD-ROM half
        .equ naoSetDimmSysInfo, 0x0C0940A0      ! waits for a task only a NAOMI has
        .equ NGS_NAME,          0x0C11CE6C      ! the text "ngs"
        .equ NGS_SEMAPHORE,     0x0C129538
        .equ NGS_STATE,         0x0C129AA0
        .equ NGS_STATE_IDLE,    7               ! game file open, waiting for a request
        .equ NGS_STATE_PAUSE,   10              ! as 7, during the pause between checks
        .equ NGS_ERROR,         0x0C129AA4      ! 0, or the error number
        .equ NGS_LOAD,          0x0C129AC8      ! not 0 = load the game. Task clears it

! ---- Triforce/Chihiro loader -----------------------------------------------
! The loader is a list of steps:
!   0  start the drive, read the security PIC
!   2  wait for a disc
!   3  find the game. Compare the CRC of what is in DIMM RAM: go to 4 or 5
!   4  load the game, then back to 3
!   5  loaded. Checks the drive once a second, and the disc every 2 hours
!   6  show an error and stop
        .equ LoaderMain,        0x0C082800      ! the Triforce/Chihiro boot task
        .equ Step0Ready,        0x0C09C2C0      ! leave step 0: go to step 3
        .equ Step0Error,        0x0C09C29E      ! leave step 0: go to step 6, error r0
        .equ Step4Error,        0x0C09C91C      ! leave step 4: go to step 6, error r0

! ---- GD-ROM functions the loader calls -------------------------------------
        .equ GdInit,            0x0C091AC0      ! start the driver, take the interrupt
        .equ GdReady,           0x0C091FA0
        .equ GdSeek,            0x0C091D00      ! (file, position, DIMM RAM position)
        .equ GdRead,            0x0C091D40      ! (file, bytes)
        .equ GdHealth,          0x0C097040      ! 0 = ok, or the error number
        .equ IsCdr,             0x0C096CA0      ! checks the marker file on the disc
        .equ GdInfoRecheck,     0x0C096FA0      ! reads the info file again and compares it
                                                ! with the copy from the start

! ---- An open file: offsets from its address --------------------------------
        .equ FILE_SIZE,         8
        .equ FILE_POS,          16              ! bytes read so far
        .equ FILE_RAM_POS,      24              ! where in DIMM RAM the next bytes go
