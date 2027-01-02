# Exact stored-word scores and conditional binary64 action intervals

## 1. Fixed mathematical object and evidence boundary

There are exactly two already-saved 2 by 48 binary32 fields and 704 fixed 48-word binary64 designs: 384 TRAIN rows followed by 64 previously exposed flows with five fixed designs per flow. The existing NumPy target is two row dot products followed by row 1 minus row 0. For a design h and field W define, over the rationals,
    r_i = sum_{j=0}^{47} h_j W_{ij},
    S = r_1-r_0,
    A = sum_{i=0}^{1} sum_{j=0}^{47} |h_j W_{ij}|.
No centered-row shortcut is used in the new calculation. Binary32 widening to binary64 is exact. The original 48-word design identities are checked against the old cached SHA-256 values. The original 48 non-posterior field words are checked bit for bit against the saved current field. Negative-zero field bits are preserved in custody although their rational value is zero.

This is a new exact-rational mathematical experiment. It neither imports nor invokes NumPy, C.score, BLAS, a model, an encoder, or a scientific actor. The remote original 1408-call NumPy experiment retains its independent unresolved execution status. An interval certificate is conditional on the target arithmetic graph below; it is not an observation that the target ran or that its installed backend satisfies that graph.

## 2. Arithmetic graph covered by the theorem

Each of the 96 products occurs once, each row reduces its 48 terms by binary64 additions, and one binary64 subtraction forms the final difference. Any reduction tree on those terms is covered. A fused multiply-add contraction is covered if it merely combines one of these multiplication/addition operations; it does not add terms or change precision. No term duplication, algebraic replacement, approximate dot kernel, reduced-precision accumulation, fast-math exception, flush-to-zero, denormals-are-zero, or unbound extended-precision-to-binary64 path is asserted.

All operations are correctly rounded IEEE binary64. The input words are interpreted exactly. A conventional tree has 96 product roundings, 94 addition roundings and one final subtraction: 191 potentially inexact sites. Initial zero additions, if used, are exact and do not enlarge the error. A leaf has at most 49 potentially inexact sites on its path (one product, 47 row additions, final subtraction). Using 99 throughout is deliberately conservative. FMA contractions do not increase these bounds. Arithmetic graph qualification must be supplied independently to apply these conditional results to an actual implementation.

## 3. Common dyadic lattice and non-underflow

Every nonzero exact product is n*2^k for an integer n. Let k_min be the least reduced dyadic exponent of the nonzero products. If all products are zero, handle that case directly. Suppose k_min >= -1022 and put q=2^k_min. Every exact product is on q Z.

Lemma: correctly rounding a finite real x in q Z to binary64, without overflow, preserves membership in q Z. If binary64 spacing around x is no larger than q, x itself is representable and the rounding is exact. Otherwise the adjacent binary64 endpoints have spacing a power of two that is an integer multiple of q, so either rounded endpoint lies in q Z. This includes a binade boundary. The same statement applies to each of the four standard rounding modes and to zero.

Products round onto the lattice. Addition/subtraction of lattice elements is again on the lattice, so induction proves the property for the complete graph. Every nonzero exact value presented for rounding, and every nonzero rounded value, has magnitude at least q >= 2^-1022. Cancellation may yield zero but cannot yield a nonzero subnormal. The theorem does not assume that source operands themselves were normal; correct reading of their original subnormal words and absence of DAZ are explicit premises.

## 4. A sufficient range condition

Require A <= 2^900. This is a sufficient supported domain, not a claim about all finite words. For any intermediate subtree, the sum of the magnitudes of its exact leaf products is at most A. Inductively, relative rounding factors are bounded by (1+u)^99, with u <= 2^-52. Therefore every exact/rounded intermediate is smaller than 2^902, far below binary64 overflow. In the gradual-underflow case, the additive terms in Section 6 add less than 2^-1066 and do not affect the enormous upper-range separation. The inductive bound applies before the next rounding, so no step circularly assumes the absence of overflow.

If the range test fails, the exact rational S is still saved, but the floating interval and action are null with status UNSUPPORTED_OVERFLOW_DOMAIN. No candidate is changed and no overflow conclusion is inferred from a finite test.

## 5. Four-mode bound in the proved lattice domain

For a normal correctly rounded binary64 operation in any of round-to-nearest ties-to-even, toward zero, toward positive infinity or toward negative infinity,
    fl(x)=x(1+delta), |delta| <= u_all = 2^-52.
Exact zeros have zero error. Different operations may use different members of this set; this does not weaken the absolute bound. Let
    gamma_99(u) = 99u/(1-99u).
Expansion along each leaf path, the triangle inequality, and the usual product bound give
    |S_machine-S| <= gamma_99(u_all) A.
