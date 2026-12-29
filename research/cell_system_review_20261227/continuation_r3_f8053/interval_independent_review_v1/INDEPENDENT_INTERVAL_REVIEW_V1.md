# Independent interval-objective review

## Source identity and result

Reviewed Git commit 8d1179de0844ccc3346f11e626189c4807286c42:

- tools/cells/native_event_stem/interval_review/interval_forward.py:
  Git blob 436714d526d8205a63c2ecc405dc3a0dcb0f062c;
  SHA256 a96845f8302904882e60a09b0f104efef38b2adaa68badcc9bbb2f6f19e215fa.
- verify_interval_arithmetic.py:
  Git blob 8b86bd0667c3ee57a66722962f56a4e125af5462;
  SHA256 2e72d5dee74a014c39e2e62462b92ed8a75077a26f4116964c75609601966582.
- INTERVAL_OBJECTIVE_REVIEW.md:
  Git blob eaea391e643085ae244641d425dca299b5fb06fb.

The independent static review found no blocking enclosure, tail-order, branch,
state-layout or matrix-layout defect for the declared continuous objective.
This conclusion is conditional on the documented Decimal arithmetic contract,
the exact admitted data, and the declared binary64 constants. It does not prove
the interpreter, native update, task generalization, or an RSI loop.

## Mathematical checks

Directed addition uses lower+lower and upper+upper. Multiplication takes all four
corners with separate floor/ceiling contexts. Reciprocal reverses endpoints for
both positive and negative nonzero intervals. The zero-crossing square lower
bound is exactly zero. copy_negate avoids incidental default-context rounding.

For exp and sqrt, monotonicity plus correctly rounded endpoints and one outward
context neighbor is conservative. A nonfinite result is rejected by Interval.
The relevant primary specification is Python's Decimal documentation:
https://docs.python.org/3/library/decimal.html .
The implementation deliberately uses exp and sqrt, not Decimal.power's weaker
general non-integer-power contract.

The polynomial includes k=0 through 64 of (-g)^k/(k+1)!.
Its first omitted term is |g|^65/66!, and the largest subsequent ratio for
|g|<=3/4 is (3/4)/67. The stated geometric remainder therefore has the correct
factorial, exponent and denominator. Coefficient rounding is separately enclosed.

The exact values of binary64 .05 and .95 satisfy
dt_floor + dt_range = 1 - 3/2^56.
With clipped hit in [0,1], lambda in [1/2,3/2], and sigmoid in (0,1), the real gap
is inside [-1/4,3/4]. Refusing an interval extending outside that proved domain
may conservatively reject a computation; it cannot certify an unsupported tail.

At threshold crossing, the positive-y and negative-c branches are enclosed
separately and their hull is taken. Both meet continuously at the real boundary.
No state clipping has been silently inserted into the continuous reference.
The affine flow equations agree with the frozen continuous model, including the
ready-to-b coupling and the steady/equilibrium source terms.

The frozen V2_SOURCE_SNAPSHOT.json (Git blob
e56b4f7b19c42d688a569d679bcd94d57cf4da11) supplies profile.py and reference.py.
All 37,212 parameter positions were compared to that profile's row-major
weight/bias order: input; two drive/time/gate/out layers; seven readouts.
State blocks are layer0 b/ready, then layer1 b/ready; reset precedes the event;
the family order is PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN. The loss is the sum of all
28 squared output errors divided by exactly 2T.

## Additional finite review evidence

review_supplement.py was actually executed locally. It passed 1,044 checks:

- Every frozen matrix shape, weight slice and bias slice.
- Wide-interval multiplication/division corners, including negative divisors.
- 126 scalar point cases, including both sides and exactly at the hit threshold.
- A threshold-crossing interval hull with endpoint/interior samples.
- One artificial sparse 37,212-entry mathematical network with four events and
  a reset, where both RMS denominators, drive/time/gate, recurrent state, residual
  updates and all seven readouts affect the result.

The independent 240-digit scalar formula uses
(db-da)/(lambda-3/4), with its removable-limit case, and a rearranged affine
flow. It does not use the tested phi polynomial. The full-network mathematical
comparison uses a separately written two-active-coordinate calculation. It
loads no production parameter/model file and calls no native model, provider,
training service or source generator. It does not change any acceptance
threshold or repeat the parent's 7,594-assertion preflight.

The resulting continuous loss was enclosed in a width of 1.33e-79 around
0.044054476573088853745652868318183354839175888378451298048342272895628409466933...
The final 256 state coordinates and all 112 event/head values were also checked.
These are finite structural/algebraic cross-checks, not an independent proof of
Decimal: the high-precision comparison still uses the same elementary-function
library contract.

Supplement source SHA256:
c1976862e07d9731ca1350db0c925dcc303b227a7da62fff0ab9f1d32eb3251b.
Observed result SHA256:
7524e40e842d2aea8dd79d22fb8b8ace1c79562ac36ae7654d7ab745a8b7dbb6.

## Concrete follow-through for actual endpoint comparison

The declared object is the real extension of the exact frozen binary64 values,
not a model with exact decimal/rational replacements. In particular this
environment evaluates 2**-.5 to 0x1.6a09e667f3bcdp-1; evaluating 1/math.sqrt(2)
instead gives a different binary64 number. The current checker matches the
frozen reference expression. Each actual result should retain the constants'
hex representations (or pin those exact values), interpreter identity, input,
target, initial-state and parameter-vector identities. This avoids treating a
future constant-evaluation difference as the same frozen mathematical object.

The actual comparator must use identical event/target/initial-state identities.
A strict comparison is new.upper < old.lower. Its reported positive lower bound
must use exact subtraction or downward rounding of old.lower - new.upper.
Failure to separate is an overlap result, not permission to loosen tolerance.
The reviewed forward evaluator does not yet implement or attest that outer
comparison/identity collection, so this review does not claim those inputs were
actually bound or that an update decreased its continuous objective.
