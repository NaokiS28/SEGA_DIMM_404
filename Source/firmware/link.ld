/*
 * Where each part of cfboot.s goes in the 4.03 firmware. build404.py has the
 * same addresses, with the space there is at each one.
 */
SECTIONS
{
    /* Sega code that nothing uses: a CD read function and its helper */
    .drive_task     0x0C092720 : { *(.drive_task) }
    .loader         0x0C0930A0 : { *(.loader) }

    /* Freed by the shorter DetectDevice, see detect.s */
    .skip_gd_part   0x0C0A81F0 : { *(.skip_gd_part) }

    /* Unused gaps between Sega's functions */
    .skip_notify    0x0C091304 : { *(.skip_notify) }
    .health         0x0C09A400 : { *(.health) }
    .skip_disc_type 0x0C090AE4 : { *(.skip_disc_type) }
    .skip_same_disc 0x0C091BE4 : { *(.skip_same_disc) }
}
