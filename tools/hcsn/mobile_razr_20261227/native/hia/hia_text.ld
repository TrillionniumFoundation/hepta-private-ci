SECTIONS {
  .hepta_hia : ALIGN(16) {
    __hepta_hia_begin = .;
    KEEP(*hia_gate.o(.text))
    __hepta_hia_end = .;
  }
} INSERT BEFORE .text;
