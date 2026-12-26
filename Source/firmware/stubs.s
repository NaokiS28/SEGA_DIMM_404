! DIMM firmware 4.04: CF boot on Triforce/Chihiro hosts by reusing the NAOMI CF loader ("ngs" task).
! SH4 little endian. Placed in dead code and inter-function NOP padding of the 4.03 hi copy:
!   .a  0x0C092720-0x0C09281F  dead CdRead (256 B)
!   .b  0x0C0930A0-0x0C09315F  dead code (192 B)
!   .c  0x0C0A81F0-0x0C0A821F  behind the shortened drive check (48 B)
!   .p1 0x0C091304 (28 B pad)  .p2 0x0C09A400 (32 B pad)
!   .p4 0x0C090AE4 (28 B pad)  .p5 0x0C091BE4 (28 B pad)
	.set HOST,      0x0C129DA8
	.set NGS_STATE, 0x0C129AA0
	.set NGS_ERR,   0x0C129AA4
	.set NGS_LOAD,  0x0C129AC8
	.set VXTICKS,   0x0C161498

	.section .a,"ax"
! P1: Triforce/Chihiro boot task entry. Start the NAOMI "ngs" drive task too, then run the normal task.
! As on the NAOMI path, only if bit 1 of the feature flags is set. If the task isn't started, cfstate = 1: normal GD boot.
S_boot:
	sts.l	pr,@-r15
	mov.l	La_flags,r1
	mov.l	@r1,r0
	tst	#2,r0
	bt	16f
	mov.l	La_semCreate,r1
	mov.l	La_sem538,r4
	jsr	@r1
	nop
	mov	#0,r1
	mov	#11,r3
13:	mov.l	r1,@-r15
	dt	r3
	bf	13b
	mov.l	La_ngsEntry,r1
	mov.l	r1,@r15
	mov.l	La_ngsName,r4
	mov	#0x13,r5
	mov	#0,r6
	mov.l	La_stack,r7
	mov.l	La_taskSpawn,r1
	jsr	@r1
	nop
	add	#44,r15
	cmp/eq	#-1,r0
	bf	17f
16:	mov.l	La_cfstate,r1
	mov	#1,r0
	mov.l	r0,@r1
17:	mov.l	La_tfGroup,r1
	jmp	@r1
	lds.l	@r15+,pr

! P2: wraps DetectDevice in the drive task. On Triforce/Chihiro record CF (2) or anything else (1).
! CF: then wait here until the Triforce loader has done its own PIC read and moves cfstate on (S_ready).
! Without the wait both tasks talk to the PIC at once and the loader stops with error 26.
S_detect:
	sts.l	pr,@-r15
	mov.l	La_detect,r1
	jsr	@r1
	nop
	mov.l	r0,@-r15
	mov.l	La_host,r1
	mov.l	@r1,r1
	tst	r1,r1
	bt	1f
	extu.b	r0,r0
	cmp/eq	#1,r0
	bf/s	2f
	mov	#1,r0
	mov	#2,r0
2:	mov.l	La_cfstate,r1
	bra	4f
	mov.l	r0,@r1
3:	mov.l	La_taskDelay,r1
	jsr	@r1
	mov	#1,r4
4:	mov.l	La_cfstate,r1
	mov.l	@r1,r0
	cmp/eq	#2,r0
	bt	3b
1:	mov.l	@r15+,r0
	lds.l	@r15+,pr
	rts
	nop

! P4: replaces the GD driver init call in Triforce loader step 0. Wait for the drive task's verdict.
! GD/other: run the GD driver init. CF: skip it, so the GD driver does not take the IDE interrupt.
! No verdict after 2000 passes of taskDelay(1): the drive task is dead or stuck. Leave step 0 with error 25. No GD boot then: a late
! drive task could still be using the drive. (Step 0's exit restores r15 from r14, so the words pushed here don't matter.)
S_gdinit:
	mov.l	La_cfstate,r1
	mov.l	@r1,r0
	tst	r0,r0
	bf	7f
	sts.l	pr,@-r15
	mov.l	r4,@-r15
	mov.l	r5,@-r15
	mov.l	r6,@-r15
	mov.l	r7,@-r15
	mov.l	r8,@-r15
	mov.w	Wa_limit,r8
