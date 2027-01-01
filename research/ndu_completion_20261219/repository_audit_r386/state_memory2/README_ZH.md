# Memory state selection audit — SOURCE_ONLY

Formal accepted coverage remains 1953/3898 until Root performs the ordered join. This packet requests only two additional canonical full-source credits, removing exactly model/memories.rs and runtime/memories.rs from the fixed-85f parent remaining list. It does not count seven supporting caller files again.

The main finding is a production-reachable Phase-2 pagination race: independently read mutable OFFSET pages can return A twice after citation usage promotes B between pages. The proposed correction is one memory-database read snapshot through candidate selection and payload hydration, with the existing authoritative state checks preserved. A deterministic real-pool regression design is being prepared separately. This packet contains no production mutation.

It also records important counterevidence: atomic job ownership/running-cap admission, source-watermark finalization, bounded summary-only recall, and the distinction between the unused-by-Phase2 legacy full-row list and the actual paginated consumer. The file contains 40 existing tokio test definitions; none was run in this task.

Read NOTES_model.md, NOTES_runtime.md and SOURCE_JOIN.md for full scope, exact source counterexample and limitations. FULL_READ_LEDGER.json records continuous EOF coverage. DELTA.json and COVERAGE_CHAIN.json bind the exact ordered parent/after arrays. All source contents and fetch receipts are retained; immutable blob readback verifies storage, not Rust behavior.

No H, tests, compiler, model, provider, ordinary ref or dependency changes. Rust validation remains UNRUN.
