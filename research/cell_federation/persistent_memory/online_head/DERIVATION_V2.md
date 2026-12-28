# Observable-trajectory head learning: exact statistics, federation and represented output

## Status and purpose

This is a derivation and proposed implementation contract for a new, separately frozen learner. It does not report new training executions. The completed 96-invocation QR/GD campaign remains unchanged: exact interpolation refused conflicting observations and several represented-output constraints. The present question is how to learn a bounded readout from noisy, authorized, observable trajectories while retaining the actual Memory feature map, integer artifact and current source-use authority.

The construction uses standard anchored least squares and recursive least squares. The contribution sought in this project is their precise connection to the existing feature/profile identities, original source records, represented HMCELL3 output, owned execution and prospective utility evaluation. A small fixed-feature solver is not a new foundation model by itself.

## 1. Units, observed labels and fixed coordinates

Let q = 4096. For a fixed source artifact, encoder, clipping rule and feature profile, let a_i in Z^p be the actual raw Q12 hidden features with an appended bias q. The stored head is Z in Z^{p x K}; its entries are signed 16-bit words. The corresponding raw Q24 readout is a_i^T Z. This notation describes the readout before any output selection or task-specific interpretation.

A label y_i in Z^K must have an explicitly declared raw Q24 label profile. An external agent's observable text or selected action is not its unavailable internal logits, weights or private reasoning. Turning such an observation into a target requires a separate, recorded projection and objective; the record must distinguish a copied action label from an independently evaluated task outcome. Tool output, successful task completion and an agent's claim of success are distinct sources.

The mathematical derivation assumes that a_i, y_i and nonnegative weight w_i have already been obtained under the required source-use permission. It does not grant that permission. HMI permission to show a visible event is not a Replay learning grant. A terminal event is not an independent useful-work award.

Let W0 in Z^{p x K} be a fixed, identified anchor head and let lambda > 0 be a fixed regularization parameter in these raw units. During a statistics epoch, all records share the same feature coordinates, bias convention, output order, target units, source interpretation, anchor and regularization. An array with the same dimensions but another encoder has different coordinates and cannot be silently merged.

For the continuous optimization below W is real-valued in head-word units, not normalized by q. This differs from the old QR/GD campaign's real feature rows a_i/q and real head parameters Z/q. Changing these conventions requires converting the objective and lambda as well as the reported residuals. Specifically, with the normalized objective using a/q, Z/q and y/q^2, multiplication of the whole objective by q^4 yields lambda_raw = q^2 lambda_normalized. Keeping the same numerical lambda across those conventions would define a different objective.

## 2. Anchored ridge problem and exact sufficient statistics

For a finite set I of distinct authorized contributions, define

J_I(W) = sum_{i in I} w_i ||a_i^T W - y_i^T||_2^2
         + lambda ||W - W0||_F^2.

The proposed bounded integer profile uses integer weights and integer lambda. The algebra in this section also holds for nonnegative real weights.

Define the data statistics

A_I = sum_i w_i a_i a_i^T,
D_I = sum_i w_i a_i y_i^T,
E_I = sum_i w_i ||y_i||_2^2,

and anchored statistics

S_I = lambda I_p + A_I,
B_I = lambda W0 + D_I,
C_I = lambda ||W0||_F^2 + E_I.

Then

J_I(W) = tr(W^T S_I W) - 2 tr(W^T B_I) + C_I.

Every term follows by expanding the squared residual and anchor penalty. For any nonzero vector v,

v^T S_I v = lambda ||v||_2^2 + sum_i w_i (a_i^T v)^2
          >= lambda ||v||_2^2 > 0.

Thus S_I is symmetric positive definite. The continuous minimizer is unique and satisfies

S_I W_I^* = B_I.

Completing the square gives the exact identity

J_I(W) - J_I(W_I^*)
  = tr((W-W_I^*)^T S_I (W-W_I^*)).

The minimizer remains well-defined when duplicate feature rows have conflicting targets or when there are fewer observations than coordinates. This removes the algebraic requirement to interpolate every label. It does not make every target representable by an integer head, establish generalization, choose the right labels or show usefulness on independent tasks.

A finite-precision implementation should solve the positive-definite system using a checked factorization and a declared residual/conditioning policy. It should not explicitly construct an inverse solely because the next section uses one in a proof.

## 3. Online update and its limited cost claim

Suppose P = S^{-1} and W = PB are exact for the current statistics. On admitting one contribution (a,y,w), set

v = P a,
d = 1 + w a^T v.

Because P is positive definite and w >= 0, d >= 1. The rank-one inverse identity gives

P' = P - (w/d) v v^T,

