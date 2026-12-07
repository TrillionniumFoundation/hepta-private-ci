# HCSN ingress weight programs, matched-subspace BP, and stale messages

## Question fixed before fitting

Can a small, interpretable edit of input gains and operating biases improve the
existing HCSN's early-source recall through its unchanged three-value messages?
Does it outperform a bounded random search or an adjoint optimizer in the same
hidden parameter subspace? What happens when the two cross-Cell messages are
exchanged less frequently? All comparisons include actual elapsed costs.

Development evidence from the preceding published experiments already exposed
poor early A recall. Independent review of the stored state-probe artifacts
shows that the sink's full 28-state representation retains information absent
from its three-feature summary. This study does not assume all information was
destroyed, and does not modify the PDE, reset law, message representation, graph,
state capacity, or readout capacity. It asks if a four-scalar hidden edit makes
the existing low-dimensional path more usable.

Inspection, without model fitting, found original A content gains 0.482, -0.418,
and -4.293 in the three previously studied initializers, compared with B gains
-1.693, -5.701, and 2.440. The fixed candidate program follows this structural
diagnosis. It is a bounded, hypothesis-informed program family; it is not a
reproduction of WeightCode's complete LLM search or a general discovery of
unknown neural circuit semantics.

## Source and architecture

UPSTREAM.json binds seven actual Git blobs from hepta-private-ci commit
951e6f06b6b5a0595a3714df7767426f8e71c546, including original pricing geometry,
reset dynamics, model, hand-written adjoint, FP32 backend, and data generator.
Every source is verified before import. Study sources and this protocol are
published before fitting; all candidate files are published before evaluation.

There are eight Cells, each with 26 active and two refractory probability states,
40 local steps, and the original three-value messages. Only source 0 observes
A and its marker, source 1 observes B and its marker, and sink 7 observes Q.
Self-feedback is preserved; the only two cross edges are source 0/1 to sink 7.
The readout sees only the sink's three features and its own current query.
It has two query-selected affine blocks, totaling eight fitted coefficients.

All arms start at the original initializer quantized to FP32. Seeds are 65201,
65203, 65209 (previously inspected) and 65311, 65317, 65323 (additional templates).
These are frozen initialized reservoirs, not pretrained language-model
checkpoints. This experiment cannot be described as fixing HeptaTrader weights.

Each seed uses the original generator with 128 training rows at seed s and 64
development validation rows at s+10000. Validation is not an independent final
test. Per-query means and standard deviations of the baseline's FP64 training
sink features are stored in FP32, with scale floor 1e-6, and then FROZEN for
every method, candidate, and evaluation. All heads minimize mean-square error
plus lambda=1e-6 slope norm; both intercepts are unpenalized. Fitting uses FP64
augmented SVD, cutoff eps64*max(shape), and normalized stationarity <=1e-7.
Deployment casts the head and hidden parameters to FP32 and uses the FP32
physical backend. The slight FP64 training/FP32 deployment distinction applies
to every arm; all candidate selection uses actual FP32 predictions.

## Three editable hidden degrees of freedom

theta = (absolute A gain, absolute B gain, common source bias shift).
The original signs of both gains are preserved. The shift is added to source
0 and source 1's original biases. No marker weight, recurrent coefficient,
sink bias or other hidden scalar changes. At most FOUR hidden scalars change.
The same three-dimensional subspace is used by all search methods. For random
search and projected Adam, bounds are [.25,16], [.25,16], [0,12].

- frozen: unchanged hidden parameters, with the same fitted head.
- program16: the Cartesian product A={2,4,8,16},
  B={original absolute B gain,4}, shift={0,12}; exactly 16 candidates.
- random16: 16 independent uniform draws from the above box using seed
  s+706000. The baseline remains an eligible candidate.
- adjoint16: 16 projected Adam steps starting at the baseline, learning rate 1,
  beta1=.9, beta2=.999, epsilon=1e-8; no hidden hyperparameter search.
  Every step refits the head for the current training features, differentiates
  the resulting continuous FP64 objective via the original physical adjoint,
  then proposes a hidden update and refits/evaluates its deployable candidate.

