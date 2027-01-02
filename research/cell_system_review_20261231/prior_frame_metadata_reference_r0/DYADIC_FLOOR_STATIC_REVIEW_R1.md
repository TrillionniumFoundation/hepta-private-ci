# Gaussian dyadic mass floor: independent static review R1

## Conclusion and limits

The proposed seed → at most 64 observations → one ratio edit in [1/4,4]
mass-floor lemma is valid, conditional on add64, mul64 and gp_div_normal
implementing binary64 round-to-nearest ties-to-even (RN) on the finite normal
intermediates used below. This review does not execute floating-point code,
the new Fraction reference, HIA, native, a model, or an owner.

The accepted old pairwise sum does NOT justify merely adding gamma12 and
discarding cross terms. Use the explicit bound A <= (1+epsilon)/(1-gamma12).
“Within the original guard” here means the mass-range and pairwise-normalization
checks. It is not a proof of metadata 128/136/144, source provenance, model
identity, generation/clock, current owner permission, or historical bit replay.

The already frozen reference capsule 61bef0276691a6082c1da12c8b81759a89fa8ea7
is unchanged. This review is a separate artifact for the next HIA design.

## Fixed implementation facts

Repository TrillionniumFoundation/hepta-private-ci, revision
431cbc500503849e9381e8a0124ac50b011de7fa.
File: hia/gaussian_pairwise_frame.hepta.
Git blob: 4c21386b491a3f01dbed257f515b604cd71a163c.
SHA256: 522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4.

- gp_pairwise, lines 626–672: adjacent adds, odd-tail carry. Maximum depth is
  12 for 2178 masses and 11 for 1089 prior products.
- gp_model_valid, 804–880: both prior-weight arrays lie in [2^-20,1];
  h/p complements are checked using the original RN subtraction. Every emission
  coefficient lies between 2^-11 and 1-2^-11.
- gp_predict_minus, 763–774: at cursor 0 return the old mass; otherwise two
  multiplications followed by one addition.
- gp_seed, 968–1025: 1089 rounded products, pairwise S, divide by S, multiply 1/2.
- gp_step, 1230–1239: old-cursor mass range [2^(-64-14t),1].
- gp_step, 1269–1281: old pairwise sum lies in [1-2^-40,1+2^-40].
  Exact endpoint words are 4607182418800009216 and 4607182418800021504.
- gp_step, 1322–1385: prediction, observed emission, pairwise conditional
  normalizer c, then each mass divided by c.
- gp_step, 1387–1409: new mass floor drops 14 exponent bits and the same
  pairwise normalization check is applied.

## Seed

Let a_ij=RN(wp_i*wh_j). Monotonicity gives 2^-40 <= a_ij <= 1.
A pairwise subtree with k leaves has value <= k: this follows by induction,
because its child bounds are integers and every resulting integer <=1089 is
exactly representable. Thus the actual rounded S <=1089<2^11.

Consequently a_ij/S>2^-51, RN(a_ij/S)>=2^-51, and multiplication by exactly
1/2 gives each seeded hidden mass >=2^-52. All these operations stay normal.
This argument bounds the rounded tree; it does not replace it by exact summation.

## Why the original step has c<1

Set u=2^-53, epsilon=2^-40, gamma_k=k*u/(1-k*u). Let A be the exact real sum
of the stored old words and Ahat the original pairwise result. Positive normal
pairwise arithmetic with depth 12 gives:

  (1-gamma12) A <= Ahat <= (1+gamma12) A,
  A <= (1+epsilon)/(1-gamma12).

With h in [2^-11,1/2) and hn=RN(1-h), Sh=h+hn<=1+2^-54.
The two products plus add used by each prediction contribute at most 1+gamma2.
Observed emission contributes at most (1+u)(1-2^-11).
The final pairwise normalizer contributes at most 1+gamma12. Therefore:

  c <= (1-2^-11) * (1+epsilon)/(1-gamma12)
       * (1+gamma2) * (1+2^-54) * (1+u) * (1+gamma12) < 1.

This also covers the first observation, where prediction is actually omitted.
The strict inequality needs no floating approximation: gamma12<2^-49,
gamma2<2^-51, and each of the six factors above 1 is <=1+epsilon.
Their product is <(1+epsilon)^6<1+8*epsilon=1+2^-37; hence multiplying by
1-2^-11 leaves a strict gap below 1.