and the updated optimum is

W' = W + (w/d) v (y^T - a^T W).

To verify the inverse identity, multiply P' by S + w a a^T, use SP = I and a^T P a = a^T v, and cancel the coefficient of a v^T. For the head update, expand P'(B + w a y^T) and substitute PB = W. Therefore this update exactly equals resolving the expanded continuous objective in exact arithmetic.

With a stored dense factor or inverse, the matrix update is O(p^2), the prediction error and head update are O(pK), and feature extraction has already occurred. Maintaining the full normal-equation statistics also costs O(p^2+pK) per contribution. These are arithmetic operation bounds for a fixed feature/readout problem, not measurements of complete agent training.

An actual online implementation must account for feature extraction, source authorization, deduplication, durable writes, data transport, factorization maintenance, periodic recomputation if used, integer finalization, all failed attempts and evaluation. Recursive floating-point updates need explicit numerical checks; the real-arithmetic identity does not imply long-horizon binary64 stability. A bounded first implementation may maintain exact integer statistics and perform a checked fresh solve on each admitted batch. Its actual solve cost must then be measured.

## 4. Federation: add data once, anchor once

Let I_1,...,I_m be disjoint partitions of the same authorized contribution set and coordinate profile. Their data statistics add:

A_I = sum_j A_{I_j}, D_I = sum_j D_{I_j}, E_I = sum_j E_{I_j}.

The global anchored statistics are

S_I = lambda I_p + sum_j A_{I_j},
B_I = lambda W0 + sum_j D_{I_j},
C_I = lambda ||W0||_F^2 + sum_j E_{I_j}.

If each shard transmits already anchored S_j, B_j, C_j, the equivalent merge subtracts the repeated anchor:

S_I = sum_j S_j - (m-1) lambda I_p,
B_I = sum_j B_j - (m-1) lambda W0,
C_I = sum_j C_j - (m-1) lambda ||W0||_F^2.

Adding anchored matrices without this correction changes the regularization strength to m lambda. Averaging local optimal heads generally does not solve the merged objective because inversion is nonlinear.

Disjointness is an actual requirement. If a contribution appears in two shards, summing both counts it twice and changes its effective weight. Content hashes can detect byte equality but do not by themselves establish that two differently rendered records come from different user events. The implementation needs an admitted contribution identity, original-source binding, a declared revision policy and exact deduplication before merging. A replay of an already admitted identical contribution should be idempotent; reuse of the same identity with changed content should be refused or handled by an explicit removal/replacement transaction.

Shard identity and sample identity are distinct. The same shard imported twice is not new information. A child shard must not inherit and retransmit an undisclosed copy of the parent's statistics. All merged nodes must use the same feature/profile identity, target semantics, anchor, lambda and epoch. These identities must be checked before any numerical update.

These equations are not a privacy protocol or an authorization protocol. Sufficient statistics can reveal information about contributions. Cross-user permission, private aggregation, source independence, malicious submissions, differential weighting and reward allocation remain separate requirements. No cryptographic mechanism or weakness claim is introduced here.

## 5. A bounded exact integer profile

The following is a proposed arithmetic envelope, not authorization to execute 4096 model calls or a claim that they have occurred:

- At most N = 4096 distinct admitted records per statistics object, including zero-weight records.
- Feature width p <= 257 and output width K <= 16.
- Each raw feature satisfies |a_ij| <= 2^12; the bias coordinate equals 2^12.
- Integer contribution weights satisfy 0 <= w_i < 2^16.
- Integer raw targets satisfy |y_ik| <= 2^38.
- Integer regularization satisfies 1 <= lambda <= 2^48.
- The fixed anchor and any represented candidate use signed 16-bit words, hence absolute value at most 2^15.

Every addition, multiplication, removal, merge and loss evaluation must use checked arithmetic and enforce the total record bound before publishing the updated state. A serialized value claiming to be within the envelope is not proof that it came from the admitted records.

For an individual S entry,

|S_jl| <= lambda + N (2^16-1) 2^24 < 2^53.

For B,

|B_jk| <= lambda 2^15 + N (2^16-1) 2^12 2^38 < 2^79.

For C,

0 <= C <= lambda pK 2^30 + N (2^16-1) K 2^76 < 2^109.

These coarse bounds include the anchor once. Signed 128-bit arithmetic has ample capacity for these individual exact statistics. The implementation still needs checked operations because malformed or partially updated state must not bypass the envelope.

For any represented candidate Z, |a_i^T Z| <= p 2^27 < 2^36 and therefore |a_i^T Z - y_i| < 2^39. Its data loss is less than 2^110 and its anchor loss is less than 2^93, so

