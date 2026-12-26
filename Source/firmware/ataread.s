/*
 * AtaReadData: send a read command to a CF card or IDE drive and copy the
 * sectors it returns into memory.
 *
 * Replaces Sega's function of the same purpose, in the same place:
 * 0x0C0A77C0-0x0C0A78BF (256 bytes) in the main half of the 4.03 firmware.
 * Arguments are the same as Sega's, so none of the callers change.
 *
 *   int AtaReadData(const uint8_t *cmd, uint16_t *buf, int words, uint32_t limit)
 *
 *   r4  cmd     7 bytes for the drive: features, sector count, sector number,
 *               cylinder low, cylinder high, drive/head, command
 *   r5  buf     where to put the data
 *   r6  words   number of 16-bit words. Must be a multiple of 256 (one sector)
 *   r7  limit   longest time to wait for any one sector, in system ticks
 *
 *   Returns in r0:
 *     0  all sectors read
 *     2  the drive reported an error, or a wait ran out of time
 *     3  the drive refused the command (from SendCommand)
 *     4  the drive still had data after the last sector
 *
 * What differs from Sega's version:
 *   - The status is only trusted 400 ns after a command or a sector, as the
 *     ATA standard asks. Sega's read it at once, so a drive that was slow to
 *     show "busy" could have its next sector read too early. (Shown with a
 *     simulated drive. Not caught happening on a real one.)
 *   - Errors are checked before every sector, not only after the last one.
 *   - Every wait has a time limit. Sega's wait between sectors had none.
 *   - A failed read is tried again, up to three tries in all.
 */

! ---- Drive registers -------------------------------------------------------
        .equ ATA_DATA,          0xB80001C0      ! 16 bits wide
        .equ ATA_STATUS,        0xB80001DC      ! reading it clears the drive's interrupt
        .equ ATA_ALT_STATUS,    0xB80003C8      ! same bits, leaves the interrupt alone

! ---- Bits in the status register -------------------------------------------
        .equ ST_BSY,            0x80            ! busy: the other bits mean nothing yet
        .equ ST_DF,             0x20            ! drive fault
        .equ ST_DRQ,            0x08            ! a sector of data is ready
        .equ ST_ERR,            0x01            ! the command failed

! ---- In Sega's 4.03 firmware -----------------------------------------------
        .equ SendCommand,       0x0C0A7700      ! int SendCommand(cmd, limit), 0 = ok
        .equ TICK_COUNT,        0x0C161498      ! system tick counter, 32 bits

! ---- Settings and return values --------------------------------------------
        .equ MAX_TRIES,         3
        .equ RESULT_OK,         0
        .equ RESULT_ERROR,      2
        .equ RESULT_DATA_LEFT,  4

/*
 * Registers for the whole function:
 *   r8  buf          r11 limit                       r13 where the next word goes
 *   r9  words        r12 tries left                  r14 sectors left
 *   r10 cmd
 * Inside the loops:
 *   r0  drive status, or the result on the way out
 *   r1  address of the tick counter                  r4  address of ATA_DATA
 *   r2  tick count when the wait began               r5  address of a status register
 *   r3  scratch: time waited, or loop counter
 */
        .text
AtaReadData:
        mov.l   r8,@-r15                ! save the caller's registers
        mov.l   r9,@-r15
        mov.l   r10,@-r15
        mov.l   r11,@-r15
        mov.l   r12,@-r15
        mov.l   r13,@-r15
        mov.l   r14,@-r15
        sts.l   pr,@-r15

        mov     r5,r8                   ! r8  = buf
        mov     r6,r9                   ! r9  = words
        mov     r4,r10                  ! r10 = cmd
        mov     r7,r11                  ! r11 = limit
        mov     #MAX_TRIES,r12

