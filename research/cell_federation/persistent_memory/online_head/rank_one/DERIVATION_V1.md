# Square-root online ridge updates for a fixed Hepta feature epoch

Status: prospective derivation and implementation specification. No new
rank-one numerical control or timing result has been executed for this file.

## 1. Exact problem and current cost

For p = H + 1 raw Q12 features (including bias q = 4096), K output heads,
retained rows (a_i,y_i,w_i), and immutable integer anchor W0, the state has

J(W) = sum_i w_i ||a_i'W-y_i'||^2 + lambda ||W-W0||_F^2,
S = lambda I + sum_i w_i a_i a_i',
B = lambda W0 + sum_i w_i a_i y_i',
c = lambda ||W0||_F^2 + sum_i w_i ||y_i||^2.

Hence J(W)=tr(W'SW)-2tr(W'B)+c. The trusted state stores checked i128
statistics, permanent removed identities and disjoint import history.
It computes features from the actual artifact. Caller-supplied hidden
vectors are not accepted.

The current proposal factors S=LL' afresh and solves the exactly centered
right-hand side B-SW0. Its cost is O(p^3+p^2 K), apart from feature,
identity, quantization, guard and exact-objective work. Updating S/B already
takes O(p^2+pK). Maintaining L removes repeated cubic factorization within
a fixed feature epoch.

The original sources are memory_ridge.rs, memory_ridge_stats.rs,
memory_ridge_solve.rs, memory_ridge_proposal.rs and memory_ridge_lifecycle.rs
at 8a049a820b2d01819b6d40588c2ef4c8c2ffe5ed in codex-hepta-neuron.

## 2. Exact rank-one optimum identities

For S positive definite, SW=B, v=S^-1 a and h=a'v, addition gives

S+ = S+w aa', B+ = B+w ay',
W+ = W + [w/(1+wh)] v(y'-a'W).

Multiplication by S+w aa' proves the identity: the additional terms
reduce to wa(y'-a'W)+waa'W=way'. Since 1+wh>=1, the solution is unique.
Zero weight is the exact identity update.

Removal gives

S- = S-w aa', B- = B-w ay',
W- = W - [w/(1-wh)] v(y'-a'W),