Relative-error bounds do not hide an underflow assumption here. Even using only
the original weak codec floor, an old state supplied to step has t<=63 and mass
>=2^-946. Multiplication by h reaches no lower than 2^-957, and emission no
lower than 2^-968. These are all normal. Positive sums do not reduce their
largest term, and finite upper bounds exclude overflow.

## Dyadic transition preservation and induction

The rounded complement has |h+hn-1|<=2^-54. At the worst lower endpoint
1-2^-54, ties-to-even selects 1; the corresponding upper endpoint is still
below the upper rounding midpoint. Thus RN(h+hn)=1.

Suppose both old hidden masses are >=L, where L is the current dyadic lower
bound. Scaling a normal value by this L is exact in the relevant normal range.
Monotonicity and the actual two-products-then-add order give:

  RN(RN(mu_minus*hn)+RN(mu_plus*h))
    >= RN(L*hn+L*h) = L*RN(h+hn) = L.

At cursor 0 the implementation directly preserves the mass, so the same lower
bound holds. Emission is >=2^-11, giving raw mass >=L*2^-11. Since c<1,
RN(raw/c)>=raw; normalization does not lower that bound.

Starting from the real seed, for every authentic unmigrated t in [0,64]:

  mu_t >= 2^(-52-11t).

At t=64 this is 2^-756, far above the least normal 2^-1022.
The ratio to the original codec floor 2^(-64-14t) is 2^(12+3t).
This is a reachability-based sufficient floor, not a certificate available from
arbitrary caller-supplied structurally accepted bytes.

## One explicitly bounded ratio edit

r denotes the final actual multiplier word applied to a mass, checked in
[1/4,4]. Checking two prior-axis ratios separately does not imply this bound
for their product or the normalized final ratio. Bayesian semantics also
requires the same static-node prior ratio for the two hidden signs.

Let tau_i=RN(mu_i*r_i), and let Mhat be their original pairwise sum. Then:

  tau_i >= L/4,
  Mhat <= 4*(1+u)*(1+gamma12)*(1+epsilon)/(1-gamma12) < 8.

Therefore RN(tau_i/Mhat)>=L/32, so the edited floor is:

  mu_edited >= 2^(-57-11t).

This is at least 2^(7+3t) times the original codec floor.
Positive rounded addition gives Mhat>=each tau_i, hence every new mass is
also <=1. The result meets both ends of the mass-range check.

The normalization guard has its own bound. If q_i=RN(tau_i/Mhat) and Qhat
is the pairwise sum of the q_i, then:

  (1-gamma12)*(1-u)/(1+gamma12)
    <= Qhat <=
  (1+gamma12)*(1+u)/(1-gamma12).

Since u<=gamma12<2^-49, each deviation is less than 4*gamma12<2^-47<2^-40.
Thus this normalization also stays inside the original accepted sum interval,
conditional on the same RN semantics. The mass lower bound already ensures
all these divisions remain normal.

Only one edit is established. Multiple edits can each cost another five
exponent bits; no unbounded-edit qualification follows. Following one edit,
the same per-observation induction can continue under the original model
domain and accepted normalization guard.

## What remains open

The lemma neither implements nor authenticates a model migration. New
metadata128/136 must still be defined and recomputed; 144 must use the new
packed prior tree. Mass acceptance does not imply those fields are correct.

No bit-equivalence to fresh native replay, native helper correctness, or
rounding-error theorem for treating stored joint as an exact posterior follows.
Model/ratio consistency, original source/selection/currentness, generation,
clock/deadline, costs and UNKNOWN remain under the original owner contract.
No journal, genesis, receipt domain, cursor or numerical sequence is changed.

Execution accounting for this review: source reads and algebra only;
floating program calls=0, native=0, model/provider=0, owner writes=0.

R1 changes only the tolerance name to epsilon=2^-40, keeping it distinct from
prior-edit ratios or other delta symbols. The original static R0 blob
7a5242e89291ac7fabb645d8e93def27451f8ce5 is retained; no candidate or reference
source, resource budget, or execution was changed by this notation revision.
