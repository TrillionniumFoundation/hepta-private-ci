# Event-stem numerical analysis: independent R3 review

## Reproducible result

This review covers the frozen complete-event-stem profiles: 32 inputs, two
layers of width 64, 37,212 parameters, 256 recurrent state coordinates and
seven four-dimensional readouts. Model source:
a09f6a410113eea200c5d4651d1c61d8dc7e0fea; compiler:
e8e4620c38ddad64a57a8fc54aed027fb85b82b7.

The protocols, source snapshots, failures and execution records remain in
[event_native_increment](../continuation_f8053/event_native_increment/README.md).
[verify_event_profiles_r3.py](verify_event_profiles_r3.py) uses exact rational
arithmetic; [MATHEMATICAL_REVIEW_R3.json](MATHEMATICAL_REVIEW_R3.json) is its
actual output. It evaluates no model and changes no experimental threshold.

From the repository root:

~~~bash
python3 research/cell_system_review_20261227/continuation_r3_f8053/verify_event_profiles_r3.py \
  research/cell_system_review_20261227/continuation_f8053/event_native_increment \
  /tmp/hepta-event-mathematical-review-new.json
~~~

With q=2^-40:

| Quantity | Checked bound |
|---|---:|
| Continuous state infinity-norm contraction | 40/41 |
| v1 normalization local error | <905q, within frozen 1024q |
| v2 normalization local error | <8001.000015276q, within frozen 8192q |
| v2 RMS global infinity-norm Lipschitz constant | <1964 |
| v1 16-event head bound, upward rounded | 304682933/2^40 = 0.0002771075132841361 |
| v2 frozen-9001 head bound, upward rounded | 740033059365/2^40 = 0.6730561466292784 |
| v2 with the proven 1964 constant | 41856443242/2^40 = 0.03806821336365829 |

The last two rows differ only in the proven RMS sensitivity constant; the
ratio of exact unrounded bounds is 17.68026621598649. The theoretical bound
remains much larger than the separately frozen 1e-6 finite-test objective.

Input, parameter row/bias caps, intermediate ranges, event count and initial
conditions remain those of the frozen profiles. Changed parameters require
these conditions to be rechecked. Numerical agreement is not task-quality
or RSI evidence.

## 1. State invariance and contraction

Let h,c,p in [0,1] be hit, call and put; delta in [1/20,1],
beta=3/4, lambda=1/2+h and e=(1/2)/lambda. Define
\[
d_b=e^{-\beta\delta},\quad d_a=e^{-\lambda\delta},\quad
s=(3c+9p+4eh)/16,\quad
g=\frac{3h}{16}\int_0^\delta e^{-\beta(\delta-u)}e^{-\lambda u}\,du.
\]
The update is
\[
b'=d_b b+g r+(1-d_b)s-ge,\qquad r'=d_a r+(1-d_a)e.
\]
The integral covers lambda=beta without singular division.
Since \(0\le g\le(h/4)(1-d_b)\) and s>=eh/4, b' is nonnegative at
b=r=0. At b=r=1 its upper bound follows from
\[
s+\tfrac h4(1-e)=(3c+9p)/16+h/4\le1.
\]
Thus [0,1]^2 is invariant. At fixed drive/time, the state Jacobian is
\[
A=\begin{pmatrix}d_b&g\\0&d_a\end{pmatrix}.
\]
Using exp(-x)<=1/(1+x),
\[
d_a\le40/41,\qquad d_b+g\le\tfrac14+\tfrac34e^{-3/80}\le323/332.
\]
Therefore ||A||_infinity<=40/41<122/125<0.98, justifying the frozen
state-error factor. This contraction concerns the two state coordinates
at fixed drive/time, not the whole learnable network or parameter updates.

## 2. Channels and transcendental arithmetic

Set y=max(33/40-drive,0), z=exp(-y), A=469/2474, U=2944/11133,
W=640/3711. Before clipping, call is
\[
(1-z)^2[A(2+z)+U(3+2z+z^2)]+W[yz^4-(1-z)].
\]
Using 2z(1-z)<=1/2, z(1-z)^2<=4/27 and
|(1-4y)exp(-4y)|<=1 gives
\[
|\partial_y c|\le(3A+6U)/2+(4/27)(A+4U)+2W
=1932661/1202364<6.
\]
Put has derivative magnitude 9y exp(-3y)<=3/e<3. Hit has magnitude
(3/4+y)exp(-2y)<=3/4 on the nonnegative branch and at most 3/4 on the
negative branch; values and first derivatives agree at zero.

The continuous call already lies in [0,1]: 2A+3U-W=1 and
\[
\partial_y c=z[3A(1-z^2)+(4U-W)(1-z^3)-4Wy z^3]\ge0
\]
by 1-z^3>=3y z^3 and 12U>=7W. It rises from zero to one.
Thus its continuous derivative does not omit an active clipping derivative.
The numerical profile's projections remain nonexpansive.

For exp(-x), x in [0,64], native reduction by 64 costs less than q,
the degree-16 remainder at most 1/17!, coefficient rounding at most 8.5q,
and Horner truncation at most 16q. The sum is below 26q. Six squarings
on [0,1] multiply error by at most 64 and add less than 63q, staying
below the frozen 2304q.

For
\[
\phi(v)=\int_0^1e^{-uv}\,du
       =\sum_{k\ge0}(-v)^k/(k+1)!,
\]
degree 16 on [-1/4,3/4] has remainder at most
(4/3)(3/4)^17/18!: use the alternating bound for positive v and
exp(1/4)<4/3 for negative v. Adding geometric coefficient and arithmetic
error of 6q stays below 128q. Also
\[
|\phi'(v)|\le e^{1/4}/2<2/3<3/4.
\]
The checker verifies the rational inequalities; these integral and Taylor
arguments supply their mathematical justification.

