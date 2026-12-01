# Cauchy distance-helper comparison

The first real frozen qualification passed every numerical and refusal control,
but its HIA encoder was slower than the original Rust encoder. On its training-64
warm batch, HIA took 112.584 microseconds per row, versus 14.153 for the Rust
Driver and 16.369 for the full Rust owner. The exact source and complete evidence
remain in [#7795](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7795).
These scopes have different validation boundaries; their ratio is not a training
speedup or a statistical estimate.

## One explicit change

The actual f33 emitter stages every carried machine word through stack slots at
each block edge. The original distance loop carries thirteen machine words on
each of its two edges. `compile_helper.py` moves its unchanged `inner` and `term`
operations into a read-only, trapping helper with eight carried words per edge.
The caller retains output, scale, total and output position. It now makes sixty-four
real internal helper calls per positive encoded row, whose cost remains measured.

The static receipt attests only Core verification and exact preservation of the
two operation lists. It is not an executed native result or a timing result. The
actual numeric, bounds, validation-order and late-trap partial-output controls
must pass for both arms before any numerical qualification can be reported.

## Frozen comparison

`PROTOCOL.json` inherits the exact original input bytes, five batches, cold/warm
schedule, complete output checks, all named refusal controls and budgets. It
changes neither the old freeze nor the already qualified source. Each of the
three implementations executes 763 positive forwards, including 109 warmups.
No training, final input, new fit, task score, threshold selection or adoption is
part of this epoch.

The primary comparison is original HIA against helper HIA under the same f33
compiler, runner, ABI and machine. Their invocation order alternates by the
predeclared batch/phase parity. Rust remains the actual numerical reference and
a contextual cost measurement. Report cold and warm FFI timings alongside full
native process wall and CPU cost; do not select only the favorable scope. One
fixed schedule does not establish a statistical speedup or learning advantage.

## Execution and custody

The runner reuses source-pinned original evidence adapters, the unchanged Rust
probe and the exact original subject workspace. It retains both actual ELF files,
Core files, build receipts, compiler source, all request/results, complete checked
snapshots, command logs and a file manifest, on success or failure. The native
API exposes structured results and stdout/stderr hashes, not its raw streams.

CPU metadata is captured prospectively; it does not reconstruct the earlier
runner's missing CPU inventory. Original crate tests precede scoped fix and final
format, with no tests afterward. Both source trees and the exact measured binaries
must remain unchanged. The workflow is restricted to the new comparison branch;
no original scientific branch is updated or rerun.
