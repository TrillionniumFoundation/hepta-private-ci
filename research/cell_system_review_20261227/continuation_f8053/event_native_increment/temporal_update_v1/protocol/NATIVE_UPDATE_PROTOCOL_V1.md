# Native complete-matrix update v1 — preregistered contract

This stage is isolated from qualified credit v1 and forward v2. Freeze this
contract before compiling or measuring any updated weights.

## Scope, arithmetic and identity

The complete two-layer, 37,212-parameter Q40 stem remains the model. Exactly
the last-layer drive/time 8,320 weights and biases may change. HIA computes
the complete old-model forward and continuous-model temporal gradient;
there is no host-supplied gradient or primal tape.

An update episode starts with b=ready=1/2 in both layers and all 16,640
eligibility words zero. These are parameter-independent initial conditions.
Use 1–16 events and 28 targets per event, with the existing feature/target
domains and reset semantics. Keep parameters fixed throughout differentiation.

The returned old-model trace and eligibility belong to the old parameters.
A successful result also includes all candidate parameters, fresh one-half
primal state, zero eligibility, candidate Q40 mean loss and changed-coordinate
count. Bind the fresh checkpoint to the new complete parameter identity and
artifact. A changed parameter identity must reject old eligibility before
native dispatch. A no-change step preserves parameter identity but still
provides the explicitly fresh checkpoint.

For every selected coordinate simultaneously compute
theta_new=theta_old-trunc_toward_zero(alpha*gradient_q40), in Q40.
Require alpha in [0,1]. All frozen parameters stay byte-identical. Check the
candidate's complete original parameter range, matrix L1 and bias domains,
without projection or host repair, before numerical replay.

HIA evaluates the complete candidate forward on exactly the same initial
state, events and targets, with the existing Q40 sum((head-target)^2)/(2*T)
operation order. For alpha=0 require zero changed coordinates and exact
old/new loss equality. For alpha>0 require at least one changed coordinate
and old_loss-new_loss>=32 Q40 units. Otherwise refuse, preserving all caller
output bytes. Input bytes always remain read-only.

This gate establishes the observed deterministic Q40 episode objective
decrease. It does not itself establish a global F64/F32 objective theorem,
generalization or RSI. Continuous comparisons evaluate the real model at
the actual Q40 weights (exact rational multiples of 2^-40), not newly rounded
F32 parameters. The original F32 model identity remains separate.

## Frozen candidates and episodes

Rates are exactly 0,1/64,1/16,1/4,1. Every first-round candidate starts from
the same original parameter vector. Record all admissions and refusals.
Select the largest accepted positive rate in order 1,1/4,1/16,1/64 using
only the training episode's native gate. Perform one follow-up update with
that rate, recomputing the gradient at the new parameters and restarting
one-half primal state and zero eligibility.

Use the existing deterministic 16-event mixed features with and without
event-8 reset. Initial state is always one-half. Targets are Q40-rounded
0.6*sin(0.31*(head+1)+0.19*(event+1)).
Require at least one accepted positive first-round candidate and an accepted
positive follow-up for each of these two training episodes. Retain failures;
do not weaken this contract to obtain success.

The held-out synthetic diagnostic uses 16 events with reset at event 5,
features 0.6*sin((event+2)*(feature+5)*0.19)+0.2*cos((feature+1)*0.43),
and targets 0.55*cos(0.23*(head+2)+0.17*(event+3)), all Q40-rounded.
Evaluate its baseline and every accepted candidate. Never use its values
for rate selection. Report improvement or regression descriptively, without
claiming unknown-task learning.

## Independent qualification

Run the unchanged 21-record credit suite and 480 continuous finite differences
on the integrated artifact, without changing its thresholds.

Independently recompute old integer credit, all candidate parameters, complete
candidate integer forward/loss, domain admission and native acceptance.
Require bit-for-bit agreement of the complete old credit output, all 37,212
candidate parameters, fresh state/eligibility, loss and changed count.
Explicitly check every frozen parameter for exact identity.

For every candidate record actual Q40 before/after losses and independent
continuous F64 full losses at the exact Q40 parameter vectors, retaining
F64 perturbations without recasting to F32. Also record dot(g,delta), step
norms and the observed difference from that first-order prediction. These
measurements do not replace a local smoothness bound. Every accepted
positive candidate and follow-up must decrease the independently recomputed
F64 training objective; disagreement fails qualification and is retained.

Test wrong version, rate below zero or above one, nonconstant initial state,
nonzero initial eligibility, short input and short output. Also use two
drive-bias boundary probes: all last-layer drive biases at +cap or -cap,
rate 1, reset training episode. Verify candidate-domain refusals against the
independent integer evaluator and require at least one actual late domain
refusal. All refusals preserve caller output.

Preserve original inputs, native outputs and immutable attempt directories.
For accepted updates emit an interval-review request containing the exact
before/after full Q40 parameters, rows, targets and initial state, together
with original byte-request/output hashes. The root's directed-rounding
full-forward objective review is independent of this harness.

Report complete native allocations, all forward/transpose work and actual
wall/CPU costs. Repeated transport and fixed-episode tests are not additional
independent scientific samples.

## Conditional numerical claims

Q40 AXPY differs by less than one Q40 unit per coordinate from the exact
product of admitted alpha and computed gradient. Existing credit guards
give |gradient|<=65536. With alpha<=1, each candidate coordinate has magnitude
below 65545 before range validation, and all AXPY operations fit signed i64.
The original [-8,8] parameter check runs before matrix row sums; candidate
domain refusal is atomic.

Continuous descent additionally requires gradient-error and smoothness bounds
on the actual step segment, or an independent full-objective interval proof
at the before/after points. Neither the observed gradient error, the
finite-case 1e-6 forward target nor the global 0.038 head bound is used as a
proof of tiny loss decreases. The root's conditional and interval analyses
are reported separately.
