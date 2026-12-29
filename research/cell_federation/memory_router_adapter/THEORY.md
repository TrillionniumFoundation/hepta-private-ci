# Memory-driven router edits: functional identity and bounded drift

This is a prospective specification and proof. It does not change the frozen
HCSN implementations or reinterpret their completed trajectories. The existing
two-process main used source 7ffa72b; the three fault continuations used 9bad550.
Their original suite failure, corrected readback, and separate outcomes remain
as recorded. No new Memory, Cell, HIA, or native execution is reported here.

The pinned implementation sources are listed in SOURCE_BINDINGS.json. In
particular, the actual Rust API is MemoryCellArtifactV1::head_edit_bound at
02690b6b74aa445ff540759b8cbbbbdf504adf5b. The independent composition proof and
its qualifications are in the runtime memory_router_gain documents at
8a588e2f57bfffae9504ffe9be1405194fa7ea62 and
739089813cacdff81daf8edebd4f8d60caba6f9b.

## 1. Domain and the exact meaning of a functional edit

Let Q=2^24, C=[0,1]^8, and consider the independent input pair (v,f) in C x C.
The value vector v and feature vector f may come from different retained
state times. They must not be identified when proving the admission bound.
For each of the four fixed, ordered, distinct peer pairs (j,k), write

    s_i(f) = a_i + h_i · (f - 1/2)
    a_i = (bias_i0 - bias_i1) / temperature_i
    h_i = (feature_i0 - feature_i1) / temperature_i
    p_i(f) = sigmoid(s_i(f))
    G_i(v,f) = M_i(p_i(f) v_j + (1-p_i(f)) v_k) + b_i.

Here M_i and b_i are the existing prepared Q24 coefficient profile expressed
as an ideal real affine map. Both coordinates are in [0,1]. Local row gains
are at most 3/4. The second output has a strictly positive coefficient
d_ai/Q multiplying the second input coordinate. The actual d_ai values are
11930877, 11733238, 11502410, and 11235433. These coefficients, the ordered
supports, and the domain are fixed throughout this proposed profile.

Define the exact canonical gap tuple K(theta)=((a_i,h_i)) for all four rows.
It is a tuple of reduced rational numbers, not a floating tolerance or a
digest used as an equality oracle.

**Proposition 1.** Within this fixed family,
G_theta = G_theta' on C x C if and only if K(theta)=K(theta').

Sufficiency follows by substituting identical gaps into the sigmoid, mixer,
and local affine maps. For necessity, fix any f and any row i. Choose the
second coordinate of peer j to be 1 and of peer k to be 0. Equality of the
second output gives d_ai p_i(f)/Q = d_ai p_i'(f)/Q. Positivity of d_ai makes
the probabilities equal. Sigmoid is injective, so the two affine gap
functions agree on C. Evaluating at its center identifies a_i, and varying
each coordinate away from that center identifies every component of h_i.
Repeat for each row. This proof uses independent v and f and fixed supports.
It does not claim necessity for degenerate local maps or changing supports.

For frozen local coefficients, the existing functional_drift upper bound is

    max_i (3/8) min(2, (|Delta a_i| + (1/2)||Delta h_i||_1)/2).

Every term is nonnegative with a positive prefactor. Thus it is zero exactly
when K is unchanged. A positive upper bound is not the exact function
distance, a lower bound on useful progress, or evidence of learning.

Three legal aliases of the current family are a literal parameter copy, a
common offset added to both logits, and multiplication of both feature
vectors, both biases, and the positive temperature by the same factor.
All preserve K. Invalid representations, including temperature zero, must
be rejected by the full family validator before attempting canonicalization.

## 2. Current behavior and the proposed version policy

The pinned HybridSession.stage validates the expected snapshot, builds an
active-parented candidate, and accepts drift <= nu_max. Consequently it
accepts a zero bound and stages generation active.generation+1. A later
successful transition can publish a new generation with the same ideal map.
This is actual source behavior; the earlier nonzero-bias experimental paths
did not establish a general no-zero-edit invariant.

The following policy requires a NEW contract/version schema:

| Condition after full validation | Proposed result |
|---|---|
| Owner poisoned or expected snapshot stale/foreign | Existing guard failure |
| Candidate K equals active K | Refuse no_functional_change |
| Exact pending proposal replay, including its immutable Memory origin | Return already_staged, without replacing anything |
| Candidate K equals pending K but the full proposal/origin differs | Refuse pending_function_alias |
| Positive active-relative drift exceeds budget | Refuse aggregate_functional_drift |
| Positive active-relative drift within budget | Replace the pending proposal atomically |