6:	mov.l	La_taskDelay,r1
	jsr	@r1
	mov	#1,r4
	dt	r8
	bt	18f
	mov.l	La_cfstate,r1
	mov.l	@r1,r0
	tst	r0,r0
	bt	6b
	mov.l	@r15+,r8
	mov.l	@r15+,r7
	mov.l	@r15+,r6
	mov.l	@r15+,r5
	mov.l	@r15+,r4
	lds.l	@r15+,pr
7:	cmp/eq	#1,r0
	bf	15f
	mov.l	La_gdinit,r1
	jmp	@r1
	nop
15:	rts
	nop
18:	mov.l	La_fail,r1
	jmp	@r1
	mov	#25,r0
Wa_limit:	.word 2000

	.align 2
La_semCreate:	.long 0x0C086200
La_sem538:	.long 0x0C129538
La_ngsEntry:	.long 0x0C094E80
La_ngsName:	.long 0x0C11CE6C
La_stack:	.long 0x00010000
La_taskSpawn:	.long 0x0C0F8460
La_tfGroup:	.long 0x0C082800
La_detect:	.long 0x0C0A8160
La_host:	.long HOST
La_cfstate:	.long cfstate
La_taskDelay:	.long 0x0C086240
La_gdinit:	.long 0x0C091AC0
La_flags:	.long 0x0C1298A8
La_fail:	.long 0x0C09C29E

	.section .c,"ax"
! P3: wraps ngsGdMain. On Triforce/Chihiro end the drive task; the Triforce loader keeps the GD.
S_gdmain:
	mov.l	Lc_host,r1
	mov.l	@r1,r1
	tst	r1,r1
	bt	3f
	mov.l	Lc_cfstate,r1
	mov.l	@r1,r0
	tst	r0,r0
	bf	4f
	mov	#1,r0
	mov.l	r0,@r1
4:	rts
	mov	#1,r0
3:	mov.l	Lc_gdmain,r1
	jmp	@r1
	nop

	.align 2
Lc_host:	.long HOST
Lc_cfstate:	.long cfstate
Lc_gdmain:	.long 0x0C094F80

	.section .b,"ax"
! P5: replaces the IdeReady call in Triforce loader step 0 (after the PIC key setup).
! GD/other: original IdeReady. CF: let the drive task go on, wait until it has opened the game file (state 7 or 10),
! then leave step 0 as "ready" (3). Its errors leave step 0 as error (6).
S_ready:
	mov.l	Lb_cfstate,r1
	mov.l	@r1,r0
	cmp/eq	#1,r0
	bf/s	5f
	mov	#4,r0
	mov.l	Lb_ideReady,r1
	jmp	@r1
	nop
5:	mov.l	r0,@r1		! our PIC read is done, let the drive task go on (4)
8:	mov.l	Lb_taskDelay,r1
	jsr	@r1
	mov	#1,r4
	mov.l	Lb_ngsErr,r1
	mov.l	@r1,r0
	tst	r0,r0
	bf	err
	mov.l	Lb_ngsState,r1
	mov.l	@r1,r0
	cmp/eq	#7,r0
	bt	9f
	cmp/eq	#10,r0
	bf	8b
9:	mov.l	Lb_cfstate,r1
	mov	#3,r0
	mov.l	Lb_ok,r2
	jmp	@r2
	mov.l	r0,@r1
err:	mov.l	Lb_fail,r1
	jmp	@r1
	nop

! H_read: the "read 64 KB" call in the loader's load step (4). CF: the drive task does the reading and counts it in the
! file handle (+0x10), which Sega's step turns into the percentage. Return 0 to let the step go on.
! At the end wait for ngs_load = 0: the drive task still has to rebuild one sector.
H_read:
	mov.l	Lb_cfstate,r1
	mov.l	@r1,r0
	cmp/eq	#3,r0
	bt	1f
	mov.l	Lb_gdread,r1
	jmp	@r1
	nop