0 <= J_I(Z) < 2^111.

The expanded-statistics evaluation is also safe under this envelope: bounding the absolute terms of tr(Z^T S Z), 2 tr(Z^T B) and C by the corresponding sums gives a total less than 2^111. All intermediate operations must remain checked signed 128-bit operations. A failed check is a refusal, not a saturation to the maximum integer.

This allows exact comparison of two represented heads' admitted-data objectives, J_I(Z_new) and J_I(W0), without treating a tiny floating-point difference as a measured improvement. It also allows an exact direct-row versus statistics identity check in bounded controls. Neither comparison supplies an independent task outcome.

The maximum S entry magnitude is below 2^53, so its integer entries are exactly representable as binary64. The B and C bounds exceed binary64's consecutive-integer range. Converting them to floating point can lose information. A checked numerical solver must report its scaling, finite values and residuals and preserve the original integer statistics; exact storage does not make the solve exact.

At maximum dimensions, an upper-triangular S needs 257*258/2 = 33153 entries, B needs 257*16 = 4112, and C needs one. Storing those 37266 entries as 16-byte integers needs 596256 bytes before identities, source records, revision data or transport framing. Sending such an object after every token is not automatically efficient. Batching, sparse structure or bounded deltas would need their own measured cost and ownership rules.

## 6. Integer finalization and an explicit quantization bound

The continuous optimum W* need not be an integer head and need not satisfy existing operational gates. Let Qround round a real head-word value by floor(x+1/2). To obtain an in-range signed 16-bit word with this rule, each coordinate must lie in [-32768.5,32767.5). Values outside the declared domain are refused instead of clipped into apparent success.

If Z = Qround(W*) is in range, every coordinate of E = Z-W* has absolute value at most 1/2. For any query feature a,

|(a^T E)_k| <= (1/2) ||a||_1 <= pq/2

in raw Q24 units. Dividing by q^2 yields at most p/(2q) in normalized readout units. This is a conservative coordinatewise bound. It can be much larger than the decision margin, so it does not imply that a selected action or thresholded bit remains unchanged.

The completed-square identity gives

J_I(Z)-J_I(W*) = tr(E^T S E)
              <= ||S||_2 ||E||_F^2
              <= ||S||_2 pK/4
              <= tr(S) pK/4.

This statement concerns rounding the exact continuous optimum. If a finite-precision solve returns W_hat rather than W*, its error must also be included. One possible real-arithmetic bound uses R = S W_hat - B: since the smallest eigenvalue of S is at least lambda,

||W_hat-W*||_F <= ||R||_F/lambda.

Thus ||Qround(W_hat)-W*||_F <= sqrt(pK)/2 + ||R||_F/lambda, provided rounding remains in range. A floating-point computed residual is not automatically a rigorous upper bound on the exact residual; the implementation must either account for its error or label it as a diagnostic.

The real half-up formula is a mathematical definition. The implementation must retain the existing finite half-grid boundary comparison, rather than naively evaluating a potentially rounded floating x+0.5.

The existing exact-row compiler accepts at most 512 hard constraints and bounds replacement targets by the actual raw logit envelope q(H+1)32768, which is below 2^36 for H <= 256. The proposed soft-training profile allows targets as large as 2^38: reducing their error is meaningful even if exact interpolation is impossible. Therefore soft identified observations and the separate hard-preserve/task guard set must have distinct interfaces. Do not clip original labels or relax the old exact compiler's semantics to force the new observations through it.

The implementation should retain the actual represented candidate artifact, decode it through the real Memory path and enforce the existing profile identity, first-layer identity, represented L2 movement, complete-head integer output bound and any separately declared preserve/task constraints. A convenient objective reduction cannot override those constraints. All source and candidate prediction calls, refusals and publication costs remain chargeable.

Exact represented training loss can support a local admission rule such as J_I(Z_new) <= J_I(W0), but this is an in-sample objective condition. Candidate promotion and useful-work reward require the separately owned prospective evaluator. The learner must not award itself credit for reducing the same labels used to fit it.

## 7. What noisy labels and feature limitations imply

### Conflicting observations remain irreducible in fixed coordinates

Consider two records with exactly the same feature row a and scalar targets y1 != y2, with positive weights w1,w2. Even allowing a^T W to be any real scalar t, the minimum data loss is

min_t [w1(t-y1)^2 + w2(t-y2)^2]
   = (w1*w2/(w1+w2)) (y1-y2)^2 > 0.

This follows by completing the square around the weighted mean tbar = (w1*y1+w2*y2)/(w1+w2). Adding an anchor penalty cannot reduce this data-loss lower bound. Ridge resolves the continuous optimization conflict, but it cannot manufacture a feature that distinguishes the two contexts.

