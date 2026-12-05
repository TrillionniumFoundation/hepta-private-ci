# One fresh T61 / Q91 / matched-gradient comparison with continuous-cost guards

This is a prospective new experiment, written before the T-gradient outputs
exist. The two prior 256-world batches and earlier64 are exposed research data.
They are excluded here, not reused as new confirmation. No new entropy or model
quality has been requested for this experiment.

## Fixed question, four arms and admission

Compare four fixed checkpoints against the original608e model on the same new
128IID and128OOD schedules: terminal-preserving T61, previous joint-linear/C0-NDU
Q91, and the final FISTA and Adam iterates from the already sealed T-gradient
program153106413edebbac3c29ceaeafcb0bafcc4e30c96bc4c0bd3cc0eceb3c44e082.
The baseline is the same original for all four paired comparisons.

T61 was selected as the first eligible proposal in a fixed25-target TRAIN menu:
6 were structurally excluded,19 primary LPs were run,5 infeasibility certificates
were produced and14 exact proposals passed. Preserve the entire search and its
69.873260599-second wall cost. T61's target is ordinal43/state19506/action5.
Q91 is a fixed historical control with a different selected target and safe set.
It is not an information-matched T optimizer. T's three optimization methods use
the same147 editable Q coordinates,34,878 exact constraints, original zero
displacement, delta2^-20, per-score error2^-35, L-infinity16 and L1<=128 budgets.
T's LP minimizes L1 subject to hard constraints; FISTA/Adam minimize a squared
violation surrogate. Their objectives differ, and gradient design occurred
after the TRAIN direct-edit result. None of those differences are concealed by
calling all methods equivalent training.

Both final gradient iterates must be fixed by complete checkpoint SHA256 before
EXECUTION_PLAN.json is created. Pending placeholders make preparation refuse.
No choice depends on gradient TRAIN margins, values or this new test. Finite,
shape-valid outputs within the fixed parameter domain are included even if
TRAIN quality fails. An invalid checkpoint stops the whole experiment before
entropy rather than dropping an arm or substituting an earlier iterate.

Admission verifies the complete85/48/4 network, all4,324 F64 words finite within
the native absolute bound1e6, the exact4,177 protected words, all non-network
fields, and exact L1/L-infinity displacement. Signed zero and invalid editable
words are checked before any masking. This is parameter admission only.

## Single independent schedule draw

Use the unchanged exact mixed-radix sampler and fixed existing public menus.
Draw128IID plus128OOD uniformly without replacement, excluding17,652 known
schedule13 hashes: original history, earlier64, prior linear256, and prior
joint256. Verify all known public records and their schedule identities. The
512 lost historical schedules remain unavailable; retain the conditional
collision bound, not an assertion that they were explicitly excluded.

Every256-bit entropy word is journaled and fsynced before its decision. Preserve
modulo-tail, known-history and duplicate rejections. At most4,096 requests;
failure does not permit another draw. Freeze all accepted public bytes, hashes,
ranks, domains and ordinals before the first reader call. An independent rank
encoder must verify the journal before scientific execution. It authenticates
the recorded derivation, not the operating system entropy source or all global
host history.

## Full evaluation and two separate objectives

For each fixed pair of schedules, call the original608e/608e feature reader
once, then every candidate's unchanged linear reader and qualified all-cost
NDU reader. Exactly128 feature +512 linear +512 all-cost calls =1,152 native
calls. These are graph-reader invocations, not equal-cost forward equivalents.
No model fitting, candidate reselection or live model mutation occurs.

The same feature reader binds baseline graphs and hidden words. Independently
recompute each F64 Q score, legality-masked argmax, immutable terminal score,
linear baseline value and coupled policy difference with Fraction arithmetic.
The terminal-preserving guarantee is not assumed outside TRAIN: verify actual
actions and all-state retention in every new world.

For NDU, use the fixed all-cost implementation
ac06fce76ce312dbd470ad5b27c85018862479819ad975f55251794ba5b489fa,
binary538e8e0c0bfdc49dc43c18a390a3b7b478616006d2baf3248725843c718297ea.
Independently reconstruct the F64-to-Q32 fees, complete fixed-policy suffixes,
comparison knots on[0,2S], downstream query closure, all exact value intervals,
five canonical coverage/value digests, and the first negative/unresolved
witness. Cost>=2S is saturated. Convex-combination interpolation applies to
each common fixed law between complete suffix knots; do not interpolate an
interval optimizer or assume a finite old cost closure covers all real costs.

Keep the native caps unchanged:65,536 queries per world,131,072 per pair,
262,144 suffix terms. Derive the second world's query cap using the first
world's actual source-defined query count. Check all cohort counts, objective
fields, exact root means and acceptance verdicts. The original finite-closure
profile is unchanged. There is no strict-gain-at-every-cost claim.

Linear fees are the actual F64 fee words, while NDU uses Q32 converted fees.
The two objectives are evaluated separately. An all-cost NDU nonnegative
bound alone is not treated as an exact linear-F64 certificate.

Report linear negative/unresolved native states and NDU negative/unresolved
comparison knots separately. NDU knot counts depend on the policy pair; they
are proof-domain counts, not common sample sizes or probabilities of failure.
Retain native-state counts, evaluation-query counts and zero-cost diagnostics
for every arm. A positive root average does not erase a single-state failure.

## Prespecified inference, no optional expansion

For each objective and IID/OOD domain, report four arm-versus-original
contrasts and T61-versus-Q91/FISTA/Adam:7 contrasts,28 simultaneous intervals.
Use the unchanged exact-rational familywise95% Hoeffding construction, sampling
without replacement bounded by the corresponding with-replacement inequality.
With n128 and alpha1/20, log(2*28/alpha)=log1120<8; verify this with an exact
partial sum for exp8. R=176776696/10^9 has R^2>8/(2n).

For linear paired gains use support[-D,D], D=2+the source-verified charge cap
(IID.616, OOD1.201); for NDU at C=0 use[-2,2]. The simultaneous half-width is
2D*R. Intersect exact per-root and final intervals with their physical support.
NDU population means here concern roots at C=0, while retention is tested for
every nonnegative additional cost in each sampled world. They are different
claims.

Keep every finite interval and positive/negative/exact-zero/unresolved count.
The intervals are too broad to certify tiny mean gains. This fixed sample can
expose structural regressions; it cannot prove market profitability. No
post-result narrower method, sample expansion, zero-discarding, sign-balancing,
arm dropping or best-arm-only report is allowed. No fresh model is trained
after the schedule draw in this experiment.

## Execution, retention and failure

This is a bounded CPU exact-arithmetic task on the existing ROG worker. Prior
unresolved Runtime Colab/Kaggle operations are retained and not replayed.
Parent1CPU/2GiB, CPUsoft1,200s/hard1,230s, wall1,500s, outer1,530s. Each native
child1GiB, CPU35s/36s, wall40s, file16MiB, always reaped. Record parent and
child CPU separately. Limits are safety caps, not target durations.

Require4GiB free space before draw/evaluation, cap new evidence at2GiB, and
reserve128MiB before every call. Preserve original compressed requests,
responses, stderr, exact hashes, partial results and failure diagnostics.
Before and after execution, re-read all pinned inputs, sources, executables,
plan, entropy and schedule bytes. An incomplete cohort receives no complete
experiment or population claim. Unknown dispatch is reconciled, not repeated.
