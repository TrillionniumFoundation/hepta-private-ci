# Independent review: Q30 boundary relaxation

Reviewer: the separate temporal/theory agent. This is a read-only mathematical,
source, and retained-evidence review. No HIA emission, native execution,
qualification rerun, training, or backend change was performed by this
reviewer.

## Reviewed identities

| Artifact | SHA-256 |
|---|---|
| THEORY.md | dc3af41f028bb923670725261d08f0e4c32eebb736aad888889e68e2547be81f |
| kernel.hiaasm | 90c62e77382f2fda3630566ee237cc23eee2c1807c2983b726804761d6a7ebe2 |
| prepare.py | ecb2afbee52b1689f8b5b593ff97d47fbf68841e3e5c0ec8f55f7b30ffaa4a9d |
| qualify_native.py | fe99c78ff4b6a18f0df1b1ebfdaf314ef494134a47e11312917b31e55d92854b |
| results/QUALIFICATION.json | 56bee38a9ffc51c8dae9b648e400548cd4338dbffdea5ba2aa55c995d1c4049d |
| receipts/REFINEMENT_EVIDENCE.json | e7065038cf1e11bd616ec5b51beee067ea912ef46734278745583eabdd4e71d7 |
| receipts/NATIVE_VERIFICATION_RESPONSE.json | 7d70087298771af16fae8cca5088737b1a96be51cd28ce104e53dee852664e34 |
| receipts/EVALUATION_RECEIPT.json | 8699c0c0d0fe01767c58770603fc3e1e3fe9daa2332413fca5400ebe2b789409 |

The supplemental report binds the actual shared image to
14363bc98a7c2ed344eb53f109b9b5ceb39cba5b2ac866dbfc370b6bd221135c
and its trace to
07f349da7bd2834c2709786571bd93d46a990cb75434553d9c2e6ea7c46f78ff.
Reading the retained reports and checking their source logic is not an
independent rerun of the native trace.

## 1. Guarded integer program

The three unsigned arguments are compared with \(S=2^{30}\) before
entering the arithmetic block. The checked subtraction therefore has a
nonnegative result. The two coefficients are exact complements, giving

\[
0\le(S-A)B+AT\le(S-A)S+AS=S^2.
\]

Every multiplication and addition consequently stays below
\(S^2+S/2=2^{60}+2^{29}<2^{63}<2^{64}\). This is tighter than treating two
independent products as both \(S^2\), and it matches the actual program.
The constant right shift of 30 is in range. The rounded output belongs to
\([0,S]\).

The half-up formula, including its tie direction, is correct. Its normalized
rounding residual belongs to \((-1/(2S),1/(2S)]\). At \(A=0\), \(A=S\), or
\(B=T\), the weighted value is already an integer grid point and the final
rounding residual is exactly zero. The invalid branch is a trap, not a
clipped or synthesized boundary. The review makes no assertion that native
abort preserves a distinguishable HIA trap code.

## 2. Error recurrences and zero-rate handling

Independently subtracting the ideal convex update gives

\[
\widehat b'-b'=(1-\widehat\alpha)(\widehat b-b)
+\widehat\alpha(\widehat t-t)
+(\widehat\alpha-\alpha)(t-b)+\eta.
\]

The single-step bound in THEORY.md follows directly. The nonuniform
product/sum recurrence and constant positive-\(\widehat\alpha\) geometric
sum use the correct coefficient on the target error.

The separate zero-coefficient treatment is necessary and is correct.
Integer \(A=0\) preserves the integer state exactly, but does not eliminate
the coefficient mismatch if the ideal \(\alpha\) is nonzero. A bound
dividing by \(\widehat\alpha\) is invalid there. At \(A=S\), target and
coefficient errors remain even though integer rounding vanishes.

Physical-boundary errors multiply by the interval width only for exact
normalization/dequantization. The document correctly keeps finite-precision
normalization and endpoint storage outside this integer kernel's theorem.

## 3. External exponential coefficients

