# Cell / RSI audit and bounded HIA editor comparison

Audit date: **2026-12-13, America/New_York**. Main source baseline:
`e76b324a27d8fdb4a3aeddbf2794123c860c48d5`.

The [Chinese audit](AUDIT_ZH.md) answers the architecture and seven-cell research
questions. This directory adds a small **executed HIA numerical kernel** and a
fixed-panel statistical protocol. It does not introduce a production selection
authority, a new self-improving model, or a replacement for the runtime.

The original repository already has an editor-by-target 2 x 2 EVOLVE-1 design.
Its [original protocol](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbc5562b5793889950c55b2ec1e9cad0442e7201/qualification/evolve-1-20261108/PROTOCOL.md)
and [retrospective exact summary](evidence/EVOLVE1_EXACT_SUMMARY.json) remain
separate. This work contributes a bounded implementation, source/target
pairing, conservative fixed-horizon uncertainty, and actual host/native
agreement. It does not claim to invent crossed editor evaluation.

## What is implemented

| File | Responsibility |
| --- | --- |
| `editor_delta.hepta` | Explicit typed HIA v8 assembly: paired score difference, two-stage editor-effect sum, strict integer confidence threshold. Invalid domain inputs trap. |
| `evaluate.py` | Fixed protocol and observation schema, panel/source matching, all-attempt cost declarations, cluster-based bound, exact rational lower bound, descriptive stage effects. |
| `test_evaluate.py` | Synthetic counterexamples for incorrect attribution, mismatched panels, duplicate sources, cost omission, failed edits, callback errors and statistical boundaries. |
| `qualify_native.py` | Pinned direct x86-64 emission, GNU ld linking, actual calls, independent VM comparison, isolated invalid-input traps and four full synthetic host/native panels. |
| `analyze_evolve_tradeoff.py` | Exact retrospective gain/retention utility sensitivity of the historical four-arm data; preserves the registered outcome and incomplete qualification. |
| `evidence/native/` | New execution records retained after rebuilding the transient environment. |
| `evidence/cloud/` | Actual Kaggle numerical replication, source/protocol identities, per-seed analysis and download verification. |

The language source is `.hepta`. Python handles protocol ingestion, hashing,
the conservative logarithm/square-root calculation and compiler hosting. GNU ld
links the directly emitted object. No C, Rust, LLVM code generator or external
assembler is used to emit this kernel. This narrow division is not a claim that
the compiler, evaluator or seven-cell application is wholly self-hosted in HIA.

## Estimand: distinguish the editor from its target

Let E0 and E1 be two frozen editors. Each edits exactly the same target T under
the same information profile and work-budget cap B. A frozen evaluator produces
a predeclared utility U in [0,1]. Raw task metrics or an NDU objective must be
mapped to this interval using a rule fixed before outcomes are observed.

For cluster c and target stage s, define:

```
D[c,s] = U(edit(E1,T[c,s]; B)) - U(edit(E0,T[c,s]; B))
D[c]   = mean_s D[c,s]
effect = mean_c D[c]
```

The unedited target score cancels in the difference of improvements. Both
records must nevertheless agree on it so that the producer cannot silently
change the comparison baseline. The initial and mature target stages are
assigned equal weight. A mature target getting better on its own does not
produce a positive editor effect.

`crossed_sum` computes `D[c,initial] + D[c,mature]` in integer score units.
Dividing the sum across clusters by `2*K*SCALE` is exactly the host's two-stage
mean. It is **not** the factorial interaction. The latter is
`D[mature] - D[initial]`, which the host reports descriptively without a second
statistical test. A positive overall effect does not establish improvement in
each stage. Stage-specific non-inferiority would require its own prespecified
acceptance criterion and error accounting.

The host also accepts one, three or four equal-weight stages; the dedicated
two-stage HIA helper applies only to two. `paired_delta` and `confidence_gate`
serve the general bounded host aggregation.

