# HIA native head for the frozen H3 finite-control model

This bridge places literal decision weights in a real HIA v8 program. It uses
the frozen base model from `finite_control_qualification/base`: 128 horizon-3
alpha vectors with two components each. It does not supply a text encoder,
learn unknown dynamics, train a language model, or grant effect authority.
Bayesian belief updates and the known physical model remain host computations.

## Interface and representation

The Linux x86-64 shared object exports `choose_h3(ready: u64) -> u64`.
`ready` is a Q30 probability in `[0, 2**30]`. Raw native calls outside that
interval abort; the Python adapter rejects them before invoking the ELF.

Let `S=2**30`, `T=2**32`, and `U[i,s]=floor(T*(alpha[i,s]+1))`, with each
binary64 alpha treated as an exact rational number. The full program selects
the first maximum of `U[i,0]*(S-ready)+U[i,1]*ready` using unsigned arithmetic.
It returns `(((best_score+S//2)>>30)<<7)|index`. Decode the low seven bits as
the policy index and the remaining bits as Q32 utility shifted by +1.
The common offset leaves the argmax unchanged. All admitted scores fit u64;
some exceed signed i64, so an unsigned comparison is necessary.

`NativeH3Selector.select_quantized(int)` consumes the exact grid input.
`select_probability(float)` rounds the host scalar probability to the nearest
Q30 value, ties to even. The belief contract is exactly `(1-p,p)`.
Results are advisory and explicitly carry `effect_authority="none"` and
`production_adoption=False`.

Each bundle file is read once into bounded immutable bytes. Weights are parsed
from those verified bytes; the verified ELF bytes are copied to a Linux memfd,
sealed against writes, growth, and shrinkage, and loaded through its live fd.
Failure to seal is an error. There is no mutable-path or host-argmax fallback.
The unkeyed binding establishes consistency, not caller authorization or a
security sandbox.

## Two retained implementations

The research bundle `research/hcsn_direct_programmed_20261227/hia_control`
contains the full 128-policy implementation. Its `compact` subdirectory
contains a separate, exactly compressed integer implementation. An independent
affine-envelope certificate proves the only winning integer policies are:

| Q30 ready interval, inclusive | Policy |
| --- | ---: |
| 0 through 55,658,492 | 9 |
| 55,658,493 through 899,875,193 | 13 |
| 899,875,194 through 1,073,741,824 | 77 |

The compact compiler rechecks all 762 strict endpoint inequalities against the
128 original coefficient rows. It emits two threshold branches and calculates
only the selected score. Executable alpha components fall from 256 to 6.
The compact `weights.json` is a byte-identical provenance copy of the complete
table: its `native_computation` field describes the baseline. Actual compact
execution is described by `compact/compression.json` and the compact source.

At Q30 inputs 55,658,493 and 899,875,193, both integer implementations differ
from the original FP64 policy index. The second also changes `emit` to `hold`.
These near-boundary differences are retained, not counted as exact FP64
equivalence. Grid policy regret is strictly below `1/2**32`; returned utility
error is below `1.5/2**32`. Host belief rounding adds the stated bound in the
adapter. See the research README and independent quantization review.

## Reproduce host construction and retained-native feedback

Run from the repository root. Generator output directories must not exist.

```bash
python -B tools/hcsn/direct_programmed_stem_20261227/hia_control/compile_selector.py \
  --base research/hcsn_direct_programmed_20261227/finite_control_qualification/base \
  --output /tmp/hcsn-h3-regenerated

python -B research/hcsn_direct_programmed_20261227/hia_control/quantization_review.py --check

python -B tools/hcsn/direct_programmed_stem_20261227/hia_control/compile_compact.py \
  --bundle research/hcsn_direct_programmed_20261227/hia_control \
  --output /tmp/hcsn-h3-compact-regenerated

python -B tools/hcsn/direct_programmed_stem_20261227/hia_control/qualify_feedback.py \
  --bundle research/hcsn_direct_programmed_20261227/hia_control \
  --base research/hcsn_direct_programmed_20261227/finite_control_qualification/base \
  --output /tmp/hcsn-h3-feedback.json

python -B tools/hcsn/direct_programmed_stem_20261227/hia_control/qualify_snapshot.py \
  --bundle research/hcsn_direct_programmed_20261227/hia_control \
  --output /tmp/hcsn-h3-snapshot-regression.json
```

These commands reconstruct weights/source and execute the retained ELF; they
do not replace the HIA compiler. The actual rebuild uses the installed `h`
HIA tool contract: discover profiles, retain source/workload with `hia_artifact`,
create `hia_context`, import with `hia_candidate`, verify Core admission,
emit shared output with `hia_emit`, verify actual native bytes, then run
`hia_evaluate`. Use the server-issued refs and current advertised schemas.
All successful request/report pairs are retained in `receipts/` and
`compact/receipts/`. The compact comparison imports and emits the same baseline
in its own context, because cross-context native artifacts are rejected.
No slot-adoption operation is used.

The full integer-grid certificate proves a mathematical source specification.
The native observations are finite tests. The installed native-refinement
checker reports `unsupported`; compact `int.mul.checked` lies outside its
Safe Core profile. Encoding checks are from the same installed implementation
and are not an independent proof of the complete machine semantics.
