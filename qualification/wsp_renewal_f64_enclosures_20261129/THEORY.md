# A conservative binary64 Q-score enclosure with optional flushing

Status: pure mathematical extension and synthetic emulator controls only.
It does not change the first sealed RN/gradual-underflow policy-cell experiment,
authenticate a model or runtime, choose a candidate, or provide a new quality result.

## 1. Remaining numerical boundary

The existing Q147 cell construction is conditional on round-to-nearest and gradual
underflow. Bit-identical parent preflight is necessary for its source contract,
but one observed head cannot prove a uniform arithmetic property over an entire
weight ball. A future outer exclusion should retain this distinction.

The extension below covers all four ordinary IEEE binary64 rounding directions
and optional subnormal input/output flushing. FTZ and DAZ are not themselves
IEEE-conforming gradual-underflow modes. It still assumes a bound binary64
multiply/add implementation and a reduction that includes each exact product once.
It does not cover arbitrary reduced precision, approximate arithmetic, changed H,
unbound terminal scores, NaNs, unmasked exceptions or an arbitrary executable.

## 2. Parameter and operation contract

Use the original represented 3-by49 Q0, hidden row h with |h_i| <= 1 and h_48=1,
and the unchanged shared radius

    4 ||delta||_2^2 <= ||Q0||_2^2.

The exact difference delta is between the final stored head and the original
stored head, not the unrounded optimizer vector. For one Q row q0 define

    R1 = (1/2) sum over all147 coordinates |Q0_i|
    Tq = sum_i |q0_i h_i| + R1 sum_i |h_i|.

R1 is only a conservative upper bound for the original Euclidean radius.
The sphere used for candidate admission is not enlarged.

The computation consists of49 binary64 products and a sum that uses each once,
with at most N=98 rounded operations in total. This is the current pinned
NumPy49-product/reduction source contract, not a BLAS or arbitrary GPU claim.
The argument allows any tree order and any permitted mode at each operation.

Set the exact rational constants

    u = 2^-52, tau = 2^-1022, d = 1-Nu, gamma = Nu/d.

The larger unit u covers directed rounding as well as nearest rounding.
Every input and bound is an exact rational interpretation of stored F64 words.

## 3. Input flushing

Optional DAZ changes each subnormal input to signed zero, so its absolute change
is below tau. Sign of zero is irrelevant to this absolute-error argument.

For final row w=q0+delta, and one multiplication leaf,

    |(w_i+e_w)(h_i+e_h) - w_i h_i|
       <= tau(|w_i|+|h_i|) + tau^2,

where |e_w|, |e_h| <= tau. Since |delta_i| <= R1, summing49 leaves yields

    E_in = tau(sum_i |q0_i| + 49 R1 + sum_i |h_i|) + 49 tau^2.

This bounds the difference between the exact sum of original products and the
exact sum after leaf-input flushing. It is a deliberately conservative bound;
normal inputs usually incur no such change.

## 4. Intermediate DAZ must also be counted

For an ordinary rounded operation on nonflushed operands, with no overflow,
write its result as z(1+epsilon)+e with |epsilon| <= u and |e| <= tau.
This covers gradual underflow and optional flushing of a subnormal result.

At an addition, DAZ may separately remove two subnormal intermediate operands.
Their total error is at most2 tau. After rounding and possible FTZ, the local
additive error, relative to the unflushed sum, is bounded by

    2 tau(1+u) + tau = (3+2u) tau < 4 tau.

Leaf multiplication input errors were already included in E_in. Its remaining
rounding/output-flush error is at most tau, hence also at most4 tau.

Using only N*tau for all operations would be unsound when DAZ is enabled but FTZ
is disabled: adding two values tau-2^-1074 can return zero after input flushing,
losing almost2 tau in one operation. The independent control includes this case.
The chosen4 tau bound intentionally covers independent FTZ and DAZ settings.

## 5. Whole dot-product enclosure