If different agent outputs encode distinct preferences, environments or task phases, those distinctions must be observable and represented in the inputs. Blindly combining all teachers' labels can erase useful specialization. An output objective should specify whether it estimates a conditional mean, a distribution, a ranking or a decision value.

### Expanding the encoder requires information absent from old statistics

A counterexample shows why an old fixed-width Gram matrix is insufficient for arbitrary feature growth. Take one observation, old feature a=1 and target y=1. Two underlying sources have latent input x=+1 or x=-1. Their old data statistics are identical: A=1, D=1, E=1. If the new feature becomes (1,x), the new cross term between the old and new coordinates and the new target cross term have opposite signs.

An actual Q12-coordinate embedding uses input x=+q or -q, old augmented feature (0,q) and target y=q^2. The old statistics are identical. A new hidden map giving augmented feature (0,x,q) produces cross terms +q^2 versus -q^2 and target cross terms +q^3 versus -q^3. This is an algebraic construction within the stated raw ranges, not a new executed model case.

No function of the old statistics alone can recover both expanded statistics correctly. New features require replay of permitted original inputs or previously stored cross-statistics whose meaning was already defined. A new neuron, a newly learned encoder or a new Cell cannot inherit arbitrary old sufficient statistics as though its coordinates had always existed.

### More records do not guarantee monotone predictive quality

For common coordinates and nonnegative weights, S grows in the positive-semidefinite order when records are added. That algebraic fact does not imply that task accuracy, real-user utility or generalization improves after every record. Added labels can be biased, noisy, duplicated, shifted or adversarial; teacher agreement is not independent correctness.

Under a separately stated probabilistic model, an inverse-information matrix can have a covariance interpretation. The present engineering contract does not assume such a model merely because P=S^{-1} is available. A routing or reward system must not use a decreasing matrix entry as proof of real-world learning.

## 8. Removal, revisions and changing weights

If an admitted contribution's exact a, y and w are retained, its data terms w aa^T, w ay^T and w ||y||^2 can be subtracted. For a fixed anchor, fixed encoder, fixed target construction and fixed weights, subtracting a subset and solving again equals clean recomputation from the retained set in exact arithmetic. The implementation must check membership before removal, prevent double subtraction and publish the contribution set and statistics atomically.

This is a precise retraining-equivalence statement for a conditional fixed-feature problem. If W0, the encoder, the label mapping or a teacher was itself trained from the removed source, subtraction of this learner's row does not remove that earlier dependence. An anchor reset using a head already influenced by the source also preserves dependence. Claims of source removal must describe the dependency boundary and rebuild the affected dependencies when required.

The owner must retain removed contribution identities or an authoritative tombstone frontier, so importing an old shard cannot resurrect removed data. The bounded identity-history budget must include zero-weight and removed identities; it is not merely the active positive-weight count. An immutable statistics epoch and anchor are distinct from the expected current serving-head generation during adoption.

A revision of a contribution requires an explicit old-revision removal and new-revision admission or a new epoch. If the target projection or source meaning changes, identity equality cannot turn it into the same observation. Durable recovery must retain which operation was committed; a crash after provider work must not silently reopen a one-time opportunity.

An exponential forgetting rule or other time-dependent weight policy changes the objective. Shards must agree on the reference time and weight interpretation. Summing independently decayed matrices with different clocks is not the stated global ridge problem. Integer weights may support an explicitly bounded, quantized policy, but its quantization and update cost must be included.

A source-use lease can expire or be revoked while an update is running. Checking permission at initial read establishes the state at that read, not a lease spanning all later computation and publication. A production owner must define which current checks or owned guards cover feature extraction, statistics mutation, candidate construction and durable publication. Unknown completion must retain a pending/closed state according to that owner. The mathematical solution supplies no substitute for this lifecycle.

## 9. Relationship to Cells, neural circuits and HIA

A practical first connection is: the authorized observable-event projection supplies identified examples; an existing owner admits them to one bounded statistics object; the solver proposes a real integer Memory head; the complete represented-head gates run; the independent current evaluator decides any later promotion. None of these steps gives an external observer access to another agent's private internal trajectory.

Cell-level parallelism can distribute independent feature extraction and disjoint batch statistics when the shared coordinate assumptions hold. Cells with heterogeneous encoders need explicit alignment, distillation on permitted common inputs or a circuit that routes between them. Raw parameter averaging or adding incompatible Gram matrices does not perform that alignment.

