# Parent-anchored direct editing of the frozen Laya readout

This study is an offline diagnostic of the original pinned checkpoint. Its new
GPU profile must be recorded and qualified before any model result is reported.
No model has been executed by this draft. The existing ROCm checkpoint and its
historical measurements remain separate evidence.

## A tractable subproblem

For fixed encoder and first scorer layer, let g[i,j] be the 768-dimensional
post-GELU feature of option j for row i. The ideal last-row logit is
g[i,j]^T w + b. Subtracting each question's seven-option mean removes b and
every option-shared feature direction. Let D be the resulting 224-by-768
matrix for the original 32 training questions.

The declared target is the centered one-hot score vector of amplitude one.
This is a proxy objective; its optimum is not an NLL, Brier, ACT-risk, trading
profit or global NDU optimum. The proposal solves

    minimize_delta  1/2 ||D delta - (target - D w_parent)||^2
                      + ridge/2 ||delta||^2
    subject to       ||delta|| <= R

with ridge = 1e-6. Its reference is the original parent's final effective row.
Every unchanged scorer.1 and ACT parameter still consumes its original
global displacement allowance. Neither a current-checkpoint rebase nor a
fresh radius is introduced.

Writing D=U diag(s) V^T, the unique ideal solution has coordinates

    delta(lambda) = V diag(s/(s^2+ridge+lambda)) U^T r.

If lambda=0 fits the ball, it is the solution. Otherwise the norm decreases
continuously with lambda, and a bracketed scalar secular solve locates its
positive multiplier. This is one small linear-algebra solve and scalar
bisection, with zero neural derivatives and zero optimizer updates. The code
records the actual SVD, KKT and complementarity residuals and costs. Floating
point residual checks are numerical evidence, not a formal exact optimizer
certificate.

## Emission is a separate question

The actual program evaluates base(x) + B(Ax), not a premerged weight matrix.
The last adapter has rank one. Holding its nonzero scalar B fixed, a desired
effective row is emitted through A'=(w_desired-w_base)/B and rounded to F32.
This division and every later kernel round. The original factor path remains
authoritative.

Consequently the proposal uses a 1e-4 relative radius reserve and must pass the
original model's actual F32-effective norm report after emission. A failed
proposal is retained and rejected; the solver is not run again with a looser
radius. The stored adapter, every unedited tensor and the original parent
binding are rechecked. Passing an ideal quadratic solve never authorizes the
emitted model.

## What the ablation must distinguish

The intended paired arms for each of RAW and the pre-existing COMPACT causal
input renderer are KEEP, DIRECT_LAST_ROW, ADAMW_LAST_ROW_64,
ADAMW_PRICE_64 and GAUGE_BALANCED_ADAMW_LAST_ROW_64. All begin from the same
current adapter and retain the same original parent reference and ACT factors.
The 64-step arms repeat the original 16 two-row batches for four epochs, with
the original learning rate, teacher auxiliary term, clipping and rollback of
both parameters and optimizer state on a failed norm gate.

The gauge control multiplies the last A by one exact power of two and divides
B by the same power. The exponent is fixed from the factor norms, without
labels. It is admitted only if actual cached price and ACT outputs and the
effective norm state are unchanged; otherwise that arm abstains before training.
This tests optimization parameterization, not a free capability improvement.
Ordinary factor SGD's pullback metric b^2 I + a a^T is gauge dependent, while
the deployed function can remain identical. The actual AdamW experiment is
needed to assess whether this matters in this checkpoint.

Frozen features must be captured with the exact single-row evaluation and
two-row gradient-mode shapes used by the original program. A cache hit must
recompute every adapted scorer layer. Old encoder features are never reused
across RAW and COMPACT renderings. One actual re-forward of each selected
research candidate checks the cached computation after editing.

## Evaluation and limitations

The original 32 actually used rows determine proposals and training-only
selection. The ten rows whose closed source-to-label information intervals do
not intersect TRAIN are evaluated only after all arm artifacts are sealed.
The remaining 470 unused rows overlap TRAIN and are excluded. There are zero
prospective rows. This temporal purge does not establish statistical
independence, absence of use elsewhere or live profitability.

Report raw NLL, Brier, correctness and ACT/ESCALATE predictive risk, including
the full paired row records privately. ACT/ESCALATE is not BUY/SELL or Call/Put.
Changing the price path can change ACT inputs even when ACT weights are frozen.
No financial reward or general Hepta Neuron NDU interpretation is substituted.

Report preprocessing, feature capture, SVD, neural forward/backward, optimizer,
validation, serialization and rollback costs separately. Shared frozen-feature
costs are charged once and shown separately from per-arm incremental costs.
Do not report matched compute merely because each arm has the same checkpoint.
No production model, service, source hold or trading permission is changed.

## Finite numerical evidence and active-constraint failure

A finite input does not imply finite intermediate or certificate quantities. The
numerical proposal rejects any nonfinite SVD product, secular point, norm,
residual, stationarity, objective or complementarity quantity. If its multiplier
is positive, it also requires relative active-radius error and normalized
complementarity at most 2e-8. The fixed 80-step bisection budget is unchanged;
exhaustion with an unresolved active sphere is an abstention, never a qualified
optimum. Two manufactured adversarial tests cover overflow and an extreme
spectral range. These checks provide numerical evidence, not an exact F32 proof.