The path length above is less than 99, so this is conservative for all listed trees and permitted contractions. The implementation uses the exact rational expression, not a rounded numerical approximation.

Both the lattice proof and range proof must pass to receive the ALL_FOUR_STANDARD_ROUNDING_MODES_CONDITIONAL label. This does not certify a particular NumPy build, FENV state or BLAS dispatch.

## 6. RNE-only fallback with gradual underflow

If the range premise passes but the common-lattice premise does not, the supported fallback assumes round-to-nearest ties-to-even and gradual underflow. For any non-overflowing binary64 operation,
    |fl(x)-x| <= u_rne |x| + eta,
    u_rne=2^-53, eta=2^-1075.
Expanding relative terms gives gamma_99(u_rne) A. Each of at most 191 additive errors propagates through fewer than 99 later relative factors. Their total is at most
    191 eta/(1-99u_rne) < 192 eta = 96*2^-1074.
Consequently the deliberately larger exact constant
    TINY = 196*2^-1074
gives the valid bound
    |S_machine-S| <= gamma_99(u_rne) A + TINY.
This fallback makes no all-four-modes statement. It does not silently assume FTZ/DAZ or reinterpret an unsupported machine graph as RNE. Output fields explicitly retain its narrower hypothesis.

## 7. Action and unknown semantics

Write [L,U]=[S-radius,S+radius]. Certify action +1 only when L>0, and action -1 only when U<0. If 0 belongs to the interval, including [0,0], return unknown. In particular, this deliberately does not infer the original consumer's nonpositive/negative-zero tie branch from an interval containing zero. An unsupported range also returns unknown.

For evaluation, an unknown is represented by the set {-1,+1}. All reported correct-count, repair, regression and change bounds are conservative extrema over that set; they are not imputed classifications or confidence intervals. The valid-program/rounding hypothesis remains attached. Certified values do not prove target completion, and unsupported intervals do not certify that an actual score is finite.

## 8. Exact arithmetic size and counters

A finite binary64 word is a dyadic rational with denominator dividing 2^1074 and magnitude <2^1024; a finite binary32 word has denominator dividing 2^149 and magnitude <2^128. A product has denominator dividing 2^1223 and magnitude <2^1152. A sum of 96 absolute products is <2^1159. Thus its unreduced numerator on that common grid is <2^2382. The odd denominator from gamma_99 adds at most 53 bits, and the fallback TINY denominator already divides 2^1223. The score/radius/endpoints therefore fit comfortably within the declared 4096-bit numerator and denominator bound. No boundedness claim about arbitrary Fraction inputs is made.

Success entails:
- 704 design SHA equalities and 33792 exact binary64 word decodes;
- 192 exact binary32 field-word decodes;
- 1408 new exact score points, 2816 exact row dot products;
- 135168 exact point multiplications and 135168 absolute-scale accumulations;
- 132352 row-sum additions and 1408 final subtractions.
The radius/endpoint calculations, grid/range decisions, label assignments and group summaries have separate counters. Module-level rational constant initialization is also disclosed. These are named semantic operations, not an exhaustive count of internal bigint instructions or all Fraction operations.

## 9. Labels, stored observations and dependence

All five containers are read and hashed before prediction. This includes mixed raw bytes that contain labels and old scores. The inherited bounded projection skips their value tokens during the prediction phase; only selected feature/id/split/design identity values are semantically decoded. After all 704 prediction records are fsynced, closed, read back and included in a durable prediction seal, the evaluator decodes labels, original protection metadata and old cached score values.

The old cache contributes exactly 2112 saved observations: three methods for each of 704 designs. It supplies no new baseline dot products or interval-containment calculations in this scope. No 1920 historical parity record is recomputed. The TRAIN partition is all 384, including the original 354 protected rows and the other 30 TRAIN rows. The 708 protected action comparisons are interval/action observations, not a new 379-constraint or parent-budget verification.

There are only 32 independent exposed mirror pairs in total, 16 per family, repeatedly viewed through five designs. The 70 pair summaries are 7 method comparisons times 5 designs times 2 families, not 70 independent pairs. Their integer numerators are paired over the two mirror flows. All 64 flow labels were previously exposed; this is not a new blind holdout.

## 10. Scope limits

The fixed fields remain the previously verified payloads; no RNE field materialization, path search, solver, fitting, rescaling, q normalization, sample replacement or candidate selection is performed. The joint q masses are preserved as stored and are not assumed to sum to one. Classification counts are not probability calibration, Brier scores, ACT, PnL, financial utility, full NDU or a production-adoption gate. Lower weight cost and changed predictive actions are different questions. This experiment answers only the explicitly fixed mathematical action-interval question.
