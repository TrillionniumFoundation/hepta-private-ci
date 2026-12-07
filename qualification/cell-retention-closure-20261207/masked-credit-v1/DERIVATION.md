# Masked credit on original executable-program sources

This protocol is frozen before reconstruction or fitting. It changes neither
the original software source nor the earlier failed calibration/retention
experiments. The observations and original readouts already exist. This study
tests a numerical and persistent-state mechanism on those actual sources.

## Why each output needs its own Gram matrix

Let `phi_i` be the six declared score/context features followed by a bias,
`m_ia` indicate whether action `a` was observed in pair `i`, and `p_a` be the
fixed parent vector. The masked, parent-centered objective is

\[
J_a(w)=\sum_i m_{ia}(\phi_i^T w-y_{ia})^2
       +\lambda\|w-p_a\|_2^2.
\]

Setting its derivative to zero gives

\[
G_a=\lambda I+\sum_i m_{ia}\phi_i\phi_i^T,\qquad
b_a=\lambda p_a+\sum_i m_{ia}\phi_i y_{ia},\qquad
w_a=G_a^{-1}b_a.
\]

Both sufficient statistics depend on the observation mask. Adding every
feature outer product to a shared Gram while omitting unobserved targets from
the RHS instead minimizes an objective that includes a zero-valued target for
each unobserved action. That changes the estimator and can change even an
entirely unobserved output. With a scalar feature equal to one, lambda one,
parent one, and no observation of action `a`, the correct weight stays one.
Adding another action's Gram contribution changes it to one half despite
receiving no evidence about `a`. A shared Gram is valid only when the masks are
identical, or after an explicitly justified different model—not by treating
missing feedback as a negative label.

The independent ordinary control solves the same objective through the
augmented design `[X_a; sqrt(lambda) I]` and target
`[y_a; sqrt(lambda) p_a]` using SVD. Lambda one makes the minimizer unique,
including the declared redundant difference and context/bias coordinates.
Agreement therefore demonstrates an implementation equivalence, not a novel
learning rule or a cell-specific advantage.

## What missing feedback identifies

For a finite pair with target-policy probabilities `q(a)`, observed binary
outcomes identify the contribution `L = sum_known q(a)*y(a)`. Missing outcomes
are only bounded in `[0,1]`, so the sharp bound is

\[
L\leq R\leq L+\sum_{a\text{ unobserved}}q(a).
\]

For a deterministic new policy that switches to an unobserved action, this is
`[0,1]`. These are finite-context identification bounds, not statistical
confidence intervals. The logging policy has no exploration propensities that
could identify unchosen outcomes. Full-oracle replay uses twice the training
feedback and is explicitly an information upper bound. It does not repair the
selected-only policy's support gap retrospectively.

## Scientific and authority boundaries

The frozen raw readouts already trained on these original TRAIN programs.
Their source-authenticated labels are reused, not newly acquired. Development
describes the one fixed study and cannot choose lambda, features, candidate or
stopping rule. Cold restore and a repeated actual program execution establish
local numerical/state continuity; repeated programs add zero independent N.

The observed-action numerical schema carries provenance commitments, not
native permissions. It is not a wire-compatible registered native outcome,
decision, adoption or FinalUse capability. The independently owned runtime
source/decision/ACK/outcome and qualification contracts remain necessary.
