# Forward-only graph adaptation with a query-local decoder

## Motivation and falsifiable question

The independently reviewed query-decoder study established that a fixed HCSN
representation can benefit from an explicit local query interaction. It did not
learn a graph. Earlier per-edge deletion assembly could lose a source path; its
unpublished raw artifacts were lost in an execution-environment rebuild, so that
observation is not treated as independently replayed evidence.

This new study asks whether a bounded global train-loss graph search improves on
a task-informed fixed graph and a random search with the same number of encoder
queries and small head solves. All outcomes, including failure, are retained.
No result will be labeled autonomous organization, online-user training or a
foundation model.

## Frozen computational and data contract

Reuse query_decoder.py SHA256
94686d588feb9f282f5f1501d890bd3e5aae4bc75a5425722f73ce94cf8ea565 and its pinned
upstream commit 951e6f06b6b5a0595a3714df7767426f8e71c546 (120 files). The original
backend, input masking, source seeds 65201/65203/65209, 128 training and 64 old
validation episodes, 40 steps, eight 28-state Cells and three message features
are unchanged. Source 0 sees A/mask, source 1 sees B/mask, sink 7 sees Q.

Every model uses the same gated8_centered head: one of two three-feature affine
heads selected by the Q currently present at the sink. There are eight head
weights, twelve train-only mean/scale scalars, scale floor 1e-6, FP32 feature
design and prediction. Hidden numerical weights remain fixed random values.
Only the discrete cross-edge mask and the readout change. All self edges stay.

Every solve uses mean SSE + lambda times the six branch slope squares; branch
intercepts are unpenalized. Unlike the previous study's epsilon-only cutoff,
use FP64 epsilon * max(augmented_design.shape) as the SVD relative cutoff. This
change is declared before execution because six unused zero-lambda candidates
in the previous study showed numerical rank inflation. Require finite weights
and normalized precast first-order residual <=1e-7 for every solve. Define that
residual as maxabs(D.T@(D@w-y)+n*lambda*P*w)/(1+maxabs(D.T@y)). A failure aborts
the run and preserves its partial records; no silent new candidate is substituted.
On an ordinary exception, save the completed search/grid prefix, the pending
mask/features when available, and the failing solve's inputs and computed
diagnostics. Evidence writes are best effort: an I/O failure is recorded as a
secondary note and must not replace the primary exception. A hard kill or loss
of the execution filesystem cannot guarantee an in-memory prefix checkpoint;
the outer-process receipt and already published artifacts delimit that case.

For search scoring use fixed lambda=1e-8 and actual FP32 training prediction MSE.
For each final graph compare the same eight lambdas
0,1e-12,1e-10,1e-8,1e-6,1e-4,.01,1 on the old validation set, selecting the first
minimum. No graph selection uses validation or new evaluation labels.

## Fixed graph references

- no_cross: no cross edges.
- dense: all 56 cross edges.
- ring16: each receiver takes its two adjacent ring senders.
- two_direct2: only 0->7 and 1->7 cross edges, a strong minimal task-structure
  reference; it receives the same readout fitting.
- collector16: each receiver except sources 0/1 takes senders 0 and 1. Receiver
  0 takes 1 and 2; receiver 1 takes 0 and 2. Exactly two incoming cross edges
  per receiver, including direct source-to-sink routes.
- random16: one seeded connected-to-sink mask, with two non-self incoming
  senders per receiver; seed=model seed+901000. Both sources must reach sink 7.

The two-edge baseline has a different communication budget and is explicitly
reported as such. Logical payload is edges*40*3*4 bytes per episode, excluding
headers/retries/self feedback. Matrix multiplications remain dense-shaped, so
logical payload reduction is not a measured CPU or network throughput speedup.

## Search methods and exact budget

Compute the collector16 train forward and fixed-lambda score once as a shared
baseline. Both algorithms may return that common baseline if no candidate wins.

