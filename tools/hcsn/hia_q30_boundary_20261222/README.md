# HIA Q30 boundary relaxation qualification

This directory contains one real HIA direct-machine deployment suboperator for
a normalized boundary. It is not a native implementation of the complete HCSN
cell, its floating-point channels, or BP training.

## Observed result

The canonical Core was admitted and emitted as a Linux x86-64 shared ELF by
the installed HIA direct backend, with GNU ld linking its generated object.
The emitted shared image has SHA256
14363bc98a7c2ed344eb53f109b9b5ceb39cba5b2ac866dbfc370b6bd221135c
(13,720 bytes); generated machine text is 724 bytes. The exact original object,
shared image and build receipt are retained in native/ and receipts/.

The frozen HIA workload has 402 cases: 125 endpoint-grid cases, 12 exact-half
and adjacent rounding cases, 9 invalid range guards, 128 fixed random triples,
and a 128-step declared chained path. Both the native and VM observations
match every frozen expected return/trap. The baseline and candidate deliberately
name the same immutable image. There is one tool evaluation, with the explicit
outcome unchanged; this is functional qualification and makes no speedup claim.

The supplemental task-owned process used actual native output as its next
state for seven sequences of 4096 steps: 28,672 native scalar calls. Every
state matched the Python arbitrary-precision integer oracle. No native state
left the box and no binary64 comparison exceeded the stated error envelope.
No model data, fit, weight update or runtime adoption occurred.

| Sequence | Largest observed normalized error versus binary64 |
| --- | ---: |
| constant_mid_target | 2.173085878e-9 |
| alternating_box_targets | 8.783884731e-10 |
| piecewise_target | 2.173085878e-9 |
| zero_alpha | 1.330460742e-10 |
| full_alpha | 4.346172311e-10 |
| unit_quantum_alpha | 1.816393272e-6 |
| varying_frozen_alpha | 1.944432504e-9 |

The small coefficient A=1 is an intentional pressure test: its roughly
1.8e-6 accumulated difference remains inside the roughly 1.9e-6 derived bound.
The results do not establish a uniform-accuracy zero-relaxation limit.

## Mathematical and machine-proof scopes

THEORY.md proves the guarded integer intermediate bound
2^60+2^29 < 2^63, the output box, nearest-half-up error, and the one-step and
multi-step approximation bounds. frozen/COEFFICIENTS.json retains exact rational
32/33-term alternating-series enclosures for the external exponential
coefficients. The native kernel computes no exp or floating-point value.

Core admission and the same-implementation encoding check are proved within
their recorded profiles. The independent supplied-ELF refinement request is
unsupported, with the exact reason retained in receipts/REFINEMENT_EVIDENCE.json:
E_HIA_SAFE_CORE: operation lies outside Safe Core: int.mul.checked.
That missing machine-refinement proof is not replaced by finite test success.
The integer input/output map is not an everywhere C1 training operator.

## Evidence and cost

- kernel.hiaasm and canonical_program.json are the exact source and admitted Core.
- native/program.o and native/program.so are the actual emitted bytes, not rebuilt substitutes.
- receipts/BUILD_RECEIPT.json and the verification responses retain exact
  compiler, worker, linker, profile, Core and image identities and proof scopes.
- receipts/MEASUREMENTS.json.gz is the complete original 1,326,942-byte tool
  measurement artifact, losslessly compressed; its decompressed SHA256 is
  acebacf180d108ddab85d534101f026c12ceebb58f05fcc1d3ed808fa96ce448.
- receipts/MEASUREMENT_AUDIT.json checks all 402 saved rows against the frozen
  expected observations, without another native invocation.
- results/QUALIFICATION.json and results/TRACE.csv.gz retain every long-step
  native/integer/float value and its error envelope.
- NATIVE_BINDING.json binds the supplemental run to the exact source, native
  image and already completed tool evaluation.
- FORMAT_RECEIPT.json records an actual just fmt on the identity-checked,
  task-owned isolated desktop source. HCSN Python is outside its formatter groups.

The HIA task-context tool cost before evaluation was 0.694000537 seconds,
including 0.251671414 seconds for emission. Evaluation took
26.438690610 seconds, including 22.778295734 seconds of disposable native-child
wall time; these inclusive scopes must not be added together. The supplemental
qualification took 2.379419353 seconds wall and 2.377541660 seconds CPU.
Model/discovery cost attribution is incomplete and monetary cost is unknown.
The full server cost artifact also contains unscoped operations from other
contexts; it stays in the task-private x230 capture, while
receipts/COST_LEDGER_TASK.json retains this context's exact entries, complete
scope limitations and source-artifact identity. Unknown costs are not zero.

## Public receipt projections (2026-12-27)

Five published path-redacted receipts differ from their original manifest hashes.
The [byte review](../../../research/hcsn_audit_20261227/runtime/Q30_RETAINED_BYTE_REVIEW.json)
records all 41 files. The [build projection](../../../research/hcsn_audit_20261227/runtime/Q30_BUILD_PUBLIC_PROJECTION.json)
verifies that exactly six path strings changed and every other field is identical.
The [capture and cost projections](../../../research/hcsn_audit_20261227/runtime/q30_remaining/README.zh.md)
also match complete original byte identities and prove one observed path-token
replacement each. Format and supplemental wrapper originals remain unavailable;
their whole-object projections are not established by retained success logs.
Original MANIFEST and NATIVE_BINDING identities remain unchanged. The public-only
package therefore does not satisfy the original build-receipt byte check; use
the retained original receipt or establish a new independently bound qualification.

## Reproduce within the stated boundary

The portable integer oracle and coefficient/workload preparation are in
prepare.py. Generate into a new output directory; existing results are never
overwritten. This preparation does not compile or execute native code.

For a fresh native build, discover and read the current HIA manifest and exact
profiles, retain the authored source/workload/objective/cost artifacts, freeze a
new context, admit the source, verify Core admission, emit canonical shared
output, request exact-image encoding and native-refinement checks, and evaluate
the entire workload. Use new request identities for a deliberate new experiment;
accepted or unknown operations are recovered with their original identity.
Current binary/profile compatibility and actual execution authority must be
checked again on a different runtime. No adoption operation is part of this study.

qualify_native.py executes the retained exact image only after all listed
bindings match. Its pure-u64 ABI is source checked and the exact opened inode is
loaded via /proc/self/fd. The original run was supervised for 60 seconds, with
30 CPU seconds, 256 MiB address space and core dumps disabled. A fresh
qualification requires its own new output directory and binding. The recorded
success concerns the actual retained image and finite cases, not every future
compiler, platform or full HCSN implementation.