The preparer uses exact Fraction arithmetic. On \(0<x\le1/5\), the terms of
the alternating expansion of \(1-e^{-x}\) decrease. The 32-term even partial
sum is below the true value; adding the 33rd positive term is above it.
The same rounded integer at both interval endpoints certifies a unique
Q30 rounding for every coefficient in that enclosure.

The exact rational midpoint, enclosure half-width, and midpoint-to-Q30
quantization error are retained separately. Thus the precomputation
enclosure is not confused with the quantization error. The binary64 clock
and libm coefficient observations are also separate, with exact rational
comparisons to the mathematical enclosure. In the retained report every
observed coefficient lies in \([0,1]\); no universal libm accuracy claim
is needed for those observed bits.

The five table entries correspond to exact rational design times. The
structural full-relaxation case \(A=S\) is correctly excluded from the claim
that a finite positive exponential argument has zero survival.

## 4. Supplemental verifier logic

The verifier binds frozen files and its own source, checks the single
unsigned scalar ABI, opens and hashes the actual image, and loads it from
that open file descriptor. Each loop iteration feeds the previous native
output back as the next native state. Its integer oracle advances an
independent retained integer state.

Exact Fraction comparisons check every native result, box membership,
rounding residual, and structural zero-rounding case. The floating
reference uses the stored binary64 target and coefficient. Their mismatch
with Q30 is measured exactly before conversion to upward bounds. All
multipliers in that envelope are nonnegative, and the Q30 coefficient and
its complement are exactly representable dyadics.

The added \(8\,2^{-53}\) per-step allowance is conservative for the three
basic operations in \(b+\alpha(t-b)\) when all inputs lie in the stated
unit box and basic operations are correctly rounded. The retained input
coefficients meet that condition, and the code checks every floating
output remains in the box. This is a comparison against the declared
binary64 recurrence, not an unqualified exact-flow or complete-HCSN claim.

## 5. Actual retained observations and proof status

The preparer declares 402 HIA cases: 125 endpoint-grid cases, 12 half-tie
and adjacent cases, 9 invalid guards, 128 fixed random cases, and 128
declared chained cases. That is 393 expected returns and 9 expected traps.
The retained evaluation receipt reports the planned workload complete,
termination confirmed, and an unchanged outcome. Baseline and candidate
name the same immutable native bytes; this establishes no optimization
gain.

The separate supplemental report records seven 4,096-step native-feedback
sequences, totaling 28,672 native calls, with zero integer, box, or floating
envelope failures. It reports about 2.3794 seconds wall and 2.3775 seconds CPU
for that bounded run, not an end-to-end inference or training benchmark.
The largest observed intermediate equals the proved integer upper bound.

The unit-quantum coefficient is a useful retained limit case: its maximum
floating comparison error is approximately \(1.8164\times10^{-6}\), inside
its \(1.9075\times10^{-6}\) envelope. The larger accumulated error at a tiny
nonzero coefficient is consistent with the theorem and should not be hidden
behind the much smaller errors of the ordinary relaxation cases.

The native verification response explicitly distinguishes:

- Encoding check: proved by the identified implementation's reemission and
  linkage; common implementation defects remain possible.
- Independent lowering refinement: unsupported. The retained reason is
  that int.mul.checked lies outside the supplied Safe Core subset.
  The result has no solver queries and does not establish the requested
  all-input machine-refinement property.

Neither the finite native observations nor the hand-derived arithmetic
bound closes that unsupported proof obligation. The report preserves
native_refinement_proved=false, full_HCSN_native=false, training=false,
and adoption=false.

## Conclusion

No discrepancy was found between the guarded arithmetic, error derivations,
external coefficient enclosures, or reviewed qualifier logic. The evidence
supports a narrowly scoped deployable integer boundary-relaxation
suboperator under its recorded assumptions. It does not establish a C1
integer training map, a complete native HCSN, a universal compiler
refinement theorem, or a training/time-to-quality advantage.
