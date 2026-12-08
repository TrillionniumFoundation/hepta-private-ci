# Native shared operation fence, first stage

This stage extracts the existing V1 operation checks into
`codex-rs/hepta-neuron/src/cell_operation_fence.rs`. CellPartitionOwnerV1 still
owns the same SparseCheckpoint, SparseTick, admission and receipt types. Its
journal encoding, model permissions, capacity checks, commit settlement and
source-reset behavior are unchanged.

The shared implementation preserves both readback modes. Semantic lookup blocks
behind any pending operation; encoded-request reconciliation blocks only on the
same pending ID. Matching completed operations return their original receipt;
changed semantics or request bytes conflict. Commit replay requires the entire
receipt to agree. Snapshot CAS still compares the entire expected snapshot,
including definition, source frontier, writer epoch, revision and checkpoint.
These functions will also be used by the separately typed capsule interface;
they do not themselves dispatch, authorize a source or publish a capsule.

Validation used the existing desktop warm workspace and the required
`just test -p codex-hepta-neuron` command. The initial source did not compile:
two `Option::cloned` method references were ambiguous between shared and mutable
references (E0034). Job `1a2544ecb6e-e37d-1ac46` records exit 101 and
22.224586960161105 s. No tests or model steps were reported as passed by that
attempt. Its source pins and complete diagnostic are retained in
`evidence_v1/native_fence/fence_v1/`.

The repair explicitly names `Option::<&CellDecisionReceiptV1>::cloned`, without
changing owner logic. Job `1a254512bec-e37d-1ac68` records exit 0 and
40.33274760493077 s, with **444 tests passed, 0 skipped** (9.827 s test execution).
Then `just fix -p codex-hepta-neuron` passed in 28.25847330619581 s; its four
warnings concern existing unrelated test code. The jointly coordinated
`just fmt` job `1a2545412cb-e37d-1ac89` completed successfully. Final source bytes
were read back and SHA-verified. In accordance with repository instructions,
tests were not repeated after fix/fmt in this phase.

This stage is not a claim that agentd consumes FP64 capsules. It prepares the
shared fence without broadening V1 admission or introducing a research flag.
