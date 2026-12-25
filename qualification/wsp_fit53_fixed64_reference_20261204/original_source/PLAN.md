# Fixed fit53 models on new public schedules: prospective design

Status: design and sampler only. No entropy, new schedule, policy forward,
Bellman evaluation, parameter fitting or quality selection is authorized by
executing the design checker. The separate execution freeze must bind the
qualified reference reader, all eight immutable models, source, environment,
statistics and this design before the sole draw begins.

## Scientific question and fixed models

Evaluate already fixed models under an independently supplied finite CTMC
environment, with the original TRAIN-fitted decoder confusion as a fixed
reference. The environment supplies outcomes and terminal rewards. Each policy
continues to use its own immutable stored transition tables, belief, bank,
encoder and readout. Environment tables must never be substituted into policy
features. This is a finite synthetic reference environment, not population
FullHX decoder truth, real market truth, general first-passage control or a
production deployment decision.

The unit of population inference is a public schedule for this one fixed
fit53 checkpoint family. There is no inference over independent training seeds,
other fitted encoders, or other training runs.

Bind root's `MODEL_SET.json`, SHA
`8e890e88c64a2051f0b9960a34952386d677bd58eb5ba1cca188df44f77996b6`:

1. trained Q / trained Belief, the original trained model `608e4f54...`;
2. trained Q / compiled 12-word Belief;
3. historical derived Q / trained Belief, `d64fe724...`;
4. historical derived Q / compiled 12-word Belief;
5. newly compiled Q / trained Belief;
6. newly compiled Q / compiled 12-word Belief.

Add exactly two existing matched-gradient endpoints, without fitting or
creating new combinations: the B49 FISTA model `a092c848989fd605232617044e648365a6e4dcf9cda29a09682c834fa71d7707`
and the Q147 FISTA model `a1a40894a3f6ebc4f8e311967f476ed26bdc046ef01c56df0e32000498775b1f`.
The latter retains the already compiled 12-word Belief. The former retains
the historical derived Q. These are eight complete fixed files, including
the no-edit trained baseline. Every byte is bound before sampling.

The historical `d64fe724...` baseline is the earlier masked proximal
least-squares Q edit selected at lambda .001 using the original sixteen
validation worlds. It differs from original trained `608e4f54...` in all
147 Q words; its other 4,177 neural words and all non-network fields are
unchanged. The previous two-world LP/FISTA results used this derived input.
They are not prior evidence of efficacy relative to untouched training.

## Fixed environment reference

Use `ENVIRONMENT_REFERENCE.json`, SHA
`776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7`.
It preserves 12 original F64 matrices from historical `truth_transitions.npz`,
SHA `3a62c48272d90b459622ed8818fddf36de983831fbc0c1306fc39b27345228f0`.
The independent law is the original 31-active-state plus two-refractory-state
CTMC, with declared raw parameters `[.1,-.15,.25,.1,.45,-.45,-.2,.2]`.

The reference decoder matrix is the original TRAIN calibration result from
64 balanced packets, counts `[[32,0],[0,32]]`, smoothed by
`(count+.5)/(row_count+1)`. Its recorded F64 values equal the original
model's C. It is not authenticated population confusion of the FullHX
network over all possible packets. No actual packet is decoded here.

Historical raw expm matrices have row-sum roundoff up to about 2.05e-14.
The new reader must explicitly qualify its independently normalized
environment-table interpretation. The raw asset remains unchanged. The
new typed profile and its exact source/binary identities are part of the
execution freeze; old same-law TerminalPermutation receipts cannot stand
in for this split-law reader's qualification.
It is not a byte-for-byte reproduction of the original training Oracle:
that implementation used the historical raw transition rows, whereas this
profile interprets the fixed historical T and C through explicit exact row
normalization.

Reward is the fixed-deadline sign payoff, zero for STOP or +/-1 for a
submission, minus the task's read, repair and elapsed-time charges.
Research edit fee is zero. Compute cost is reported separately; no net
economic or generalized NDU conclusion is inferred from this score.

## New schedule distribution, history and entropy

