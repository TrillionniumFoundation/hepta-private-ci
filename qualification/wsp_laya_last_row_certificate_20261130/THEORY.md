# Saved-feature last-row non-flip certificate

This analysis makes no new forward pass. It reads all 84 original singleton
feature captures (32 TRAIN + 10 purged historical rows, two renderers), their
original F32 scores, the original parent/current rank-one adapters, and the
original norm receipts. It does not select a new weight, change a budget, or
claim prospective or financial utility. The pair-batch caches are not silently
substituted for singleton features.

## Scope and arithmetic premises

The scorer.1 path, cached F32 G, pretrained last-row weights/bias and current
scalar B are fixed. Only the 768 entries of last-row A may vary. The base(g)
F32 output is identical for the same cached input shape and kernel profile.
Its exact real value is not inferred from the merged weight matrix.

Conditional F32 arithmetic uses ordinary binary32 multiplication/addition/FMA,
with each dot product including every input product once and at most 1536
rounding operations. It excludes reduced-precision/approximate dot kernels.
Any IEEE rounding direction and gradual underflow or FTZ/DAZ are enclosed.
No new disassembly or hardware trace proves that premise for every future
kernel; the conditional flag is part of the result. A model/profile change
requires its own admission. ACT *weights* are fixed, but ACT's downstream
price-derived features and decisions are not certified by this price bound.

For F64 norm reports, differences, squares and sums obey IEEE arithmetic and
the final square root is faithful. A generous 2^21 operation allowance covers
all three complete matrices, including scorer.1's 768x768 reference. The
analysis encloses the floating acceptance gate; it does not equate that gate
to an exact-radius comparison. No subnormal F64 result or overflow is possible
when squaring finite F32 weight differences at these matrix sizes.

## Storage reconstruction and a bounded factor domain

Let b be the frozen pretrained row, v=B A the exact real rank-one product,
and q=fl(b+fl(B A)) the F32 row used by the norm report. Let q0 and v0 denote
the original parent, and vc the incumbent exact product. All products in v0
and vc are computed as exact rationals from the saved F32 words. The parent
norm P, radius R and incumbent distance are outward rational bounds from
the original F64 receipts. The existing layer gate uses .005; a separate
counterfactual removes that layer gate while retaining the .0025 global gate
and the original fixed other-layer displacement. It changes no actual run.

Write u=2^-23 and tau=2^-126. Since the original B values are normal, below
one, and the original A norms are at most one, the original product and add
have absolute local errors at most 4 tau beyond their relative u terms.
Inverting the parent's final addition gives

    W = (P + 4 sqrt(n) tau)/(1-u) + (1+u)||v0|| + 4 sqrt(n) tau >= ||b||.

For any candidate q in the ball, the same inversion first bounds ||B A|| and
then ||A|| using the fixed nonzero current B. This preliminary bound is used
before any stronger reconstruction estimate. It proves all scalar operands
are below M=2^16 and all dot absolute partial sums below M/2. The implementation
uses n>=sqrt(n) to avoid an unnecessary square root in the tiny additive term.

At this range each mul/add/FMA, including input DAZ and output FTZ, satisfies

    |fl(op)-op| <= u |op| + eta,  eta=2^18 tau.

For a product/FMA, the input-flush loss is at most
2 M tau + tau^2 (plus one more tau for the addend); rounding and output flush
leave it strictly below eta. Addition has the smaller bound. All exact and
rounded operations remain far below binary32 overflow.

Hence reconstruction error satisfies, with X=||B A||,

    E(X) = u W + (2u+u^2) X + (2+u) sqrt(n) eta.

Let c=2u+u^2 and k=(2+u)sqrt(n)eta. Triangle inequalities give

    ||v-v0|| <= R+E(X)+E(X0),
    X <= [(1+c)X0 + R + 2uW + 2k]/(1-c).

These bounds hold for all admitted fixed-B candidates, not only the two
observed DIRECT/PROXY files. No bound is claimed for arbitrary gauges or for
scorer.1 edits. An equal rounded effective matrix alone is not a forward
equivalence certificate.

## Both old and candidate forward errors

For a feature vector g and X=||B A||, the two-stage low-rank path has error

    L(X,g) = ((1+u)/(1-Ku)-1) X||g||
             + [(1+u)|B|K/(1-Ku)+1] eta,  K=1536.

Let zc be the saved incumbent score and C the common base(g) F32 output.
Invert its final rounded addition:

    |C| <= (|zc|+eta)/(1-u) + Xc||g|| + L(Xc,g).

The saved final-add error is at most u(|zc|+eta)/(1-u)+eta. The candidate
final-add error is at most u(|C|+X||g||+L(X,g))+eta. Add each to its own
low-rank error. **Both old and new errors are retained.** The common C cancels
in the exact change, but its two final-add rounding errors do not cancel.

For saved winner a, rival j and d=ga-gj, compute exactly

    m0 = zc[a]-zc[j] + (v0-vc) dot d.

If D=R+E(X)+E(X0), the new actual gap is bounded below by

    m0 - D||d|| - Eold[a]-Eold[j] - Enew[a]-Enew[j].

The ideal factor-affine bound omits only the two *new* rounding errors; it
still includes the old anchor errors. It is the affine correction around
the frozen base(g) path, not an assertion that an unobserved merged base
matrix reproduces the old logits. Every norm is rounded outwards by integer
square root, and every final comparison is exact Fraction arithmetic.
A strictly positive lower bound for all six rivals proves the original
winner remains unique. Equality or a negative bound is inconclusive.

The private result retains all 1008 pair comparisons (84 rows x 6 rivals x
two separately named balls), not just successful rows. The global-only
counterfactual cannot authorize relaxing the actual source policy.
