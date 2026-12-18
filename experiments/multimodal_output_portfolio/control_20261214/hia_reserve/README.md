# HIA anytime-emission reserve admission

This experiment implements and executes a small integer control kernel in HIA. It returns whether a proposed refinement preserves enough budget to emit at the current state and at every supported successor. The HIA source was admitted, compiled by the installed direct x86-64 backend, linked, and executed through the HIA workload service. The actual Rust Bellman solver and an independent Python predicate supply separate comparisons.

## Contract and invariant

The ABI is twenty `u32` scalar arguments: `budget`, `emit`, `refine`, `count`, and sixteen successor emission costs. The result is one Boolean. This bounded profile requires `budget <= 4096`, `1 <= count <= 16`, positive current emission and refinement costs, and both costs individually affordable from the current budget. Only after checking `refine <= budget` does the program execute checked subtraction. Every active successor cost must be positive and at most `budget - refine`; unused padded slots are ignored. Test padding uses `u32::MAX` so accidental dependence on an inactive slot is observable.

The caller must already have a positive remaining refinement horizon and a validated transition model: positive-probability support, successor identities, and model identity are outside this kernel. If the kernel admits an action, current emission is affordable and each supported successor retains an affordable emission after the refinement cost is paid. Applying the same rule at each transition preserves this integer-budget invariant along every supported path. This statement assumes the supplied costs and support are correct; it does not establish their empirical calibration.

## Executed evidence

| Check | Actual result |
| --- | --- |
| Frozen input cases | 126 unique cases: 70 admit, 56 reject |
| HIA native observations | Two runs of the same immutable image, each 126 cases; 252 calls, zero mismatches |
| Python/Rust comparison | 117 valid Rust models agree; nine invalid profiles are rejected |
| Core admission | Completed, canonical Core digest matches local assembly |
| Encoding check | Completed against the same backend implementation |
| Object artifact | 6,280 bytes, retained losslessly as `artifacts/reserve.o.gz` |
| Linked shared image | 17,808 bytes, retained by the provider and actually executed |

The Rust comparison invokes the existing `native_control` binary importing the production Rust solver. For one refinement step, it sets current emission utility to zero, successor emission utilities to one, and refinement charge to zero. Refinement is then uniquely preferred exactly when the reserve rule admits it. It checks the complete returned table and requires nonzero exits without TSV output for invalid profiles. It does not replace Rust with a copied integer predicate.

`NATIVE_RESULTS.json` summarizes verified results. `RUST_COMPARISON.json` records every Rust comparison. `evidence/NATIVE_OBSERVATIONS.json` retains both complete native observation report objects. Source, cases, immutable references, admission receipts, build receipt, evaluation receipt, requests, installed profile identities, and local file hashes accompany them.

The compiler used the `hia-direct` backend and `hepta.hia.program.direct-linux-x86_64.v1` profile. Its recorded code generation uses direct machine code, without C, Rust, LLVM, an external assembler, or a fallback. GNU ld 2.42 performs linking. The compiler itself is hosted in CPython 3.12.3 and is not self-hosted. Exact implementation and artifact digests are recorded in the receipts and `NATIVE_RESULTS.json`.

## Evidence limits

The two workload arms intentionally use the same image; their evaluation outcome is `unchanged`. They are two executions of 126 unique cases, not 252 independent cases. No speedup, lifecycle net benefit, deployment adoption, or whole-language correctness is claimed. Build metadata still reports `native_execution_qualified=false`; observed finite execution success does not change that broader qualification flag.

Encoding verification is a same-implementation check. The twenty-argument kernel exceeds the current independent Safe Core refinement profile, so this experiment does not claim an independent compiler refinement proof. It also does not provide floating-point NDU evaluation, tensors, automatic differentiation, GPU training, or an end-to-end multimodal model.

The provider retained and executed the full shared image. Local download of its final page remains unresolved under the original read job `1a2782ec89f-10ced-1c8ef`; no partial image is presented as a complete binary. Both complete native report objects were obtained and checked against all workload cases, but the remaining tail of the larger raw measurement artifact is unresolved under its original read job `1a278335abc-10ced-1c928`. The immutable full-artifact digests remain recorded; neither complete source artifact has been independently hashed locally. These collection gaps are distinct from the completed execution and per-case comparison. The full lifecycle cost ledger is incomplete, and unavailable costs are not treated as zero.

## Reproduction inputs

`python prepare.py` regenerates the explicit HIA assembly and the deterministic 126-case workload; it does not compile or execute native code. With a separately built native driver, run:

```sh
python compare_rust.py --binary /absolute/path/to/native_control --output RUST_COMPARISON.json
```

HIA execution uses the installed, pinned artifact/context/candidate/verify/emit/evaluate interfaces and the recorded profile identities in `evidence/REQUESTS.json`. Those retained request identities refer to the original operation and should be reconciled when recovering its results. A future independent experiment needs its own explicit identity, installed-profile checks, and full receipts; the Python generator is not an HIA backend.
