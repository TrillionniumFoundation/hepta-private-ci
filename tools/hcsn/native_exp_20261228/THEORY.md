# A native integer enclosure of exp(−x)

This is a new deployment primitive, separate from the frozen Float32 / Float64
HCSN training profiles. It computes an interval using only HIA integer arithmetic.
The range reduction and alternating Taylor bounds are classical numerical methods;
the work here specifies the exact integer contract and connects it to the current
HIA backend. It does not introduce a new real exponential formula.

## Contract and construction

Let S = 2^24, Q = 2^30. The input is an integer n in [0,16S], representing x=n/S.
The native u64 result packs two unsigned integers: L in the high 32 bits, U in
the low 32 bits. The intended property is

    0 ≤ L/Q ≤ exp(−x) ≤ U/Q ≤ 1.

An out-of-domain u64 input traps in the native kernel. The caller must validate
ordinary use; the qualification invokes invalid words only in disposable children.
There are no floating-point inputs, conversions, external exp calls or tables
inside the generated kernel.

Put y=x/64, so yQ=n exactly and 0≤y≤1/4. For degree N, the nested polynomial

    P_N(y)=1−y(1−y/2(1−…(1−y/N)…))

equals the degree-N Taylor polynomial of exp(−y). Every inner real quantity lies
in [3/4,1]. Starting with l=u=Q, for k=N,…,1 compute simultaneously

    l_new = Q − ceil(n u / (kQ)),
    u_new = Q − floor(n l / (kQ)).

Induction, including the reversal caused by subtraction, proves that the pair
encloses the corresponding exact nested quantity. All integer endpoints remain
in [0,Q]. The alternating-series theorem gives P_7(y)≤exp(−y)≤P_8(y).
Take l_7 as the initial lower endpoint and u_8 as the initial upper endpoint.
Apply six directed squarings:

    L_new=floor(L²/Q), U_new=ceil(U²/Q).

Squaring is monotone on nonnegative numbers. Thus the final interval encloses
exp(−64y)=exp(−x). The endpoint x=0 returns [Q,Q] exactly.

## Uniform width bound

One-sided fixed-point error of either nested polynomial is strictly less than

    (1 + y + y²/2! + …)/Q ≤ exp(1/4)/Q.

The exact difference P_8−P_7 is y^8/8!. Therefore the initial integer width is
strictly less than

    2 exp(1/4) + Q/(4^8 8!) < 3.

The final inequality also follows without a transcendental approximation:
exp(1/4) < 1 + 1/4 + (1/32)/(1−1/12) = 113/88, and
Q/(4^8 8!) = 128/315. Twice the first bound plus the second is less than 3.
The initial width is a nonnegative integer, hence at most 2.

For an integer interval of width w, directed squaring has width at most 2w+1,
because U+L≤2Q and ceil(a)−floor(b)<a−b+2. After six squarings,

    U−L ≤ 2^6·2 + (2^6−1) = 191.

Consequently the uniform absolute width is at most 191/2^30, about 1.78e−7.
Returning a rounded integer midpoint gives absolute error at most 96/2^30.
These are bounds for the exact represented input n/S. If a real input is first
rounded to the nearest Q24 word within the domain, add at most 1/(2S), since
|d exp(−x)/dx|≤1 on [0,16]. No relative-accuracy claim is made near exp(−16).

## No integer overflow for admitted inputs

Horner products are bounded by 2^28·2^30=2^58. A ceiling numerator is less than
2^58+8·2^30<2^59. Divisors are positive and at most 8Q. Subtractions from Q are
nonnegative because each ratio is at most Q/4. Squaring numerators are less
than Q²+Q<2^61. The packed lower endpoint is at most Q·2^32=2^62; the low
32-bit field occupies disjoint bits. All intermediates fit in unsigned u64.
Checked arithmetic retains native traps for violations of the declared domain.

This arithmetic proof is about the specified integer program. Core admission,
machine generation and finite native checks are recorded separately. They do not
constitute an independent all-input refinement proof of the x86 emitter.

## Relationship to HCSN

The current renewal stem requires exp(−0.75 dt), exp(−lambda dt), channel
exponentials and stable divided differences. This primitive supplies a bounded
exponential building block. Matrix products, RMS normalization, signed inputs,
sigmoid, channel assembly and the near-equal-rate divided difference still need
their own numerical contracts. Substituting interval midpoints into a floating
training profile would change that profile and has not been done.

The selected standalone compiler is Hepta commit
321daf28ef230a532f0f382469a9f6fc4f4fa249, recovered with exact source pins from
the user's archived F64 transaction build. The F64 transaction itself uses byte
and integer operations; it is not evidence of a floating-point arithmetic emitter.
The new exponential likewise demonstrates integer-native computation, without
claiming that a runtime MCP slot or production model has adopted it.
