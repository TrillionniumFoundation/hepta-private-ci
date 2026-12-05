# Exact retained-dual L1 bracket for the selected terminal-preserving edit

This proof concerns the fixed T-family target index2, TRAIN ordinal43, State19506,
SUBMIT1. It bounds the smallest L1 increment in that sufficient affine-action
system with the frozen147 Q coordinates, original margin and budgets. It does
not maximize NDU value, minimize L0 support, optimize over all25 targets or all
neural parameters, or establish generalization. The separate all-cost safety
qualification of T61 remains a prerequisite, not the objective of this LP.

Let d be147 Q increments, t their147 absolute-value auxiliaries, x=(d,t), and
c=(0,1). All34878 original-margin action comparisons form A_action x <= b_delta.
Add294 rows d_j-t_j<=0 and -d_j-t_j<=0, and one row sum(t)<=128. The domain is
d in[-16,16]^147, t in[0,16]^147. Thus the35173-row problem minimizes ||d||1
subject to the declared action comparisons and L1/Linf budgets. All38214 fixed
terminal comparisons are separately checked under the actual F64 score and
index-based tie order.

For any exact y<=0 and any feasible x, y^T A x >= y^T b_delta. Therefore, with
r=c-A^T y,

L(y) = y^T b_delta -16 ||r_d||1 +128 min(0,min_j r_t,j)

is a valid lower bound. The first correction minimizes r_d^T d over its box.
The second minimizes r_t^T t over the relaxed domain t>=0, sum(t)<=128; dropping
the coordinate upper bounds on t can only weaken the lower bound. Including
the budget row in A as well does not invalidate that relaxation. No exact
stationarity, normalization, complementarity or claimed solver optimum is used.

Use only the marginals already saved by the selected02.SOLVER.json.gz. Decode
each as its exact IEEE F64 rational and set y_i=min(marginal_i,0). Do not call an
optimizer, rescale, refine or choose a better multiplier. If marginals are absent
or their length is wrong, report certificate unavailable or failed; do not solve
again. The retained solve used a conservative F64 RHS for internal2delta, but
the bound must rebuild every exact b_delta from original hidden words, trained
Q words, terminal score words, delta=2^-20 and per-Q allowance epsilon=2^-35.
The internal2delta RHS is checked only as a link to the retained matrix.

The candidate is the unchanged61-word edit with SHA
b30172388ef98765eb05e4859b71cb851086a91ded18acaacc225280c1f8f921.
Its exact L1 upper bound is

U = 4740044764078019705 / 4611686018427387904.

Reload all candidate words and recheck original-delta feasibility, fixed
comparisons, protected4177 words and both budgets. Set t=|d|. Report the raw
lower L, lower=max(0,L), U, absolute gap U-lower and relative gap/U. If lower>U,
refuse the certificate; never clip it to the candidate. A negative or loose
raw lower bound is retained rather than repaired by another solve.

The assembly order is part of the proof: COMMON_LP.npz contains34876 common
action rows only, plus separate295 auxiliary arrays. Append the selected two
target rows at indices34876 and34877, then the unchanged auxiliary rows at
34878 through35172. There are no old target rows to remove in this T system.
The original matrix, target matrix, bounds and objective are checked exactly.

A support certificate retains all35173 marginal words, every nonzero dual row,
its original-delta RHS and actual feature context, and the exact residual terms.
The full audit checks all zero-weight rows and candidate feasibility as well.
As a separate byte-origin check during the same read-only feature pass, bind
the302 distinct contexts in the five already proved infeasibility certificates
to the original32 native feature streams. This verifies their source words and
mask identity; it does not rerun their LPs, the native model, or the reference DP.
