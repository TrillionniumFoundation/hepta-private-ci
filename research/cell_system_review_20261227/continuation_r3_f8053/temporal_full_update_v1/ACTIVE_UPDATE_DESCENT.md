# Active-coordinate Q40 update: conditional descent and endpoint criterion

This note is prospective: it adds mathematical criteria for the next full active-coordinate update experiment, with no new training result. The qualified full-credit profile has 37,212 derivative coordinates. Its current admissible model contract allows 36,992 coordinates to change and fixes 220 bias coordinates at zero.

## Fixed comparison object

Let `D = (s0, events, targets)` be one frozen finite-window input, including reset bits, and let

\[
F_D(\theta)=\frac{1}{2T}\sum_{t=1}^{T}\lVert h_t(\theta;D)-y_t\rVert_2^2.
\]

Both endpoints use the same `D`. A fresh state for a later invocation is a separate output and cannot replace `s0` in the post-update comparison. Let `P` be the diagonal zero/one mask of the allowed 36,992 coordinates. The remaining coordinates stay bitwise equal to their original zero values.

## Conditional smooth descent with imperfect credit

Assume the continuous objective has a beta-Lipschitz gradient on the segment between the two parameter endpoints. Write `g = grad F_D(theta)`, let `g_hat` be the decoded Q40 credit, and suppose

\[
\lVert P(\widehat g-g)\rVert_2\leq\varepsilon.
\]

For a nonnegative learning rate eta, model the actual stored parameter displacement as

\[
d=-\eta P\widehat g+r,\qquad Pr=r,\quad\lVert r\rVert_2\leq\delta.
\]

The descent lemma and Cauchy-Schwarz give

\[
F_D(\theta+d)-F_D(\theta)
\leq-\eta\lVert Pg\rVert_2^2
+\eta\lVert Pg\rVert_2\varepsilon
+\lVert Pg\rVert_2\delta
+\frac{\beta}{2}\left[\eta(\lVert Pg\rVert_2+\varepsilon)+\delta\right]^2.
\]

Proof: `g^T d = -eta ||Pg||^2 - eta (Pg)^T P(g_hat-g) + (Pg)^T r`. Bound the last two terms by their norms and use `||d|| <= eta (||Pg||+epsilon)+delta` in the descent lemma. A strictly negative right-hand side establishes continuous endpoint decrease for this fixed input.

If each active Q40 multiplication has rounding error at most one Q40 unit and parameter subtraction is exact without overflow, a conservative bound is

\[
\delta\leq\sqrt{36,992}\,2^{-40}.
\]

This must be checked against the actual rounding and rejected-overflow behavior. It is not a measured credit-accuracy guarantee. The previous finite suite supplies observed errors on frozen inputs, not a uniform epsilon for every future parameter/state/input. A global numerical beta has not been established here. The conditional theorem therefore does not supply an unconditional learning guarantee.

## Relation to native acceptance

The native rule requires a positive-step decrease of at least 32 native integer objective units. If independently established endpoint discrepancies between continuous and decoded native objectives are at most `a_before` and `a_after`, then

\[
F_D(\theta_b)-F_D(\theta_a)
\geq (L^{native}_b-L^{native}_a)2^{-40}-a_b-a_a.
\]

An exactly implemented native acceptance rule alone supplies no bound on the last two terms. Independent continuous endpoint evaluation addresses this distinction.

## Prospective independent endpoint evidence

Reuse the frozen 80-digit directed-Decimal evaluator, exact Q40 inputs, eight original binary64 constants, and degree-64 phi polynomial with its proved tail enclosure. Evaluate every successful positive-rate candidate and every successful selected-model follow-up. Retain complete before/after parameters and unchanged state/events/targets. If

\[
F_D(\theta_b)\in[\ell_b,u_b],\qquad
F_D(\theta_a)\in[\ell_a,u_a],
\]

strict continuous descent is established when `ell_b - u_a > 0`. A gap containing zero is unresolved; `u_b - ell_a < 0` establishes an increase. Keep the native selection unchanged and publish all outcomes. Interval evaluation is an independent assessment, not another selector.

Zero-rate cases require identical stored parameters and matching comparison inputs. Refused native candidates preserve their statuses and untouched-output assertions. Reference rejection outside its proved enclosure domain remains a rejection. The criterion concerns this finite scalar objective; alignment with authenticated NDU, independent future-task gains, and improvement of the learning procedure itself remain separate obligations.
