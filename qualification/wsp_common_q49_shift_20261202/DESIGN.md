# Common Q49 shift: design only

Status: DESIGN_ONLY. No solver, candidate, neural forward, new world or holdout access is authorized by this document alone. This is a new mathematical proposal after the full safe-union Q147 MILP returned no finite endpoint. It is not a repeat of that MILP.

## 1. Target and immutable inputs

Start with the original four-head F64 checkpoint, the already frozen B49 candidate, the original captured hidden H49 words, and the exact raw nonnegative-A_KEEP masks from all 59,256 states in the disclosed 128 worlds. Keep body, physical model and B49 fixed. For each of the three continuation heads i and coordinates j=0..48, parameterize

w_ij(u) = RN64(q0_ij + u_j).

This is 49 shared free variables, with the last coordinate acting as bias. The candidate remains a 4324-word/four-head checkpoint. The first implementation targets the same pinned NumPy strict_hidden/strict_scores program as the preceding Q147 protocol. The current Rust native H words differ; current-native qualification is a separate required integration gate before any native claim. The successful five-head confidence-gauge candidate is not substituted as this four-head baseline.

Every selected action must belong to the exact raw S(s)={a legal:A_KEEP(s,a)>=0}. This is a sufficient subset of complete-policy noninferiority; negative local advantage followed by compensating continuation is outside the family. No theorem here excludes the full Q147 family or all full-delta-safe policies.

## 2. Preserve the original joint word-norm budget

Interpret every checkpoint F64 word as its exact dyadic real. Define

J = (sum over Q147 q0_ij^2)/4,
D_B = sum over B49 (Bfixed_j-B0_j)^2,
R^2 = J-D_B.

The inherited remaining radius is about 0.56798, but the exact rational R^2 is authoritative. Admission requires R^2>=0. Every final serialized candidate must satisfy

sum_ij (w_ij(u)-q0_ij)^2 + D_B <= J

with exact rational/integer word arithmetic. Neither 3||u||_2^2 nor the solver's norm is substituted for that check. Likewise, |u_j|<=R/sqrt(3) is NOT a valid necessary restriction after serialization.

### A necessary outer u-box covering every norm-qualified endpoint

Let R_up be an outward binary64 upper bound on sqrt(R^2), checked by exact squaring. For each ij let

L_ij = down64(q0_ij-R_up),
U_ij = up64(q0_ij+R_up).

These are outward finite F64 weight bounds. A joint-norm-qualified w_ij must lie between them. Let prev and next mean adjacent finite F64 values, and form the exact real midpoints

mlo_ij=(prev(L_ij)+L_ij)/2,
mhi_ij=(U_ij+next(U_ij))/2.

For finite round-to-nearest-even, the preimage of all representable words in [L_ij,U_ij] is contained in [mlo_ij,mhi_ij]. Ties may make an endpoint open, but closing it is a safe outer relaxation. Thus any norm-qualified common shift obeys

max_i(mlo_ij-q0_ij) <= u_j <= min_i(mhi_ij-q0_ij).

Round the lower endpoint downward and upper upward for the LP. This includes every finite binary64 u that can serialize to a norm-qualified candidate. It also includes zero whenever the fixed B displacement itself is feasible.

Admission verifies all quantities, neighbors and endpoint sums are finite and separated from overflow. If a finite preimage cannot be constructed, stop with NUMERICAL_DOMAIN_NOT_ADMITTED; do not silently clip. The theorem concerns the represented finite checkpoint and RN-even with gradual underflow. Signed-zero word differences do not alter the numerical norm; actual serialization and first-index action checks still preserve their separate bit-level accounting.

## 3. Roundoff enclosure, including three different serialization residuals

Let the admitted u-box endpoints be l_j,r_j. Define exact

X_ij=max(|q0_ij+l_j|,|q0_ij+r_j|),
rho_ij=2^-53 X_ij + 2^-1075.

The standard nearest-even bound gives |w_ij-(q0_ij+u_j)|<=rho_ij, including subnormal values. Monotonicity of RN yields an independent finite bound

M_ij=max(|RN(q0_ij+l_j)|,|RN(q0_ij+r_j)|)

on every possible serialized weight. Endpoint rounding is evaluated from exact rationals and checked, rather than using an unbound real approximation.

The captured H49 has |H_j|<=1, including the appended bias1; check that condition on all archived words. Let eps=2^-53 and gamma100=100 eps/(1-100 eps). For a head with at most 49 products and at most 49 additions, use

E_old_i = gamma100 sum_j |q0_ij| + 100(1+gamma100)2^-1074,
E_new_i = gamma100 sum_j M_ij + 100(1+gamma100)2^-1074.

These conservative bounds cover sequential or pairwise reductions under the frozen finite primitive program, with no reassociation beyond its admitted source. The implementation must verify RN mode and gradual-underflow assumptions, without using a task/model forward as the probe. An implementation not satisfying the primitive contract is not covered.

Let c_i(s) be the captured original F64 Q score and t_s=H_s dot u interpreted as an exact real dot. Then

actual_Q_i(s,u) = c_i(s) + t_s + e_i(s,u),
|e_i(s,u)| <= eta_i,
eta_i = E_old_i + E_new_i + sum_j rho_ij.

This follows by adding and subtracting the exact old and new affine scores. The serialization residuals differ across the three rows and are all included. Using |H_j|<=1 avoids a new full matrix multiplication or 59,256 exact-dot recomputation. Each eta_i is computed exactly and then rounded outward to a deterministic enclosing dyadic/F64 constant. No epsilon is tuned after a result.

The captured scores and H are an authenticated input premise of the old-program analysis. A finite candidate must pass a complete actual original-body/old-head reconstruction against those captures before an old-program certificate can be claimed. Actual native results are not used to silently replace these arrays.

