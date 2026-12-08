# Exact native continuation request

`CellCapsuleRequestV1` retains the full starting checkpoint and complete event
bytes. Its semantic identity binds scope, definition, source frontier, writer,
operation, target clock, event bytes and deadline; its exact identity also binds
the state revision, original admission time and full checkpoint. A descriptive
binding never grants source currency or dispatch authority.

The constructor checks physical-clock order, alignment and summed step counts.
Read requests cannot advance time or carry extra input. Advance requests retain
the frozen codec's original event-file SHA requirement. This profile therefore
remains a qualified continuation of the original event stream, not a general
new-task input contract. A separate input-domain experiment must establish that
next boundary without rewriting old qualification evidence.

Successor checks preserve model/clock interpretation, all static component
identities, exact array roster/shape/dtype, and static array bytes. Read also
preserves all temporal bytes. The actual frozen backend still recomputes the
complete qualification components and checks source/runtime/domain validity.

The two added behavior tests use the original 710-byte event file, verify
semantic versus exact replay identity, and reject altered events, unaligned
time and a rehashed coordinate change at the same physical clock before any
dispatch. **451/451 tests passed** in `1a25485c93c-e37d-1b022`: 34.405612656 s
including compilation; 14.085 s test runner. Scoped fix
`1a25486a68e-e37d-1b038` succeeded in 26.003312129 s with no new fixes or warnings;
four pre-existing unrelated warnings remained. Format
`1a2548770f6-e37d-1b058` succeeded in 9.804802843 s. No tests were repeated after
fix/format. Complete source, output logs and preimages remain in the corresponding
Desktop `capsule_request_v1` proof directory; final hashes are committed beside
this report. This interface stage adds no research continuation, fit or utility
observation. Native process execution and actual current-owner use follow it.
