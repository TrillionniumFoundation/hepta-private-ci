# Numerical boundary: selected Fraction profile, unselected i128 alternative

This note changes no candidate, parameter or gate. The supplied Python science core projects the original F64 scores exactly. The integer alternative is an unselected design option: adopting it requires a new preregistration, profile/format, source and qualification. Neither profile has been executed here.

## Selected scientific profile

Four raw scores must be finite F64 with absolute value <=2^64. Nonfinite, wrong-type or out-of-domain scores reject; a Stage failure preserves its original score words and incomplete prefix. A direct projector admission failure has zero arithmetic attempts. A finite magnitude bound does not bound F64 denominators to64 or128 bits: a subnormal can require denominator2^1074.

Each explicit Fraction result is checked at <=1200 numerator/denominator bits. Cross-products of admitted operands have at most2400 bits, subtraction at most2401. The four-element sort and active-set scan have fixed finite length. Each eight-score prediction uses at most78 explicit rational arithmetic operations and53 explicit rational comparisons, in addition to affine F64, integer quantization and validation work. Fraction reduction, allocation, hashing/copying and runtime overhead are not asserted zero or equivalent to those counters. No native/HIA implementation of this1200-bit profile is supplied.

The joint order is [00,10,01,11]. Stable sort ties retain this cell order. With Q=2^52, the selected exact simplex projection p is quantized by floor(Q*p_i), then largest fractional remainder, lowest cell index on ties. The residual is an integer0..3. Returned masses are in[0,Q] and sum exactlyQ. Each coordinate differs from p by <1/Q, hence L1<4/Q, TV<2/Q and L2<2/Q. A two-cell marginal differs by at most2/Q; the moment differs by at most2(1-b)/Q. These are quantization errors relative to the projected proposal, not statistical errors relative to the real conditional law.

## Unselected raw-Q52-first integer profile

Retain |z_i|<=2^64 and compute s_i=RNE(Q*z_i) exactly from the F64 bits, ties to the even signed integer. Then |s_i|<=S=2^116 and |z_i-s_i/Q|<=1/(2Q). Nonfinite/out-of-domain inputs reject. Negative zero maps numerically to0 while its original word remains part of identity.

For normal F64 significand m and unbiased exponent e, Q*|z|=m*2^e. For e>=0, the checked left shift is at most64 in this domain. For e<0, only right-shift counts1..53 need quotient/remainder RNE; for e<=-54 the result is0. All subnormals also round to0 at Q52. Thus the conversion need not shift an integer by1074 bits.

Sort s descending, stable original index. With T_k the prefix sum, the active-set test is k*s_(k)>T_k-Q. Choose the last active rho. In Q52 units the exact projected coordinate is

max(rho*s_i - T_rho + Q, 0)/rho.

All denominators are the same rho<=4. Integer division supplies floor and remainder; allocate Q-sum floors units by descending remainder, cell-index tie break. No general rational division is required.

Checked-i128 bounds are:

- |s_i|<=2^116.
- |T_k|<=4*2^116.
- |k*s_i|<=4*2^116.
- |rho*s_i-T_rho+Q|<=8*2^116+2^52<2^120.
- After establishing the projected unit-mass law, each positive numerator is <=rho*Q<=2^54.
- Returned masses are <=2^52, with at most3 extra units.

These bounds apply only to this domain and exact expression order. They do not assert that an existing Rust or HIA ABI implements the operation. Wider domains/expressions require new checks.

## Difference from the selected profile

Let P be Euclidean simplex projection, p=P(z), p'=P(s/Q), and p_hat the final quantized vector. Nonexpansiveness gives

||p'-p||_2 <= ||s/Q-z||_2 <=1/Q.

Final Hamilton quantization has L2<2/Q. Hence

||p_hat-p||_2<3/Q, L1<6/Q, TV<3/Q.

Each marginal differs by at most3/Q, and the moment by at most3(1-b)/Q. These bounds cover only numerical approximation to the selected projected proposal. They are not the statistical beta or a risk confidence bound.

Raw quantization can change an active set, a tie or a near-boundary action. Small probability error does not ensure identical routing. The alternative therefore cannot silently replace the Fraction candidate or inherit its empirical/calibration/word-parity results. Preserving a decision requires independently justified margins; none is selected from exposed CAL.

## Exact moment after either Q52 law

The original TARGET_WORDS have a common denominator2^60, with numerators:

1:1152921504606846976,
a:94637560119116368,
b:7768323992146806.

For masses [n00,n10,n01,n11] summing to2^52, the moment numerator is

7768323992146806*n00
+94637560119116368*(n10+n01)
+1152921504606846976*n11

over2^112, in[0,2^112]. Pairwise moments can thus be compared using checked-i128 numerators and a common denominator; risks use n10+n11 and n01+n11. This avoids new exp/log and does not claim an already-qualified native operation.

Only the current two-binary-error terminal entropic profile is represented. General recursive NDU still needs its actual conditional continuation operator, joint history/cost law, separate risk-capital bounds and complete implementation accounting.
