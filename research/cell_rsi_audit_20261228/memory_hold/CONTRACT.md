# Frozen memory-hold experiment contract

## Existing implementations inspected first

The frozen research head is `f564ad396e3142fa306b6a40305c6c24b33f539d`.
`source_review/SOURCES.json` pins the complete reviewed source bytes. This branch
already has a real `TemporalTraceConfigV1`, Temporal/MEM joint journal, integer
parameter-memory model, and a source-bound HCSN ridge readout. It is incorrect to
describe Temporal or MEM as absent.

TemporalTrace uses the implicit-Euler Q24 rule
`x' = trunc((tau*x + dt*drive)/(tau+dt))`, initializes the first lineage at its
first drive, and binds config/scope/objective/body/sequence/strictly advancing
time. Its source explicitly disclaims continuous-time/subdivision invariance.
The Temporal/MEM journal checks two distinct cells under one owner/table/anchor;
the two steps are still separate commits and observation grants no effect rights.
The integer memory readout validates tensor/manifest identities and produces a
prediction, not a trusted source revision. The HCSN shadow readout pins its
feature origin and frozen flow and remains read-only. This experiment preserves
these distinctions and proposes an additional exact hold payload operation; it
does not replace these mechanisms or claim their production integration.

## Question and task

Can an explicit write/hold memory plus a readout independent of elapsed horizon
repair the observed long-gap representation problem on a specified retrieval
task? This is a new independently generated two-address last-write task, not a
relabeling of the previously observed stem gaps. It is not a neuroscience
replication, universal memory benchmark, complete MEM cell, or RSI result.

Each event is a 32-coordinate F32 raw frame. Coordinate 0 is a signed Q12
payload; coordinates 1/2 specify one of two addresses; 3:6 are a noisy event-code
embedding; remaining coordinates are nuisance. A terminal query names one
address. The continuous target is the payload of its latest legitimate write.
Every episode initializes both addresses, has additional overwrites, and has
interleaved distractors. Cue position and last overwrite vary. Targets have no
added label noise; the earlier 0.125 Bayes-noise value does not apply here.

All models may consume the same raw stream, the explicit episode boundary and
the current terminal query. Padding is excluded by transport length; it is not
an input event. No model receives the true event-kind array, target, pair ID,
future query address during a past write, or evaluation labels. Payload/address
coordinates, terminal-query semantics and gate feature coordinates are declared
architectural priors. Thus learning the write gate is not representation learning
from untyped pixels or language.

The oracle marker parser knows which code means write and therefore has task
knowledge. It is a classical exact last-write table, not a novel biological
algorithm or equal-prior competitor. The learned gate sees code coordinates but
is trained only from terminal continuous targets; it receives no supervised
write/nonwrite labels. Gate accuracy may be measured afterward using hidden
generator metadata, which never enters fitting. The learned readout is an
affine function of the selected stored value, fitted on training episodes only.

## Frozen comparisons

`PLAN.json` fixes all seeds, sample counts, methods, thresholds, optimizer and
budgets. The soft gate has three weights and one bias; the readout has two
address-specific coefficients and one bias. Training uses 600 Adam steps at
0.03 on 256 episodes. The hard version thresholds the same learned gate at 0.5;
one control keeps the soft-trained readout, another refits its readout solely on
hard-gated training states. This distinguishes exact storage from readout
calibration. There is no test-driven threshold or optimizer search.

Classical controls include the exact last-write table, a last-eight-event window,
and the average of all recognized writes per address. Other controls are the
reviewed TemporalTrace formula at fixed tau 8, the original fixed DirectProgram
stem with a learned ridge head, and a query-only ridge head. The temporal control
is a source-bound numerical reproduction, not a new Rust/HIA execution. The
direct stem uses the existing Torch consumer when the experiment runs on Torch.
No biological novelty or superiority over a correctly specified dictionary is
claimed if the adapter simply matches that dictionary.

## Fresh evaluation and its negative control

Only after the training artifact and code freeze are sealed does evaluation
generate the declared test streams. New seeds, longer prefixes, more overwrites,
wider payload ranges and new nuisance generators differ from training. Tested
gaps are 37, 257, 2049 and 8193; none of these gap values was used in the earlier
stem/causal results. Base episodes are reused across horizons to measure hold
invariance; these are correlated observations, not independent samples. The
independent sampling unit is a base episode within its generator.

The negative control changes some nonwrite markers into valid-looking write
codes at probability 0.002 while the target still refers to legitimate writes.
All raw-stream methods, including the task-knowledge parser, see the same
corrupted marker. No privileged latent-kind oracle is included. This tests the
conditionality of write selection; it does not establish a general Bayes bound
for corrupted streams or claim that the numerical hold operation authenticates
events. An authenticated write authority would be additional information.

Report every method/horizon/generator: MSE, MAE, maximum error, sign accuracy,
numeric state retention, write false positives/negatives, sample/input hashes,
elapsed time, state/parameter bytes and available process memory measurements.
Source/code/model identities are recorded. Failures and numerical differences
stay in the outputs. No candidate is promoted after these tests.

## Cell responsibilities and identity boundaries

PERC supplies the bounded typed event frame and provenance. MEM stores a payload
and explicit validity bits. LEARN fits gate/readout using admitted training
targets. CTRL selects the memory/query contract and budget. PRED may consume the
retrieved state without treating it as an outcome. VERIFY owns the independent
evaluation and corruption controls. ACT remains responsible for effects; a
retrieved value is not permission to act.

The research adapter will bind scope, session, model artifact, codec, objective,
source frontier, generation, writer epoch, exact next sequence, monotonic time
and predecessor. Reset creates
a new session explicitly. Hold keeps payload bits unchanged while sequence/time
and the checkpoint digest advance. Integrity hashes do not authenticate the
producer or grant owner authority; the existing runtime must provide that.

## Exact hold theorem and its limits

For a finite encoded payload `m`, define `HOLD(m) = m` as an identity branch with
no arithmetic, normalization, cast, aging or other writer. If the same admitted
schema/owner/session applies, there are no intervening writes/resets/corruptions,
and sequence/time remain representable, induction gives `HOLD^n(m) = m`
bit-for-bit for every admissible finite n. A deterministic fixed readout of that
payload and the same query is therefore horizon invariant. This does not imply
correct retrieval if the selected write was wrong or the payload itself was
wrong. It preserves the encoded value, not unquantized source information.

For the soft update `m'=(1-g)m+gv`, arbitrary payload preservation for all `v`
requires exactly `g=0`. A sigmoid normally gives `0<g<1`; constant distractor
input causes a factor `(1-g)^n` on prior state. Floating-point rounding may
temporarily mask a small update but cannot establish a universal exact hold.
For non-identical false-write probabilities `p_t`, without independence the
probability of any false write is at most `min(1,sum(p_t))`. For independent
equal-probability events it is exactly `1-(1-p)^n`. If, additionally, every such
write destroys the queried old cue and no later write repairs it, survival is
`(1-p)^n`. Address-specific writes, coincident equal values, and repairs invalidate
that last equality as a task-accuracy formula. These are event-selection bounds,
not universal task error bounds. Long-gap evaluation therefore records actual
gate false positives/negatives as well as exact hold-operation preservation.
