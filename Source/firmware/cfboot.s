/*
 * CF card and IDE drive boot for Triforce and Chihiro.
 *
 * Sega's 4.03 can already load a game from CF, but only on a NAOMI. There the
 * "ngs" drive task does it. A Triforce or Chihiro never starts that task: its
 * loader only knows the GD-ROM drive.
 *
 * The code here starts the drive task on Triforce and Chihiro too, and sits
 * between Sega's loader and the GD-ROM functions it calls. With a CF card the
 * calls are answered from the drive task. With a GD-ROM drive they go on to
 * Sega's own functions. On a NAOMI everything runs as before.
 *
 * Each function below takes the place of one of Sega's calls. build404.py
 * changes the pointers, and link.ld sets the addresses.
 *
 *   Function         Called from             In place of
 *   ---------------  ----------------------  -------------
 *   StartDriveTask   boot                    LoaderMain
 *   ReportDevice     drive task              DetectDevice
 *   SkipGdPart       drive task              ngsGdMain
 *   SkipNotifyHost   drive task, CF half     naoSetDimmSysInfo
 *   WaitForDevice    loader step 0           GdInit
 *   WaitForGame      loader step 0           GdReady
 *   StartLoad        loader step 4           GdSeek
 *   ReadProgress     loader step 4           GdRead
 *   CfHealth         loader steps 3 and 5    GdHealth
 *   SkipDiscType     loader step 5           IsCdr
 *   SkipSameDisc     loader step 5           GdInfoRecheck
 *
 *
 * cf_state: how the drive task and the loader keep in step
 *
 *   Drive task                    cf_state          Loader
 *   ----------------------------  ----------------  ---------------------------
 *                                 0 UNDECIDED       WaitForDevice waits
 *   ReportDevice finds no CF ---> 1 NOT_CF          GD-ROM boot, Sega's code
 *
 *   ReportDevice finds a CF ----> 2 CF_FOUND        reads the security PIC
 *   (waits)                       4 CF_GO <-------- WaitForGame: PIC is done
 *   opens the game file                             (waits)
 *                                 3 CF_OPEN <------ WaitForGame: file is open
 *   loads the game                                  shows the percentage
 *
 *   The wait in state 2 keeps the two tasks from talking to the PIC at the
 *   same time. That stopped the loader with error 26 in a MAME test where the
 *   drive task was held up on purpose.
 *   If the drive task can't be started, StartDriveTask sets NOT_CF.
 *   On a NAOMI cf_state stays 0.
 */

        .include "dimm403.inc"

! ---- Values of cf_state ----------------------------------------------------
        .equ UNDECIDED,         0
        .equ NOT_CF,            1
        .equ CF_FOUND,          2
        .equ CF_OPEN,           3
        .equ CF_GO,             4

! ---- Settings --------------------------------------------------------------
        .equ NGS_PRIORITY,      19              ! priority and stack as on a NAOMI
        .equ NGS_STACK,         0x10000
        .equ DEVICE_WAITS,      2000            ! WaitForDevice gives up after this many
        .equ ERROR_NO_DRIVE,    25


/* ===========================================================================
 * Part 1: starting the drive task, and finding the device
 * ======================================================================== */
        .section .drive_task,"ax"

! ---- StartDriveTask --------------------------------------------------------
! First thing the Triforce/Chihiro boot task runs. Starts the drive task the
! way Sega does on a NAOMI, then goes on to Sega's loader.
StartDriveTask:
        sts.l   pr,@-r15
        mov.l   pD_FEATURE_FLAGS,r1
        mov.l   @r1,r0
        tst     #FEATURE_DRIVE_TASK,r0
        bt      no_drive_task

        mov.l   pD_SemCreate,r1         ! the drive task needs this semaphore
        mov.l   pD_NGS_SEMAPHORE,r4
        jsr     @r1
         nop

        ! TaskSpawn("ngs", priority, options, stack size, entry, 10 arguments)
        ! The first four go in r4-r7, the other eleven on the stack.
        mov     #0,r1
        mov     #11,r3