Every refusal preserves the exact old live object, including a nonzero
pending proposal. An active-equivalent candidate must never act as implicit
cancellation. Cancellation or metadata-only provenance rebinding would need
a separately specified operation; neither is part of this finite interface.
The poisoned/stale guards precede even an idempotent replay. An idempotent
verdict reports the still positive ACTIVE-relative drift and the existing
pending identity. It does not claim a new generation, new adoption, or zero
distance from active.

All positive candidates, including pending replacements, are compared to
the complete active version. Comparing pending to replacement is insufficient:
two individually small increments can exceed one transition's total budget.
The full candidate Memory origin is part of the version identity, while
functional equality is decided by K. Artifact identity, function identity,
and currently permitted use are separate facts.

**Proposition 2.** Under this policy and the existing locked CAS/one-publication
transition protocol, every newly activated edit generation changes the ideal
map relative to its active parent.

Initially the assertion is vacuous. A staged candidate has positive
active-relative bound, hence a different K by Proposition 1. Pending aliases
and no-change proposals cannot alter it. A publication either retains the
active version or activates that pending version once; the next transaction
uses the new complete active anchor. Failed computation publishes no edit.
This proves the invariant inductively. State-clock advances without an edit
remain allowed, and parameter-aged computation may use an older full version.
The theorem does not assert that no temporary candidate object was allocated.

## 3. Four real Memory heads and the independent-input gain

For declared indices I=(0,1,2,3), require both artifacts' output_bits() >= 4.
Let raw integer logits be ell_i, and freeze

    u_i = clip(ell_i, -Q, Q) / Q,
    row biases = (u_i/8, -u_i/8).

These are absolute biases relative to the registered prepared family, not
increments to the current or pending biases. Features, supports, local
coefficients, and temperature 1 remain unchanged. The port's earlier
[-8Q,8Q] clipping composes to the same u. Output-width padding and the port's
zero prediction vector are not real heads and cannot supply missing indices.

For this family s_i(f)= (1/2)(f[2i+1]-1/2) + u_i/4. For two possibly
different frozen drives and independently chosen v,f,v',f',

    ||G_u(v,f)-G_u'(v',f')||_infinity
    <= (3/4)||v-v'||_infinity
       + (3/32)||f-f'||_infinity
       + (3/64)||u-u'||_infinity.

Indeed, a stochastic mixer is nonexpansive in v. The sigmoid derivative is
at most 1/4; the two-entry probability vector has l1 derivative at most
1/2. Centering values in [-1/2,1/2] gives mixer sensitivity at most one
quarter of the gap change. The feature-gap gain is 1/2 and drive-gap gain
is 1/4. Multiplication by the local gain 3/4 gives the displayed constants.

Consequently alpha=27/32 for frozen u, and kappa=3/64 for a drive edit.
The bound is on the whole independent-input domain, not a diagonal or a
single observed state. Rounded physical outputs require the separate
per-output error epsilon=5/(4Q); comparing two successful physical outputs
adds at most 2 epsilon. Rounded maps are not thereby proved Lipschitz.

If u is recomputed as a function of fast state, the extra gain must be
bounded. A sufficient condition is 27/32+(3/64)L_u < 1, i.e. L_u < 10/3.
A head-edit bound at the same input does not supply L_u. The proposed
interface freezes u per version and does not implement that feedback system.

## 4. Two different comparison scopes

The actual API returns raw_logit_delta_bound_q24[i] equal to

    B_i = 4096 sum_{h=0}^{hidden_width} |Delta W_hi|.

The bias row is included. This is already in integer Q24-logit units.
The API checks identical dimensions and every first-layer word, including
its bias row. It returns DimensionsDiffer or FeatureMapChanged on violation.
Its public return struct is constructible data, not proof that a trusted
caller actually ran the computation or an adoption/authority decision.
The adapter must own the call on its pinned active and candidate artifacts.

**Same-query uniform comparison.** For a common legal encoded Q12 input x,
let B=max_{i in I} B_i. Nonexpansive clipping gives

    sup_{v,f,x} ||G_{u_candidate(x)}(v,f)-G_{u_active(x)}(v,f)||_infinity
    <= kappa min(2, B/Q).