## Conditional statistical bound

There are K declared independent clusters. Arbitrary dependence is allowed
among a cluster's stages, including repeated use of the same target or source.
Each cluster mean lies in [-1,1], whose range is **two**, not one. For a single
fixed, prespecified comparison, Hoeffding gives

```
P(mean(D) - E[mean(D)] >= r) <= exp(-K*r*r/2)
r = sqrt(2*ln(1/alpha)/K)
```

Thus `mean(D) - r` is a one-sided lower confidence bound for the conditional
average expected effect. The denominator is **K**, not K multiplied by the
number of stages. The independent units must reflect the actual sampling and
shared training dependencies. Merely assigning unique hashes or random seeds
does not establish independence.

This comparison is conditional on the frozen pair of editor checkpoints. To
claim that an editor-learning method reliably improves across independently
formed descendants, the experiment needs independent formation lineages and
an appropriate higher-level analysis. Thousands of episodes from one trained
descendant do not establish that broader claim.

All scores use `SCALE=1_000_000`. With nearest-grid rounding, the error of one
paired difference is at most one score unit. The host therefore adds one unit
after conservatively bounding the radius. It uses an isolated 80-digit Decimal
context, correctly rounded `ln`/`sqrt`, an outward adjacent value after positive
intermediates, and a final integer ceiling. Selection uses the exact test

```
delta_sum > pairs * (radius_upper_q + 1 + minimum_effect_q)
```

The threshold is strict. The floating-point lower bound is display-only; the
numerator/denominator pair is retained for exact checking. The rounding allowance
does not cover arbitrary evaluator error, truncation at multiple hidden stages,
or a score normalization chosen after inspecting outcomes.

At alpha=0.05, K=100 gives a radius of about 0.244775. K=1000 gives about
0.077405. Consequently a synthetic mean of +0.1 is inconclusive under the first
bound and positive under the second. These examples check arithmetic, not a
formal power analysis and not observed Hepta learning. A tighter valid design
may be worthwhile, but cannot be selected retrospectively because it crosses a
desired threshold.

The protocol is fixed-horizon and single-use. It does not implement alpha
spending, sequential confidence sequences, repeated holdout access tracking,
multiple-comparison correction or selection-adjusted model-search inference.
Stopping when a positive bound first appears or selecting the best of many
unaccounted comparisons invalidates the stated guarantee.

## Source, budget and evidence semantics

The protocol freezes editor, evaluator, information-profile, budget-profile and
panel digests, cluster IDs, stage IDs, alpha and the minimum effect. The panel
digest commits the assignment of target, input and exogenous source; it excludes
scores, costs and outcomes. It is a content commitment, not proof of when the
commitment was produced.

`target_digest` identifies the checkpoint being edited. It may legitimately
repeat across tasks. `source_digest` identifies the complete exogenous sampling
manifest: task origin, environment, randomization seeds and dependencies. One
source cannot be split across nominally independent clusters. Distinct source
digests cannot prove that the underlying sources really are independent.

Every cluster/stage requires exactly one observation for each editor. Missing,
expanded and duplicate panels are rejected. Paired records must have the same
target, input, source and unedited score, and the frozen evaluator/information/
budget identities. Failed edits use the predeclared zero utility and retain
attempted work; an unchanged but valid returned target may instead be a
completed outcome according to the frozen producer policy. The implementation
does not discard failed proposals to make successful edits appear cheaper.

`work_units` is bounded accounting under a declared profile, not automatically
FLOPs, elapsed time, energy or money. It must include all work prescribed by
that profile. Costs incurred to create E1, search among editors, evaluate them,
migrate state or operate external services require separate lifetime accounting.
This module alone cannot assert net economic value. The actual Kaggle report
demonstrates why amortizing search cost matters.

Host callbacks are checked against exact reference semantics. A numerically
in-range but wrong delta, or a truthy string returned as a gate result, is
rejected. This catches integration mistakes; it does not authenticate a malicious
producer that controls the records and their declarations.