The existing fixed four-cell contraction work can bound a declared composed update under its specific gains, external-query epochs, current owned source and finite state map. It does not establish that learned head updates, newly born Cells or new cross-Cell edges preserve that same map. Each proposed circuit change must bind the actual new operator, verify an applicable complete-map gain/domain condition or supply a different stability argument, and retain actual execution and state-transfer costs. Input-context reset is not neuron birth; computational stability is not learning quality.

A system can combine complementary teachers only to the extent that permitted observations expose their useful behavior, the learner's representation can express it, the objective resolves conflicting targets, and the evaluation measures transfer. Adding users can increase data and parallel work; it does not on its own guarantee new useful information, higher generalization, a stable circuit or a foundation model. The project needs independent multi-task, held-out evidence of those effects.

HIA can be useful for a bounded exact-statistics kernel, checked integer reductions, device-specific feature extraction and owned execution. Its benefit is an implementation question: compare equivalent output/permission/quality gates, real bytes transferred, all failed work and actual end-to-end latency on the target device. Using a different language neither removes the feature-information limitation nor grants source permission.

This design can replace repeated gradient steps for this particular quadratic fixed-feature readout objective. It makes no equivalence claim for optimizing a changing nonlinear encoder, language-model pretraining, attention blocks or end-to-end agent behavior. Whether a direct update wins in total time depends on dimensions, batch size, numerical conditioning, data movement, durable ownership and the required quality.

## 10. Separately frozen implementation and validation plan

The next implementation should expose typed state and operations for: construction from an identified fixed anchor/profile; admission of one bounded original contribution; exact duplicate idempotence and changed-content refusal; disjoint shard merge; exact removal; checked continuous solve; and a candidate-only handoff to the existing represented Memory gates.

A concrete source review should inspect atomic rollback on overflow or invalid input, complete profile/source identity, zero-weight handling, total unique-count limits, anchor-once merge, overlap refusal, output-coordinate ordering and endian/serialized integer bounds. It should not import ordinary learning or reward authority into a numerical API.

A prospective validation set should include actual feature extraction and artifact decoding; conflicting labels; identical event retry; changed revision under the same identity; overlapping shard rejection; merged statistics versus a single admitted union; removal versus clean reconstruction; deliberate overflow/shape errors; non-finite or unresolved solves; half-grid and out-of-range rounding; exact represented objective comparisons; whole-head movement and drift refusal; and a case where objective reduction harms an independent task gate.

Every numerical case, input, threshold, order, retry policy and cost scope must be frozen before executing that validation. Keep all original outcomes, including refused candidates and metadata-reader failures. New ridge experiments must not overwrite the completed exact-constraint QR/GD campaign.

## Primary references and project evidence

- Stephen Boyd, EE263, Recursive estimation lecture notes, Stanford University: https://ee263.stanford.edu/lectures/recursive.pdf . Standard rank-one least-squares updates and their arithmetic cost motivate Section 3; the proof and unit-specific engineering bounds above are stated explicitly here.
- Tao Lin et al., Ensemble Distillation for Robust Model Fusion in Federated Learning, NeurIPS 2020: https://proceedings.neurips.cc/paper/2020/hash/18df51b97ccd68128e994804f3eccc87-Abstract.html . This provides a distinct distillation approach to heterogeneous teacher models; it does not establish that arbitrary closed agents expose compatible features or grant data permission.
- Yichen Li et al., Feature Distillation is the Better Choice for Model-Heterogeneous Federated Learning, NeurIPS 2025: https://proceedings.neurips.cc/paper_files/paper/2025/hash/96dd63ab8fd79163a5399e0b385f208d-Abstract-Conference.html . Its architecture-specific feature projection and alignment should not be silently assumed for the external-agent setting.
- Frozen project experiment: research/cell_federation/persistent_memory/head_comparison/PROTOCOL_V1.md and research/cell_federation/persistent_memory/head_comparison/evidence/20261228/{RESULTS_V1.md,FINAL_RECEIPT_V1.json,UNITS_ADDENDUM_V1.md}. The tested source is 118d6a25fa4e4dd7156c159ff99b8d6d9080561a; the style-only source is 67aebcdc8300406e83e1b92b2adf5bbe967e4d65. Refer to the published source/evidence tree for exact relative paths.

Version 2 incorporates the independent runtime review of the original V1 (SHA-256 ad53aea6d9e3ad841ef0ca01e3c676caec1546a2a9d1c79dfc1d1a5d102f31a1). It corrects the project reference and clarifies unit conversion, actual half-grid implementation, the soft/hard target interface, native-unit feature-growth example and retained removal identities. The V1 and its full independent review remain retained. No mathematical claim is extended to a new experiment, no original result is changed, and no new experimental result is asserted here.
