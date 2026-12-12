# Independent result review: local external-cost boundary

Reviewer: `/root/editing_literature`, 2026-12-10 UTC.

**Conclusion:** the saved first qualification passes its predeclared local
roster and gates. The independent evidence audit confirms all 42 inverse cases,
210 state rows, 336 stationary activity/count rows and 2,934 individual checks.
This is qualification of a frozen-financial-parameter local operator, not the
global positive-cost phase or an end-to-end neural network.

## Source and evidence identity

- Original result: `hx_cost_boundary/result_v1.json`, 2,554,015 bytes,
  SHA256 `ee3941b526c89c2edfb78e9812765c726af1474dc9c28b8f1a11d173c131a703`.
- Pre-execution manifest: SHA256
  `efef73c9c31ac5a9d6ead1969bfffe7dbb76a02ef5add9b77c32b1acfd543cd2`.
- Independent audit: `hx_cost_boundary_independent_audit.json`, SHA256
  `80c348b77e1a492fe9aa3b3d5ac40d6ab428bc7e1a552e209d8b4ed85d0d0ea1`.
- Independent auditor: `audit_hx_cost_evidence.py`, SHA256
  `52fb52e38ced9106e44297368e7023cc7e3d2c39227792e9d14000f9f90e6964`.

All 15 manifest dependencies match their current file bytes. All five sources
recorded in `HX_COST_BOUNDARY_PRE_EXECUTION_REVIEW.md` retain the reviewed hashes.
The protocol, roster, numerical candidate, independent oracle and qualifier
have not changed since the approved freeze.

The auditor used only standard-library parsing, SHA256 and 100-digit Decimal
arithmetic on saved observations and reference strings. It imported neither
the candidate nor the oracle and performed no numerical forward, fit or new
qualification. It independently reconstructed every absolute/normalized/relative
gate, verified every check reference appears exactly once, and reproduced the
registered Cartesian roster, trace classifications and negative-control groups.

## Verified outcomes

| Item | Independent result |
|---|---:|
| Inverse cases | 42 / 42 |
| State rows | 210 / 210 |
| Stationary activity/count rows | 336 / 336 |
| Numeric/status checks | 2,934 / 2,934 pass |
| Explicit domain refusals | 20 / 20 pass |
| Risk boundary trace rows | 6; no two-sided derivative claimed |
| Stored negative-control rows | 105; all six configuration/type gates pass |
| Exceptions / failed checks | 0 / 0 |
| Original qualification wall time | 20.455919 s |
| Independent saved-evidence audit wall time | 0.070543 s |

The cost derivatives use different contracts correctly. Stationary cost
includes the renewal denominator; current-only cost fixes `Q_next` and omits
it. The risk derivative has distinct active and immediate-intervention formulas.
The stationary activity chain differentiates both the initial gap and every
reset gap. The negative controls expose exactly these two omissions:

| Configuration | Wrong stationary factor in current-only derivative | Omitted reset-gap chain |
|---|---:|---:|
| Short | 0.003594876 normalized discrepancy | 0.111646109 |
| Baseline | 0.004728647 | 0.064335771 |
| Long | 0.006932878 | 0.041875201 |

The preregistered lower bounds were respectively 0.001 and 0.0001. These
controls therefore have a measured separating effect in every configuration.

## Error sizes and limits

| Quantity | Largest recorded error |
|---|---:|
| Inverse log threshold | 4.477004e-14 absolute |
| Physical boundary | 4.421348e-14 normalized |
| Inverse residual | 2.693653e-12 normalized |
| Value/stop value | 3.077882e-12 normalized |
| Independent matching/smooth fit | 1.277162e-10 absolute/normalized |
| Cost/continuation derivative family | 3.386202e-13 normalized |
| Risk/count output | 3.386202e-13 normalized |
| Activity density/count | 1.588758e-12 normalized |
| Activity cost derivative | 7.338955e-13 normalized |

The matching maximum is the short configuration's independent smooth-fit
residual at the target threshold 0.003: approximately `-1.277162e-10`.
It is below the fixed gate; it is not machine zero.

Passing normalized and floor-qualified relative gates does not guarantee
uniform relative accuracy near zero. For the baseline stationary matched-cost
case, the candidate stop value is approximately `-3.815961e-13`, while the
80-digit reference is approximately `-1.124203e-16`. The absolute discrepancy
is about `3.814837e-13`, but relative error is about **3,393.37**. That reference
was below the preregistered `1e-7` value floor, so the extra relative gate did
not apply. The corresponding near-zero inverse threshold has the same relative
conditioning limitation. These observations remain in the full result and in
the independent audit; neither was dropped or reclassified after execution.

For values above the fixed floor, the maximum gated value relative error is
6.231164e-9. The maximum gated gradient relative error is 2.486514e-12 and the
maximum gated activity-gradient relative error is 5.775153e-12. Those are
finite-roster observations, not guarantees outside this local domain.

## Scope retained

The API numerically qualifies cost inversion and the declared cost/continuation
derivatives with financial parameters held fixed. It deliberately refuses
costs outside a small fixed bracket, activity from nonpositive initial gap,
current-only future activity and excessive generation counts. It does not
qualify the entire `0<K<Kmax` branch, the no-intervention phase, financial
parameter gradients, input streams that vary during an episode, or a learned
coupled encoder. The returned state derivative `value_x` was checked by source
algebra in the pre-review; the new state-grid numeric gates target the specified
cost/continuation derivatives and do not separately qualify that extra output.

This result closes the specific implementation-and-qualification gap for the
declared local external-cost boundary interface. It leaves the mathematical
state risk kink and global cost-boundary kink intact. The full model has not
become globally C1 merely because the finite local tests passed.
