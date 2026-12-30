# HIA state-to-plasticity arithmetic qualification

This slice adds **eligibility generation/decay and homeostatic threshold update**
to the existing HIA vector-plasticity experiment. It does not introduce a new
plasticity algorithm, a serving Cell implementation or a learned RSI result.

`state_q24.hepta` exports two scalar functions on Linux x86-64:

| Function | Q24 semantics | Admitted domain |
| --- | --- | --- |
| `cell_eligibility(old, pre, post, decay)` | `clip(RNE(decay*old/Q) + RNE(pre*post/Q), -4Q, 4Q)` | `old ∈ [-4Q,4Q]`, `pre ∈ [-8Q,8Q]`, `post ∈ [0,8Q]`, `decay ∈ [0,Q]` |
| `cell_homeostasis(theta, activity, target, rate, lo, hi)` | `clip(theta + RNE(rate*(activity-target)/Q), lo, hi)` | `-8Q <= lo <= theta <= hi <= 8Q`; activity, target and rate in `[0,Q]` |

Here `Q=2^24`; RNE means round to nearest with ties to even. Invalid numeric
arguments return `i64::MIN` before any arithmetic update. Valid outputs cannot
equal that sentinel. The functions are pure; callers retain state and authority.
The largest product is `(8Q)^2=2^54`; prevalidated domains make signed i64
intermediates sufficient. This bound is a mathematical argument, not a proof of
the compiler. Eligibility clipping matches the existing sparse runtime's L1
projection **only for one coordinate**. Vector projection remains its own owner.

These equations follow `codex-rs/hepta-neuron/src/sparse.rs` at
`7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6`. Their two separately rounded products
must not be fused. `cell_head.rs` instead truncates its complete weighted sum
toward zero; this slice does not replace or reinterpret that head semantics.

## Existing vector source and explicit ABI adaptation

The runner requires the unchanged
[`plasticity_q24.hepta`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14b02a5e9d65289e72355922381f9acd878b9716/research/cell_rsi_20261213/hia/plasticity_q24.hepta),
SHA-256 `66d08c9b88ae467187dd409b9c6c7e87722721fdbe3aaed089ee765a4f4fe2c1`.
That source already implements projected three-factor deltas, group clipping and
global L1 projection for 1–256 groups. Its final L1 rescaling truncates toward zero,
while its two Q24 multiplications use RNE.

The historical compiler exposed a two-pointer slot ABI. Hepta main at
`1f42d962952a9ab76ac9d09be453d074e587b7fb` rejects that resource export. The runner
removes only its `exports` line and appends a typed u32 wrapper for the explicit
current borrowed-byte ABI. All original function bodies remain byte-identical.
Both original and adapted source bytes are retained with separate digests. The
current ABI's high 32 result bits are wrapper status; low 32 bits are Core status.
The harness supplies live exclusive buffers with surrounding canaries. This
does not qualify arbitrary foreign pointers or change an installed ABI.

## Run and inspect

Use a clean checkout of the pinned Hepta compiler and supply the exact original
vector file. Neither this command nor its driver downloads code or changes a
service. The result directory must be new:

```bash
python -B qualification/cell_biomimetic_kernel/qualify.py \
  --hepta-root /absolute/Hepta-pinned \
  --plasticity-source /absolute/plasticity_q24.hepta \
  --output /absolute/new-result-directory
```

`RESULT.json` records source/toolchain identities, actual object/shared builds,
native-call counts, finite comparisons and claims. `CASES.jsonl.gz` contains all
numeric inputs and observed results. Coverage includes exact Fraction references,
signed halfway rounding, clipping, endpoint and invalid domains, duplicate calls,
16 sequences of 128 state-to-vector steps, zero-factor controls, 256-group global
projection, frame rejection without mutation and source/profile refusal.

The compiler is the **hosted direct HIA backend**; GNU ld only links its generated
machine objects. Python runs the oracle and FFI harness, not the HIA operations.
No selfhost qualification, complete Cell parity, causal learning benefit,
performance advantage, external execution, production adoption or RSI is claimed.
Persistence, generation fences, eligibility history provenance, vector state,
whole-owner integration and future-task ablations remain separate work.