1:	sts.l	pr,@-r15
	mov.l	r4,@-r15
	mov.l	Lb_taskDelay,r1
	jsr	@r1
	mov	#1,r4
	mov.l	@r15+,r4
	lds.l	@r15+,pr
	mov.l	Lb_ngsErr,r1
	mov.l	@r1,r0
	tst	r0,r0
	bf	2f
	mov.l	Lb_ngsLoad,r1
	mov.l	@r1,r0
	tst	r0,r0
	bt	3f
	mov.l	@(16,r4),r1
	mov.l	@(8,r4),r2
	cmp/hs	r2,r1
	bt	1b
3:	rts
	mov	#0,r0
2:	mov.l	Lb_rdfail,r1
	jmp	@r1
	nop

! H_start: the "back to the start of the file" call in the load step. CF: clear the count and ask the drive task to load.
H_start:
	mov.l	cfstate,r0
	cmp/eq	#3,r0
	bt	3f
	mov.l	Lb_gdstart,r1
	jmp	@r1
	nop
3:	mov.l	Lb_ngsLoad,r1
	mov.l	r5,@(16,r4)	! r5 = 0: position in the file
	mov.l	r5,@(24,r4)	! and in DIMM RAM; without this a second load would go behind the first
	rts
	mov.l	r0,@r1

	.align 2
Lb_cfstate:	.long cfstate
Lb_gdstart:	.long 0x0C091D00
Lb_ideReady:	.long 0x0C091FA0
Lb_ngsErr:	.long NGS_ERR
Lb_ngsState:	.long NGS_STATE
Lb_ngsLoad:	.long NGS_LOAD
Lb_ok:		.long 0x0C09C2C0
Lb_fail:	.long 0x0C09C29E
Lb_rdfail:	.long 0x0C09C91C
Lb_taskDelay:	.long 0x0C086240
Lb_gdread:	.long 0x0C091D40
! 0 = drive task undecided, 1 = GD/other, 2 = CF found (drive task waits), 4 = drive task released, 3 = CF file open, loader runs
cfstate:	.long 0

	.section .p1,"ax"
! P6: ngs "tell the NAOMI host" helper. There is no NAOMI host task on Triforce/Chihiro: skip it.
H_notify:
	mov.l	L1_cfstate,r1
	mov.l	@r1,r1
	tst	r1,r1
	bt	1f
	rts
	nop
1:	mov.l	L1_orig,r1
	jmp	@r1
	nop
	.align 2
L1_cfstate:	.long cfstate
L1_orig:	.long 0x0C0940A0

	.section .p2,"ax"
! replaces the GD health check on a CF boot: hand on the drive task's own error (Sega's once-a-second card check)
H_health:
	mov.l	L2_cfstate,r1
	mov.l	@r1,r0
	mov.l	L2_orig,r1
	cmp/eq	#3,r0
	bf	1f
	mov.l	L2_err,r1
	rts
	mov.l	@r1,r0
1:	jmp	@r1
	nop
	.align 2
L2_cfstate:	.long cfstate
L2_orig:	.long 0x0C097040
L2_err:	.long NGS_ERR


! P8, P9: disc type and disc info checks in the done step. A CF has no disc files to check, so skip them (0) once CF data is loaded.
	.macro hcheck name, orig, sec
	.section \sec,"ax"
\name:
	mov.l	1f,r1
	mov.l	@r1,r1
	mov	#3,r2
	cmp/eq	r1,r2
	bt	3f
	mov.l	2f,r1
	jmp	@r1
	nop
3:	rts
	mov	#0,r0
	.align 2
1:	.long cfstate
2:	.long \orig
	.endm
	hcheck H_iscdr, 0x0C096CA0, .p4
	hcheck H_6fa0, 0x0C096FA0, .p5

