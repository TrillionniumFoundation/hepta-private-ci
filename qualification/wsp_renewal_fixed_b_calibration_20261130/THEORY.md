# Fixed-B score calibration and a matched solver comparison

Status: manufactured-input implementation and proposed historical mechanism
diagnostic. No original checkpoint has been fitted or evaluated by this revision.
The proposed comparison has five arms: KEEP, RAW_DIRECT, RAW_GD,
ALIGNED_DIRECT and ALIGNED_GD. There is no arm selection or production adoption.

## Prior work and the new question

The score construction below is already stated in [PR7427, section 6][alignment]
as `m_B + kappa * (Q_B_star - r_B)` for every positive kappa. This implementation
uses the fixed value kappa=1. It does not propose a new alignment theorem.
The prior document's exact source SHA is
`c1e5d98f8f2817eaaf0d2bc6b7fe35085bd0aa0b4b86ac96f2c8a0936789ad7a`.

[PR6984][old-method] already compared a direct common-ball spectral solve and
128 projected full-batch steps using identical sufficient statistics. Its
objective fitted all 196 head parameters to absolute all-action oracle Q and
the posterior logit, with displacement ridge 0.01 and a different row weighting.
Those solver ideas and that completed negative experiment are not new here.
The present factorial diagnostic freezes B49, uses fixed-B Bellman continuation
targets, removes the ridge, and compares RAW versus ALIGNED targets within the
same Q147 ball and the same legal-row weighting. Any difference from PR6984
therefore involves several predeclared objective/family changes; it cannot be
attributed solely to the alignment factor by comparing across the two studies.

The question is whether calibration of the continuation target, or error left
by a fixed 128-step optimizer, explains historical task losses. A lower teacher
loss alone does not answer that question. Both target losses and actual task
values must be reported for every arm, including harmful edits.

## Exact-real action equivalence

At a state s, let t_B(s) be the lowest-index maximizer among the legal fixed
terminal actions {0,4,5}, using the actual retained terminal scores. Write
T_B(s) for this score and r_B(s) for the true stored-graph reward of that same
action. They have different meanings and need not have the same numerical value.

The fixed-B Bellman recursion allows t_B and every legal continuation. Its
continuation value is

    Q*_B(s,a) = sum_e p_e * (U_B(next_e) - fee_e).

The shared `fixed_b_targets.compute` performs this recursion with exact
Fractions of the stored binary64 numbers. It validates the whole finite DAG
before evaluating it, and preserves its nonunit outgoing weights.

Let c(s)=T_B(s)-r_B(s). Give every legal continuation the score

    y_ALIGNED(s,a) = c(s) + Q*_B(s,a),

and leave all three terminal scores unchanged. For comparing continuations
with one another, the common c cancels. Comparing a continuation with t_B is
equivalent to comparing Q*_B(s,a) with r_B(s), since T_B=c+r_B. Every other legal
terminal is dominated by t_B; if its score ties, it has no smaller index. Thus
the six-action masked, lowest-index argmax is exactly the fixed-B Bellman
lowest-index argmax. If t_B=0 it wins a tie against actions 1..3; if t_B is 4
or 5 the tying continuation wins. The same rule is used by the exact recursion.
Backward induction therefore gives U_B from every state in exact real arithmetic.

This is an action-order construction at each state, not a potential-based
transformation of the graph rewards. It does not require probability
renormalization. It also does not assert that shared H49 can represent these
scores, or that the prescribed scores fit inside the original parameter ball.
For example, H=1, original Q=0.75 and radius=0.375 admit Q=1, which beats a
terminal score 0.875. If its true reward is 0.125 and the optimal continuation
value is 0.625, the aligned score is 1.375, outside that ball. Failure to fit
that particular score is not a proof that the optimal policy is unreachable.

## Once-rounded targets and the floating-point boundary

For every legal state/action row the snapshot performs

    RAW = float(exact_Q)
    shift = Fraction.from_float(actual_T_B) - exact_r_B
    ALIGNED = float(exact_Q + shift).

It does not evaluate `float(T_B) + float(Q) - float(r_B)`. For example, T_B=r_B=1
and Q=2^-53 give an aligned target 2^-53; the latter expression yields zero.
Illegal continuation targets are stored as zero and excluded by an explicit mask.

Even one correctly rounded target does not inherit the exact-real policy
theorem. A manufactured control has T_B=0.875, r_B=0.125 and
Q=0.125-2^-55. Exact alignment is slightly below the terminal score, so Bellman
chooses terminal action 4. The F64 target rounds to 0.875 and action 1 wins the
tie. Actual shared-head multiply/reduction can introduce further differences.
The future historical runner must use the saved represented head, the frozen
`strict_scores` decoder, original masks and original ordered-F64 evaluator.
Exact stored-DAG evaluation of those actual actions is a separate report.

## One coupled Q147 constrained least-squares problem

For action a, H_a includes every historical state where that continuation is
legal. No occupancy weighting or state selection is performed. Let M be the
total number of legal state/action pairs across all three actions and all 32
graphs of one parent. Both target families and both solvers use the same M.
This row weighting is not the uniform-world utility objective used for NDU.