The frozen normalizer and exact positive-ridge head make the envelope gradient
well-defined; omitting a changing normalizer's derivative would be incorrect.
The gradient is of the continuous FP64 surrogate, with quantize=False. Candidate
application and selection then round hidden values to FP32 for deployment.
No straight-through derivative of IEEE-754 rounding is claimed. Before any method comparison, each template
must pass all six central-difference checks at theta=(4,4,6), using separate
32-row development data seed 710003, steps 1e-3 and 1e-4. The gate is absolute
error <=1e-6+1e-3*abs(finite difference). Any failure preserves the attempt and
stops it, rather than weakening the gate or continuing with a broken BP arm.

Each template also compares the stride=1 forward against the original Network32
on eight development episodes. The alternate sink dot-product reduction may
change rounding: retain both state arrays and require maximum absolute difference
<=2e-5. This finite numeric gate is not bitwise equivalence. Cutting either source
edge must make the sink's complete state bitwise invariant to flipping that
source's content. Keep all four counterfactual states. Count the original backend
reference forward separately. These controls run before method fitting.

Every method receives exactly 16 candidate validation observations, the same
64 rows, the same eight-parameter head, and the same retention condition.
Retain candidates whose B validation MSE is at most baseline B MSE+0.005;
choose the eligible candidate with lowest combined validation MSE, using first
minimum and including the unchanged baseline. Fresh retention is assessed
separately; passing this development filter does not guarantee future retention.

This equalizes representation, editable subspace, head recipe, selection rule,
and validation query count. It does NOT equalize wall time or physical compute:
Adam requires additional forward/backward/refit work. Every attempt, failure,
forward episode, backward call, solve, serialization and whole-process resource
usage is recorded. Report quality AND cost; no universal training speedup follows
from this bounded comparison or from omitting the human/LLM discovery cost.
Method order rotates across templates. No GPU or external model API is used.

## Fresh evaluation and communication perturbation

Freeze and publish all training artifacts before running the separate evaluation
process. Fresh ID seeds are 195201,195203,195209,195311,195317,195323; fresh OOD
seeds are 205201,205203,205209,205311,205317,205323. Each has 1024 episodes;
OOD multiplies A, B and the target by 1.5. No fresh data chooses theta, lambda,
normalization, graph or the method winner. These are synthetic independently
generated episodes, not authenticated independent users.

Evaluate the baseline and each method's selected candidate at cross-message
exchange strides 1,2,4,8; keep source self-feedback and all local dynamics current.
The sink holds the last received messages between exchanges. The arithmetic
reduction path is identical across these conditions. No retraining or refitting
is allowed after changing stride. Logical payload is 2 edges * 3 FP32 values *
4 bytes * ceil(40/stride): 960,480,240,120 bytes per episode. These are payload
counts, not measured WAN bandwidth, packet delay, real concurrency or throughput.

Report all 192 template/distribution/method/stride rows, A and B errors,
per-template retention outcomes, selected edit sizes, training drive ranges,
probability invariants, and exact resource receipts. Preserve slower and worse
results. Even six templates do not support a universal claim about other model
architectures, foundation models, or arbitrary users.

## Acceptance and scope

This is a mechanism experiment. A valid negative result still resolves whether
this proposed local program works under its declared conditions. It does not
close production capture, real worker completion, cross-user consent, native
Cold/Adopt/FinalUse, economic contribution credit, Sybil resistance, full HIA
qualification or joint consensus security. It cannot replace those obligations
with a successful model score or a digest.

All output directories are create-only. The final archive's hash binds execution
receipts as well as candidate files; CANDIDATES.json is written before the final
process receipt and therefore covers the source, qualification, traces and
candidate files available at its creation. A subsequent independent reviewer
must replay metrics and exact candidate selection without refitting.
