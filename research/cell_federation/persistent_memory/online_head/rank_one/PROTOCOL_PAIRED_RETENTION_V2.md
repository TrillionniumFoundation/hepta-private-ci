# Paired-control original-byte retention amendment V2

Prospective only; no rank-one control or build has run. The original paired
registration and V1 benchmark source are retained. Static review found that the
original final-arm artifact write could lose an earlier candidate if a later
prefix assertion failed. V2 closes this evidence-loss boundary before execution.

Every measured arm now opens its own create-only ORIGINAL.jsonl before state
construction. Each observe, proposal and actual raw prediction records its
request before execution and its actual return afterwards. A candidate is saved
as original HMCELL3 bytes, with create_new and sync_all, immediately after the
actual method returns and before decoder/oracle/quality assertions. Individual
raw predictions are journaled before their equality checks. Prefix completion is
recorded only after its checks succeed. NoUpdate or errors are retained as actual
returns and fail the registered positive workload; no replacement is run.

Each journal record carries its sequence and elapsed wall time. The optional
Drop record marks incomplete work and unknown unrecorded tails; it does not
reconstruct a successful result. If record I/O itself fails, original partial
bytes and ordinary panic/abort traces remain, and no sync success is claimed.
This is process-level test evidence, not power-loss or filesystem durability
qualification.

All this online evidence I/O, serialization, factor initialization/hash work and
state drop is inside the external run_arm interval. The inner interval is now
named numeric_checks_and_online_evidence_wall_ns; it is not pure numerical
compute. final_journal_seal_wall_ns is only the final completion record.
arm_through_persistence_wall_ns cuts before returned measurement construction;
outer_arm_call_wall_ns remains the comparison with identical outer boundaries.
The whole owned command additionally includes full control framing/cleanup,
compilation and all old scoped regressions. Nested times are not added.

The research runner must supply HEPTA_RANK_ONE_EVIDENCE_ROOT and validate all 32
completed arm journals and 320 original candidate files. Ordinary standalone
unit use may omit this optional artifact location; the fixed research gate
cannot. Finite R01–R08 emit their own literal actual results and abort counters;
they are not timed paired arms and do not acquire invented partial outcomes.

The prospective nextest command uses --retries 0 and --test-threads 1, leaving
the dependency/configuration and ignored-test selection unchanged. Official
references: https://nexte.st/docs/features/retries/ and
https://nexte.st/docs/running/ . The registered raw command and original output
remain authoritative if any infrastructure or collector check fails.
