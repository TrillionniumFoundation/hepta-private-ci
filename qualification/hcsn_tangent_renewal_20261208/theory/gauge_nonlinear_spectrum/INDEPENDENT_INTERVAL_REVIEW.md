# Independent static review of the fixed-alpha spectrum certificate

## Decision and exact scope

I found no remaining arithmetic-enclosure, frequency-coverage, controller-comparison, or physical-response sign blocker in the final implementation for the **fixed positive-alpha protocol**. The review establishes readiness for the separately authorized single execution. It does not assert that any root bracket, spectral inequality, or BVP gate has passed: **the reviewer executed no root, interval spectrum, BVP, model or training calculation**.

Two failure-observability concerns found during review were corrected before execution: nonfinite BVP output could invalidate strict JSON serialization, and an existing partial result did not prevent an unnecessary recomputation. The final source below includes those corrections. I reread the changed failure paths; the fixed mathematical parameters, formulas, precision, margins, brackets and budgets were not altered.

| Reviewed role | SHA-256 |
|---|---|
| `PROTOCOL.json` | `28237aceaf11dd719733a89972db1f900e4ea9c6ea066dee80224da5705b9a55` |
| `CERTIFICATION_SCHEME.md` | `5d67c876eaf574b7365530698b50dda83a9c25145dddb036f8f25e561ad9156b` |
| Final `certify_spectrum.py` | `f5fe7870a2e58ae9c6137dd5c6d3d8878e3a982c27f34f18c33f2e5b5a7ab1ec` |

The conclusions below apply to alpha = 1/100, positive D and w, the three stated guard-interior brackets, and the declared delays/controller. For example, the high-frequency code uses alpha rather than an absolute-value branch, and subtracts the negative `aH`; these are correct under this protocol's positive-alpha assumptions. This is not an audit of a general negative-alpha or arbitrary-parameter solver.

## Exact inputs and exported bounds

`IntervalModel` sets `mp.iv.dps` to the protocol's 80 decimal digits. Every mathematical parameter is parsed by `Fraction`; each interval value is formed by interval conversion of its integer numerator and denominator followed by interval division. Root endpoints, root midpoints, frequency endpoints and frequency midpoints remain exact rational values throughout the certificate. The binary64 root midpoint is explicitly used only by the separate numerical BVP.

I inspected the locally installed mpmath 1.3.0 primary source, without evaluating the model. `ctx_iv.convert` rounds an ordinary scalar's lower endpoint downward and upper endpoint upward. When given the pair of interval endpoints used by `interval(lo, hi)`, it takes the left operand's lower endpoint and the right operand's upper endpoint. Thus `iv.mpf([rat(lo), rat(hi)])` preserves the enclosing interval even when an exact rational is not a singleton binary floating-point number. The inspected `libmp/libmpi.py` paths use directed endpoints for division, square root and integer powers; interval squaring also treats an interval containing zero as having lower square bound zero.

The inspected package-relative source identities are:

- `mpmath/ctx_iv.py`: `b6a74cafe1837e4664d4486819e0806a3cbba50bfe456b6b56a8588df23caf88`.
- `mpmath/libmp/libmpi.py`: `bb4239122c24a9afb8f9d5c44e2e64eccb9ac417996ef0803c5b65f7753d605d`.

This is a check of the relevant implementation contract, not a formal verification of mpmath or every elementary function. The eventual certificate remains conditional on the library's outward-rounding contract, and its execution records library versions.

`endpoint_fraction` reconstructs the signed mantissa times its power of two exactly, using integers and Fractions; negative exponents are divided by an exact integer power of two. It rejects nonfinite raw endpoints. `directed_pair` then computes floor(lower × 10^30) and ceiling(upper × 10^30) using integer arithmetic. The ceiling expression has the correct direction for negative values as well. Reading the resulting JSON fractions therefore cannot make an upper bound smaller or a lower bound larger. Any extra conservatism from this export can cause an inconclusive gate, not a false successful gate.

## Stationary and frequency calculations

The implementation's `Ta`, `TL`, `Q0`, `B0`, `M2` and stationary gain match the scheme: `B0=d+Ta`, `J=1/B0`, `Q0=-T_b`, and `Phi_b=J² Q0`. The second-moment upper bound retains all three terms `d² + 2d Ta + 2 TL Ta`. The three initial brackets and prescribed endpoint signs are used unchanged. Bisection updates only exact rational endpoints after a strict interval sign; an unresolved midpoint or exhausted fixed limit returns uncertified. Its existence enclosure and the separate DC-gain classification must both pass in the final aggregate gate.

For an imaginary spectral point, the real interval square-root construction has positive real part and the correct imaginary sign. Complex cosh is formed from real cosh/sinh and trigonometric intervals. The real/imaginary division formula uses `c**2 + d**2` and refuses to divide unless its exact lower bound is strictly positive. Rectangle dependency may widen the enclosure but cannot make this operation falsely exclude zero.

Writing `K(i omega) = kr + i ki`, the code returns

```text
B(i omega) = (-ki / omega) + i * ((kr - 1) / omega)
```

which is exactly `(1 - K(i omega)) / (i omega)`. This sign is consequential for the midpoint modulus and has been checked independently. Only strictly positive nonzero frequencies enter this formula; DC is handled through its removable limit.

