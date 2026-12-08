# Actual native cold-process continuation

The native Rust example now executes the complete backend boundary. It loads
the full original one-context capsule and raw array index, seals a typed request,
invokes the pinned Python worker, consumes the saved successor and full typed
readout, then starts a second independent worker to cold-restore and read it.
Both workers retain the original durable request/result protocol. An unresolved
request is not permission to dispatch another operation.

## Observed numerical result

ROG job `1a25497de45-e37d-1b1cd` completed successfully. The context is
`860201__hcsn__0.025`, with four existing input examples and eight populations.
It advances the existing one-second state to 1.025 seconds under the original
frozen event-stream qualification.

| Observation | Actual result |
| --- | --- |
| Backend workers | Two distinct OS processes, PIDs 1697503 and 1697507 |
| Additional numerical work | 1 engine step, 4 kernel attempts, 4 successful kernel calls |
| Training / new scientific population | 0 / 0 |
| Complete state | All 32 arrays retained, including parameters, prior metric, matched track, eligibility and slow memory |
| Full readout | 6 typed arrays: feature, prediction, memory, credit feature, credit and integer tick |
| Existing reference comparison | All 38 arrays have exactly equal shape, dtype and raw bytes |
| Second cold read | All state and readout bytes unchanged |
| Unresolved requests | None |
| Source/adoption posture | UNANCHORED / DENY_ALL; HCSN remains HOLD |

The reference is the already completed `ef958895...` eight-context typed run.
Only the matching original context was read for comparison. The reference was
not rerun, and this equality check is not an independent task-utility sample.
It must not be reported as a new 408-array or 264+48-array experiment.

## Measured cost and source binding

The native invocation, including both workers and four read-only array-export
processes, took **0.881431450 s**. Descendant user/system CPU time was
0.602020 / 0.118243 s. Linux `RUSAGE_CHILDREN.ru_maxrss` reported **61,860 KiB**;
this is the recorded child-resource maximum, not an aggregate simultaneous RSS
measurement. The job cgroup's `memory.peak` was **94,228,480 bytes**, including
memory charges such as file cache. The additional old-reference byte comparison
took 0.013586839 s and executed no model step.

Desktop job `1a254937189-e37d-1b169` passed 451/451 neuron tests before building
the executable: 19.977267704 s including compilation, 11.132 s test runner.
Locked example build, Cargo metadata and stripping took 0.828352013,
0.209873133 and 0.026645638 s respectively. The 279 original library, dependency,
Cargo and toolchain files match their expected Git blobs with zero mismatches
(`1a254957a58-e37d-1b198`). These preparation costs are separate from the 0.881 s
native invocation and are not hidden in a zero-cost transport claim.

The executed stripped binary is 1,756,088 bytes, SHA256
`448e8b3b7eebb30e9c395c0cb86614b06669bf8e5cc1d46a49154d33dc3fe16b`.
It was compiled from example source SHA256
`de741e221b2d51a2a4b1afbf6ce044a902cc185c9cb613b0e2c54e7276208158`.
Its exact source and executable are retained. Scoped fix succeeded in
14.891250644 s; format succeeded in 9.510616919 s. The final formatted example
SHA256 is `605f7a1cb4dfc759e3f0f68922039173891ab2332e6ba66a41a5fe1aea8c34d1`.
The executed binary is identified by its pre-format source, not relabeled as a
newly tested post-format build. No tests or old numerical experiments were
repeated after fix/format.

## Remaining boundary

This establishes actual full-state transport and numerical continuation across
the native/process boundary. It does not establish independent signed CURRENT,
native training provenance, a live agentd owner, arbitrary new-task input,
learning/adoption gain or recursive improvement. The existing fresh HCSN utility
failures and 5 observed + 1 UNKNOWN clock roster remain unchanged. Actual owner
consumption and separately qualified new event/episode input remain the next
implementation stages; the old event-file contract is not relaxed.
