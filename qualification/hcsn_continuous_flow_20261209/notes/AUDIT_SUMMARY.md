# Independent HCSN evidence audit summary

Reviewer: `/root/editing_literature`. Date: 2026-12-10 UTC. This summary covers
the independent evidence checks assigned to this agent. It is not a claim to
have independently read every repository line. All reported candidate results
come from frozen prior executions; the final evidence audits added no fits,
native model forwards, candidate selection or test tuning.

**Finding:** analytic CE Newton-CG closes the former square-loss-versus-CE
comparison for the frozen H48/H48+Q48 readouts. At identical CE objectives,
the analytic and two genuine autograd methods converge and produce the same
public-test argmax predictions at each lambda. A balanced 48-fit comparison
finds about a 1.12 geometric CPU ratio for the matched autograd-gradient path
over the analytic path on this shared CPU host. These results concern a small
frozen readout; they do not establish whole-encoder or multimodal-model gains.

The complete mathematical HX cell and additional exact control proofs are
separate achievements. They support a conditional differentiable single-cell
construction, while retaining explicit admissibility, numerical-domain and
phase-regularity limits.

## 1. Independent empirical audits

| Evidence | What was independently checked | Result |
|---|---|---|
| `ce_v2_independent_fit_audit.json` | All 18 seals, starts, inputs and source pins; saved F64 objective and gradient on 5,995 fit rows; exact F32 materialization | All 18 converged; objective discrepancy zero, maximum gradient discrepancy about 2.74e-17 |
| `ce_quality_v3_independent_audit.json` | Forty saved candidate logits, 19 fixed calibrations, all 22 final native panels, exact rounding, freeze and validation ranking, 18 raw method pairs | All checks passed; no test-driven reselection |
| `ce_paired_v2_independent_audit.json` | Four round seals, all 48 fits and eight warmups, AB/BA order, source/options/start identities, original coefficient and head bytes, full cost sums and geometric means | All 48 converged and all 24 paired gates passed |

The actual frozen CPU experiment used 5,995 training rows and 1,499 validation
rows, two frozen feature families, three lambda values and three solvers:
analytic Newton-CG, a true Torch-autograd gradient callback with the same
analytic HVP/Newton-CG, and Torch L-BFGS. Every arm had the same regularized
mean CE, initial coefficients and external gradient gate. The matched-gradient
arm is not an entirely autograd Hessian implementation. L-BFGS was required
to meet the same final gate and was not counted as a speed failure merely
because it used many iterations.

All ten classes occur in the fit split. Positive slope regularization and
removing the common-bias gauge give a unique finite convex optimum; the bias
is unpenalized, so global strong convexity with constant lambda is not claimed.
A gradient threshold is not a parameter, F32, logit or prediction-equivalence
certificate. The saved native output checks below supply their own evidence.

## 2. Quality, prediction identity and selection

All six solver/family winners were selected from validation only and were
uncalibrated: H48 selected lambda `1e-6`, H48+Q48 selected `1e-4`. Historical
comparators were excluded from selection. The final panel had 22 unique heads,
so no actual final-panel alias was used. The fixed selection hash was
`8ffd1a32f5096282cee0865db48cbdf726a21a10a35bb14496aa94f261341d3d`.

| Selected family | New analytic, matched autograd and L-BFGS | Historical CE comparator | Exact prediction comparison |
|---|---|---|---|
| H48 | 3,306 / 3,498, 94.5111% | 3,307 / 3,498 | Two changed argmax positions; one correct-to-wrong, one wrong-class change |
| H48+Q48 | 3,319 / 3,498, 94.8828% | 3,319 / 3,498 | All 3,498 argmax predictions match the historical comparator |

Across all **18 same-lambda method pairs**, correct counts and complete test
argmax vectors match in 18/18 comparisons. Logits are bit-identical in **0/18**
comparisons; F32 heads differ in 9 to 970 words. Maximum raw pair logit
difference is 0.083984375. Matching accuracy, matching full predictions,
matching logits and matching head bytes are therefore distinct statements.