With original rows q0_a, target y_a and z_a=y_a-H_a q0_a, solve

    min_delta  (1/(2M)) * sum_a ||H_a delta_a - z_a||^2
    subject to sum_a ||delta_a||^2 <= R^2,
    R^2 = (1/4) * sum of the squares of the 147 original Q words.

The sum and radius in the constraint interpret represented words as exact
dyadic numbers. There is no ridge, independently chosen action radius, or
hyperparameter scan. B49 is protected byte for byte.

Define G_a=H_a^T H_a/M and g_a=H_a^T z_a/M. The quadratic gradient is
G_a delta_a-g_a. The factor one-half in the loss is why this gradient has no
extra factor two. Its common Lipschitz constant is max_a lambda_max(G_a).

For a positive common multiplier lambda, the KKT equation is

    delta_a(lambda) = (G_a + lambda I)^(-1) g_a.

Write G_a=V_a diag(mu_ai) V_a^T and c_a=V_a^T g_a. If the minimum-displacement
unconstrained minimizer lies inside the ball, lambda=0 and the Moore-Penrose
solution is used. Otherwise the same lambda for all 147 coordinates solves

    sum_(a,i) c_ai^2 / (mu_ai + lambda)^2 = R^2.

For real positive-semidefinite Grams this left side is continuous and decreasing
on the relevant positive interval. The ball-constrained optimum follows from
convex KKT sufficiency. In the interior, the minimum-displacement convention
fixes otherwise undetermined null-space components. Empty action blocks keep
their original row. A zero-radius problem returns KEEP explicitly.

The implementation makes three Grams and three eigendecompositions shared by
both target families and both solvers. Each action's cross-product call has two
target columns. DIRECT uses a finite bracket with at most 32 doublings and at
most 96 scalar bisections; it is a numerical spectral trust-region solver, not
a claim to an exact closed-form root in floating point. Negative eigenvalues
are clipped only after a fixed numerical PSD/eigensystem gate. The returned
KKT residual is diagnostic and `exact_optimizer_certificate` remains false.

GD starts at delta=0 and uses eta=1/max_a lambda_max(G_a), computed from the
same admitted numerical eigensystems. It applies exactly 128 projected updates
unless a declared failure or zero-radius degeneracy occurs. Its gradients are
the common sufficient-statistic quadratic gradients. They are not neural
backpropagation, and their floating-point operation order is not asserted to
equal a dense residual/autograd implementation. Only the final iterate is used;
there is no best-loss, best-NDU or intermediate-step selection.

## Represented ball and limits of numerical diagnostics

Both methods use the same global projection routine. It projects the proposed
147-vector to a conservative F64 radius, forms the new F64 parameters, and then
computes the exact rational squared difference of those final words from q0.
If word rounding leaves the candidate outside the ball, it applies the fixed
factor 1-2^-40 to the step, at most four times, recording every contraction.
An unresolved violation refuses the arm; it does not enlarge the ball. Zero
increments preserve original signed-zero words. The exact radius check is also
repeated for each final arm. Final B49 bytes must equal the parent bytes.

This bounded numerical repair can perturb the ideal optimizer. Eigensystem,
stationarity and complementarity residuals, clipping counts and the final
exact radius are reported separately. None certifies a globally best F64 head
or a globally best hard policy. Both dense fitting losses are independently
computed at every returned head, using the actual final Q words; they are not
inferred solely from the Gram objective.

## Cost, retention and future actual execution

The current module has no input-authority or execution-authority capability.
Its source/owner checks are explicitly false. Original inputs are not read by
these controls. Complete scientific runtime and byte custody remain required
before any historical experiment.

Shared teacher construction, shared Grams/eigensystems, the two DIRECT solves,
the two GD runs, independent fitting-loss evaluation and actual task evaluation
must have separate work/timing records. Shared setup is counted once, with any
standalone-method cost comparison clearly adding it back. A numerical gradient
call contains three 49-dimensional matvecs. A target-cross call contains two
right-hand sides. These are algorithmic operation counts, not hardware FLOPs.
Total parent/child/process CPU and wall time include validation and persistence;
they must not be replaced by the core's narrower kernel timings.

Every arm is emitted synchronously after its head, losses and exact radius are
available and before the next arm starts. On failure, prior arms remain in the
caller-owned prefix and attempted/completed counters remain distinct. A callback
acknowledgement alone does not prove disk durability. The actual owner must
write/read back the complete heads and per-world outputs, record any partial
failure and stop without another scientific attempt.

The proposed data are the already-seen five parents and their original 32 GEN
graphs. Results would be historical mechanism diagnostics. There is no fresh
generalization test, sample replacement, promotion, matched-budget full-model
training claim, or retroactive modification of any earlier result.

[alignment]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a62281bd48eabe6b3afedce0f710fe5617740972/qualification/wsp_renewal_transfer_limits_20261129/THEORY.md
[old-method]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c5125c5462a45a1b91170ebad82f348e282df92/tools/hcsn/wsp_oracle_distill_20261122/README.md
