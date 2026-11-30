# Conditional non-flip certificate with both rank-one factors editable

This is a new domain extension of the completed fixed-B saved-feature proof.
It keeps the original effective-weight gate, scorer.1, cached singleton G,
pretrained row/bias and base(G) path fixed. It allows both last-row factors
A (768 binary32 words) and scalar B to change. The admitted extra factor box is

    2^-16 <= |B| <= 2^16,  ||A||_2 <= 2^32.

The signs of B are unrestricted. Zero, subnormal and more extreme B gauges
are excluded; arbitrary factor gauges and other-layer edits are not certified.
The A box excludes overflow before a preliminary product bound is derived.
It is an explicit premise, not an unobserved property of every possible edit.
No edit, new objective selection, gradient or model execution is proposed.

## Reconstruction and range proof

Use the original exact rational parent/current products v0=B0 A0 and vc=Bc Ac,
the original outer norm radius R, parent norm upper bound P, u=2^-23 and
tau=2^-126. The original norm-gate enclosure and unchanged F64 arithmetic
premises are imported byte for byte. Original A norms are at most one and
original B values are normal and below one. Therefore the old bound

    W = (P + 4 n tau)/(1-u) + (1+u)||v0|| + 4 n tau

still encloses the frozen pretrained row norm. Every admitted candidate has
q=fl(b+fl(BA)) with ||q|| <= P+R. Its factor box makes each exact reconstructed
product less than 2^48 before any inversion, so multiplication and addition
cannot overflow. Since B is normal, DAZ can erase only subnormal A; its product
loss is at most Bmax*tau. All rounding directions and FTZ are enclosed by

    |fl(BA)-BA| <= u|BA| + (Bmax+4)tau,
    |fl(b+m)-(b+m)| <= u|b+m| + 3tau.

Inverting those two inequalities, with n >= sqrt(n), gives

    Xpre = [W + (P+R+3n tau)/(1-u) + n(Bmax+4)tau]/(1-u),
    ||A|| <= Xpre/Bmin.

The executable certificate requires that latter quantity be below 2^32.
Thus the tighter bound is established without assuming the later improved
error estimate. Put M=2^40 and eta=4M*tau. Each subsequent ordinary F32
mul/add/FMA has error at most u|exact result|+eta, including input DAZ and output
FTZ, provided its operands are below M. The code verifies those ranges using
Xpre/Bmin and every cached feature norm; the absolute dot partial sums and final
additions are below M/2. Products of operands below M remain below 2^80,
far below binary32 overflow. Dot reductions include every term exactly once
and at most K=1536 rounding operations. Reduced-precision/approximate kernels
are outside this conditional contract. No hardware trace is claimed.

With c=2u+u^2 and k=(2+u)n eta, the original triangle proof gives

    E(X)=uW+cX+k,
    X <= [(1+c)X0+R+2uW+2k]/(1-c),
    ||v-v0|| <= D = R+E(X)+E(X0).

This bound concerns the exact factor product, while the original admission
gate concerns rounded effective weights; these objects are not equated.

## Separate incumbent and candidate forward errors

For g with norm G, the low-rank path errors are bounded by

    L_old(Xc,G) = [(1+u)/(1-Ku)-1] Xc G
                  + [(1+u)|Bc|K/(1-Ku)+1] eta,
    L_new(X,G) = [(1+u)/(1-Ku)-1] X G
                 + [(1+u)Bmax K/(1-Ku)+1] eta.

The constants differ because the candidate's B is no longer fixed. The common
base output is bounded by inverting the saved incumbent final addition.
Both old and new final-add errors are retained exactly as in the predecessor
proof. For saved winner a and rival j, d=ga-gj, the certified lower bound is

    zc[a]-zc[j] + (v0-vc) dot d - D||d||
        - Eold[a] - Eold[j] - Enew[a] - Enew[j].

Strict positivity for all six rivals proves the original winner remains
unique for every jointly edited pair in the stated box and norm ball.
Nonpositive output is inconclusive; it is not a counterexample. All original
84 singleton rows and both original separately named balls must be reported.
The global-only ball is a counterfactual, not authorization to change policy.
ACT decisions, new inputs, NDU or trading profitability are not certified.