H48+Q48 lambda `1e-6` happens to score 3,339 / 3,498, but it was not the
validation winner and was not promoted after seeing test results. The public
test is a historically observed regression set, not a new blind holdout.
Pre-freeze byte hashing of that historical input is disclosed separately from
candidate scoring. The independent audit found no test-based candidate rank.

Nineteen temperature calibrations used the fixed 64-update/68-evaluation,
fit-only scalar protocol. Exact alpha-times-F32 one-round-to-nearest-even
materialization was checked through an independent rational nearest-neighbor
method. H48+Q48 evaluation retained the original H48/bias and separate Q48
FMA ordering. Candidate/source/selection/evaluation seals, all saved train and
test logits, nonreadout model prefixes and native parity were checked. Actual
original evaluation counted 593,568 native forwards and 299,760 cached head
rows; the audit itself added zero.

## 3. Speed and full recorded costs

The balanced comparison comprises six family/lambda cells, four rounds and
two methods, for 48 fits. AB/BA order alternates by round and cell; all rounds
are retained. Each repeated F64 coefficient file and F32 head is byte-identical
to its corresponding original method/cell result. This does **not** say the
two different methods have mutually identical coefficients.

| Paired result | Verified value |
|---|---:|
| Geometric mean of the 24 CPU ratios, autograd / analytic | 1.1200462809 |
| Geometric mean of the 24 wall ratios | 1.1209132827 |
| CPU ratio range | 1.01591–1.32673 |
| Ratio of pooled CPU totals | 1.1085467061 |
| All 48 real-fit CPU / wall seconds | 33.0690283 / 33.1799098 |
| Eight warmup CPU / wall seconds | 0.7710937 / 1.4028029 |
| Four main-block CPU / wall seconds | 37.9410498 / 58.8805874 |

The geometric comparison corresponds to about 10.72% less analytic CPU time
within these measured paths. It is not a tenfold improvement, a whole-network
training speedup or a clean isolation of only backward-kernel cost. Finite
gradient differences change some CG/Newton trajectories: for H48 lambda
`1e-6`, analytic uses 12 outer steps and 1,971 HVPs, whereas the matched
autograd arm uses 13 and 2,505. The latter also has Torch/NumPy callback
conversion costs. Those costs and path changes are part of the result.

The shared ROG host had 32 logical CPUs and observed one-minute loads of
9.6089–16.2573, including unrelated user work. The team paused its own new
compute for the paired window; this was not an exclusive-host benchmark.
The original unpaired 18-run wall times show load interference and must not
be used to cherry-pick a fastest arm.

| Other recorded component | Solver or operation wall | Main-block wall |
|---|---:|---:|
| Original v1 six attempts, including two operational L-BFGS failures | 6.7367373 s | 21.7779866 s |
| Final v2 all 18 fits | 99.3155221 s | 337.9005334 s |
| Quality selection | 7.9817842 s | Same measured operation |
| Quality fixed-panel evaluation | 12.7547343 s | Same measured operation |

The v2 optimization portion is 98.9725643 s; final diagnostics add 0.3429608 s.
Callback-inclusive dispatch is 99.3784963 s and preparation is 0.9956835 s.
These nested fields are not independent costs to add twice. Main timings do
not cover the entire human/control/transfer wall time or every process import.
The first v1 L-BFGS failures were a noncontiguous parameter `.view` error,
not mathematical nonconvergence; their costs remain in the v1 total.

The independent quality auditor itself had a list-accumulator initialization
typo on its first attempt, fixed only in the auditor. Its approximately
0.305-second failed attempt and source identity are retained in
`QUALITY_AUDITOR_OPERATIONAL_CORRECTION.json`. This did not change any
candidate, source pin, selection, score or gate.

## 4. Numerical operator reviews and their scope

