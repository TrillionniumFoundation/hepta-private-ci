# A new domain certificate for the existing fixed-B dual

This study tests one fixed rational factor, 57/50. It does not change the original ball, regenerate a dual direction, solve a QP, evaluate a policy, or create a candidate.

## Source-level domain

The pinned `policy_cell.py` computes the original exact parent radius R0²=||q0||2²/4, but `row_enclosures` uses only B0=||q0||1/2 in its magnitude/error formulas. The returned R0² is metadata; it is not another parameter of those formulas. The original source's maximum-finite guard uses the same B0. The hidden rows have |H_i|≤1 and H_48=1.

For every represented final head with d=q−q0 and ||d||2≤B0, each |d_i|≤B0. Thus for every row j and every original hidden h,

Σ_i |(q0[j,i]+d[j,i])h_i| ≤ Σ_i |q0[j,i]h_i| + B0 Σ_i |h_i|.

This is exactly the magnitude upper bound used by the old source. Its γ98 and gradual-underflow bounds are therefore valid throughout that enlarged ball under the same RN/gradual and bounded-operation premises. To recheck finiteness without reading or reevaluating any model, the new certificate uses the stronger bound Σ_i|q0[j,i]|+49B0 for each of the three rows. If that bound plus its rounding allowance is below MAX_FINITE, every original state-specific guard also holds throughout this entire domain.

The terminal words, fixed-B terminal winner and lowest-index ties do not depend on Q or its radius. Hidden vectors, graph rewards/edges/masks and original necessary decisions remain fixed. No other radius-dependent term occurs in `build_cell` or `row_enclosures`; the strict inner margin is irrelevant to the outer certificate.

Consequently, if (57/50)²R0²≤B0², the original complete outer RHS b is valid for the test ball as well. Here b(R_test)=b(R0) is justified by a newly checked domain inclusion, not an unproved extrapolation. This study authenticates the identical old A and b words instead of recalculating an unchanged RHS or replacing missing old multipliers.

## Exclusion

For the original nonnegative dual λ, its original exactly certified L=λᵀb−||Aᵀλ||²/2 still applies because A and b are unchanged. All 48 positive rows were previously proved necessary using unique exact optimal actions and positive minimum hitting mass; that necessity is independent of Q radius. A source-family head attaining every fixed-B upper must satisfy those rows.

If the old source domain gate, finite guard and 2L>(57/50)²R0² all hold, no represented head in the test ball can attain all 32 original fixed-B upper values. The certificate is conditional on the old source/input/numerical authentication and exact necessity result. No fresh numeric environment is inferred from this standard-library arithmetic check.

## Continuous mathematical consequence

If also 2L≤B0², all radii r<sqrt(2L) are inside the source-valid domain and fail the same dual inequality. Thus every upper-attaining represented head must satisfy ||d||2≥sqrt(2L), including heads outside the old coordinate envelope (whose norms already exceed B0≥sqrt(2L)). The ratio sqrt(2L)/R0 can then be reported as a necessary radius ratio for this fixed-B source family. It does not establish feasibility at that radius, an ordered-F64 global value bound, initial-policy optimality, future-world behavior or permission to alter a production head.

The 57/50 check is the sole fixed-factor actual case. The continuous statement is an algebraic consequence of the same certificate, not a factor search or another experiment.

## Failure and prior history

Failure of enclosure inclusion, finiteness, source/input identity or strict dual margin does not prove feasibility or infeasibility outside the checked family. No alternative factor, new λ or alternate environment is tried. Original-radius and cutoff-primal results remain unchanged. Existing scopes explicitly restricted the certificate to the original ball; no matching expanded-radius certificate was found in the reviewed source/history.
