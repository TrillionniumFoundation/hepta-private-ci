# Paired-control uncertain-tail amendment V3

Prospective source change only: no rank-one compilation, test or model has run.
V2 remains retained as the preceding source and registration amendment.

An original candidate is now written with create_new/write_all/sync_all before
either journal notification of that candidate. A later journal failure therefore
does not prevent saving bytes that the solver already returned. Any incomplete
candidate file is left as observed; its completion is explicitly unknown.

The first journal write or sync error poisons that journal. No subsequent event
or Drop handler appends to that possibly partial tail. Drop instead attempts one
ordinary stderr HEPTA_MEMORY_RANK_ONE_IO_UNKNOWN_V1 record containing the original
directory, first error, uncommitted sequence and unknown-tail status. Stderr may
itself fail; an absent record is not proof that no work occurred. The owned raw
command, panic/abort traces and all extant candidate/journal files remain.

The research collector retains these literal unknown-tail frames and refuses a
complete qualification if any is observed. It independently parses each actual
journal sequence, compares each original artifact with the full HMCELL3 integer
oracle and with its paired arm, and checks exact integer objectives and actual
prediction request/return records. This is post-command readback, without a new
model execution. Partial files are inventoried even when qualification fails.

No power-loss qualification or parent-directory fsync claim is introduced.
All in-arm work, including the revised original-byte and journal writes, stays
within the same external arm timing boundary. All 32 original complete journals
and 320 full candidates are still mandatory, with no retries or substitute run.