push_zero:
        mov.l   r1,@-r15
        dt      r3
        bf      push_zero
        mov.l   pD_NgsTask,r1
        mov.l   r1,@r15                 ! entry replaces the last zero pushed
        mov.l   pD_NGS_NAME,r4
        mov     #NGS_PRIORITY,r5
        mov     #0,r6
        mov.l   d_NGS_STACK,r7
        mov.l   pD_TaskSpawn,r1
        jsr     @r1
         nop
        add     #11*4,r15
        cmp/eq  #-1,r0                  ! -1: the task could not be started
        bf      run_loader

no_drive_task:
        mov.l   pD_cf_state,r1          ! nobody will look for a CF: GD-ROM boot
        mov     #NOT_CF,r0
        mov.l   r0,@r1
run_loader:
        mov.l   pD_LoaderMain,r1
        jmp     @r1
         lds.l  @r15+,pr

! ---- ReportDevice ----------------------------------------------------------
! The drive task calls this in place of DetectDevice. Same return value. On
! Triforce and Chihiro it also tells the loader what was found, and with a CF
! holds the drive task here until the loader is done with the PIC.
ReportDevice:
        sts.l   pr,@-r15
        mov.l   pD_DetectDevice,r1
        jsr     @r1
         nop
        mov.l   r0,@-r15                ! keep the answer for the return
        mov.l   pD_HOST_TYPE,r1
        mov.l   @r1,r1
        tst     r1,r1
        bt      report_done             ! NAOMI: nothing more to do

        extu.b  r0,r0
        cmp/eq  #1,r0
        bf/s    set_state
         mov    #NOT_CF,r0
        mov     #CF_FOUND,r0
set_state:
        mov.l   pD_cf_state,r1
        bra     check_released
         mov.l  r0,@r1

wait_released:
        mov.l   pD_TaskDelay,r1
        jsr     @r1
         mov    #1,r4
check_released:
        mov.l   pD_cf_state,r1
        mov.l   @r1,r0
        cmp/eq  #CF_FOUND,r0
        bt      wait_released           ! until WaitForGame sets CF_GO
report_done:
        mov.l   @r15+,r0
        lds.l   @r15+,pr
        rts
         nop

! ---- WaitForDevice ---------------------------------------------------------
! Loader step 0 calls this in place of GdInit. Waits until the drive task has
! reported, then goes on to GdInit. With a CF the drive task calls GdInit again
! later, with the same arguments, which starts everything afresh.
WaitForDevice:
        mov.l   pD_cf_state,r1
        mov.l   @r1,r0
        tst     r0,r0
        bf      device_known

        sts.l   pr,@-r15
        mov.l   r4,@-r15                ! keep GdInit's arguments
        mov.l   r5,@-r15
        mov.l   r6,@-r15
        mov.l   r7,@-r15
        mov.l   r8,@-r15
        mov.w   device_waits,r8         ! r8 = waits left
wait_device:
        mov.l   pD_TaskDelay,r1
        jsr     @r1
         mov    #1,r4
        dt      r8
        bt      device_timeout
        mov.l   pD_cf_state,r1
        mov.l   @r1,r0
        tst     r0,r0
        bt      wait_device
        mov.l   @r15+,r8
        mov.l   @r15+,r7
        mov.l   @r15+,r6
        mov.l   @r15+,r5
        mov.l   @r15+,r4
        lds.l   @r15+,pr

device_known:
        mov.l   pD_GdInit,r1
        jmp     @r1
         nop

! The drive task never reported, so it is dead or stuck. Stop with an error. A
! GD-ROM boot isn't safe here: the drive task might still be using the drive.
! The registers saved above can stay on the stack, as Sega's exit code for
! step 0 sets r15 again from r14.
device_timeout:
        mov.l   pD_Step0Error,r1
        jmp     @r1
         mov    #ERROR_NO_DRIVE,r0

! ---- Values and addresses for part 1 ---------------------------------------
device_waits:           .word DEVICE_WAITS
        .align 2
pD_SemCreate:           .long SemCreate
pD_NGS_SEMAPHORE:       .long NGS_SEMAPHORE
pD_NgsTask:             .long NgsTask
pD_NGS_NAME:            .long NGS_NAME
d_NGS_STACK:            .long NGS_STACK
pD_TaskSpawn:           .long TaskSpawn
pD_LoaderMain:          .long LoaderMain
pD_DetectDevice:        .long DetectDevice
pD_HOST_TYPE:           .long HOST_TYPE
pD_cf_state:            .long cf_state
pD_TaskDelay:           .long TaskDelay
pD_GdInit:              .long GdInit
pD_FEATURE_FLAGS:       .long FEATURE_FLAGS
pD_Step0Error:          .long Step0Error


