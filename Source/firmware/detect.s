/*
 * DetectDevice: find out whether a CF card or IDE drive is connected.
 *
 * Replaces Sega's function in the same place: 0x0C0A8160-0x0C0A81EF. Sega's
 * ran to 0x0C0A821F. The space this frees holds SkipGdPart, see cfboot.s.
 *
 *   int DetectDevice(void)
 *
 *   Returns in r0:
 *     1  CF card or IDE drive
 *     0  anything else, such as a GD-ROM drive
 *
 * How it works, same as Sega's: send EXECUTE DEVICE DIAGNOSTIC to the master
 * drive, then read the four registers where the drive leaves its signature.
 * A plain ATA drive or CF card shows 1, 1, 0, 0.
 *
 * What differs from Sega's version:
 *   - The drive's interrupt handler is connected before the command is sent.
 *     The command ends with an interrupt, and Sega's code only connected the
 *     handler later. In MAME that crashed the DIMM. It has not been shown to
 *     happen on a real board, where 4.03 did boot from an IDE drive.
 *   - Sega's "StatError!!" debug message is gone.
 */

        .include "dimm403.inc"

! ---- Settings --------------------------------------------------------------
        .equ DRIVE_VECTOR,      0x0860          ! interrupt vector of the drive
        .equ DIAG_LIMIT,        10000           ! ticks
        .equ MSG_CF,            0x0C121B48      ! "Connecting Device : CF!\n"
        .equ MSG_GD,            0x0C121B64      ! "Connecting Device : GD!\n"

/*
 * Registers:
 *   r8   the result, 0 until all four registers match
 *   r14  address of the 7 command bytes, on the stack
 */
        .section .text
        .align 2
        .global _detect
_detect:
        mov.l   r8,@-r15                ! save the caller's registers
        mov.l   r14,@-r15
        sts.l   pr,@-r15
        add     #-8,r15                 ! room for the command
        mov     r15,r14

! ---- Build the command -----------------------------------------------------
        mov     #0,r8
        mov.l   r8,@r14                 ! bytes 0-3: features, count, sector, cyl low
        mov.l   p_command_end,r1
        mov.l   r1,@(4,r14)             ! bytes 4-6: cyl high, drive, command

! ---- Connect the interrupt handler -----------------------------------------
! With Ethernet on, Sega's start-up code has already put another handler on
! this vector, so leave it alone.
        mov.l   p_FEATURE_FLAGS,r1
        mov.l   @r1,r0
        tst     #FEATURE_ETHERNET,r0
        bf      send_command
        mov.l   p_SetInterrupt,r0
        mov.w   drive_vector,r4
        mov.l   p_DriveInterrupt,r5
        jsr     @r0
         mov    r8,r6                   ! argument for the handler: 0

! ---- Send it ---------------------------------------------------------------
! The result isn't checked, same as Sega's. If the command fails, the
! registers below decide.
send_command:
        mov.l   p_SendCommand,r0
        mov.w   diag_limit,r5
        jsr     @r0
         mov    r14,r4

! ---- Read the signature ----------------------------------------------------
        mov.l   p_ATA_SECTOR_COUNT,r1
        mov.b   @r1,r0
        cmp/eq  #1,r0
        bf      not_cf
        mov.b   @(ATA_SECTOR_NUMBER-ATA_SECTOR_COUNT,r1),r0
        cmp/eq  #1,r0
        bf      not_cf
        mov.b   @(ATA_CYL_LOW-ATA_SECTOR_COUNT,r1),r0
        tst     r0,r0
        bf      not_cf
        mov.b   @(ATA_CYL_HIGH-ATA_SECTOR_COUNT,r1),r0
        tst     r0,r0
        bf      not_cf
        mov     #1,r8                   ! all four match
        bra     is_cf
         mov.l  r8,@r14                 ! no effect: the command isn't used again

! ---- Print which it is, return r8 ------------------------------------------
not_cf:
        mov.l   p_MSG_GD,r4
        bra     print
         nop
is_cf:
        mov.l   p_MSG_CF,r4
print:
        mov.l   p_Printf,r0
        jsr     @r0
         nop
        mov     r8,r0
        add     #8,r14                  ! restore the caller's registers
        mov     r14,r15
        lds.l   @r15+,pr
        mov.l   @r15+,r14
        rts
         mov.l  @r15+,r8

! ---- Values and addresses --------------------------------------------------
drive_vector:           .word DRIVE_VECTOR
diag_limit:             .word DIAG_LIMIT
        .align 2
p_command_end:          .long 0x0090A000        ! low byte first: 00 cylinder high,
                                                ! A0 master drive, 90 the command
p_FEATURE_FLAGS:        .long FEATURE_FLAGS
p_SetInterrupt:         .long SetInterrupt
p_DriveInterrupt:       .long DriveInterrupt
p_SendCommand:          .long SendCommand
p_ATA_SECTOR_COUNT:     .long ATA_SECTOR_COUNT
p_MSG_CF:               .long MSG_CF
p_MSG_GD:               .long MSG_GD
p_Printf:               .long Printf
