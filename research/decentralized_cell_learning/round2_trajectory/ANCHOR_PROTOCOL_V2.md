# Anchor-constrained edit follow-up V2

Declared after V1's genuine NoUpdate (future6/32->28/32, six retention
regressions), and before any V2 fit or evaluation. Preserve V1 completely.
V2 is a controlled method-development experiment, not independent users or a
foundation-model benchmark. Do not tune its rule on V2 outcomes.

Reuse ONLY the frozen32 initial training examples and the64 independently
admitted visible-agent training demonstrations. The old V1 future, retention
and next-use tasks are not fitting inputs or anchors. The Q24 parent is fixed.
Generate new task identities, numeric arrays and instruction templates with
seed271228:64 future,32 retention,32 next-use tasks (eight actions times8/4/4
templates). Template groups are the source clusters. The task grammar remains
the same small declared domain, so new identities do not imply independent
natural-user data. Freeze all task/source hashes before scoring.

Let U0 be the parent's actual Q24 coefficients decoded as reals, including
bias. Let A contain the32 old training feature rows and X/Y the64 new admitted
feature/one-hot rows. Use lambda0.1. Compute a full SVD of A, rank tolerance
1e-10 times its largest singular value, and orthonormal nullspace basis N.
The primary candidate is

$$U_c=U_0+N[(XN)^T(XN)+\lambda I]^{-1}(XN)^T(Y-XU_0).$$

For a zero-dimensional nullspace return unchanged coefficients, with a new
candidate generation. This minimizes the new squared residual plus lambda
times squared update norm subject to A(Uc-U0)=0. Native action rows are rounded
to Q24, ties away from zero; value/uncertainty rows remain the original ones.
Record rank, condition number, residual, actual anchor drift before/after
quantization, solver timing and complete coefficients. Bounds do not assert
that unseen retention inputs belong to A's span.

Mandatory comparisons, all frozen before V2 scoring:

1. The original parent and V1 pooled ridge candidate, unchanged.
2. Unconstrained residual editing: the same residual/prior/lambda using X in
   place of XN, with no anchor constraint.
3. Primary anchor-constrained residual editing above.
4. A transparent action-keyword baseline using the fixed public action names
   and training aliases; it calibrates the triviality of this controlled domain.

Each numerical candidate is compared to the same parent through the unchanged
native snapshot evaluator and Chain owned collector. The original selection
rule remains: at least one more future correct, zero individual retention
regressions, candidate CPU and wall excess no more than1second, each arm within
5CPU-seconds/10wall-seconds. These are research gates, not statistical reward
qualification. Selected exact weights are cold-evaluated on reserved next-use
tasks. Their predicted actions are then really executed by task_tool; report
both action and outcome correctness. No fabricated predictions, label-aware
routing, teacher substitutions or relaxed retention gates.

The constrained coefficients use explicit NumPy linear algebra, then the
original native Q24 constructor/evaluator. They are not claimed to have been
compiled by the unconstrained native ridge fitter. All three candidates are
alternative local proposals at generation2 from the same generation1 parent,
not three production adoptions. Evaluate every candidate and retain all
outcomes; do not report only a winning arm.

For the constrained objective write delta=N B. Orthogonality gives
||delta||F=||B||F and A delta=0. Differentiation in B yields the positive definite
normal equations above, hence a unique minimizer. The constraint preserves
only declared anchors. After quantization, for anchor z the score drift is
bounded by ||z||1/(2*2^24)+1/2^24 plus measured floating-point constraint
residual. First-maximum decisions remain unchanged where the old native margin
exceeds twice that bound. This finite known-input guarantee does not replace
the frozen empirical check of future quality and retention.