The sum-of-products graph has at most N local errors. Expanding each leaf and
local error through its later additions gives products of at most N factors
(1+epsilon), with |epsilon| <= u. Since Nu<1,

    (1+u)^N <= 1/(1-Nu),
    |product(1+epsilon_j)-1| <= gamma.

Every product is included exactly once; this is not a graph that duplicates
intermediate contributions. Also sum |w_i h_i| <= Tq over the original ball.
After input flushing, the sum of absolute products is at most Tq+E_in.

Therefore the difference between the computed score and the exact original dot is

    |score_F64(w,h) - sum_i w_i h_i|
      <= gamma*Tq + (E_in + 4*N*tau)/d = E_q.

The E_in coefficient includes both its initial contribution and its propagation:
1+gamma=1/d. The absolute local-error term is amplified by at most1/d.

The implementation refuses unless Tq+E_q is strictly below the largest finite
binary64 value. The same absolute-sum bound applies to each reduction subtree,
providing an intermediate-range proof in the corresponding unbounded-exponent
rounding model before identifying it with the finite hardware computation.
A failed range proof means unavailable qualification, not a valid model result.

All bounds, the range check and original radius quantities are rational.
No empirical error maximum or floating square root is used.

## 6. Use and limits for weight-space programming

For a target action i and legal rival a, the necessary outer condition is still

    A delta >= -(exact_parent_score_i-exact_parent_score_a) - E_i - E_a,

with RHS rounded down. The sufficient inner construction may add both errors
and the predeclared strict-tie margin, with RHS rounded up. This extension changes
the enclosure, not the original shared-coordinate radius or tie semantics.

Terminal constants are not covered by this Q-dot theorem. Zero terminal error
requires their literal actual score bits to be authenticated and unchanged.
The sigmoid, source hidden computation and any cross-host cached terminal values
must not be silently treated as exact or interchangeable.

For a future application, the larger bound and its operation contract must be
sealed before candidate generation or an outer exclusion. It cannot retroactively
turn a failed first protocol into a qualified result. The current controls create
no actual candidate and invoke no optimizer, graph, network or cloud workload.

## 7. Independent controls

The test emulator rounds exact rationals by integer quotient and remainder,
including tie-to-even and directed rounding, with a binary64 subnormal grid.
It does not implement its rounding using host floating arithmetic. Separate
controls cover subnormal ties, the normal boundary, cancellation, FTZ of products
from normal inputs and the two-input DAZ counterexample.

The uniform-ball control evaluates320 synthetic dot contexts across the four
rounding directions, all four FTZ/DAZ combinations and two reduction orders,
with fixed represented perturbations inside the original ball. These are
mathematical controls, not320 neural inference calls or a hardware proof.
General validity rests on the argument above, not exhaustive experimental testing.

## Primary references and existing source

- [Intel FTZ and DAZ documentation](https://www.intel.com/content/www/us/en/docs/dpcpp-cpp-compiler/developer-guide-reference/2025-0/set-the-ftz-and-daz-flags.html)
  distinguishes flushing results from replacing subnormal instruction inputs.
- [Intel floating-point reference sheet](https://cdrdv2-public.intel.com/786447/floating-point-reference-sheet-for-intel-architecture.pdf)
  lists MXCSR rounding, FTZ and DAZ controls.
- [Oracle IEEE arithmetic model](https://docs.oracle.com/cd/E60778_01/html/E60763/z4000ac019843.html)
  describes binary64 precision and the four ordinary rounding directions.
- [Oracle underflow discussion](https://docs.oracle.com/cd/E77782_01/html/E77791/z4000ac020351.html)
  explains the different error scale with gradual and abrupt underflow.
- [Frozen conditional policy-cell core](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7c8f252ccd90a8ef1b561cbd27331713eabf1d8c/qualification/wsp_renewal_fixed_b_cell_20261129)
  supplies the original sphere, source pins and strict/outer-cell semantics.

The arithmetic ingredients are established numerical-analysis techniques.
This is a source-specific conservative derivation, not a claim to invent
floating-point interval error analysis.