The low-frequency bound uses the uniform root enclosure, requires the lower bound of `B0 - epsilon M2/2` to be positive, and applies the stated strict target. The middle-frequency Lipschitz bound is the minimum of two independently valid **upper** bounds. This minimum remains an upper bound on the derivative for every root in the root enclosure. The modulus lower bound at a segment midpoint is an exact extracted interval endpoint; subtracting the rational Lipschitz radius then gives a conservative lower denominator for the entire frequency segment.

The middle traversal is deterministic depth first, left child before right child. It uses the fixed depth 22, processed-segment 100,000 and accepted-segment 50,000 caps. Failure at a cap retains the unresolved segment and pending work. Accepted segments are sorted and compared using exact Fraction equality: each left endpoint must equal the previous right endpoint, and the final endpoint must be the fixed radius. Gaps, overlaps, duplicated segments or incomplete coverage cannot produce `exact_coverage_verified=True`.

The high-frequency bound has the correct `H(b)/H(a)` factor, reset gap `a-b`, denominator `1-exp(-2*xR*Z)`, and numerator `sqrt(R/D+alpha)*coth(xR*Z)-aH`. For this positive-alpha instance, `-aH=|aH|`. The stated fixed radius meets the scheme's high-frequency prerequisite; the bound is used with the scheme's monotone radial tail argument, not as a single sampled frequency.

All final stored low/middle/high bounds are combined conservatively, and the final result also requires the exported rational whole bound to stay below the target. The actual guarded controller has effective time at least 50, and its positive transmission delay cannot increase loop magnitude on the closed right half-plane. The middle-branch test uses the actual effective controller time and transmission factor, with the removable DC value and the fixed positive-real endpoint.

The code covers nonnegative frequencies explicitly. Real coefficients, delays and parameters imply conjugate symmetry, so negative frequencies have the same magnitude. Together with the uniform right-half-plane tail and the scheme's analyticity/removable-zero argument, this is the intended full-half-plane argument. A finite frequency list alone would not be sufficient. Failure of an outer bound remains an uncertified result, not a diagnosis of instability.

## Physical forward BVP audit

The physical drift is `mu(y) = -2 D kappa tanh(kappa (L-y))`; its derivative is **positive**, `mu_y = 2 D alpha sech²(kappa (L-y))`. Away from reset, the physical forward operator is

```text
L* u = D u'' - mu u' - mu_y u,
u''  = ((s + mu_y) u + mu u') / D.
```

The code uses this forward operator, rather than the backward hitting-time generator. Its two unit-coordinate pieces store physical spatial derivatives, so multiplying each ODE row by its physical piece length is correct.

For a unit boundary displacement, differentiating absorption gives `u(b)=-J/D`. Differentiating the physical boundary flux gives

```text
j = D u'(b) + D rho_0''(b)
  = D u'(b) + mu(b) J / D,
```

where the last equality uses stationarity and `rho_0(b)=0`. Both the sign and D factor appear correctly in the boundary callback. The reset derivative jump is `u'(a+) - u'(a-) = -exp(-s d) j / D`; the code uses right-piece value at unit coordinate zero minus left-piece value at unit coordinate one with the correct sign. It also enforces density continuity. At the reflecting upper endpoint `mu(L)=0`, so `u'(L)=0` is the appropriate flux condition.

There are four state components and one unknown flux parameter, with five boundary conditions. All ODE/boundary dependence on the complex solution variables is linear and holomorphic, appropriate for the complex `solve_bvp` call. The initial state and unknown-flux guess are zero; the analytic response is formed only after the physical solve. Thus the closed-form answer is not inserted as the numerical initial guess. The five fixed frequencies, tolerances and node cap are retained. This remains a floating-point cross-check, separate from interval certification.

## Failure records, costs and limitations

Root traces, outer partitions, middle-root records and each BVP frequency's finite metadata are attached to the shared result before the corresponding risky operation. Current midpoint/segment/frequency and unattempted root lists make an interrupted computation distinguishable from completed failure. `KeyboardInterrupt` also reaches the result writer. Ordinary root-bracket, coverage or numerical-gate failures do not change the parameters, precision, margin or budgets.

The reviewed earlier version could insert NaN/Inf returned by a failed BVP into its outcomes and then fail `allow_nan=False` JSON serialization. The final source tests the solution arrays, response components, error, boundary components and boundary norm before storing numeric fields. Nonfinite outputs become explicit failed rows with null numeric fields and counts where applicable; later fixed frequencies can still be attempted. Exceptions leave the already attached finite row and global phase/exception metadata intact.

The final entry rejects both an existing result and an existing `.partial` before mathematical computation. The writer uses exclusive creation, strict JSON, flush/fsync, and a same-directory hard link that cannot replace an existing result. A publication/write failure leaves the partial file. Storage failures still cannot guarantee a complete readable JSON file; they are not converted into successful numerical gates.

The recorded numerical CPU/wall clocks start after imports and frozen-parent identity checks. They cover the attempted certificate/BVP computation and receipt preparation, not interpreter startup, source review or final result serialization. No training-time comparison follows from them.

**Review outcome:** ready for the coordinator's separately authorized single fixed-protocol execution, conditional on unchanged source/protocol identities. No numerical pass result, nonlinear attraction theorem, arbitrary-state guarantee, finite-state closure, real-audio success or training-speed claim is supplied by this review.
