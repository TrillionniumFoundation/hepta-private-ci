# Independent saved-evidence audit: global cost phase v1

## Decision

**The frozen first-run evidence passes the independently reconstructed
registered checks.** All source identities, case coverage, numeric gates,
representation gates, semantic checks, negative controls, and expected
refusals are consistent. This audit read saved JSON and performed standard
library arithmetic only; it imported no candidate, oracle, Torch, or pricing
module and executed no new forward evaluation or fit.

| Item | Independently checked |
|---|---:|
| Frozen source/dependency SHA-256 identities | 25 |
| Financial shapes / cases | 3 / 60 |
| Numeric comparisons | 1,797 |
| Representation checks | 955 |
| Semantic checks | 368 |
| Saved central-difference derivative values reconstructed | 384 |
| Saved renewal generation geometry terms | 528 |
| Expected domain refusals | 13 |
| Natural underflows retained | 143 |

The 384 derivative reconstructions use the saved independent high-precision
`plus`, `minus`, and `step` values. Their maximum relative reconstruction
difference is `4.052684808718656e-56`, consistent with serialized finite
precision and subtraction. Decimal precision is 120 digits and its exponent
range is explicitly enlarged; several finite-time flow references have
exponents below minus ten million and would underflow under the default
Decimal context.

## Frozen identity and independent artifacts

| Artifact | SHA-256 |
|---|---|
| `hx_global_cost_phase/result_v1.json` | `5f6c31718ac382b143dd2ac76b57c070cb6246324f462fbb77ccd348e656dbbf` |
| `hx_global_cost_phase/SOURCE_MANIFEST.json` | `07f834b42d252a5b9204dc90962532b1b647e20c9b8c8b400c1643d5071331b4` |
| `audit_hx_global_cost_phase_evidence.py` | `d85224992ef23bd70bb5fff8ac5d974f32f7b075892bddecb9273551dd6e7cf1` |
| `hx_global_cost_phase_independent_audit.json` | `1d6313bb3999cdd70805cfb2f312995805fe93961221ed19c4c08efd0d9829ac` |

The audit CLI accepts `--math-root`, `--result`, `--summary`, and a
create-only `--out`. The raw result may live separately from source, for
example in a public `evidence` directory. The math root must retain paths
relative to the frozen manifest. A reproducible invocation is:

```bash
python /path/to/audit_hx_global_cost_phase_evidence.py \
  --math-root /path/to/math \
  --result /path/to/evidence/global_phase_result_v1.json \
  --summary /path/to/evidence/global_phase_result_v1_summary.json \
  --out /path/to/new_global_phase_audit.json
```

## What the result establishes

The registered shapes have exact exponents `gamma=0.5,1,2`. The independent
input is `ell=log(K/Kmax)`; values of `ell` below zero, exactly zero, and above
zero are all covered. The active solution uses the full original HX pricing
on its positive-threshold side and the stated stable negative extension on
its negative-threshold side. Boundary squared, continuation-value excess,
event count, cubed event count, and the finite-time renewal flow retain their
separate derivative semantics.

The audit independently links every numeric comparison to its actual saved
output and oracle field, rebuilds relative-floor decisions, and checks all
ordinary/undefined derivative statuses. At the phase, raw boundary has
unequal one-sided derivatives. Raw count has an infinite left derivative for
`gamma=0.5`, unequal one-sided derivatives for `gamma=1`, and a zero derivative
for `gamma=2`. The composite phase-regular outputs use zero derivatives there.

All six controls omitting the reset-gap factor are retained. Five exceed the
predeclared relative-separation criterion, and one does not. The protocol
requires at least one separated eligible control, so it passes without
discarding the nonseparated control. The matched-threshold controls have
relative gaps approximately `0.381`, `0.345`, and `0.213`. Three naive
`Kmax-displayed_K` controls lose the phase distance to zero while the stable
distance is positive. Three raw-boundary and two raw-risk controls reject an
incorrect ordinary zero derivative at the phase.

## Error and representability limits that must remain visible

The largest threshold absolute error is `1.00866e-13` against a `2e-9`
absolute gate. The largest gated relative state, derivative, and flow errors
are approximately `9.23242e-12`, `1.61940e-11`, and `7.53297e-12` respectively.
The largest state-log absolute error is `1.61939e-11` against `2e-8`; the
largest flow-log absolute error is `2.13939e-8` against `2e-6`.

**Tiny cost does not have a uniform relative inverse guarantee.** For
`gamma_half/small_0`, `ell=-36`, displayed `K=3.370439714355869e-13`, the
normalized root residual is `1.7839260948077112e-12`, while residual divided
by cost is **`5.292858635655032`**. The registered normalized/root-threshold
conditions pass. They do not imply that cost reconstruction has a small
relative error at this tiny cost. The source also predeclares a matched-root
roundoff allowance: an exactly returned zero threshold can differ from a
very small nonzero oracle threshold, making an ungated relative error one.

The 955 representation checks consist of 625 nonzero representable values,
143 natural underflows, and 187 exact zeros. The logs and flags remain in the
raw result. Seven state values have underflowed to zero while their derivatives
remain representable and nonzero. Two examples are:

| Case | Underflowed value | Retained derivative with respect to ell |
|---|---:|---:|
| `gamma_two`, `ell=-1e-200`, event count | 0 | `-1.689076523404919e-200` |
| `gamma_one`, `ell=-1e-120`, cubed count | 0 | `-1.0808944187270199e-239` |

The largest derivative absolute error, `1.84991e86`, belongs to a raw-risk
derivative approximately `-5.74643e99`; its relative error is
`3.21923e-14`. Reporting only this absolute number or only a pass flag would
misdescribe the result. Tiny finite-time density and derivative references
can naturally underflow; the log-error gates are a separate retained test.

## Execution accounting and audit correction

The original qualification ran once in `2.544567291999556` seconds. It was
not rerun during this audit. The first auditor attempt stopped after
`0.0706502480` seconds because the auditor used naive left-associative float
addition for a saved generation gap, while the frozen candidate correctly
used a compensated sum. The difference was one ULP. The correction affected
only the auditor's geometry reconstruction; no candidate, gate, source
manifest, or result changed. The first auditor source and receipt are kept
as `audit_hx_global_cost_phase_evidence_attempt001.py` and
`hx_global_cost_phase_audit_run_001.json`.

The second auditor process succeeded in `0.1885153990` seconds; its internal
audit time was `0.1418548630` seconds. Its receipt is
`hx_global_cost_phase_audit_run_002.json`. These are saved-evidence processing
costs, not additional training or numerical qualification costs.

## Scope

This result qualifies a scalar, fixed-financial-shape interface in the
registered finite domain, using an independent log-cost coordinate. It does
not restore phase distance already lost by rounding an externally supplied
raw cost. It does not qualify a global Torch feedback implementation, joint
financial-parameter gradients, a temporal population, an encoder or multimodal
training run, or superiority to Transformer/SSM/SNN baselines. The first-run
oracle comparisons are finite numerical evidence rather than an interval
bound on the entire domain. The proof establishing a possible contractive
global phase feedback uses transformed risk and has a separate review.
