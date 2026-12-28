# Restored HCSN input binding v1

`restored_hcsn_pen_request_v1` accepts independently retained
`HcsnCellMaterialBindingV1` pins and `RestoredHcsnPenInputV1`. It compares the
original Cell version, store, duty, contract, catalog floor and the full existing
Hepta manifest identity. The payload stays a regular, exactly 10,664-byte `File`.
The returned value is the existing `SharedTerminalRuntimeRequestV1::LoadPenPhase`.

This adapter neither authenticates a Cell storage receipt nor issues authority.
Callers must not derive their expected pins from the same recovered catalog or
provider readback being checked. The existing caller supplies the real owner,
CURRENT snapshot, manifest and Replay policy. The original actor, pinned loader
and `HcsnPenPhaseV1` decoder still check the actual payload, CURRENT, Replay,
dataset withdrawal, expiry and numeric format. A profile JSON or matching hash
does not replace any of those checks. Predictions remain `DENY_ALL`.

Restoration should finish before opening the fresh owner registry snapshot and
queueing this request. If the actual registry advances before the actor consumes
the snapshot, its existing exact-snapshot check can refuse. There is no fallback
to a snapshot carried by Cell, no renewed grant, no automatic publication and no
new producer/selection/FinalUse path. The HCSNPD01 numeric ABI is unchanged.

The new tests under `hcsn_cell_input_tests.rs` are expressly **synthetic test
authority**, using the repository's existing HCSN publication fixture. Two tests
exercise binding-only refusal and the original actual-payload check. The two
ignored-by-default native qualification entries require explicit
`HEPTA_HCSN_CELL_EXAMPLE` and `HEPTA_HCSN_CELL_EXAMPLE_SHA256` inputs and must be run
explicitly; a missing input fails them. They invoke the actual ordinary Chain
example in explicit pack/reserve/acknowledge/seal-source/restore processes,
carry the same original contract and duty, retain independent pins before recovery,
require source-cache deletion, and use the recovered file through the actual
owner actor. They check eight raw rows, fresh Replay revocation and fresh CURRENT
registry corruption. They do not establish production CURRENT, product model
approval, learning efficacy, adoption, funding settlement or FinalUse.

Each explicitly named child has a 10-second local functional bound. This is
fixture protocol v2, distinct from the previous new aggregate 10-second setup
experiment and its preserved failures. Complete phase and total times stay in
the evidence. The existing synthetic manifest and CURRENT expire after 30,000 ms;
the original test Replay grant lasts 3,600 seconds. None of these lifetimes or
grants is extended. The CURRENT-corruption control must finish before the
original publication expires. The caller's
installed runtime remains external; restored descriptors never execute code.
