# Root review of the moving-boundary implicit edit

This is a source, mathematical and retained-result review. The reviewer inspected THEORY.md, implicit.py, edit.py, bounds.py, the frozen synthetic protocol, QUALIFICATION.json and ARTIFACT_AUDIT.json. No additional neural step, optimizer, data fit or qualification rerun was performed for this review.

## Mathematical and source checks

Eliminating recovery v from the endpoint implicit Euler equations produces the stated scalar equation and d coefficient. The nonnegative Call spatial derivative and the Risk derivative bound imply d-h B S_P>0 is sufficient for a globally strictly increasing residual. Bounded channels provide the stated bracket and coercivity. The unique mathematical root and C1 fields justify the implicit pullback, including old-boundary and held-target cotangents at the actual endpoint boundary.

The global physical-boundary bounds retain both Risk amplitude change and hitting-transform shape change. Normalized Call differentiation includes the denominator derivative. The source uses these terms consistently.

The quadratic energy calculation has the correct negative increment term for implicit Euler and retains both dynamic residuals at numerical endpoints. It establishes bounded-input energy control, without asserting difference contraction or an implicit-step Hopf threshold.

The desired margin/Risk pair determines x and b through the reviewed geometry. Recovery v then follows from the old state and x endpoint. A finite boundary logit requires a strictly interior one-step reachable boundary. The planner checks the Risk interval before decoding, then the decoded boundary and target; unresolved reachability is rejected.

The target drive formula and prior-centered affine least-squares edit match the endpoint equations. Positive regularization leaves a realization residual. Identical features with incompatible desired controls cannot both be realized, as the retained conflicting-anchor example demonstrates.

## Complete error budget

The budget separately retains actual and desired scalar, recovery, boundary and sigmoid residuals. It includes old x/v/b drift, full control error after changed features, and both observation-evaluation residuals. Strong monotonicity is applied after separating and bounding the physical boundary difference.

Independent 80/160-digit closed forms give consistency evidence. Moving the final positive binary64 bound upward one ulp is not an interval proof of all preceding operations. Saturated floating sigmoid values and decoder resolution still require checks when using the inverse path outside the qualified fixtures.

## Retained observations

The saved default sufficient margin is 0.9285607269629655. The interior complete 7-output/5-input derivative discrepancy is 4.291e-11. The two contact central errors remain reported; the separately declared one-sided three-point comparisons are below 5.471e-10. Independent 90-digit field/root discrepancies are below 4.355e-17.

The 16-anchor teacher's maximum pair error is 2.617e-7 within its 9.811e-7 complete bound. Old-state drift breaks the same-state bound and satisfies the drift-aware bound. The contradictory pair error exceeds the required half-separation floor. These negative controls remain visible.

The first run failed at NumPy-Boolean JSON serialization after numerical work completed. ARTIFACT_AUDIT.json retains both source versions and verifies the original and corrected 55-array NPZ archives are byte-identical. The numerical fixtures were unchanged.

## Reviewed identities and conclusion

- implicit.py: 5424f6244075013306d7f4dfce540582780a2345bff7fe72bc7daa95c9b05f13
- edit.py: 1a1449cde3dc4128af93d7b4111f9f09f5bfccf37555154beb95195b8ae52d6f
- bounds.py: c33fa1a635c86fcf887e08416149b4540a4301f9b43f18b63f10496720ff3c52
- THEORY.md: 04ccd2506c58ae4fe17f14ed565acfe719e7ba7a0fe1af93d97cb4340eebb6ae
- QUALIFICATION.json: 1429f13b85f62ee3764f61e4090e9cc20e43c9fecdf3f40652d1fbf963b8c666
- ARTIFACT_AUDIT.json: 45e173769bf25a2dcad282e5fed64e5c16e1976cebb19cbe98edd7d7bb308ddc

No discrepancy was found in these declared conditional results. The package realizes supplied internal targets, without discovering them from task labels. This endpoint implicit model inherits no RK4-network task-quality, convergence-order or training-speed result.