provided 1-wh>0. With z=sqrt(w)L^-1 a, S-=L(I-zz')L'; the eigenvalues of
I-zz' are 1 except for 1-||z||^2. Thus the condition is necessary and
sufficient. Removing a genuinely present row leaves lambda I plus other
positive semidefinite row terms, so lambda>0 implies exact positive
definiteness.

Exact positivity does not guarantee a positive finite-precision pivot.
A failed numerical downdate must refuse without publishing a new live
state. No jitter, clipping or automatic full-factor fallback is allowed.

## 3. Square-root recurrence

For u=sqrt(w)a and sigma in {+1,-1}, process i=0,...,p-1:

r = sqrt(L_ii^2 + sigma u_i^2),
c_i = r/L_ii, s_i = u_i/L_ii,
L_ii <- r,
L_ji <- (L_ji + sigma s_i u_j)/c_i  for j>i,
u_j <- c_i u_j - s_i L_ji          for j>i.

The final expression uses the newly updated L_ji. All intermediates must
be finite and r strictly positive. Addition may use hypot; removal must
check the positive difference before sqrt. Stored upper entries stay zero.

In exact arithmetic this factors S+sigma uu'. Eliminating the first
coordinate leaves the same rank-one form on the trailing block, giving
the result by induction. There are p diagonal and p(p-1)/2 off-diagonal
steps. Zero-weight updates perform no floating factor work but retain
the exact identity and revision effects.

The implementation will not recursively maintain an approximate head.
It reconstructs B-SW0 in checked i128 and solves two triangular systems
against the current exact statistics. That costs O(p^2 K) and keeps the
factor as the sole floating cache.

## 4. Finite bounds and limits

The current profile has H<=256, K<=16, at most 4096 lifetime identities,
w<=65535, lambda<=2^48, |a_j|<=2^12, |y_k|<=2^38 and |W0_jk|<=2^15.
Consequently

|S_jl| <= 2^48 + 4096*65535*2^24 < 2^53.

Every direct i128-to-binary64 conversion of S is exact for this bounded
profile. The Cholesky factor is still approximate. B, B-SW0 and c can
exceed binary64's exact integer range and remain checked integers until
their required conversion.

The spectral bounds are

lambda <= lambda_min(S) <= lambda_max(S)
<= lambda + sum_i w_i ||a_i||^2
<= lambda + 4096*65535*p*2^24.

A small lambda can leave a large condition number. Repeated floating
downdates can accumulate error. Preserve the existing componentwise
residual check

max_jk |(SW)_jk-B_jk| /
 [1+|B_jk|+sum_l |S_jl W_lk|] <= 1e-10.

This is a diagnostic, not a forward-error guarantee, proof of correct
rounding, semantic utility result or neural-circuit stability result.

For an exact continuous optimum, a representable nearest-integer head
has error E with |E_jk|<=1/2. Its objective gap is tr(E'SE), bounded by
tr(S)*p*K/4. A computed floating solution need not equal that optimum;
the actual integer candidate must pass the existing exact gates.
Two valid solvers may round differently near a half-integer boundary.
Such disagreements must be retained rather than silently excluded.

## 5. Owning transaction interface

A new wrapper owns a trusted MemoryCellRidgeStateV1 and private factor.
It exposes read-only state/snapshot access, observe, remove and propose.
It exposes no factor deserializer, arbitrary matrix constructor, mutable
inner state, source permission, serving adoption or network reward.

Initialization performs one ordinary full factorization, bound to epoch,
revision, feature width and output shape. Feature expansion creates a new
epoch and requires explicit full initialization. Disjoint merge is not
silently interpreted as a single row update.

Observe/remove prepare a private cloned state and factor. The original
state methods enforce identity, source binding, epoch, revision, capacity,
tombstone and checked-integer rules. Only a genuinely Applied change
reaches the rank recurrence. The feature and weight come from the exact
typed retained row. All recoverable errors precede replacement of state,
factor and binding together.

Cloning is charged. It includes retained inputs, targets, identity data
and O(p^2+pK) statistics. Thus the whole transaction is not claimed to be
O(p^2) independent of history. The first implementation reduces
factorization work while retaining current ownership semantics.

Exact retries retain original behavior; stale revisions still refuse.
Zero-weight rows remain lifetime identities and revisions. Removing a row
does not erase its earlier influence in the fixed encoder or anchor.

## 6. Actual integer candidate admission

Cached propose uses the same artifact decode, head-only feature-map check,
original hard-guard preparation, integer quantizer/finalizer, head bound,
exact objective and minimum-improvement gate. The request digest names
the cached solver profile.

Mutation receipts report the factor-update work. Cached solve has zero
fresh-factorization time, not zero prior training cost. Account for
initialization, copying, exact row mutation, rank update, triangular solve,
diagnostic, quantization, guards and whole-method wall time. Overlapping
intervals must not be added as disjoint process CPU.

NoUpdate is a numerical outcome. Candidate bytes are not a serving-adopted
model. Valid current authority, actual actions, known completion, held-out
utility and total lifecycle cost remain separate requirements. Lower
training J does not authorize a useful-work reward.

## 7. Prospective finite control requirements

Freeze the complete source, exact command, fixture inputs, first-attempt
policy and original-output capture before numerical execution.

1. Nontrivial add sequences compare cached/fresh actual integer artifacts,
   raw predictions and exact objectives at every prefix.
2. Removal sequences include the last positive-weight row; S/B/c and
   permanent identity state must return to the correct anchor state.
3. Zero weight, active/removal retries and stale revisions preserve the
   API's factor-work, identity and revision behavior.
4. Known small rational optima and real integer constraints verify that
   approximate weights cannot bypass the original hard guards.
5. Half-integer and ill-conditioned fixtures retain any disagreement or
   refusal without choosing a replacement fixture after seeing results.
6. Private factor/binding faults must refuse nonfinite, shape or pivot
   errors before mutation; failed residuals cannot yield candidates.
7. Feature expansion and disjoint merge require explicit full
   initialization instead of reusing the old feature factor.
8. Matched end-to-end timing fixes dimensions, row sequences, seeds,
   ordering and repetitions, charging initialization and cloning.

Both arms use the same artifacts, observations, targets, weights,
constraints, per-prefix requests and prediction workload. Every planned
failure/skipped operation remains visible. Count actual feature, solve,
quantization and prediction calls. Easier quality constraints in a selected
subset cannot support a speed claim.

An advantage over repeated full Cholesky would support this fixed-feature
online solver only. It would not establish superiority over
backpropagation for learned representations or foundation-model pretraining.

## 8. Connection to the original system goal

The update can reduce repeated local adaptation cost when a shared
representation remains useful. Appending features addresses a separate
span limitation; discovering useful new features still requires supervision
and a defensible selection procedure. Finite visible input/output traces
do not identify every weight or unobserved reasoning step of another model.

A decentralized system may combine disjoint, authorized contributions in
the same feature/objective epoch and use measured held-out utility to
decide adoption. The numerical recurrence alone does not establish cell
specialization, an efficient communication topology, multi-cell credit
assignment or composition of all teacher strengths. Those remain separate
research and integration tasks.
