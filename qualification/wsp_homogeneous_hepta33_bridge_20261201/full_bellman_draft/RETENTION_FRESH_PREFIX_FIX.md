# Fresh-prefix guard correction (source only)

Parent: 6d9688c1254af0db757c05ab1837f671c47ce7af.

Root's full review found that the stated reject-any-nonempty-prefix contract did not inspect every field. In particular prefilled writer magic_confirmed could skip the magic write, and reader parsed_bytes_in_current_payload plus several counters were not checked. The previous source remains preserved in its immutable commit.

The narrow correction derives PartialEq/Eq for the two all-integer work structs and compares every work field against Default. The writer additionally checks frame_kind, frame_index, magic_confirmed and both current confirmed offsets. The reader additionally checks its current parse cursor. All existing boolean/string/buffer/option gates remain. The guard still sets only rejected_reentry before returning; it never clears original evidence.

The capacity document now describes the committed DRAFT codec and its wire caps; RSS/durability/owner qualification remains open. Mathematical function_tree and law_adapter_tree bytes are unchanged. No new test function, fixture, control or execution has been added.

New retention.rs: {"bytes":45486,"sha256":"e79850bb151fe446845edff3a3aec3914bce66000272fd1e1f54ca16c6b811a7"}.
