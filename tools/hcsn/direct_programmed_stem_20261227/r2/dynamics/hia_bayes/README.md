# Native Q24 Bayes update for the frozen R2 event skill

This substage compiles the **16 existing event coefficients** of the qualified R2 base skill into a HIA v8, checked-u64, three-argument state-update kernel. It performs no fitting, backpropagation, optimizer step, or GPU weight update. It does not establish foundation-model capability or usefulness of the 0.1B/0.5B/1B dense body.

## Public call

```python
from tools.hcsn.direct_programmed_stem_20261227.r2.dynamics.hia_bayes.native_bayes import NativeBayes

native = NativeBayes(bundle_directory,
    "8ab3564fba24848d5dbf55d065f997ab28c4d336a00538c247221a567aec65b6")
ready_q24 = 1 << 23
ready_q24 = native.update(ready_q24, 0, 1)
ready_q24 = native.update(ready_q24, 1, 0)
```

`ready_q24` is an exact Python integer in `[0, 2**24]`. Action `0/1` means `hold/emit`; observation `0/1` means `quiet/active`. Each actual output is the next input state. Bool, floats, NaN, infinity and out-of-domain values are rejected by the wrapper before entering native code. The HIA function independently guards the integer domain. Scope, generation fencing and server authority remain responsibilities of the composing provider.

The loader verifies a caller-pinned binding digest and the complete profile/source/ELF inventory, then loads immutable sealed memfd bytes. This is content identity, not authentication. The artifact requires Linux x86-64 with the documented SysV calling and loader assumptions.

## Reproduce CPU construction

Run from the repository root, choosing a new output directory:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -m tools.hcsn.direct_programmed_stem_20261227.r2.dynamics.hia_bayes.compile_bayes --skill research/hcsn_direct_programmed_20261227/r2/dynamics/qualification_v1/model_base --output /tmp/hcsn_bayes_new_bundle
```

The compiler emits the HIA source, 436-valid/9-invalid workload, objective, cost policy, numeric profile and source bounds. Actual HIA compilation uses the installed contracts and requests retained under `research/.../hia_bayes/contracts/` and `receipts/`. The source text is registered as a HIA artifact, imported into a context, admitted, emitted through canonical `hia-direct` lowering, checked, then evaluated. No LLVM or external assembler generated this kernel. A separately identified linker was used.

The pretty workload is 98,081 bytes; its losslessly whitespace-compacted form is 47,155 bytes. Use the retained compact bytes for the HIA UTF-8 artifact interface's 65,536-character limit. Preserve the full unsigned-64 integer literals; do not parse and re-encode them through JavaScript Number.

## Reproduce native feedback qualification

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -m tools.hcsn.direct_programmed_stem_20261227.r2.dynamics.hia_bayes.qualify_native --bundle research/hcsn_direct_programmed_20261227/r2/dynamics/hia_bayes/bundle_v1 --skill research/hcsn_direct_programmed_20261227/r2/dynamics/qualification_v1/model_base --output /tmp/hcsn_bayes_new_feedback --binding-sha256 8ab3564fba24848d5dbf55d065f997ab28c4d336a00538c247221a567aec65b6
```

The qualification records each native output, the independent rational integer oracle, and an independently evolving FP64 session. Eight priors, three schedules and 128 steps give 3,072 native-feedback updates. The third schedule selects actions using the existing CPU-authored H3 policy from the actual native posterior; the H3 policy itself remains Python.

## Qualified result and retained limitation

- 436 single-step comparisons and 3,072 feedback updates match the integer oracle exactly.
- Maximum measured single-step FP64 difference: `1.3229622597421553e-7`.
- Maximum measured accumulated FP64 difference: `1.4881717225190272e-7`.
- Uniform mathematical one-step bound over the declared Q24 domain: `2.8465392506212144e-7`.
- Core admission and encoding rederivation passed. All-input independent machine refinement is **unsupported**: `E_HIA_SAFE_CORE: operation lies outside Safe Core: int.mul.checked`.
- The HIA compiler supports the checked multiplication/division and actually emitted and executed them; the independent proof profile is narrower. No substitute arithmetic was introduced to hide the gap.
- The evaluator compares the same artifact as baseline and candidate and reports `unchanged`; no optimization or performance gain is claimed.

See `HIA_BAYES_REPORT_ZH.md`, the exact proof/evaluation receipts, and `native_feedback_v1/QUALIFICATION.json` for the complete evidence and scope.
