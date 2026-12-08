# Independent mathematical review of the fixed ridge-head diagnostic

Reviewer: `free_boundary_theory`. This review is a read-only inspection of the
prospective mathematics, implementation and retained synthetic validation.
It executed no native model, feature construction, real-data fit, development
evaluation or new numerical experiment. No scientific source was edited.

**Conclusion:** no blocking mathematical or wiring issue was found in the
reviewed source. This is a supervised linear readout solve with fixed hidden
parameters; it is not an independently trained full population network or a
demonstration that BP can be replaced throughout the encoder/controller.

## Reviewed identities

| File | SHA256 |
|---|---|
| `PROTOCOL.json` | `8189a29fd6ae44e1ed6cf4e43b10fada795bff2b4b56c4d18c37403f05fdf6e8` |
| `ridge_head.py` | `c4eaf4a26f8f611ff9d3952ef603e740972d6ecf08d76dd6a570b1ced404de18` |
| `run_head_ridge.py` | `6ffcd7a5cfb2dae4649120fb6483664324187a511bc1763f9892c96d90e2e306` |
| `SYNTHETIC_VALIDATION.json` | `18772eb2855c4a8fb3192752a00b354c354dfdced3ef9c5cbf28874d10793eef` |

The synthetic record reports an independent augmented-intercept least-squares
comparison and failure-path checks. Those results were read, not independently
rerun by this reviewer. They must remain identified as synthetic rather than
real-audio evidence.

## 1. Objective, intercept and exact folding

For calibration rows F, let m be their feature mean, s the component population
standard deviation with the fixed floor, and Z=(F-m)/s. Let Y be ten-dimensional
one-hot labels, with calibration mean ybar. The admitted objective is

\[
\min_A\;n^{-1}\|ZA-(Y-\mathbf1\bar y^T)\|_F^2
              +\lambda\|A\|_F^2,\qquad\lambda=.001.
\]

Its unique normal equation is
`(Z.T@Z/n + lambda*I) A = Z.T@(Y-ybar)/n`. Both factors of n in `fit_ridge`
are correct; the objective is per example, not divided again by ten classes.
Centering Z makes the optimum unconstrained, unpenalized intercept in this
standardized parameterization exactly ybar. The implementation uses Cholesky
and its transpose in the correct order and checks the resulting residual.

The folded original-head parameters are

\[
W=\operatorname{diag}(s)^{-1}A,\qquad b=\bar y-mW.
\]

The code divides A along its feature rows (`scale[:,None]`), so
`F@W+b == ((F-m)/s)@A+ybar` for arbitrary future rows, not only the calibration
rows. The runner checks this identity again when scoring each retained panel.
This head contains an intercept; a no-bias folding restriction would be
inappropriate here. In original-head coordinates the fixed penalty is
`lambda*||diag(s) W||_F^2`, rather than isotropic `lambda*||W||_F^2`; this is a
consequence of the explicitly chosen standardization, not an implementation bug.

## 2. Rank and conditioning claims

A rank-deficient feature matrix does not make this positive-ridge solve
nonunique. In exact arithmetic, each standardized column has squared norm/n
at most one because its denominator is at least its population standard
deviation. Hence

\[
\lambda_{\min}(Z^TZ/n+\lambda I)\ge\lambda,\quad
\lambda_{\max}(Z^TZ/n+\lambda I)\le12+\lambda,
\quad\kappa_2\le12001.
\]

The code correctly reports raw and standardized design spectra separately
from the eigenvalues and condition number of the actual regularized system.
A reported infinite/null unregularized design condition number must therefore
not be described as failure of the ridge factorization. Conversely, this
regularized-system bound does not bound the norm of the folded W independently
of the feature scale: the fixed scale floor can still produce a large raw head.
The retained synthetic near-constant-feature example exhibits that distinction.

## 3. Hidden identity, supervision and data boundaries

`replace_head` copies the original eight parameter groups, changes only the
120 weight and ten bias entries, then compares dtype/shape/byte-bound hashes
of the other 174 entries. Both the initially random head and the stage-two
head are replaced completely. This does not leave an unreported learned head
inside the `initial_hidden` candidate. The stage-two candidate still inherits
its previously learned encoder/controller and the associated training cost.

The runner obtains feature means, feature scales and target means only from
the two calibration panels. It freezes one specified lambda and one specified
representation. Both candidate checkpoints and ridge records are sealed before
the development loader admits either development panel; the content hashes and
candidate identities are rechecked. The already-seen development panels remain
development evidence. There is no historical test access or candidate/seed
selection in the reviewed flow. The fixed cal fine-grid diagnostic is recorded
for each candidate after scoring and does not select or replace a head.

The calibration labels enter the one-hot target, so this is supervised ridge
training of a readout, not an unlabeled statistical transport/edit. The solve
uses no reverse differentiation, but that fact cannot erase the full cost of
constructing the features or the inherited stage-two BP. The protocol and
runner keep those cost scopes separate and explicitly reject a same-quality
end-to-end training-speed claim based on the matrix solve alone.

## 4. Finite-volume feature error and the folded head

With the same fixed W and b on the coarse and fine population features,
`Delta logits = Delta F @ W` exactly. With 12 features and ten logits, the
recorded RMS norm bound is

\[
\operatorname{RMS}(\Delta\mathrm{logits})
 \le\sqrt{12/10}\;\operatorname{RMS}(\Delta F)\;\|W\|_2.
\]

The runner's factor `sqrt(12/10)` and use of the spectral/operator norm are
correct for its elementwise RMS convention. The bias cancels. This is an upper
bound for the specified pair of grids with the same frozen head and feature
normalizers. It does not by itself prove that classification changes, that
coarse predictions are wrong, or that an infinite-resolution solution has been
certified. Feature-error alignment and classification margins still matter.

## Remaining limits of this review

The review does not authorize or report a real-data run. It does not benchmark
the native helper, recount future predictions, establish calibration-to-test
generalization, or prove that a trained hidden state is superior to random
features. Those require the separately authorized fixed execution and its
retained outputs. The present conclusion covers the declared algebra, folding,
identity/data flow and the stated error-bound interpretation.