! ---- SkipGdPart ------------------------------------------------------------
! The drive task calls this in place of ngsGdMain, its GD-ROM half. On Triforce
! and Chihiro the loader runs the GD-ROM drive itself, so return 1, which ends
! the drive task.
        .section .skip_gd_part,"ax"
SkipGdPart:
        mov.l   pG_HOST_TYPE,r1
        mov.l   @r1,r1
        tst     r1,r1
        bt      naomi_gd
        mov.l   pG_cf_state,r1
        mov.l   @r1,r0
        tst     r0,r0
        bf      end_drive_task
        mov     #NOT_CF,r0              ! still 0 if the drive never got ready, as
        mov.l   r0,@r1                  ! ReportDevice isn't called then
end_drive_task:
        rts
         mov    #1,r0
naomi_gd:
        mov.l   pG_ngsGdMain,r1
        jmp     @r1
         nop

        .align 2
pG_HOST_TYPE:           .long HOST_TYPE
pG_cf_state:            .long cf_state
pG_ngsGdMain:           .long ngsGdMain


/* ===========================================================================
 * Part 2: loading the game
 * ======================================================================== */
        .section .loader,"ax"

! ---- WaitForGame -----------------------------------------------------------
! Loader step 0 calls this in place of GdReady, after it has read the PIC. With
! a CF it lets the drive task go on, waits until the game file is open, then
! leaves step 0 directly. It doesn't return to Sega's code after the call.
WaitForGame:
        mov.l   pL_cf_state,r1
        mov.l   @r1,r0
        cmp/eq  #NOT_CF,r0
        bf/s    release_drive_task
         mov    #CF_GO,r0
        mov.l   pL_GdReady,r1
        jmp     @r1
         nop

release_drive_task:
        mov.l   r0,@r1                  ! cf_state = CF_GO
wait_game:
        mov.l   pL_TaskDelay,r1
        jsr     @r1
         mov    #1,r4
        mov.l   pL_NGS_ERROR,r1
        mov.l   @r1,r0
        tst     r0,r0
        bf      game_error
        mov.l   pL_NGS_STATE,r1
        mov.l   @r1,r0
        cmp/eq  #NGS_STATE_IDLE,r0
        bt      game_open
        cmp/eq  #NGS_STATE_PAUSE,r0
        bf      wait_game
game_open:
        mov.l   pL_cf_state,r1
        mov     #CF_OPEN,r0
        mov.l   pL_Step0Ready,r2
        jmp     @r2
         mov.l  r0,@r1
game_error:
        mov.l   pL_Step0Error,r1        ! r0 = the drive task's error number
        jmp     @r1
         nop

! ---- ReadProgress ----------------------------------------------------------
! Loader step 4 calls this in place of GdRead(file, 64 KB), again and again
! until the whole file is read. After each call Sega's code works out the
! percentage from FILE_POS.
! With a CF the drive task does the reading and moves FILE_POS on itself. So
! wait one tick and return 0 (ok), which lets step 4 update the percentage.
!   r4 = file, r5 = bytes (not used for a CF)
ReadProgress:
        mov.l   pL_cf_state,r1
        mov.l   @r1,r0
        cmp/eq  #CF_OPEN,r0
        bt      wait_read
        mov.l   pL_GdRead,r1
        jmp     @r1
         nop

wait_read:
        sts.l   pr,@-r15
        mov.l   r4,@-r15
        mov.l   pL_TaskDelay,r1
        jsr     @r1
         mov    #1,r4
        mov.l   @r15+,r4
        lds.l   @r15+,pr
        mov.l   pL_NGS_ERROR,r1
        mov.l   @r1,r0
        tst     r0,r0
        bf      read_error
        mov.l   pL_NGS_LOAD,r1
        mov.l   @r1,r0
        tst     r0,r0
        bt      read_ok                 ! the drive task has finished
        ! Still loading. If everything has been read, step 4 would now think the
        ! load is done, but the drive task still has one sector to rebuild. Stay
        ! here until it clears NGS_LOAD.
        mov.l   @(FILE_POS,r4),r1
        mov.l   @(FILE_SIZE,r4),r2
        cmp/hs  r2,r1                   ! FILE_POS >= FILE_SIZE?
        bt      wait_read