Exactly 32 IID and 32 OOD schedules will be accepted, in that order.
No quality-dependent replacement, additional batch, changed seed, early
success stopping, extension after a wide interval or selection of a winning
model is allowed.

The supports and uniform marginal probabilities are recovered from the
original `joint_data.cohort` and `joint_protocol.json` at source commit
`36e9ddd099e09688593bccf2c32d1dfabc39ac99`. In each domain independently
choose each of six durations, six drives, six reliabilities, six read prices,
six read delays, then one prior distance, uniformly from these menus:

| Field | IID | OOD |
|---|---|---|
| duration | .25, .5 | .25, .75, 1.5 |
| drive | -1, 0, 1 | -1, 0, 1 |
| reliability | .65, .85 | .55, .95 |
| read price | .03, .12 | .01, .18 |
| read delay | 1, 2 | 1, 2 |
| prior distance | .125, .375, .75 | .125, .375, .75 |
| elapsed-time price | .025 | .04 |
| repair price | .03 | .05 |
| missing probability | .08 | .16 |

Deadline and target tick are six; initial read budget is three. The
13-field schedule identity excludes id and unused packet placeholders.
Domain supports are disjoint because their fixed fee/failure fields differ.
There are `3*48**6 = 36,691,771,392` IID schedules and
`3*72**6 = 417,942,208,512` OOD schedules.

Sampling uses fresh 256-bit OS cryptographic entropy for each proposal,
integer rejection below `2**256 - (2**256 % N)`, reduction modulo N, and a
bijective mixed-radix decode of the resulting rank. Rejected entropy,
known-history overlaps and within-batch duplicates are retained with
their reason. This implements the original public marginal distribution
conditioned on the declared exclusions. It does not reproduce the original
PCG64 trajectory, which interleaved public draws with latent trajectories,
noise, packet seeds and failures. It does not claim that the original
benchmark or its distribution was never disclosed.

Exclude the 17,076 known 13-field SHA256 hashes bound by
`KNOWN_SCHEDULE13_UNION.json`, SHA
`69afe89f4e2106ef4418d7dfbb8ecadcdcdf412fb99e514947e753d4965b1ecc`,
plus accepted current-batch hashes. The selected historical worlds 0 and 32
and all 2,048 historical common schedules are in that union. The source
audit documents 512 old schedules whose raw content was lost; they cannot
be explicitly excluded. Arbitrary unrecorded external history is also
unknown. Accordingly, do not claim absolute historical non-overlap.

Conditional on independent uniform entropy, no relevant SHA256 collisions,
the lost set having at most 512 fixed schedules before this draw, and the
declared finite supports, a conservative union bound for hitting that
documented lost set is

`512*32*(1/(N_IID-17076-31) + 1/(N_OOD-17076-31))`.

This is a conditional probability bound, not a proof that no old schedule
will recur. It does not cover unrecorded history. Known exclusion and
without-replacement sampling preserve uniformity on each remaining
finite support. The sampler accepts at most 64 schedules, uses at most
4,096 entropy requests, and persists every entropy record before decoding
or acceptance. A draw marker is exclusive; any interruption is retained
and must not be hidden by starting another directory or key.

## Outcomes and predeclared statistics

The primary contrast is compiled Q / compiled Belief versus original
trained Q / trained Belief, separately in IID and OOD. Report all seven
nonbaseline-versus-trained contrasts, plus B49-FISTA minus B49-LP and
Q147-FISTA minus Q147-LP, giving nine paired contrasts per domain.
Neither a model nor a contrast is selected from observed results.

For every schedule and model retain complete native evaluation evidence,
root-value enclosure, action/State coverage, negative and unresolved State
counts and reasons, root gain enclosure, byte identities and elapsed cost.
Report every one of the 64 root-gain intervals, paired mean enclosures,
negative-root counts, nonnegative-root counts, unresolved-root counts,
and all-State preservation results. A root or State is definitely negative
only when its gain upper bound is below zero; it is certified nonnegative
only when its lower bound is at least zero. Remaining cases are unresolved.
An API or numerical refusal is a retained failure, not a dropped schedule.

