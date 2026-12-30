# Cauchy encoder qualification executor

This executor implements the unchanged protocol in PR #7777, frozen at
`45f0a6017294b0e4e5242247e168b1d14862c195`. Its manifest SHA-256 is
`7af9e95df9f1fbf4fef259f0166be1024423e80f39e3519c52fa3e14953b7612`.
The Rust subject is the full original workspace at
`af4784cdbdc057e9664c48dc3033f961f758d154`; the actual HIA compiler and native
runner are `TrillionniumFoundation/Hepta@f33d8da316de8fdf27b504371f1a5310997ff548`.
The workflow reuses the pinned Ubuntu, Rust, just, nextest and artifact actions
from PR #7729. It runs only on this independent research branch.

## Evidence contract

The Rust probe includes the unchanged original `encoder.rs` and calls its
canonical decoder, `Driver` and `SharedEncoderOwnerV1`. Every expected feature
comes from that executable. HIA executes the frozen checked Core through actual
direct machine emission and `ld` linkage. No interpreter supplies expected
values or substitutes for either executable.

All five batches, both phases, 10 native controls, 8 owner controls, 8 ingress
controls, 3 artifact controls and 3 frozen unit controls remain unchanged. The
runner checks all words, input/feature digests, order, cardinality, read-only
snapshots and original Driver work counters. Warmup moves the same Driver out
of the owner once to observe its counters, then rewraps it without a new decode,
forward or counter reset. There are exactly 763 positive physical forwards per
implementation, including 109 warmup forwards; no CellHead is evaluated.

Preparation, Rust build, HIA build, each actual process invocation, readback,
CPU and wall costs are recorded separately. FFI time excludes child startup,
buffer reset and hashing; those remain in native outer cost. Rust owner time
includes its validation and shared feature construction, while Driver cost
covers the original arithmetic. These boundaries do not justify a training or
statistical speedup claim.

The artifact contains exact protocol and runner files, relevant original Rust
source bytes and hashes, complete HIA source and ABI documents, Rust binary, Core, ELF,
requests, captured bytes, full command logs and a hash manifest. Source and
executable identity are checked before and after execution. Every failure is
retained; a numerical result alone is not overall qualification. Final gates
are the original crate tests with zero retries, scoped `just fix`, then `just
fmt --base` in both workspaces with no subsequent tests; any source change fails
qualification. Both probe placements have a format check before execution.
Native child observations follow the pinned f33 API: they retain actual buffer
snapshots and stdout/stderr hashes; that API does not expose the raw streams.

Review stages are the probe/evidence adapters, followed by orchestration and
the qualification workflow. No production module or dependency changes. This
stage reads only the frozen encoder and training prefix, never a consumed final
set, and gives no training, adoption, reward or model-equivalence authority.
Execution status is pending until an actual workflow artifact reports success.