The output always retains:

```
fixed_horizon_only = true
evidence_authenticated = false
sampling_independence_verified = false
cost_completeness_verified = false
confirmation_reuse_verified = false
general_rsi_demonstrated = false
production_adoption = false
```

`POSITIVE_CONDITIONAL_COMPARISON` means only that the supplied fixed-panel numbers
satisfy the conditional bound under the external premises. This result must not
be used as independent EVAL authority or a production release receipt.

## Numerical domain and direct machine execution

The HIA kernel validates scores in [0,1,000,000], pair counts in [1,16,384] and
margin units in [0,16,000,000]. Its greatest threshold product is
262,144,000,000, safely inside signed i64. Deltas, crossed sums and multiplications
use checked operations. Host protocol sizes are limited to 4,096 clusters and
four stages, so valid host calls remain inside that machine domain.

The new retained execution includes 2,052 paired cases, 1,024 crossed cases,
seven threshold boundaries, 43 independent-VM cases, eight real child-process
traps and four full synthetic host/native panels. Eleven host tests pass. This
is finite verification, not a compiler-refinement theorem or a speed benchmark.

The earlier temporary clone and uncommitted gate were lost when the execution
environment restarted. These files were reconstructed and executed again. The
retained manifest binds the new source hashes; no missing earlier result is
relabeled as this revision's evidence.

## Reproduce the bounded qualification

Use Python 3.12 or later. Host tests use only the standard library. Native
qualification is explicitly Linux x86-64 and requires GNU ld. It refuses a dirty
or different toolchain checkout. The independent Hepta repository must be at
`e63949fb5030ad5f916a6626dc0ed84a0c02c94c`.

```sh
cd qualification/cell-rsi-evaluation
python3 -B -m unittest test_evaluate -v
python3 -B qualify_native.py --toolchain /absolute/path/to/Hepta --output /absolute/new/result-directory
```

The output directory must not already exist. Qualification keeps canonical Core,
admission/build/link records, traps, complete scenario records and a result
manifest. Native traps are isolated in children with core dumps disabled. No
production cell, weight, worker or policy is changed.

## Related work and next evidence

The architecture report maps seven roles to concrete experiments and HIA work.
Its next major gate is real-task benefit over a strong monolithic/fixed-graph
baseline at comparable total data, parameters and resource budgets, including
role lesions, retained-task evaluation and actual downstream owner consumption.
General RSI remains an open research claim.

Recent primary references motivating the distinction between target and editor:

- [Waiting for Godel, December 2026](https://arxiv.org/abs/2612.06167): fixed-target
  editor comparisons; task improvement did not consistently imply better editors
  in the studied harnesses.
- [AIDE2, September 2026](https://arxiv.org/html/2609.26457v1): useful accepted
  changes and held-out transfer, with an explicitly inconclusive outer-editor
  ignition comparison in section 3.6.
- [Python Decimal specification](https://docs.python.org/3/library/decimal.html):
  correctly rounded logarithm/square-root and adjacent representable values.

These publications did not evaluate this repository. The repository's historical
EVOLVE study and this new Kaggle replication are the project-specific evidence.

The [historical utility sensitivity](evidence/EVOLVE1_UTILITY_SENSITIVITY.json)
also guards against an overbroad negative conclusion. I1 has less adaptation
gain and less forgetting. Its mean difference under `gain - lambda*loss` is
`(-85 + 103*lambda)/1536`; at the historical discovery weight of two it is
`121/1536`, despite a negative gain-only contrast. This is a descriptive
tradeoff, not a newly preregistered primary endpoint or a change to HOLD. It
does not include unknown physical costs and is not an accuracy difference.

```sh
python3 -B analyze_evolve_tradeoff.py --source evidence/EVOLVE1_EXACT_SUMMARY.json --output /absolute/new/utility-sensitivity.json
```