| Artifact | Independently checked conclusion | Retained limitation |
|---|---|---|
| `HX_PRICE_GRADIENT_V4_INDEPENDENT_REVIEW.md` | Fixed-V high-precision boundary/derivative chain, all financial coefficients and recovery synchronized; 138-case qualification | Finite declared cases; exact analytic primitive derivatives are not literal AD of every numerical branch; negative values remain |
| `FINITE_RENEWAL_INDEPENDENT_REVIEW.md` | Fixed half-line finite-generation density/count and all five physical derivatives, including delay | Same constant generator only; law existed in history; cost grows with the number of generations |
| `REFLECTED_PARAMETER_JVP_V2_INDEPENDENT_REVIEW.md` | All 8,991 v2 checks and source identities, including stable low-rate geometry derivatives | All 27 v1 failures retained; supplied-mass readout JVP, not full population-trajectory derivatives |
| `hx_regenerative_cell/FINDINGS.zh-CN.md` | Complete original HX equity and same half-line reset process composed in one single-cell interface; 21 scalar, 42 activity and 7 consistency checks pass | No coupled network or task training; coarse causal-grid diagnostics are not uniformly accurate |

The regenerative cell distinguishes matched cost from an independent cost
whose numerical value happens to equal the matched cost. Only the former
differentiates the full matching relation. Matched value is exactly `U=E`,
so its reset/delay derivatives vanish; a value-only matched loss cannot identify
those parameters. Its event-count and time-flow outputs retain those paths.
The cell exposes the original financial boundary and its nine derivatives,
but that boundary has zero dependence on initial state when financial
parameters are fixed. Transmitting only that fixed boundary would discard
input dependence. Margin/flow or a separately qualified cost-conditioned
neural boundary is required.

The reflected-population model and the financial half-line use different
generators/boundary contracts. Their qualifications must not be combined into
a nonexistent all-channel population theorem. The new mathematical control
notes provide one explicit same-generator route, with their own stated limits.

## 5. Conditional proofs and remaining learning scope

`REVIEW.md` independently approves the matched-reset global verification,
local cost derivatives, smooth sufficient-domain parameterization, global
positive-cost phase classification and compact feedback/direct-edit argument.
These are analytical results, not broad numerical or task qualifications.

Two non-smooth features are real model properties: the physical optimal
boundary has a derivative jump at the no-intervention transition, and the
exact expected-event-count channel has a state-derivative jump at the finite
threshold. The value channel's smooth fit does not transfer to that risk
channel. Ordinary BP is supported inside the declared smooth domains;
arbitrary streaming feedback is not covered by a stationary closed form.

The supplied-internal-target ridge construction is a valid direct controller
edit. It neither obtains those targets from final task labels nor trains all
physical encoder parameters. The frozen CE readout experiment uses historical
features and has not trained the new HX regenerative cell. No measured full
multimodal model, preservation guarantee for arbitrary edits, end-to-end
replacement of BP, or advantage over modern Transformer/SSM baselines is
established by these artifacts.

## 6. Traceability

Authoritative local evidence roots:

- `runtime_execution/native_v2_evidence/`: 167 source/result/head/seal files.
- `runtime_execution/quality_v3_evidence/`: all 330 recovered files; original
  archive SHA256 `cf97209f5c883e85335247bdcd270bef2bc77843163078cb3b9b843f1d696f83`.
- `runtime_execution/paired_v2_evidence/`: all 235 paired source/result/head/seal files.

Independent audit JSON SHA256 values:

- CE: `d2ee067fa59733fc7503e7b245acf70532886ecb9de44b6591f083afc77d1650`.
- Quality: `153bd426d91c2539c8dacd165dbc3b7fa60b85ef8a44db4357b9ea2aa748bead`.
- Paired: `541f7aa3266f6ca0e67f7aa1d54aa3bcf2da1e76063b540612a681b16dcc81f2`.

The JSON records contain detailed source identities, exact checks and individual
results. Successful empirical qualification remains confined to its frozen
roster. The proof review and this summary do not erase failed evidence,
reclassify undecided financial cases, or assert that every project blocker
has been closed.
