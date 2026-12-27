# HIA direct-programmed two-state renewal primitive

This directory provides a real HIA Core v8 program compiled by the installed
`hia-direct` Linux x86-64 backend. It computes the **two-state triangular affine
renewal update** used by the HCSN renewal-cell candidate. The state update runs
as native integer machine code. The continuous-flow coefficients are computed
on the CPU by the Python FP64 host reference and conservatively quantized to
Q30. No GPU training, numerical fallback, production slot adoption, or full
foundation-model implementation is part of this primitive.

The selected installed backend declares integer/bool external scalar arguments
and results, with no FP64 arithmetic or exponential opcode. Its actual manifest,
language/backend discovery, source retention, Core admission, build, verification
and evaluation receipts are under
`research/hcsn_direct_programmed_20261227/hia/receipts/`.

## Files and executable interface

- `renewal_q30.hiaasm`: explicitly guarded HIA functions `boundary_step_q30` and
  `ready_step_q30`; no generated C, Rust, LLVM IR or external assembler.
- `renewal_reference.py`: host FP64 continuous-flow coefficient construction,
  floor quantization, exact-integer oracle, and the frozen native workload.
- `native_runner.py`: loads only the hash-pinned shared ELF, sets the actual SysV
  ABI signatures, and executes native state updates without an arithmetic
  fallback. Invalid domains are rejected before entering this in-process ABI;
  native aborts are separately exercised by the isolated HIA evaluator.

From the repository root:

```sh
python tools/hcsn/direct_programmed_stem_20261227/hia/renewal_reference.py \
  --output-dir research/hcsn_direct_programmed_20261227/hia
python tools/hcsn/direct_programmed_stem_20261227/hia/native_runner.py \
  --library research/hcsn_direct_programmed_20261227/hia/artifacts/renewal_q30.so \
  --output research/hcsn_direct_programmed_20261227/hia/native_feedback_validation.json
```

The second command requires Linux x86-64 and the exact retained ELF. To embed
the adapter in a CPU experiment:

```python
from tools.hcsn.direct_programmed_stem_20261227.hia.native_runner import NativeRenewalQ30

cell = NativeRenewalQ30("research/hcsn_direct_programmed_20261227/hia/artifacts/renewal_q30.so")
scale = 1 << 30
b, a = cell.step(scale // 3, 2 * scale // 3, c=0.2, p=0.7, f=0.25, dt=0.4)
```

Both new states are computed from the old `b, a`; `b_next` is never substituted
for the old state during this update. `step_coefficients(b, a, coefficients)`
accepts a precomputed `(db, g, rb, da, ra)` integer tuple when the caller already
has the programmed coefficients.

## Arithmetic contract

Let `S = 2**30`. Every argument is a `u64` bounded by `S`, and the program also
checks `db + g + rb <= S` and `da + ra <= S`. It returns:

```text
B_next = (db*B + g*A + rb*S + S/2) >> 30
A_next = (da*A + ra*S + S/2) >> 30
```

All coefficients in this interface are Q30 integers. If either row bound or
any unit-interval input bound fails, the HIA program traps. Under the admitted
domain, each numerator before rounding is at most `S**2`; including rounding
it is at most `2**60 + 2**29`, which is below `2**61` and therefore below the
`u64` limit. Both returned values remain in `[0, S]`.

For fixed old Q30 states, flooring the FP64 coefficients and rounding the
output changes the normalized boundary state by at most `3.5/S` and the ready
state by at most `2.5/S`, apart from host FP64 coefficient evaluation error.
The report gives the repeated-step bound and measured native witnesses.

## Rebuilding through the installed HIA service

Do not treat this document's retained profile IDs as an execution permission or
as a live installation discovery. On a later run, discover the actual manifest,
read its language/backend and request schemas, retain the authored source and
the exact workload text, create a bounded context, import the source, verify
Core admission, emit a shared library, verify its native encoding, and evaluate
the artifact. Reuse accepted request identities for observation; do not replay
unknown operations under a new identity. The retained request/receipt pairs
record the actual successful experiment and the corrected rejected attempt.

The workload contains two `2**64-1` values. Preserve its integer text exactly:
ordinary JavaScript `JSON.parse` followed by `JSON.stringify` rounds these values
outside the `u64` domain. `workload.exact.retained.json` is compacted by Python
and its SHA-256 must match the retained workload reference.

Core admission and same-producer encoding rederivation passed for the actual
program. The selected independent native-refinement profile supports only a
narrow single-function Safe Core subset and returned `unsupported` here. Finite
native execution is not a general backend-refinement proof. This adapter is a
numerical research integration; the billion-parameter stem's dense matrices,
gates, readouts, tokenizer, memory, and role handlers do not run in HIA here.
