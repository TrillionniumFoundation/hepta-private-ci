# Independent result review: sufficient-domain parameter map v1

Reviewer: `/root/editing_literature`, 2026-12-10 UTC.

**Finding:** all 45 declared latent-map points and all four expected pressure
refusals pass the v1 protocol. The same saved results expose a separate,
material numerical integration problem: materializing the returned financial
parameters and reconstituting the original boundary produces up to **7.910553%**
relative error. That diagnostic was registered before execution and must remain
visible despite the primary map qualification passing.

## Independent audit

`audit_hx_admissible_map_evidence.py` reads only saved files and uses standard
library arithmetic. It imports neither candidate nor oracle and does not run
a model, derivative contour, fit or new qualification. Its successful first
audit took 0.096549 seconds. The original numerical qualification took
5.676591 seconds wall / 5.652949 seconds process CPU.

The audit verified all nine source pins, the complete 45-point Cartesian roster
and four unchanged pressure coordinates, and independently reconstructed all
3,735 individual gates. It used the stored 64/96-node complex derivatives to
recompute the convergence and imaginary-residue metrics, allowing only the
rounding envelope of the stored 80-digit component strings. That envelope is
far below the registered `1e-35` gate. It also checked values, every Jacobian
entry, the meaningful-gradient relative gates, homogeneity, both independent
JVP directions and the strict domains. Pressure rejections add zero points
to the qualified map domain.

| Recorded quantity | Maximum |
|---|---:|
| Value relative error | 1.176867e-11 |
| Scaled Jacobian error | 5.884755e-12 |
| Relative derivative error where the signal gate applies | 1.844663e-9 |
| Scaled JVP error | 1.961584e-12 |
| Scaled homogeneity error | 3.465357e-16 |
| 64/96-node contour consistency | 1.593086e-58 |
| Scaled contour imaginary residue | 2.249441e-70 |

Both signs of `n_C` occur. All 45 primary final-domain checks pass; none of the
reported float64 intermediate comparisons are equalities or reversals in this
roster. These are finite observations, not a bound for every point in a box.
The close safety ratios in the saved summary must not be converted into an
unmeasured whole-domain conditioning statement.

## Materialized-parameter discrepancy

The primary map evaluates the positive numerator from the latent coordinates.
The independent diagnostic instead treats returned `P64` and `alpha64` as exact
binary inputs to the original financial formula, with independently stored
80-digit moments:

\[
N_{\rm mat}=(P_{64}/m)J+C n_C,
\quad b_{\rm mat}=\frac{N_{\rm mat}}{A_0+\alpha_{64}I_G/m},
\quad R_{\rm mat}=\alpha_{64}b_{\rm mat}/m.
\]

The independent audit recomputed that diagnostic for all 45 points. Their
materialized final domains remain positive and within the sufficient recovery
bound. Nevertheless, `short_high_tax/cancellation_scale` has absolute relative
differences of about 0.0791055299 in each of `N`, `b` and `R`. The sign is
negative: this materialized route underestimates the corresponding latent
values by about 7.91%.

The stored values permit a more precise attribution than calling the entire
discrepancy final float rounding:

| Saved-value decomposition at the worst point | Value |
|---|---:|
| Candidate returned P | 46,114,129.72193766 |
| Nearest binary64 value of the independent ideal P | 46,114,129.72193942 |
| Difference between those two binary64 values | -237 ULP |
| Total candidate P error relative to the ideal P | -3.8270944e-14 |
| N relative contribution from total P error | -0.0791055299 |
| Contribution from rounding the independent ideal P to its nearest float | +0.00004286556 |
| Contribution from the remaining candidate P approximation | -0.0791483955 |

The last two contributions sum to the observed N discrepancy. The remaining
approximation includes all candidate fixed-moment and map-evaluation errors;
this saved-value decomposition does not assign it to one numerical kernel.
It proves that the last correctly rounded float operation alone does not
explain the measured 7.91% discrepancy.

This is an integration limitation of v1: accurate separate output values from
the latent map do not establish that a downstream financial-parameter HX entry
will reconstruct the same free boundary. The latent value and Jacobian gates
do not erase this distinction. The planned v2 changes the sufficient family
and must have its own proof, sources, roster contract and qualification result;
v1 remains intact as the evidence motivating that work.

## Exact identities

- Original result SHA256:
  `46bf811495e0b2cc0a5f3581f7d855492159752b104a044fe382787396a26502`.
- Frozen manifest SHA256:
  `7d43acf3a161e3b12c0f24c8a1cf316054c196c57516faadec3788e93226dc51`.
- Independent audit JSON, `hx_admissible_map_independent_audit.json`:
  `4be84ebac830d5f5d086e6b288b7bc91147f60d280a3cef6f4888cba48bc041c`.
- Independent audit source:
  `61d906da77eed6595250dd5e17f8719b65a59570a5d57a6871c214f51b361174`.

Scope remains the three coordinates `C,zeta,z_alpha` at fixed physical shape
and epsilon. No complete financial-parameter Jacobian, coupled network, task
training or lossless physical-parameter interoperability is inferred from v1.