random_search16: draw 57 distinct masks with exactly two non-self incoming edges
per receiver, requiring paths from sources 0 and 1 to sink 7. Use RNG seed=model
seed+902000. Exclude the collector baseline and duplicates before forward calls.
Choose the minimum fixed-lambda train MSE among the 57 and the shared baseline;
ties keep the earlier candidate, with the baseline first.

adaptive_swap16: start at collector16. At each proposal use RNG seed=model
seed+903000 to choose a receiver, one of its two current incoming cross edges,
and one of its five absent non-self senders, replacing that edge. Reject masks
without both source paths and all masks already evaluated or equal to the common
baseline. Evaluate 57 distinct valid candidates in total. Accept a candidate
only when its FP32 train MSE is strictly smaller than the current accepted
graph's score; otherwise retain the current graph. Later proposals use the
current accepted graph. This is a sequential local search, not 57 independent
neighbors of the original collector. Every proposed/evaluated/accepted index,
mask, head, feature array, score and proposal rejection count is retained.

The two searches each use exactly 57 incremental train forwards and 57 fixed
head solves on 128 episodes. Every evaluated candidate has 16 cross edges, so
their modeled search edge work is also equal: 912 cross-edge-forwards, plus
the separately shared 16-edge baseline. Proposal generation, connectivity
checks, scoring, head solving and serialization times are included in complete
CPU/wall accounting. Each method has a 20000-proposal ceiling; reaching it is a
declared failure, not permission to enlarge the search.

The complete fit is expected to use 399 forwards over 47736 forward episodes
and 537 task head solves, including the shared baseline, all final grids,
validation and counterfactual gates. Fresh evaluation uses 48 forwards over
49152 episodes and zero fits. Each process also has one fixed 4x4 numerical
library warmup solve, outside task-head counts but inside total process cost.

No gradients, hidden updates, extra seeds, post-test repairs or unconstrained
connectivity exceptions are permitted. Reachability is a necessary condition,
not proof that a frozen physical state retains or decodes both inputs.

## Global graph utility is not edge-additive

Even the simpler utility that is 1 exactly when a source-to-sink path exists is
not generally submodular. For two serial edges e1/e2, the marginal gain of e2
at the empty graph is 0 but at {e1} is 1. Parallel alternative paths also make
single deletions appear harmless while deleting their combination destroys all
routes. Consequently local dense deletion scores do not certify a good combined
sparse graph. The new search evaluates each complete candidate and enforces
the necessary global path constraint; it still gives no global-optimum or fresh
generalization guarantee.

## Independent evaluation and checks

Seal sources, protocol, independent design review, every mask, normalizer, head
and validation selection before generating fresh data in a separate process.
ID seeds:151601,151603,151609. OOD seeds:161601,161603,161609. Each split has 1024
episodes. OOD scales A/B and target by 1.5, not Q/timing. These seeds are new.
Report all eight final graph conditions, per-template and mean ID/OOD MSE,
query-conditional errors, paired differences and descriptive intervals.
Each template has one ID and one OOD sample set. Normal 95% intervals describe
episode errors or paired differences within that fixed template; they are not
reliable three-template population inference or a generalization claim across
unseen training runs/tasks.

Retain the existing no-path counterfactual feature checks on eight development
episodes. No-cross lower bounds remain population expectations 1/3 ID and 3/4
OOD, not empirical gates. Preserve finite FP32 recurrence, mass error<=1e-4 and
minimum state>=-1e-7. Verify selected masks have intended degrees and source
paths and that no numerical hidden array changed. Keep all failed attempts.

One numerical thread; no GPU, paid model or external worker. Fit and evaluation
each have a 150-second internal deadline, 180-second CPU limit and 180-second
outer wall limit. Publish source/protocol before fitting, publish the complete
fit archive before fresh access, and publish all fresh raw arrays immediately
after execution. Subsequent independent replay must not fit a new head.
