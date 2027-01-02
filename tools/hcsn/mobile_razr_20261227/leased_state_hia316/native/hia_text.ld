SECTIONS {
  .hepta_hia : ALIGN(16) {
    __hepta_hia_begin = .;
    KEEP(*leased316.aarch64.o(.text))
    __hepta_hia_end = .;
  }
} INSERT BEFORE .text;
