# Minimal coupled policy-difference guard

Status: DRAFT implementation and three public controls; no compiler or controls
have been run for this revision. This directory is a separate prototype. The
completed predecessor's source, protocol, four tests and results remain unchanged.

The derivation is preserved at
[a74826e3e807333cb33c6e62d4bc755be020f893](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a74826e3e807333cb33c6e62d4bc755be020f893/qualification/wsp_robust_dag_guard_20261201/proposals/coupled_difference).
This implementation contains only its minimal same-action refinement. It does
not implement the optional different-action delta-reward/delta-transition method.

## 1. Shared physical semantics and original certificate

For every member of one nonempty declared model set, a common finite topological
state list has a single physical reward and transition map for each state/action:
V_pi(i)=r(i,a_pi(i))+sum(j>i)P(i,a_pi(i),j)V_pi(j), with nonnegative P.
The possible support is complete and acyclic; weights need not sum to one or be
at most one. Both action lists must be fixed and legal throughout the same set,
including tie semantics. Reward bounds still include probability-weighted fees.

In addition to the predecessor's declarations, the new entry requires explicit
declarations of common state/action reward including fees, common transition
rows, and common physical successor coordinates. These are not authenticated
empirical facts. An integer action ID match alone does not prove them. A nominal
argmax match is insufficient if uncertain features can change either policy.

The entry first calls the unchanged original certify. A private VerifiedPair
holds that invocation's completed original Certificate and immutable borrows of
the exact same inputs for the whole new pass. No caller-provided Certificate
or error vector is accepted. VerifiedPair and its constructor are not public.
Public result fields are reporting data, not an external authentication API.

The original certificate remains residual-aware:
eta=rhat+Phat*v-v; b=er+E*abs(v)+abs(eta); e_i=b_i+sum Pbar_ij*e_j.
It gives |V_pi(i)-v_pi(i)|<=e_pi(i) for every admitted model. The new pass imports
the saved words through the unchanged exact importer, counting these additional
imports, or reads already exact rational values. It never computes a new policy
value vector. The old guard's work is real new certificate work on these new
public fixtures, not a rerun of its predecessor four-test suite.

## 2. Recurrence and proof

Let g_i=vE_i-vK_i be an exact subtraction, and
I0_i=[g_i-eE_i-eK_i,g_i+eE_i+eK_i]. All true differences D_i=VE_i-VK_i lie in I0_i.

At a same physical state/action, the true reward and row are identical, hence
D_i=sum(j>i)P_ij D_j exactly. A correctly shared probability-weighted fee cancels
with the reward. This identity does not assume eta=0 or equality of saved words.

The common transition interval is
L=max(0,PhatE-EE,PhatK-EK),
U=min(PbarE,PhatE+EE,PbarK,PhatK+EK).
The unchanged original admission has already required this interval and the
common reward interval to be nonempty. Neither condition proves full joint
feasibility or real-world coverage. No probability upper cap of one is added.

Process states in reverse topological order. Different actions retain I0.
For a same-action state and a completed child interval [l,u], the product bounds
are (L*l if l>=0 else U*l) and (U*u if u>=0 else L*u). Sum these intervals across
later states, then intersect with I0. An empty intersection refuses.

Reverse induction proves the returned intervals enclose D simultaneously over
the same model set. Transition/value and cross-policy correlations are allowed:
each rectangle is an outer enclosure, and summing enclosures needs no
independence. Terminal same-action states give [0,0]. Intersections make the new
lower no smaller and upper no larger than the old difference interval whenever
the new call successfully returns. A checked arithmetic refusal can occur even
when the predecessor succeeded; that is not a returned refined certificate.

Decisions reuse the old meaning: positive lower is conditional StrictlyPositive,
zero is conditional NonInferior, negative is Inconclusive. Negative does not by
itself prove regression. Every result keeps physical_shared_action_semantics_verified,
external_model_premises_verified and production_authorization false.

## 3. Work and failure boundaries

Progress has private fields and read-only getters. Original guard progress and
completion, returned original Certificate, new completed rows, current partial
row, actual attempted logical operations and new returned status are separate.
Each original call and new pass is counted before it starts. Each original
difference endpoint and each new lower/upper product is counted before the
operation; completed rows are recorded only after the full row succeeds.

