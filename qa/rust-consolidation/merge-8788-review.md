# PR 8788: typed Cell owner merge

## State and provenance

This is an ordinary two-parent merge of `f42e3301166abb982cf98653c71f2cee1fd436d9`
into the exact integration parent `02aa1cd65717fee6aa8c43b902d6ab57fc32c0c2`.
The ordinary merge base is `7f89575044851c99995b9eb6ac28e84c8e0b8629`.
The isolated branch is `review/cell-typed-owner-9d500`.

All six conflicted files and 17 conflict hunks have semantic resolutions.
**Native compilation and tests for this combined tree remain pending.**
The cloud environment has no `just` or Rust compiler. The attempted scoped
test, fix and formatter commands each failed with `just: command not found`.
The donor's recorded historical test results do not validate this merge.

The ordinary donor diff contains 15 Rust files and eight research records.
The PR's two topology Rust paths and codespell changes are already present in
the shared ordinary history; they are not applied a second time. Research
patches and ledgers remain historical records, not additional compiled modules.
The JSON companion lists every ordinary donor path, resolution and test digest.

## Conflict decisions

| File | Resolution |
| --- | --- |
| `cell.rs` | Combine typed kernel state with the current canonical bounded request digest. Keep buffer/candidate limits before hashing and replay lookup, complete frozen definition, time, source, owner and model validation, policy, representation and late abstention. |
| `cell_inference.rs` | Keep durable admission before the current control binding hook and native contact. Keep current host queue measurement, missing-cost refusal, original readback binding and canonical recovery request validation. Each hook carries the actual kernel's admission. |
| `cell_owner.rs` | Type the partition, snapshot, pending admission and proposal. Preserve Active/Dormant/Retired guards in all current owner paths, exact receipt/pending conflicts, checked revisions and CAS checks. Sparse split lifecycle methods remain specialized. |
| `cell_journal.rs` | Type the ordinary owner without removing any existing MEM, split, CURRENT, ACK, reservation, file length, witness or incomplete-tail recovery checks. Both current advanced profiles keep their original transition dispatcher. |
| `cell_journal_codec.rs` | Keep the current shared append/replay transition validator. Generalize the kernel step and checkpoint operations; preserve all current scope, policy, confidence/OOD, checkpoint size, deadline and abstention checks. The donor's older inline duplicate is not reinstated. |
| `lib.rs` | Retain every current MEM/split module, export and test; add the actual typed kernel and Temporal modules and public types. |

## Necessary composition changes

`cell_journal_profile.rs` provides a private, typed dispatch table. Ordinary and
guarded homogeneous journals use `Profile<K>::BASIC`. It rejects MEM or split
state, uses the same typed canonical codec, and cannot convert checkpoints to
another kernel. `Profile<SparseConfig>::SPARSE` delegates to the current complete
MEM/split dispatcher. Only the existing specialized constructors select it.
Historical Sparse scans still use that exact current dispatcher and lifecycle.
No public profile selector, runtime state cast or unvalidated checkpoint
constructor is introduced.

The ordinary read-only journal view now carries the same kernel parameter. It
retains the original shared lock, exact witness head, complete-tail requirement,
no-repair behavior and current-generation checks on open and each observation.
The published owner continues to prohibit in-place frontier/epoch reset. A
guarded header cannot be reopened as an unguarded owner.

The existing inference and readback traits, model adapter and concrete
`ControlledNeuronFeaturePortV1` carry a defaulted kernel parameter. Existing
Sparse callers retain the default. The concrete adapter derives the predecessor
from the actual typed checkpoint and retains the full definition, scope, source,
writer epoch, revision, runtime tuple, feature request and deadline binding.
The durable control journal, original result readback, unresolved generation
gate, one-shot dispatch and live clock checks are unchanged.

The eight additional composition files are listed in the JSON. No other crate,
dependency, lockfile, root worktree or protected branch is changed.

## Preserved tests and new regression coverage

All eight incoming tests in `cell_temporal_journal_tests.rs`,
`cell_kernel_compat_tests.rs` and `temporal_trace_tests.rs` retain their original
function bodies byte for byte. Only the Temporal test double's implemented trait
parameters change to match the typed admission API; no assertion changes.
All original current test bodies remain intact. The current journal suite gains
the donor registrations and a nested composition suite.

Four new tests exercise the actual composition:

1. `typed_temporal_control_recovery_uses_original_binding_and_durable_receipt`
   starts from a nonempty typed checkpoint, dispatches through a real original
   durable control journal, cold-reopens both owners and reads the original
   result without a dispatch clock or second worker execution. It commits the
   late abstention and reads the complete ACK cut through the typed journal view.
2. `typed_temporal_binding_refusal_preserves_pending_without_dispatch_or_read`
   covers both timestamp and clock-measured dispatch entries. The original
   admission survives cold reopen; binding refusal permits no backend contact.
   An unmeasured host queue cost continues to block readback before the hook.
3. `typed_temporal_transition_rejects_invalid_receipt_before_append` exercises
   out-of-range confidence/OOD, substituted scope and incorrect checkpoint size.
   Rejected commits preserve original journal/witness bytes, pending intent and
   owner snapshot across cold reopen.
4. `typed_temporal_current_fences_recovery_repair_and_live_readback` exercises
   the current-generation mechanism with an explicit test double. Loss of
   CURRENT blocks owner reads, recovery and repair. Read-only reopen refuses an
   incomplete tail without changing bytes; only the live original owner repairs
   it. The fixture does not claim Root admission or production qualification.

The two frozen Sparse compatibility tests still compare the original complete
1329-byte journal and restore its original witness anchors. Existing Sparse
MEM/split, original-reader, generation, queue-cost and strict transition tests
remain registered. No compile-time data file or Cargo dependency is added.

## Validation and remaining boundaries

Static inspection and the Rust/audit scoped `git diff --cached --check` pass.
The full diff check reports 68 trailing-space notices and 1 blank-EOF notice
in the incoming research patch records. All eight research records remain
byte-identical to the donor; their patch context is preserved. The eight donor test regions were
checked against the exact incoming Git objects and their digests are recorded.
There is no native pass claim. The next native run must compile and run
`codex-hepta-neuron`, including the current full suite and the 12 incoming/new
tests, then cover `codex-hepta-agentd`'s default Sparse control callers. Scoped
Clippy/fix and the actual workspace formatter are also pending.

Temporal production startup selection, published admission, calibrated runtime
qualification and heterogeneous Temporal/MEM or Temporal/split operation remain
outside the established path. Sparse history/export and the physical original
owner observer retain their current Sparse-only contracts. Merging the donor's
ancestry does not establish those product capabilities.