The x is common at the two endpoints. A concrete admission using this scope
must also establish that the stored active drive and the newly evaluated
candidate drive came from that exact same query/encoding. It cannot compare
a new query against an active drive evaluated on a different query and cite
this theorem. The proposed finite interface uses exact raw-query bytes,
encoder/preprocessor identities, encoded-vector bytes, and arithmetic
profiles for that equality check.

**Fixed-drive comparison.** If the query changes, compare the two actual
frozen vectors instead:

    sup_{v,f} ||G_u'(v,f)-G_u(v,f)||_infinity
    <= kappa ||u'-u||_infinity.

This is uniform over fast inputs v,f for this particular pair of frozen
drives. It is not uniform over future queries, does not show that weights
changed, and is not a weight-training result. The request names its mode;
failure of the first mode must not silently become success in the second.
Both modes also pass the full parameter validator and complete active-map
admission gate. The finite profile continues to require compatible frozen
Memory features, even though the fixed-drive inequality itself is broader.

The existing tracking budgets are unchanged:

    serial H=4: nu_max = 3276775/12884901888
    batch  H=2: nu_max = 3276775/8589934592.

For uniform head comparison these imply sufficient raw B limits 91021 and
136532. Because this API returns 4096 times an integer column-l1 change,
the corresponding sufficient column budgets are 22 and 33. The bound is
sufficient; larger edits can still produce zero or small frozen-drive change.

Here nu is complete-map FUNCTION drift, not fixed-point drift. Fixed-point
drift is bounded by nu/(1-alpha). The earlier delay analysis retains

    C = (H+alpha D)nu/(1-alpha) + P nu + epsilon,

with independent read ages D and complete parameter age P. Restricting
admission to a smaller family with no functional aliases does not enlarge
alpha, nu, epsilon, H, D, or P.

## 5. Counterexamples and provenance consequences

A valid one-input, one-hidden, FOUR-head artifact can have first-layer
weights (4096,0), head weights 4096 in each head's hidden row, and zero
head biases. Inputs x=-4096 and x=4096 yield raw logits -Q and Q. Comparing
this artifact to itself gives B=0, while the changed-query drives differ
by 2. At f=1/2, peer second coordinates (1,0), the output gap for row 0 is
(d_a0/Q)tanh(1/8) >= d_a0/(9Q), because exp(1/4)>=5/4. This exceeds both
registered nu budgets. A zero head-edit bound cannot admit query change.

For a four-head artifact with zero head weights, setting each head's bias
word to 22 produces a serial-admissible uniform bound. Changing it to 44
looks admissible when compared to the pending 22 artifact but exceeds the
active-to-candidate budget. The batch version uses 33 followed by 66.
These are exact integer instances of the active-anchor requirement.

A common positive head-bias logit shift from 2Q to 3Q leaves every u_i=1.
The artifact and head identities change but the router function does not.
Similarly, editing only unselected real heads changes the artifact without
changing this four-head router. Neither event may be silently recorded as
a new useful functional generation. Exact pending replay is a separate
idempotent request and preserves the original complete provenance.

Finally, if the two peer value pairs are equal, their Q24 convex mixture
is independent of routing probability. A nonzero global functional edit
can leave every observed physical output unchanged on such a sample.
Functional novelty is therefore not evidence of positive task utility,
proof-of-useful-work reward, BP replacement, or learned semantic routing.

## 6. Historical use and the remaining implementation boundary

Every active, pending, and retained parameter-aged version needs its own
immutable Memory origin. Selecting an old version while attaching the
newest active origin is a provenance error, even when both drives coincide.
Current authority/source-cut checks must address the version actually used,
not merely the latest candidate. The P nu term grants no such authority.

Retained state can also contain earlier source influence after its parameter
version leaves the P-window. Quiescence permits freeing a future parameter
reader's binding; it does not prove state erasure. The finite proposal keeps
a conservative used-origin lineage and refuses further operation after any
of that lineage is found ineligible. Recovery, state clearing, and selective
forgetting require their own governed semantics and are outside this scope.

The concrete port owns no current-authority lease or cross-owner transaction.
Its header explicitly leaves source revocation and selected-manifest authority
to the host. INTERFACE.md specifies required observations and a limited
coordinated owner boundary; it does not claim a deployed global revocation
service. No Memory-to-router adapter, online optimizer, or new HIA primitive
has been implemented by this specification.