Only completed logical values and observed partial sums are retained, not every
temporary i128 product inside R. Counts are logical kernel operations, not a
claim to count every machine instruction. A failed upper can leave the current
g/lower observed and upper=None. A populated Progress cannot be reused to hide
that attempt. Creating a different Default is a new caller attempt; durable
single-execution identity remains the outer owner's responsibility.

The stage-labelled budget must cover the complete entry including ORIGINAL_GUARD;
its stage labels do not authorize resetting a total budget. A final budget check
precedes returned_coupled_certificate=true, so all rows can be present while the
new call still failed. The completed original certificate is retained separately
when later declarations, budget or arithmetic refuse. That fact does not authorize
a caller to bypass the new execution's cleanup/failure gate.

The predecessor's checked canonical i128 rational primitive and binary64 importer
are unchanged. New arithmetic and comparisons use only those checked operations.
There is no host floating arithmetic or approximate fallback. Its conservative
intermediate-overflow domain remains; fitting a reduced mathematical result
does not ensure every operation is admitted.

The new pass is O(N^2) checked-rational work with O(N) new row storage, excluding
the existing dense matrices and diagnostics. Running the original guard inside
the new entry is explicitly included in its cost. There are no original model
calls, value/optimal-policy DP reexecutions, gradients, new worlds or error-bound
estimates. This is nevertheless new certificate arithmetic and is measured.

## 4. Exactly three necessary new controls

1. **Independent corner values and strict tightening.** Two states have common
   root reward r in [-1,1], common transition p in [2/5,3/5], and exact terminal
   rewards 1 for E and 0 for K. Nominal root r=0,p=1/2; saved E=(1/2,1), K=(0,0).
   E saved values are original hard-coded binary64 words, not floating casts.
   Old errors are eE0=11/10,eK0=1 and old lower=-8/5. The new interval is
   [2/5,3/5]. A separate loop evaluates r+p*terminal independently for four
   (r,p) corners, giving eight policy values and four differences. It does not
   use saved values, envelopes, or the coupled recurrence as its oracle.

2. **Signs, different actions, and the physical premise.** A strictly negative
   child interval [-2,-1] with common p in [1/2,3/2] must yield [-3,-1/2];
   its upper uses p's lower endpoint. A crossing interval [-1,1] and p in [0,2]
   yields [-2,2], not zero. These include weights above one. At different root
   actions with equal nominal p=1/2 and each p in [0,1], the common terminal value
   is 1, so the child difference is zero, but the actual pE=0,pK=1 model has
   gain=-1. The method must retain the old root interval [-1,1] rather than
   cancel it to zero. A separate missing-physical-transition declaration refuses
   after original completion and before the additional pass.

3. **New-pass failure prefix.** A stage budget stops at the second new row,
   retaining the first complete child row and the original returned certificate.
   Reusing that Progress refuses without another original call. A second fixture
   has all actual/nominal rewards and transitions zero, but candidate saved
   root value 2^126. The old residual is -2^126, its error is 2^126, and its root
   lower g-e=0 completes: the original guard never constructs g+e. The new upper
   g+e=2^127 exceeds i128::MAX only after the child row was retained. It must
   refuse with BASE_UPPER, original_lower=0, original_upper=None. Finally a stop
   at COUPLED_RETURN leaves all new rows present but no returned certificate.

The fixed suite has nine calls to the new API, eight invocations of the original
guard (the reused-progress attempt stops first), and seven attempted new passes.
The predecessor's four test functions are absent from this new crate root.
These controls are not yet run; the numbers above are frozen plan counts, not
claims of completed execution.

## 5. Execution and scope

The draft owner reuses the unchanged 9bc pidfd/subreaper/wait4 supervisor and the
preceding one-compile/one-test-process envelope. Compiler identity, compilation,
test arithmetic, inner owner, complete external waited cost and artifact readback
remain separate measurements. Nested costs are not added together. Exact staged
source pins are checked before imports/compilation and after the tests.

Activation requires a separate root GO, frozen protocol, exact branch/repository,
run_number=1, run_attempt=1, and an opened-only workflow. Failure/UNKNOWN does not
authorize rerun. The current workflow is only an inactive template.

This implementation supplies conditional certificate arithmetic for new public
fixtures. It does not estimate real er/E/Pbar, prove actual state completeness
or argmax stability, alter the 85-feature/H49 representation, read a private
checkpoint, register a Runtime edit, demonstrate fresh quality or authorize
production use.
