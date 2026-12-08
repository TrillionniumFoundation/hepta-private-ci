# Explicit batch reception and ordinary initialization — PRETEST

The ordinary `hepta-learning-research` binary gains an additive
`initialize_tool_state_batches` operation with schema
`hepta.research-tool-state-batch-initialize-command.v1`. Its strict task contains
the existing complete `task` plus an explicit `batch_sizes` list. One to 16
batches, each with one to 32 members and at most 64 KiB, must cover every supplied
source in its original order. At most 256 bodies and 32 windows enter this bounded
profile. The old `initialize_tool_state` command/task/schema and single-record
receipt behavior remain unchanged.

The new command initializes only absent Tool Memory/Artifact owners from the
authored root. It cannot convert an old published lineage, reuse an operation
journal or renew a grant. It uses the existing namespace, Memory owner, shared
ModelUpdate dispatch and typed Artifact publication/cold read. There is exactly
one migration child in initialization. Old ten-file producer identity and
child schemas are unchanged. Full ordinary-entry cost includes receiving and
journaling every source, all owner/freeze/publication checks, the child and cold
reads. Partial returns and attempted-source/grant counters remain durable.

For each member, the owner first persists its complete SourceDraft intent,
appends its exact original public bytes as FileObservation, and preserves the
actual returned citation. One Memory record stores the full wrapper and cites
every member in order. The original Memory return must exactly match this body
and citation list before granting Replay. Complete grant intent and return are
separate create-only records. Verification means checked received bytes, never
historical execution attestation. The returned batch receipt distinguishes
`actual_source_body_count` from `actual_replay_grant_count`; the legacy
`actual_source_count` remains the grant count for compatibility.

## Original-body fixture

The five additional public bodies are copied byte-for-byte from parent commit
`c9de21483`, original archive SHA
`fdcfebe3d9a41bcee90fd955b6dec4edbcdf4354eb0e1d3316674288e00c8f64`, and original plan
SHA `fbef7704f216b7365140ad359454130a5a99f9eacf3ad154d555cede4c5e61a1`.
Every local member was checked against its original INDEX size and SHA before
creating the small test capsule; no original program or tool was invoked.
The capsule SHA is
`45148363daab2aa6a2a784e3415101ebaa2d596f744b77bf80b6da844cccdcc8`.

The new actual-owner test is frozen to 14 original bodies plus these five,
19 SourceDraft appends/citations, two Memory records and two Replay grants. It
reads complete citation/member bindings, drops/reopens the real Memory owner,
checks the retained cut and exact original bytes, revokes the first batch and
requires the whole 19-body scope to refuse. The remaining five-body grant may
still be read but cannot satisfy a full prior's source obligations. It invokes
zero child processes, tool calls, model fits or neural forwards. A separate
pure data test rejects incomplete or over-limit grouping.

This test source has not run. The batch ordinary command is also PRETEST; it
must be selected in a new explicit native epoch, not run over old identities.
The newer five observations may repeat the already identified `k2` mapping;
19 bodies do not imply 19 independent samples or new effective information.
Historical execution custody is false, independent science N and GoalError
labels are zero, and adoption remains NO_ADOPTION. Cross-process continuation
and an actual next task using the updated native current Artifact remain further
normal-entry gates rather than results claimed by this source phase.
