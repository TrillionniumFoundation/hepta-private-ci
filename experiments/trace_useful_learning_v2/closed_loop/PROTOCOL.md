# Closed-loop continuation: frozen protocol

This study separates agreement on a teacher's visited states from useful actions
under the student's own state distribution. The environment and expert are
synthetic, deterministic and fully specified. The study does not use real user
traces, infer hidden model reasoning or deploy a policy to an external service.

The conceptual motivation is dataset aggregation in
[Ross, Gordon and Bagnell, AISTATS 2011](https://proceedings.mlr.press/v15/ross11a.html):
actions change later observations, so teacher-state supervision alone can miss
the states encountered by the learned policy. The experiment below is a small
specified diagnostic, not a replication of that paper's applications or a new
imitation-learning algorithm.

## Environment and information

A corridor has 16 positions and a 24-action budget. Its public task instruction
lists at most three positions requiring action 1; other main-path positions
require action 0. A wrong main-path action enters a recovery state at the same
position. Action 1 in recovery advances to the next main-path position; action 0
stays in recovery. At position 16 the episode ends. There is no random transition.

The raw observation includes the task instruction, position and recovery flag.
All methods receive the same frozen lossy encoder: one of four main-path position
bins, or the recovery bin. It intentionally drops the instruction and exact
position. This models an inadequate frozen representation. The expert reads the
complete raw state; a more expressive student encoder is a distinct experiment.
The comparison here keeps that representation identical across student methods.

The two action logits are a Q24 affine head over these five one-hot features.
All 12 parameters, including both biases, are fitted together. Prediction uses
the larger logit and chooses action 0 on an exact tie. Each fit minimizes summed
squared one-hot target error plus lambda=1 distance to the actual installed
parent. The first parent is zero. Normal equations are solved in float64 and
parameters rounded to Q24; the exact integer normal residual and its quadratic
objective-gap bound are retained. This is fixed-feature ridge, not encoder learning.

Episode loss is

\[
 L=0.9(1-\mathrm{progress}/16)+0.1\,\mathrm{actions}/24\in[0,1].
\]

It charges unfinished work and actual interaction cost. A successful recovery
can take more actions than the expert and still improve substantially over a
stalled policy. Success and action counts are also reported separately.

## Training, candidates and matched budget

Twenty prespecified seeds are 620190 through 620209. A task first samples its
instruction count uniformly from 0,1,2,3, then a uniform subset of that size.
Sampling roles and rounds use separate deterministic random streams.

Every seed begins with exactly 256 expert-state labels. Both continuations share
that initial model and those original rows. Each then has two rounds with exactly
256 additional expert queries per round:

1. Extra-expert control: execute the expert and query labels along its path.
2. Learner-visited aggregation: execute the currently installed student and query
   the expert at those actual visited raw states, without using that label to
   choose the current action. Freeze the behavior policy for the whole batch.

Fit each candidate on its accumulated rows and compare the complete candidate
with its actual installed parent. An episode may be truncated when a label budget
is reached; its observed transition is retained and no unobserved label is added.
Teacher queries, executed actions, interrupted episodes, numerical work and
rejected candidates all count toward the recorded costs. A fresh training batch
after rejection uses the unchanged installed policy.

`teacher_query` is invoked exactly once per training row. Expert-controlled
collection reuses that returned label as its action. The simulator's transition
truth and the exhaustive teacher-state probe are separate computations; the probe's
reference-label and policy-forward counts are reported separately from training
queries. Replacing this synthetic teacher with an external model would additionally
require measuring its actual token, latency and source-use costs.

## Exact finite-population admission

There are 697 possible instruction sets: all subsets of 16 positions of size at
most three. Execute the entire candidate policy separately on every task, with
weight 1/[4 choose(16,k)] for a task with k instructions. Evaluate the parent on
the same complete finite population. No candidate action is scored by substituting
it into the teacher's state sequence. Keep the original instruction-free task as
the fixed old-capability anchor.

Admission requires exact rational mean-loss improvement of at least 1/100 and
old-task loss at most the original anchor loss plus 1/200. Rejection preserves
every installed parameter and generation. Raw per-task outcomes and before/after
digests are retained, including the extra-expert negative control.

This is exhaustive qualification for a public, known, finite simulator. It has no
sampling error and spends no new statistical alpha from the v2 lifetime budget.
It does not establish generalization beyond that simulator, secrecy of evaluation,
independent users, reward entitlement or a production installation capability.
Repeated evaluation remains a real computational cost.

## Frozen evidence and interpretation

The run archives the exact protocol and driver bytes and hashes before generating
formal training data. Existing output directories are rejected. All twenty seeds run;
there is no outcome-dependent selection or hyperparameter change. The report
preserves adverse outcomes. A verifier independently replays stored transitions,
reconstructs queried labels and checks complete-model rejection and exact gates.
It also solves every 6-by-6 normal system with rational elimination and checks
the fitted parameters within 0.500001 Q24 units of that independent exact optimum.
This is a measurement of these fitted candidates, not a general floating-point
solver error guarantee.

The teacher-state probe evaluates action agreement over the complete expert
trajectories. A policy may improve closed-loop completion while that probe barely
changes: it has learned recovery on states absent from demonstrations. That is
an empirical question for this frozen run, not a result assumed by the harness.
The study measures neither LLM quality nor a training-time advantage over BP.
