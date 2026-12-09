# A target-free allocator for a fixed output-law family

This extension addresses deployment of the existing conditional output heads. It does not solve neural parameter optimization or the dynamic feedback problem. Its historical population and scope are fixed in `PROTOCOL.json` before the new algorithm is evaluated.

Let `p0(x)` be the learned distribution head and `p1(x)` the learned atom head, with the same FIT-only codebook. The request-level portfolio draws one complete multimodal output from

\[
p_\lambda(x)=(1-\lambda(x))p_0(x)+\lambda(x)p_1(x),\qquad 0\leq\lambda\leq1.
\]

All modalities of that output share the selected atom. Independent requests use independent exogenous draws. A mixture of laws is not an arithmetic mixture of media pixels, a claim about independent modality noise, or a coordinated pair of outputs.

## Exact risk and inverse-utility algebra

Write `d=p1-p0`, let `K` be the media-derived positive semidefinite kernel Gram matrix, and let `q(x)` be the conditional target law. Then

\[
R(\lambda)=\|\mu(p_\lambda)-\mu(q)\|^2
=R(0)+L\lambda+D\lambda^2,
\quad L=2\langle\mu(p_0)-\mu(q),\mu(d)\rangle,
\quad D=\|\mu(d)\|^2\geq0.
\]

The parent objective first computes each atom's conditional reciprocal terminal payoff and then applies the three-step recursion. Its per-atom inverse value is `w_j(x)`. A root law mixture therefore has

\[
W(\lambda)=W(0)+\lambda\Delta W,
\qquad U=\frac{1}{\mathbb E_x W(\lambda(x))}.
\]

The distinction between this reciprocal-preference objective and distributional calibration remains explicit. Increasing `U` alone need not decrease `R`.

For a fixed risk price `nu>0`, minimizing the conditional Lagrangian gives

\[
\lambda^*(x)=\operatorname{clip}_{[0,1]}
\left(-\frac{\Delta W(x)+\nu L(x)}{2\nu D(x)}\right)
\]

when `D>0`. For `D=0` the objective is affine and an endpoint minimizes it. This formula is an exact oracle only if its conditional coefficients are known. Replacing them by FIT predictions produces a deployable policy, not an exact certificate against the unknown TEST law. DEV selects the price; it does not establish a universal constraint guarantee.

## Two predeclared estimators

The centered proxy uses the learned distribution itself as a target-embedding estimate, so `L_hat=0`. The second proxy uses the unprojected FIT ridge probability output multiplied by the FIT codebook Gram matrix, clipped componentwise to the physical kernel range `[0,1]`. Thus it predicts target/codebook cross-kernel means without being passed the TEST law. The existing ridge's inverse-payoff predictions supply `delta_W_hat`, after clipping each atom prediction to its known payoff range.

If `epsilon=||mu(q_hat)-mu(q)||`, then the centered proxy obeys

\[
\left|R(\lambda)-R(0)-\lambda^2D\right|
\leq 2\lambda\sqrt D\,\epsilon.
\]

This follows from the expansion above and Cauchy--Schwarz. It explains why an apparently small quadratic proxy does not itself certify the real risk cap. For any other embedding estimate the same bound controls the error in the linear term. The implementation does not assume that a finite DEV sample supplies a known uniform `epsilon`.

If the error in `delta_W` is at most `eta` and the target-embedding error is at most `epsilon`, the error in each relative conditional Lagrangian is at most `eta + 2*nu*sqrt(D)*epsilon`. Minimizing that proxy has conditional Lagrangian regret at most twice this bound, by inserting the true and proxy optima and using the two approximation inequalities. This is a conditional theorem under explicit error assumptions, not an empirical generalization claim.

The componentwise clipped cross-kernel vector is not assumed to be a probability-law embedding. For that estimator a directly applicable finite-vector bound is `|L-L_hat| <= 2*||d||_1*||h-h_hat||_infinity <= 4*||h-h_hat||_infinity`. It replaces the RKHS error term in the same regret argument without assuming that the clipped vector is the embedding of any target distribution.

The preparation stage parses the complete historical archive. A separate learner process receives only context, FIT models, the FIT-codebook Gram matrix and DEV coefficients; TEST coefficients are absent from its input manifest. The result is a verifiable data-role boundary in the code, not an operating-system access-control claim. Reproducible media demonstrations use successive public-seed pseudorandom draws, shared across comparison policies. They do not supply the independent paired samples for the risk calculation: the latter integrates the entire frozen law directly.

## Strong constant comparator

For a constant lambda, the weighted DEV risk is `a*lambda^2+b*lambda+c`, where `a>=0`, and its inverse utility is affine. Intersecting the quadratic sublevel interval with `[0,1]` gives all feasible constants. An endpoint of that interval minimizes the affine objective. The implemented comparator uses this full interval, rather than an arbitrarily weak constant such as 0.5.

## What the experiment can settle

It can demonstrate executable target-free inference, enforce FIT/DEV/TEST roles at the learner interface, and quantify the actual retrospective performance against an optimal DEV-priced constant mixture. It can also falsify a claimed risk guarantee by exhibiting a TEST cap violation. It cannot close natural-data scaling, neural training stability, event-time dynamics, or general dynamic-portfolio optimality.
