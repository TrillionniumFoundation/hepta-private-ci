# Independent static review

The analytic memo, native fields/wrapper/CLI, both Python oracles, both
protocols and README were reviewed without running a model, native program,
reference solve, training or compiler. No remaining mathematical or
implementation blocker was found for the declared numerical qualification.
This is a static conclusion; agreement gates require their saved execution.

## Two findings resolved

The original Section 5 marginal PDE was too broad for arbitrary adapted
Brownian-correlated boundaries. It now explicitly restricts the closed PDE
to deterministic prescribed or deterministic population-law feedback
boundaries. General stochastic boundaries require conditional drift and a
joint release measure. The adapted stopping-time survival bound remains
separate and valid; it does not imply a stationary coupled law.

The original qualify.native() wrote no call receipt until subprocess
completion. The reviewed correction writes started status before launch,
records wall/CPU in finally, preserves unavailable outputs as unknown,
and records actual known law counts after successful parsing. Failed
unparsed calls remain unknown. Planned independent work remains labelled
planned; no implicit retry or tolerance revision is introduced.

## Fields and source identities

Integrating (r-L)q=Q with q=C', q(0)=q(L)=0 gives
(r-L)C=Qy-D*C''(0). The minus sign and D factor are correct.
I=(Qb+D*C''(0))/r therefore gives (r-L)V=Q(b+y).
The A/B coefficients, both endpoint slopes, C(0)=0 and normalization C(L)>0
are correct. C is increasing and concave near L, not globally convex.

The reflected discounted-hit expression satisfies h(0)=1 and h'(L)=0.
Its native scaled forms for h, h', h'' and 1-h are algebraically correct.
The risk product rule is (r-L)(2h-h²)=r*h²+2D*(h')².
Using (1-delta)+delta*(1-h(g))² in the amplitude denominator is equivalent
to 1-delta*psi(g) and preserves the near-boundary scale.

K=delta*(I+C(g))-I and K_b=-(1-delta)Q/r-delta*C'(g) have the correct sign.
The active and remaining-age phase formulas use the stated normalization
and midpoint discount convention. These are stationary source/matching
identities, not an independently verified time-dependent stopping optimum.

The displayed MFPT, its derivative, its mu=0 limit, stationary density,
rate j=1/(tau+m(g)) and fixed-L b sensitivities are correct. Native/oracle
APIs deliberately use the fixed mu=-0.5 constants; they do not implement
a general numerical mu-to-zero API.

## Forward law and discrete oracle

Backward reflection is f_y(L)=0; forward reflection is
(mu-v)*p(L)-D*p_y(L)=0, not p_y(L)=0.
Strictly zero input escape means next.escape from the old law is only
the current step's upper loss. Returning it to active[39] removes the
upper kill and restores that probability to staying in the top cell.
Historical escaped mass is rejected. Lower killing, exact FIFO,
relative drift and B3 reset into the new boundary frame remain intact.
No clipping, mass renormalization, trained checkpoint or old phase API
is used.

For column-generator G, the backward band system correctly represents
-G^T: upper band -right, lower band -left. The occupation solve swaps
them for -G. The top diagonal is left, while the bottom is right+kill.
The exact grid rate uses j=1/(A*dt+w^T*m); active=j*(-G)^(-1)*w and each
age slot=j*dt. A lower hit waits A further transitions before release.
The discounted transform correctly uses expm1(r*dt)/dt instead of r.

The normalized B3 derivative includes the negative gap derivative and
normalization quotient rule. Fixed-grid derivatives are w_b^T*h and
-(w_b^T*m)*j². Continuous stationary density is integrated over cells
before comparison with masses. The native CSV assigns source columns and
target rows, matching matrix[target,source] in the independent owner.

## Scope of the registered gates

The owner checks all 55 analytic rows, near-zero relative errors, source
ODEs, full 48-column transitions, upper-edge return, old-escape rejection,
three constant 4096-step laws and an independent moving 4096-step law.
All finite-grid transpose, FIFO, rate and boundary-frame indices were
checked statically. The refinement gate asks only finest scalar error
below coarsest; it does not assume a convergence order.

Refinement belongs to the independent oracle; native dynamics remain
40 active plus 8 age bins. Moving-boundary results are not stationary
renewal-rate results. Neither source review nor a numerical pass qualifies
full-network gradients, training accuracy, long-horizon contraction or
speedup. Numerical admission retains the original state tolerance halo;
declared field inputs use the nominal boundary interval.

## Inspected source snapshot

These hashes identify the inspected source bytes. The executor must
separately bind its frozen source and binary; this is not a run receipt.

| File | SHA256 |
| --- | --- |
| research/hcsn_audit_20261221/REFLECTING_UPPER_PROFILE.md | 68796ab51087b2a918c154ac7273e54bb07be2b48444787d9d7f801fe80491a5 |
| tools/hcsn/reflected_boundary_20261221/PROTOCOL.json | 6481f048cb576464cf6aa0c9b271e09b4234b2fddfbb81ee385d1df96370793a |
| tools/hcsn/reflected_boundary_20261221/ORACLE_PROTOCOL.json | 9e05aa40c7ba46dbad879381dbefbc4ed2505559d2447881b354f67647e7a534 |
| tools/hcsn/reflected_boundary_20261221/reflected_ops.rs | 8359cf5ee4edd65c6a9a2a56dfe85be061be1f75a1f47c2d2737f29f5e91f9cc |
| tools/hcsn/reflected_boundary_20261221/qualification.rs | 759e976e2fa58252dff5f692f695ff2e543154c2912936efd3915ef41343b10f |
| tools/hcsn/reflected_boundary_20261221/reference.py | 2694a32790391394d8a4da9710bb00a8a55a4b451bc6e38500f4a8fe6527ad53 |
| tools/hcsn/reflected_boundary_20261221/qualify.py | 4c7eea645346c8899efc30931b1b34417bb678d8f419c0da1230a99dbfd26f74 |
| tools/hcsn/reflected_boundary_20261221/README.md | 87131211acd25d6b6b0c11ce204807824f7b5509723e5752d91c5e4049a79fbb |