! ---- Start a try: send the command -----------------------------------------
next_try:
        mov.l   p_SendCommand,r0
        mov     r10,r4                  ! argument 1: cmd
        jsr     @r0
         mov    r11,r5                  ! argument 2: limit
        tst     r0,r0
        bf      failed                  ! not 0: r0 is SendCommand's error

        mov     r8,r13                  ! start again at the front of the buffer
        mov     r9,r14
        shlr8   r14                     ! sectors = words / 256

! ---- Wait for the next sector, or for the end of the command ---------------
next_sector:
        mov.l   p_ATA_ALT_STATUS,r5     ! four reads, to use up the 400 ns the
        mov.b   @r5,r0                  ! drive may need to show a valid status
        mov.b   @r5,r0
        mov.b   @r5,r0
        mov.b   @r5,r0                  ! (inferred: time per read not measured)

        mov.l   p_ATA_STATUS,r5
        mov.l   p_TICK_COUNT,r1
        mov.l   @r1,r2                  ! r2 = time the wait began
poll_status:
        mov.b   @r5,r0
        tst     #ST_BSY,r0
        bf      check_time              ! busy: ignore the other bits
        tst     #(ST_ERR|ST_DF),r0
        bf      drive_error
        tst     r14,r14
        bt      all_read                ! no sectors left to read
        tst     #ST_DRQ,r0
        bf      copy_sector             ! data is ready
check_time:
        mov.l   @r1,r3
        sub     r2,r3                   ! r3 = ticks waited so far
        cmp/hi  r11,r3
        bf      poll_status             ! not over the limit yet
        ! out of time: carry on into drive_error
drive_error:
        bra     failed
         mov    #RESULT_ERROR,r0

! ---- Copy one sector, 256 words --------------------------------------------
copy_sector:
        mov.l   p_ATA_DATA,r4
        mov     #1,r3
        shll8   r3                      ! r3 = 256 (too big for one mov)
copy_word:
        mov.w   @r4,r0
        mov.w   r0,@r13
        dt      r3                      ! r3 = r3 - 1, T set when it reaches 0
        bf/s    copy_word
         add    #2,r13
        bra     next_sector
         add    #-1,r14                 ! one sector fewer to go

! ---- All sectors read: the drive must have nothing more to give ------------
all_read:
        and     #ST_DRQ,r0
        tst     r0,r0
        bt      return                  ! r0 is 0 here, which is RESULT_OK
        mov     #RESULT_DATA_LEFT,r0
        ! carry on into failed

! ---- This try failed, r0 = why ---------------------------------------------
failed:
        dt      r12
        bt      return                  ! that was the last try: return r0

        ! Take any data the drive still offers, so it can accept the command
        ! again. Checks the status "words" times and reads at most one word
        ! each time.
        mov.l   p_ATA_ALT_STATUS,r5
        mov.l   p_ATA_DATA,r4
        mov     r9,r3
drain_word:
        mov.b   @r5,r0
        and     #(ST_BSY|ST_DRQ),r0
        cmp/eq  #ST_DRQ,r0              ! data ready and not busy?
        bf      drain_next
        mov.w   @r4,r0                  ! read a word and drop it
drain_next:
        dt      r3
        bf      drain_word
        bra     next_try
         nop

! ---- Return r0 -------------------------------------------------------------
return:
        lds.l   @r15+,pr                ! restore the caller's registers
        mov.l   @r15+,r14
        mov.l   @r15+,r13
        mov.l   @r15+,r12
        mov.l   @r15+,r11
        mov.l   @r15+,r10
        mov.l   @r15+,r9
        rts
         mov.l  @r15+,r8

! ---- Addresses -------------------------------------------------------------
! An SH-4 instruction can't hold a 32-bit value, so they are loaded from here.
        .align 2
p_SendCommand:          .long SendCommand
p_ATA_ALT_STATUS:       .long ATA_ALT_STATUS
p_ATA_STATUS:           .long ATA_STATUS
p_ATA_DATA:             .long ATA_DATA
p_TICK_COUNT:           .long TICK_COUNT
