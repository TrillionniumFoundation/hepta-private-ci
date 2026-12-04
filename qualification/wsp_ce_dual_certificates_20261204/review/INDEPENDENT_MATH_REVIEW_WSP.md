# Independent review: frozen CE primal/dual objective-gap certificate

Reviewer: Weight-Space research agent, 4 December 2026. The review conclusions
were communicated before the parent launched the twelve-head run; this note
records that review. It read the theorem and arithmetic/
binding/witness sources, not the twelve heads' feature or parameter arrays.
It performed no optimization or model selection. It makes no numerical
claim about whether the fixed 1e-7 target will be met.

**Conclusion: no blocking mathematical or static implementation error was
found in the reviewed construction.** A completed valid certificate can
bound the exact finite-feature regularized mean-CE objective gap of its
submitted serialized head. It cannot establish a held-out accuracy bound,
full-encoder optimality, or an NDU/trading-value guarantee.

## 1. Weak duality and sample normalization

For any feasible Pi, the simplex log-sum-exp inequality gives

```text
P(W,b) >= -mean(sum(Pi log Pi))
          + <W, X^T(Pi-Y)/n>
          + <b, sum(Pi-Y)/n>
          + lambda ||W||^2 / 2.
```

Exact column margins make the bias term zero. Completing the square in W
gives the lower bound

```text
D(Pi) = -mean(sum(Pi log Pi)) - ||X^T(Pi-Y)/n||^2 / (2 lambda).
```

The placement of n and lambda in the theorem and verifier is correct.
Unpenalized bias is the reason for the column constraints; row-normalized
softmax alone is insufficient. Weak duality, not a numerical strong-duality
assumption, establishes D <= inf P <= P(submitted W,b), hence
P(submitted W,b)-inf P <= P_upper-D_lower. No Hessian estimate or optimizer
success flag enters the argument. A common bias shift remains nonunique;
no unique-global-head claim should be attached to this bound.

The objective is the original mean CE plus lambda times the coefficient
Frobenius norm squared over two. It is not ridge's one-hot MSE objective,
nor classification error. A small certificate for twelve predeclared heads
must not be stated as a certificate for all 207 candidates or the nonlinear
encoder/control system.

The cited established convex-duality background was checked on the primary
JMLR page: Ryan M. Rifkin and Ross A. Lippert, *Value Regularization and
Fenchel Duality*, JMLR 8(17):441-479 (2007),
https://www.jmlr.org/papers/v8/rifkin07a.html. The review independently
derives the particular finite-dimensional bound above; the reference is
background, not a claim that this exact new evidence artifact appears in it.

## 2. Integer witness feasibility

Q/S, S=2^52, is a valid witness when every integer row sums to S and every
class column sums to S times its exact label count, with Q>=0. The verifier
checks these conditions independently using Python-integer sums, rejects
wrong dtype/shape or values outside [0,S], and does not trust the builder's
flag. This is the necessary separation between a floating proposal and
certified feasibility.

The builder's largest-remainder correction preserves nonnegativity. In
the negative-remainder branch, `order[:-remaining]` takes the first
`-remaining` positive entries because remaining is negative; this is not
an accidental negative-end slice. Its positive branch and subsequent
transport restore exact row sums. Each transport is limited by source
surplus, destination deficit, and the selected donor cell's mass. It
preserves the row, never creates a new surplus from a deficit, and either
exhausts a column imbalance or depletes a donor cell. Depleted donor cells
are not later replenished by this monotone source/destination rule.

For this declared n=1845 and S, even n*S is below 2^63; the sensitive totals
nevertheless use Python integers. Per-cell updates remain bounded by the
row mass. The chosen donor-row heuristic can affect tightness, not validity.
An insufficiently tight feasible witness must be reported as inconclusive
against the fixed target, not followed by an unreported training extension.

Small wording improvement: say **source surplus and destination deficit**
instead of “two remaining column deficits.” The implementation already
uses the correct two quantities.

## 3. Outward logarithm and exponential arithmetic

The logarithm's range reduction to m in [1,2) is correct, including ratios
below one. Multiplication of the log(2) interval by a negative range exponent
reverses endpoints through min/max, as required. With u=(m-1)/(m+1), after
64 terms the loop variable encloses u^(129), the first omitted power.
The geometric positive tail is bounded using the interval upper endpoint
of u^2, including the grid rounding above 1/9. Its denominator remains
strictly positive under the declared reduction contract.

The exponential reduces nonnegative t to x=t/2^s in [0,1]. Its `following`
interval encloses x^(65)/65!, and the geometric tail factor is
1/(1-x_upper/66). The implemented fixed-grid numerator/denominator has the
correct scale. The exp(x) bounds are positive; reciprocal endpoints are
reversed, then repeated interval squaring encloses exp(-t). Intersecting
the squared interval with [0,1] is justified by t>=0. A zero lower endpoint
for very small exponentials is safe. The exact maximum-logit term supplies
one to the log-sum-exp denominator, so a zero overall lower denominator
cannot silently enter the logarithm.

The 8192-bit rational-input limit and 20-squaring limit reject out-of-contract
work rather than truncate it into a purported bound. They need to remain
part of the reported arithmetic contract. Platform exp/log are used only
to propose Q, not to justify returned interval endpoints.

## 4. Exact finite-array objective and signs

The verifier interprets X, W, b and lambda as exact dyadic rationals from
their submitted binary64 values. Object-dtype matrix multiplication uses
arbitrary-precision integer multiplication/summation here; it does not
certify a rounded BLAS result in place of the real XW. Bias alignment uses
the common exact exponent before adding the intercept.

The weight regularizer and dual moment quadratic are formed as exact
Fractions before outward grid division. For nonzero q, entropy's lower
endpoint uses minus q times the logarithm's upper endpoint, and its upper
endpoint uses minus q times the logarithm's lower endpoint. Zero q follows
the 0 log 0 convention. Subtracting the dual quadratic reverses its interval
endpoints. Thus the final `primal[1]-dual[0]` is in the correct outward
direction. A negative purported gap raises an error, as it must.

Primary candidate IDs, saved-model archives, source feature/label descriptors,
and exact lambda are rebound against the old v2 selection seal and fit
report. No validation/test array is necessary. The integer comparison
against the rational target avoids a floating display value deciding
qualification. Display decimals remain descriptive only.

## 5. Review limits

This is an independent mathematical and static-code review, not a rerun of
the eventual certificate or a formally verified implementation. I did not
open research arrays, run the producer, inspect future outcomes, or alter
the target/budget. The parent's reported 23 positive and 6 negative smoke
controls were not rerun as part of this review. Actual source pins and
execution receipts must accompany any later numerical claim.

Source hashes recorded when saving this review:

| File | SHA256 |
|---|---|
| THEOREM.md | 22efc44a1d69791854ae2ba935a15c66b73f166f63060e9cec48632ee21330f5 |
| outward.py | 2af71682e4f52ecc8d3c415d50f64a8818c1efc8c70f797d97737a58301b3ae3 |
| verify_gap.py | 0b498e72b3b75c7c488210d357d0a212ebeaee6d072980fa035b51eae90110d4 |
| build_witness.py | fdf17fc834b948bb64d25df97fbf79a2d85d7cc1edf8b75543d4da1339f22998 |
| io_contract.py | 88995e2ac0fa467e54a3d116e7518cd3f7d813e3584a900985ef0656c9b49b18 |

The certificate concerns the exact mathematical objective on the submitted
finite dyadic training arrays. It is not an all-hardware inference-error
certificate, a fresh holdout, or evidence that changing the loss/encoder
could not improve downstream quality.
