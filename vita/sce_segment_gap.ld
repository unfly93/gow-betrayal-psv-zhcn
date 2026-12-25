/* Keep at least 64 KiB of virtual address space between segment 0 (R E) and
 * segment 1 (RW) while preserving 64 KiB segment alignment. Without this,
 * vita-elf-create fails with "Cannot allocate N bytes for SCE data at end of
 * segment 0; segment 1 overlaps" whenever segment 0 ends within ~3 KiB of a
 * 64 KiB boundary.
 */
SECTIONS {
  . = . + 0x10000;
} INSERT BEFORE .init_array;
