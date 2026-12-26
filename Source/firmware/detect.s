! DetectDevice 0x0C0A8160, rewritten in place (192 bytes) for 4.04.
! Same job as Sega's: EXECUTE DIAGNOSTIC (0x90) to the master, return 1 = CF/ATA disk, 0 = GD/other, same two messages.
! New: connect the drive's interrupt handler first (unless the Ethernet handler owns the vector).
	.section .text
	.align 2
	.global _detect
_detect:
	mov.l	r8,@-r15
	mov.l	r14,@-r15
	sts.l	pr,@-r15
	add	#-8,r15
	mov	r15,r14
	mov	#0,r8
	mov.l	r8,@r14
	mov.l	L_tail,r1
	mov.l	r1,@(4,r14)
	mov.l	L_flags,r1
	mov.l	@r1,r0
	tst	#1,r0
	bf	1f
	mov.l	L_setisr,r0
	mov.w	W_860,r4
	mov.l	L_isr,r5
	jsr	@r0
	mov	r8,r6
1:	mov.l	L_taskfile,r0
	mov.w	W_2710,r5
	jsr	@r0
	mov	r14,r4
	mov.l	L_count,r1
	mov.b	@r1,r0
	cmp/eq	#1,r0
	bf	3f
	mov.b	@(4,r1),r0
	cmp/eq	#1,r0
	bf	3f
	mov.b	@(8,r1),r0
	tst	r0,r0
	bf	3f
	mov.b	@(12,r1),r0
	tst	r0,r0
	bf	3f
	mov	#1,r8
	bra	4f
	mov.l	r8,@r14
3:	mov.l	L_msggd,r4
	bra	5f
	nop
4:	mov.l	L_msgcf,r4
5:	mov.l	L_printf,r0
	jsr	@r0
	nop
	mov	r8,r0
	add	#8,r14
	mov	r14,r15
	lds.l	@r15+,pr
	mov.l	@r15+,r14
	rts
	mov.l	@r15+,r8
W_860:	.word 0x0860
W_2710:	.word 0x2710
	.align 2
L_tail:	.long 0x0090A000	! task file bytes 4..7: cyl high 0, drive A0, command 90
L_flags:	.long 0x0C1298A8
L_setisr:	.long 0x0C0A9060
L_isr:	.long 0x0C092AE0
L_taskfile:	.long 0x0C0A7700
L_count:	.long 0xB80001C8
L_msgcf:	.long 0x0C121B48
L_msggd:	.long 0x0C121B64
L_printf:	.long 0x0C0DFF80
_end:
