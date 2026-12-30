# Fixed-duration HCSN renewal: integer semantics and error bounds

This document describes the new `HcsnRenewalConfigV1` source slice. The canonical
module and owner contracts remain unchanged. It is the local two-state
input-conditioned Direct Stem renewal ODE with `dt_min == dt_max`; it is not the
dense backbone, learned duration, the distinct x/v/b HIA phase, or an adopted
foundation model. The retained reference formulas are in
[the source-bound flow derivation](../../HCSN_FLOW_GAIN_DERIVATION.md).

## 1. Frozen fields and state

The configuration binds model/head digest, normalization digest, generation,
width 1..256, a fixed model duration `model_step_q24` in 1..2^24, and initial
boundary/ready values in 0..2^24. Duration is a dimensionless model interval;
the existing monotonic microsecond clock orders owner events but does not choose
that duration. No inferred wall-clock-to-model-time conversion is introduced.

Inputs are actual typed tick drive and prediction vectors, both bounded by
8*2^24 in magnitude. Drive is the preactivation `d`; prediction retains its
existing error-comparison meaning. No input slot is silently reinterpreted as
a learned time preactivation.

Let S=2^56 and epsilon=1/S. State pairs are `[boundary, ready]` in unsigned Q56,
matching the upstream state order `(b,a)`. Both complete coordinates, the
configuration, scope, objective, body, predecessor, actual input binding,
sequence, monotonic time and accumulated model time enter the checkpoint hash.
Only the outward value `6*(b-3/8)` is projected toward zero into Q24. The next
transition always consumes the full Q56 coordinates. Accumulated model time is
`sequence*model_step_q24`; checked multiplication rejects overflow before the
numerical transition. It is not allowed to wrap or silently saturate.

## 2. Channels and fixed integer operations

The ideal model uses `x=33/40-d`. The encoded offset is floor(33*S/40), so its
absolute representation error is less than epsilon. Constants A=469/2474,
U=2944/11133 and W=640/3711 are likewise rounded downward into Q56.

For x>=0 the implementation follows the upstream cancellation-resistant form:

\[
C=(1-z)^2[A(2+z)+U(3+2z+z^2)]+W[xz^4-(1-z)],\quad z=e^{-x},
\]
\[
P=(1+3x)e^{-3x},\qquad H=(5/8+x/2)e^{-2x}.
\]

For x<0 it uses C=0, P=1 and H=1-(3/8)e^(2x). The final probability endpoint
projection to [0,1] is part of this numerical profile. Since the ideal values
already lie in that interval, this projection cannot increase absolute error.
It does not project the persistent state; the state box is preserved by the
positive transition itself.

Each multiply/divide is an explicit i128 operation with division toward zero.
There is no platform `libm`, fused operation or floating intermediate.
All exponential arguments are nonnegative and below 36. Each is repeatedly
halved with integer division until at most 1/8. On this reduced argument the
degree-14 alternating Taylor series is evaluated by term recurrence, and the
result is repeatedly squared to undo reduction.

The terms decrease monotonically. Pairing adjacent odd/even terms proves the
integer Taylor value is between 7/8 and 1. Squaring with downward division keeps
every exponential result in [0,1]. The largest product in the actual numerical
domain is below 2^120; i128 has positive range below 2^127. In particular, the
uniformization boundary numerator is at most 32*S^2=2^117, each accumulated
weighted state is at most S^2, and the channel formulas only multiply bounded
constants or inputs below 36*S. These are domain bounds, not empirical maxima.

## 3. Positive uniformization and exact discrete box preservation

The ideal frozen-rate ODE is

\[
a'=1/2-(1/2+H)a,\qquad
b'=3(3C+9P)/64+3Ha/16-3b/4.
\]

At uniformization rate nu=3/2, its affine Euler map P is

\[
P_a(a,b)=\frac{2(1-H)a+1}{3},\qquad
P_b(a,b)=\frac b2+\frac{3C+9P}{32}+\frac{Ha}{8}.
\]

The letter P in the second expression denotes the Put channel; the surrounding
map P denotes uniformization. The source uses separate variable names.
For all independently legal rates C,Put,H in [0,1] and states in [0,1]^2, both
map coordinates lie in [0,1]. Each integer coordinate is rounded downward only
after its full nonnegative numerator is formed. Therefore its result remains
in the exact integer interval 0..S. Both updates read the same old ready value.

For z=nu*Delta<=3/2, the affine semigroup admits

\[
\Phi_\Delta(s)=\sum_{k=0}^{\infty}e^{-z}\frac{z^k}{k!}P^k(s).
\]

The implementation constructs raw Q56 weights for k=0..23. At each k it consumes
`used=min(raw_weight,remaining)` and subtracts used from the remaining mass.
The entire remaining mass is assigned to P^24. Thus the final weights are
nonnegative and sum to **exactly S**, regardless of approximation direction.
This cap is necessary: even-degree Taylor and recursive rounding need not make
the uncapped weight sum at most S. Three retained finite cases actually exercise
excesses of 1, 6 and 9 Q56 mass units.

Weighted states are accumulated before the final division by S. Consequently
the persistent state always stays in 0..S. Equal rates H=1/4 require no special
case and no division by lambda-mu. H=0 and H=1 are also valid. These statements
prove the discrete legal box, not exact equality to the continuous ODE.

## 4. A whole-domain one-step numerical error bound

The following estimates compare the new profile to the ideal real ODE for the
same represented Q24 drive and duration and the same initial Q56 state. They
do not claim bitwise identity with Torch F32/F64 evaluation.

### Exponential

There are at most 9 squarings. Each Taylor term differs from its real reduced
term by less than (8/7)*epsilon, because its recurrence multiplier is at most
1/8. Summing fourteen terms contributes less than 16*epsilon. The analytic
tail is at most `(1/8)^15/15! < epsilon`, giving reduced error <17*epsilon.
For inputs in [0,1], squaring has Lipschitz constant 2; each integer squaring
adds less than epsilon. After m squarings this is below
`(18*2^m-1)*epsilon <= 9215*epsilon`. Argument loss from the halving divisions,
scaled back to the original interval, contributes less than 512*epsilon.
Thus **exp error <10000*epsilon** for every admitted argument.

### Channels

Use A<0.19, U<0.265, W<0.173, nonnegative x<9, and the fact that multiplication
rounding contributes less than epsilon. The offset error adds at most epsilon
to x, 3*epsilon to 3x and 2*epsilon to 2x. Product propagation through the
cancellation-resistant formula gives the following conservative bounds:

| Quantity | Absolute error divided by epsilon |
|---|---:|
| z | <10001 |
| z^2, (1-z)^2 | <20003 |
| z^4 | <40007 |
| A(2+z)+U(3+2z+z^2) | <12514 |
| First Call summand | <56522 |
| Second Call summand | <64025 |
| Call | <150000 |
| Put | <300000 |
| Hit, x>=0 | <60000 |
| Hit, x<0 | <4000 |

These bounds include constant representation, all intermediate division and
the final endpoint projection. Hence every rate error is <300000*epsilon.
At the channel branch boundary the encoded x cannot cross zero for Q24 drive:
33*2^24/40 has fractional part 1/5, while the offset approximation is less than
2^-32 Q24 units. The two possible adjacent drives therefore preserve their
true branch. No omitted cross-branch error is hidden in the table.

### Poisson weights, cap, state rounding and tail

For raw weight errors e_k, `e_0<10000*epsilon` and
`e_k <= (z/k)*e_(k-1)+epsilon`. Since e^(3/2)<5, summing k=0..23 gives
`E=sum(e_k)<50115*epsilon`. One may verify e^(3/2)<5 by the rational Taylor
partial sum through k=6 plus its geometric tail bound from k=7.

Total clipped mass cannot exceed E, because the exact partial Poisson mass
does not exceed one. Therefore the first 24 clipped weights differ in L1 by
at most 2E, and their remaining mass differs by at most 2E. Total L1 discrepancy
for the complete 25-weight convex combination is at most **4E**.

The real map P has infinity-norm Lipschitz constant at most 2/3. Each rounded
P application adds less than epsilon per coordinate, so all 24 iterates
differ from the exact P iterates by less than 3*epsilon. Final division adds
less than epsilon. Collapsing the Poisson tail onto P^24 changes the result
by at most Pr[N>=25], because all states lie in [0,1]^2. Uniformly for z<=3/2,

\[
\Pr[N\ge25]\le\frac{(3/2)^{25}}{25!}\frac1{1-3/52}<\epsilon.
\]

The uniformization numerical error is therefore less than
`4*50115*epsilon+5*epsilon = 200465*epsilon`.

### Rate errors and combined result

On the legal state box, changing all three rates by at most E_r changes the
ODE vector field by at most E_r in the infinity norm. The common-rate state
logarithmic norm is at most -1/2, as established in the source-bound flow
derivation. Variation of constants/Dini comparison consequently bounds the
flow difference by `2*(1-exp(-Delta/2))*E_r <= Delta*E_r <= E_r`.

Adding the rate and uniformization contributions gives

\[
\|\widehat\Phi_\Delta(s)-\Phi_\Delta(s)\|_\infty
<500465\,2^{-56}<2^{-36}.
\]

This is a conservative all-input one-step bound for the declared local profile.
The ideal boundary readout multiplies state error by 6. Q24 projection adds
less than one Q24 unit; at one step the state numerical bound contributes less
than 6/4096 Q24 units before that projection.

For a fixed admitted duration and an externally supplied common drive sequence,
the accumulated state comparison obeys

\[
E_n\le q^nE_0+2^{-36}\frac{1-q^n}{1-q},\quad q=e^{-\Delta/2}.
\]

At extremely small durations this bound can be conservative. It is not a
closed-loop learning or dense-backbone error theorem, and no input feedback,
parameter mutation, model migration or external adoption is included.

## 5. Executed numerical checks and remaining qualification

[check_numeric.py](check_numeric.py) independently evaluates 90-digit Decimal
channels and the triangular affine closed form. It also contains an integer
design mirror, whose results are compared to that independent formula.
[numeric_run_01](numeric_run_01/) retains all inputs, complete outputs and errors:
320 channel/flow cases and 24 endpoint/equal-rate cases. The maximum state error
was approximately 2.4914e-16; maximum rate error was approximately 3.6244e-16.
The three cap-triggering inputs are retained and included as exact integer Rust
regressions. Endpoint cases cover H=0, H=1/4, H=1, all four state corners and
the shortest/longest admitted duration. Finite samples support implementation
review; the all-input bound comes from Section 4.

This Python run did not execute Rust, a model forward, native HIA or a learner.
The Rust golden tests, typed journal, reset/fence, reopened next transition and
independent-process tests are separate qualification work. Their results must
be attached only after actual execution. No production activation, dense model
qualification, training gain or general RSI result follows from these checks.
