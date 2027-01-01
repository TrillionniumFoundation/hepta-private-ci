# Dyadic integer core independent static review

Repository: TrillionniumFoundation/hepta-private-ci.
Frozen candidate bundle: ae48c9b8666192f7f97430aed05ff3e5195d4800.
Reviewed source/dyadic_core.py: 8,352 bytes, SHA256 f5532b2d098663c6138366ef8a1992e617524ceeb5c2658f255a7809a1f883aa.
Theory: 5375b477e68ea1e8ea4c1379641544a83a0e5b71.
Primary commitment reported before this review: e1c25efcb5ce144f82c00de894985830d2d420b4.
Independent Fraction oracle was frozen first as e3dd4753901b776e48ea5f03746cec1169e735f1 and was not changed.

## Scope and result

The full 8,352-byte integer core and the full stated theory were read. No source was imported, parsed with AST, executed, or modified by this reviewer. The driver and full test panel were not reviewed here. No blocking arithmetic defect was found in the declared valid domain.

## Checked boundaries

- The bit-length difference followed by the shifted integer comparison and possible decrement gives floor(log2(n/d)). n=m*a remains strictly below 2^62. The comparison shifts have at most 62 or 34 significant bits.
- The generic normalization shift is between -33 and 1. For negative shifts the repeated quotient/remainder update maintains 0<=s<d, v=2s<2d<=2^34, and each quotient prefix is at most the final mantissa, which is below 2^28. It avoids first forming n shifted by the whole negative exponent.
- Checked addition enforces both the i64 bound and the stricter exponent floor -2^62. True-zero and canonical existing-zero states remain zero, with k=None, after multiplier validation.
- Readout checks e<=-6, returns zero analytically for e+20<=-28, and otherwise shifts only through the stated small range. Zero readout does not mutate the underlying positive state.
- Under continuous initialized, not-yet-accepted history, the next true wealth sum is strictly below 2^22. Hence the encoded sum is strictly below 2^42, including every nonnegative partial sum; the aggregate guard does not reject a valid first-hit stream. Arbitrary externally fabricated states do not inherit that history claim.
- The mixture has exactly 18 fixed bets. Candidate updates impose the tighter score-reachable k>=-17, distinguish it from the generic -33 control, preserve true-zero absorption, enforce the finite step budget, and stop after acceptance or budget exhaustion.

## Scope limits

Work.note counts explicit helper instrumentation, not all Python operations, allocation, IO, or physical CPU. The source says this explicitly. Candidate is an ephemeral mutable Python object; this review does not certify authenticated loading, owner admission, persistent replay resistance, or immutability of public fields. No model, useful-work payment, native/HIA, or deployment qualification follows from this static review.