## 3. v1 RMS rounding erratum

The original v1 prose stated mean-square error below 2q and root error
below 12q. Accounting for the rounded epsilon and one-sided truncations
changes those intermediate estimates. The original 1024q normalization
budget still covers the corrected calculation; the frozen protocol and
experimental records were not edited.

Each nonnegative square truncates, followed by the averaging truncation.
Including epsilon rounding, computed minus exact radicand lies in
[-(5/2)q,(1/2)q]. The largest integer z satisfying trunc(z*z/Q)<=M is
\[
z=\lfloor\sqrt{(M+1)Q-1}\rfloor .
\]
On the admitted interval r>=31/250, lower-side root error is at most
[(5/2)/(2r)+1]q, upper-side error at most [(3/2)/(2r)]q; both are
below 14q. Since |x_i|/r<=8, normalization local error is at most
\[
[8\cdot14/(31/250)+1]q=(28031/31)q<905q<1024q.
\]
The admission threshold 1/64 gives RMS at least 1/8 before epsilon.
The exact propagated hidden-vector error stays below 1/1000 at all 32
layer evaluations, checked in the script. RMS is 1-Lipschitz in infinity
norm, so the entire segment between the two layer inputs has RMS>=0.124.
The conservative Jacobian bound 9/0.124<80 therefore applies throughout.

## 4. v2 exact Q80 RMS and machine widths

The source binary64 epsilon has exact value
\[
\epsilon=\frac{4722366482869645}{4722366482869645213696},
\qquad E=2^{80}\epsilon=1208925819614629120.
\]
For Q40 integer coordinates X_i, v2 computes
\[
S=\sum_i X_i^2+64E,\qquad Z=\lfloor\sqrt{S/64}\rfloor .
\]
Native search compares 64Z^2 to the exact two-limb sum. Independent
arbitrary-size isqrt(S//64) produces the same integer.

A wide value uses base B=2^60. Write X=a*2^30+b with 0<=b<2^30:
\[
X^2=a^2B+2ab\,2^{30}+b^2.
\]
The width check uses |X|<=16Q, covering the search and the narrower hidden
range |X_i|<=8Q.

| Intermediate | Conservative integer upper bound |
|---|---:|
| Cross term 2ab | 35,184,372,056,064 |
| Low temporary before carry | 2,305,843,005,992,468,481 |
| Full hidden sum including epsilon, in two limbs | 4,951,760,234,512,773,554,932,760,576 |

Cross terms, low temporaries, high limbs, carried sums, scaled search limbs
and midpoint additions each fit signed i64. The full sum fits B^2 and is
less than 64(16Q)^2. This also proves the upper search bracket valid.
The full sum is a two-limb object, not one i64; positive epsilon ensures
a nonzero denominator.

For r=sqrt(mean(x_i^2)+epsilon), 0<=r-Z/Q<q. Since |x_i|/r<=8,
normalization arithmetic error is bounded by
\[
[8/(\sqrt\epsilon-q)+1]q.
\]
The rational lower bound sqrt(epsilon)>999999999/10^12 gives a
coefficient below 8001.000015276, within the frozen 8192q.

## 5. Sharp global RMS sensitivity

For N(x)=x/r, let u=x/(8r), s=||u||_2^2 in [0,1). Then
\[
DN(x)=(I-uu^\top)/r,\qquad
1/r=\sqrt{1-s}/\sqrt\epsilon.
\]
For row i, let a=|u_i| and b=sqrt(s-a^2). By Cauchy-Schwarz,
\[
\sum_j|(I-uu^\top)_{ij}|\le1-a^2+\sqrt{63}\,ab.
\]
The largest eigenvalue of
[[-1,sqrt(63)/2],[sqrt(63)/2,0]] is 7/2. Hence
\[
\|DN(x)\|_\infty
\le (1+\tfrac72s)\sqrt{1-s}/\sqrt\epsilon .
\]
The maximum occurs at s=4/7 and equals
\[
\sqrt{27/(7\epsilon)}<1964.
\]
Equality in the analytic supremum is attainable with |u_i|=1/2 and each
of the other 63 absolute coordinates equal to 1/14. The dimension-64
bound is sharp before upward rounding to 1964. Integrating the Jacobian
along any segment proves the global Lipschitz result, including zero and
arbitrarily low-energy vectors.

The earlier 9001 constant remains in the frozen v2 qualification. The
independent exact calculation using 1964 improves the theoretical bound
without changing model weights, protocol or measured target.

## 6. Outward recurrence and retained evidence

All 20 stations per layer, hidden and head bounds are evaluated for 16
events: 672 quantities per profile. Against exact rationals, the floating
recurrence slightly underestimates 488 v1 entries and 311 v2 entries.
The maximum absolute floating discrepancies are
2.515861048247523e-6 q units and 0.002385618248039551 q units respectively.

Final upper bounds use ceil(exact_bound*2^40)/2^40. Every recurrence
coefficient is rational and no observed model error enters the calculation.
The original native-versus-integer checks and finite F64 comparisons remain
separate execution evidence.

This checker and report were reconstructed after ephemeral workspace loss
and rerun successfully. They are new R3 artifacts, not byte-identical copies
of the lost R2 report. Original ROG qualification logs and frozen source
snapshots survived. Lost local per-case timings were not reconstructed.

Serialization note: [EXACT_INTEGER_TRANSPORT_ERRATUM.md](EXACT_INTEGER_TRANSPORT_ERRATUM.md) records and corrects the initial R3 JSON transport rounding.