For each of the 18 contrasts use a simultaneous familywise 95% conservative
Hoeffding interval for the finite-population mean on the known-excluded
support. Sampling is uniform without replacement. If an individual return
has range length D, a paired difference lies in [-D,D], with range 2D.
Use the conservative root charge bound

`Cmax = 6*max(duration)*elapsed_price + 3*max(read_price) + 6*repair_price`,

with all protocol numbers interpreted as their exact F64 rational values.
These sum bounds intentionally overcount mutually exclusive actions. For
the statistical range, use the deliberately larger exact rational charge
caps 616/1000 (IID) and 1201/1000 (OOD), and D = 2 + that cap. Their .001
slack covers the small number of F64 task-charge operations, rather than
rounding a stored fee word down to its decimal spelling. Before drawing,
the qualified reader must establish the same nonnegative charge/endpoint
contract and a source-level roundoff bound below this slack. If it cannot,
the execution freeze fails; observed quality cannot choose another range.
Mean bounds include the native numerical enclosure, rather than replacing
it with a midpoint.

The Hoeffding half-width is at most
`2*D*sqrt(log(2*18/.05)/(2*32))`.
For exact conservative arithmetic implement
`2*D*(165359457/500000000)`: the squared rational exceeds 7/64 and
`log(720)<7` can be checked from the positive exponential series. This
intentionally widens the interval. Clip only to the mathematically valid
population range [-D,D]. Report wide intervals and inconclusive inference.
No approximate t interval will be promoted to a finite-sample guarantee.
The without-replacement concentration inequality is Proposition 1.2 of
Bardenet and Maillard, *Bernoulli* 21(3), 2015,
DOI [10.3150/14-BEJ605](https://doi.org/10.3150/14-BEJ605).
It applies to the remaining finite support after fixed known-history
exclusion; no inference to the unexcluded support is substituted.

The primary mean-benefit qualification requires a strictly positive lower
confidence bound in both domains. A separate all-State preservation claim
requires no negative or unresolved States in all 64 full native graphs.
Failure of either is reported in full; a positive sample mean is not a
generalization or universal preservation certificate.

## Execution and evidence boundaries

No parameter fit or new training is performed. No Colab/Kaggle allocation
or unknown-provider retry is needed. The standalone reference reader runs
as a single low-priority CPU process on the already authorized Linux host.
Finalize executable limits with the qualified reader before drawing: at
most 20,000 States per world, all 64 worlds retained, process memory and
wall limits fail closed and never cause a smaller scientific cohort.

The qualified reader accepts exactly two schedules per request. The fixed
invocation order is IID pairs (0,1), (2,3), ..., (30,31), then the analogous
OOD pairs, with all eight models in the INPUT_BINDING order inside each
pair. Thus the single scientific cohort uses 32 fixed two-schedule batches
and exactly 256 intended native requests. A batch's quality rejection is
retained and never removes either schedule or stops later model requests.
Execution/integrity failures are retained; no confidence interval is
reported unless the complete 64-by-eight evaluation and all identity gates
finish. There is no model-fitting or quality-selection interface.

The qualified independent 100-digit outward-Decimal reader reconstructs
each new world once from its public schedule and the frozen reference law.
The same full graph then checks all eight actual policy action traces and
their values. Root values supplied to statistics are these independently
enclosed values, checked against the native coupled gain bands. Native
negative/unresolved State counts are retained separately from any sharper
independent enclosure. The two gradient-versus-LP contrasts use the same
fixed action traces and graph, without another native model forward.

All raw responses and source/model bytes remain in an independent remote
evidence directory, streamed and hashed. They are not all downloaded into
the space-constrained local workspace. Local deliverables contain the
complete small schedule/entropy/aggregate receipts, source and exact
private evidence pins. The execution freeze must state final CPU/wall,
per-response and total-storage budgets before entropy is read.

Freeze all candidate, law, historical exclusion, protocol, sampler,
statistics, reader/source, limit and invocation identities before sampling.
The sampler has no interface to policy quality. Its complete accepted
schedule file is sealed before any reader is invoked. Source/input hashes
are rechecked after drawing and after evaluation. Raw records, frozen
plans, rejected controls and all failures are preserved. No live Runtime,
model checkpoint, service or model pointer is modified.