read_ok:
        rts
         mov    #0,r0
read_error:
        mov.l   pL_Step4Error,r1        ! r0 = the drive task's error number
        jmp     @r1
         nop

! ---- StartLoad -------------------------------------------------------------
! Loader step 4 calls this in place of GdSeek(file, 0, 0), before the first
! read. With a CF, reset the file and ask the drive task to load the game.
!   r4 = file, r5 = position, always 0 here
StartLoad:
        mov.l   cf_state,r0
        cmp/eq  #CF_OPEN,r0
        bt      request_load
        mov.l   pL_GdSeek,r1
        jmp     @r1
         nop
request_load:
        mov.l   pL_NGS_LOAD,r1
        mov.l   r5,@(FILE_POS,r4)
        mov.l   r5,@(FILE_RAM_POS,r4)   ! or a second load would go behind the first
        rts
         mov.l  r0,@r1                  ! any value but 0 will do. r0 is CF_OPEN

! ---- Addresses for part 2 --------------------------------------------------
        .align 2
pL_cf_state:            .long cf_state
pL_GdSeek:              .long GdSeek
pL_GdReady:             .long GdReady
pL_NGS_ERROR:           .long NGS_ERROR
pL_NGS_STATE:           .long NGS_STATE
pL_NGS_LOAD:            .long NGS_LOAD
pL_Step0Ready:          .long Step0Ready
pL_Step0Error:          .long Step0Error
pL_Step4Error:          .long Step4Error
pL_TaskDelay:           .long TaskDelay
pL_GdRead:              .long GdRead

! ---- The one variable ------------------------------------------------------
! Sits with the code, because the firmware runs from RAM.
cf_state:               .long UNDECIDED


/* ===========================================================================
 * Part 3: calls that make no sense with a CF card
 * ======================================================================== */

! ---- SkipNotifyHost --------------------------------------------------------
! The drive task calls this in place of naoSetDimmSysInfo, which waits for a task
! that only runs on a NAOMI. cf_state is 0 only on a NAOMI at this point.
        .section .skip_notify,"ax"
SkipNotifyHost:
        mov.l   pN_cf_state,r1
        mov.l   @r1,r1
        tst     r1,r1
        bt      naomi_notify
        rts
         nop
naomi_notify:
        mov.l   pN_naoSetDimmSysInfo,r1
        jmp     @r1
         nop
        .align 2
pN_cf_state:            .long cf_state
pN_naoSetDimmSysInfo:       .long naoSetDimmSysInfo

! ---- CfHealth --------------------------------------------------------------
! The loader calls this in place of GdHealth. With a CF, return the drive
! task's error number instead. While idle, that task checks the card about
! once a second.
        .section .health,"ax"
CfHealth:
        mov.l   pH_cf_state,r1
        mov.l   @r1,r0
        mov.l   pH_GdHealth,r1
        cmp/eq  #CF_OPEN,r0
        bf      gd_health
        mov.l   pH_NGS_ERROR,r1
        rts
         mov.l  @r1,r0
gd_health:
        jmp     @r1
         nop
        .align 2
pH_cf_state:            .long cf_state
pH_GdHealth:            .long GdHealth
pH_NGS_ERROR:           .long NGS_ERROR

! ---- SkipDiscType, SkipSameDisc --------------------------------------------
! Once a game is loaded, loader step 5 reads two files from the disc again
! every 2 hours, and stops with error 24 the second time that fails. These take
! the place of the two checks. A CF card has no disc to check, so return 0 (ok).
! Both are the same apart from the function they stand in for, so a macro
! writes them.
        .macro  SKIP_FOR_CF name, gd_function, section
        .section \section,"ax"
\name:
        mov.l   1f,r1
        mov.l   @r1,r1
        mov     #CF_OPEN,r2
        cmp/eq  r1,r2
        bt      3f
        mov.l   2f,r1
        jmp     @r1
         nop
3:      rts
         mov    #0,r0
        .align 2
1:      .long   cf_state
2:      .long   \gd_function
        .endm

        SKIP_FOR_CF SkipDiscType, IsCdr, .skip_disc_type
        SKIP_FOR_CF SkipSameDisc, GdInfoRecheck, .skip_same_disc