## 4. Possible top continuations and fixed-action first ties

For each state, the legal fixed actions are STOP0, terminal4 and terminal5. Assert all three are legal as in the parent study, then let f_s be their actual first-index F64 winner and T_s its score. The B49 head is fixed, so this fixed-action winner does not depend on u.

For each legal continuation i define

ell_i(s)=c_i(s)-eta_i,
v_i(s)=c_i(s)+eta_i.

All actual Q scores share the same exact t_s within these intervals. Any actual top continuation must belong to

P_s={i legal: v_i(s)>=max_j legal ell_j(s)}.

The weak comparison deliberately retains all uncertain and tied possibilities. No argument assumes the captured top Q remains the actual winner. If there are no legal Q actions, handle that terminal-only state directly.

Let P_safe(s)=P_s intersect S(s). A safe Q outside P_s cannot be the overall actual winner, because another continuation is strictly above it under the admitted error bounds.

## 5. Necessary halfspaces: one outer LP, no selector binaries

Use these statewise necessary conditions:

* If f_s is safe and P_safe is nonempty, add no row. This includes mixed safe/unsafe near ties and is intentionally optimistic.
* If f_s is safe and P_safe is empty, a safe actual winner must be f_s. Necessarily
  H_s dot u <= T_s - max_i legal ell_i(s).
* If f_s is unsafe and P_safe is nonempty, an actual safe continuation must beat or tie the fixed winner. Necessarily
  H_s dot u >= T_s - max_i in P_safe v_i(s).
* If f_s is unsafe and P_safe is empty, no represented common shift in the admitted outer box can select a safe action at that state. Save the complete exact witness. This is an analytic exclusion of this serialized common-shift, nonnegative-A subfamily under its source premises, not of Q147 or compensated full-delta policies.

Closed outer inequalities relax strict first-index ties. They cannot certify a returned candidate. All H coefficients are exact existing F64 words; move constants exactly and round upper RHS upward or lower RHS downward. Keep every nontrivial state; no H grouping, anchor deletion or required desired action.

Introduce 49 nonnegative epigraph variables z_j with z_j>=u_j and z_j>=-u_j. Minimize sum_j z_j. There are 49 free weight-shift variables and 49 continuous absolute-value auxiliaries, zero selector/integer variables. This is not an L2 optimum, value optimum or NDU optimum. The norm ball is checked on the single returned serialized endpoint.

The earlier fixed-desired-policy Farkas witnesses do not exclude this LP: the safe branch may differ by state and either safe side is free when both are possible.

## 6. Inner interpretation is separate and does not trigger another solve

For a sufficient rounded-program safety condition when f_s is safe, it suffices that T_s dominate every unsafe possible-Q upper envelope after t_s, using a strict margin wherever the unsafe action wins a tie. Safe Q actions may beat T_s freely.

When f_s is unsafe, a sufficient condition is that a safe-Q lower envelope dominate every unsafe-Q upper envelope with the correct tie order, independently of t_s, and also dominate T_s after t_s. These stronger conditions may be unavailable in mixed near ties even though an actual safe u exists.

These inner inequalities may explain a returned endpoint but are not substituted for the outer family and do not authorize a second LP or endpoint. No positive fixed margin is invented to shrink the primary outer domain.

## 7. One proposal and exact actual gates

Before any solve, freeze the complete implementation, exact input hashes, NumPy/SciPy/HiGHS binaries, primitive assumptions, matrix serialization and resource limits. Planned resources are one scipy.optimize.linprog call, method highs-ds, time_limit120 seconds and maxiter10000; 100% one-core quota and 2GiB; whole self+children CPU180 seconds, wall360 seconds, supervisor480 seconds. Thread options must use supported boolean/numeric wire types. Preserve all warnings and actual cooperative overshoot. Do not reuse the earlier parallel='off' string.

A finite returned endpoint, including a budget-limited one, is the only candidate. Check LP row residuals exactly for diagnosis, but do not turn numeric residual tolerance into a theorem. Serialize all three Q rows from the same represented u, reload the full checkpoint, verify immutable body/physical/B words and the exact joint196 norm, and save an exact inverse to the original checkpoint in isolated research storage.

Then use the inherited whole-model verifier to reconstruct all128 original bodies and original/candidate four-head readouts, retain every old-H/old-score/fixed-B mismatch, apply actual F64 first-index legal argmax, require every winner in S(s), compare independent exact reverse and recursive raw DPs, and run the separately pinned normalized-law interval verifier once on the actual old/new scores. Both full-state noninferiority and pooled lower mean >2^-20 are required. Report IID/OOD and >0 separately.

A candidate passing these old-program gates still requires current-native four-head checkpoint/parameter-owner/value/inverse integration. It may be sent through an already authenticated native handler only under a separately frozen compatible wire protocol; the 4373 B-only handler rejects Q changes and cannot stand in for it. No original source or production pointer changes.

Numeric infeasible, unbounded, timeout, no endpoint, norm failure, parity failure or actual value rejection does not produce a global impossibility theorem. Exact LP infeasibility would require an independently checked exact Farkas certificate; it is not inferred from a HiGHS status. No outcome-triggered rescaling, second endpoint, alternate B, margin tweak, new world or holdout reuse is allowed.

## 8. Cost and scientific scope

This four-head family adds no logical head or state call. It does not establish equal wall cost, an amortized edit-cost convention, global NDU optimality or a positive all-state net increment. A pooled gross improvement and the existing five-head 125-zero-root net-cost obstruction remain distinct.

No source here imports a model, calls a solver, performs a forward pass or opens fresh512/final1024. The document is a reviewable design; executable source and a separate pre-execution seal remain necessary.
