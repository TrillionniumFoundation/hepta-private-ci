# CE moment boundary calibration — frozen v3 and actual Colab results

The mean-only v2 critic fixes the zero-risk value but still delays the optimal
action switch. This experiment fixes the exact zero-risk slope as well, using
the mean and variance of the same complete finite training law.

For fixed, risk-independent bounded outcomes,
\[
\mathrm{CE}_0(X)=E[X],\qquad
\left.\partial_\eta\mathrm{CE}_\eta(X)\right|_0=-\operatorname{Var}(X)/2.
\]
The v3 parameterization is
\[
q_a(\eta)=\mu_a-\eta v_a/2+
\beta_{a2}(\eta/2)^2+\beta_{a3}(\eta/2)^3.
\]
The complete derivation, risk-dependent-target qualifications, fixed-policy
multistep moments, and estimated-moment error bounds are in DERIVATION_ZH.md.

## Frozen execution

Source and protocol were published before the single scientific dispatch:

- Commit: 03c0f01d6ebd195be1efaf845d5ac9868e4b8a35.
- run_v3.py SHA-256: 043c5a631dc9b8560e681cbff322524aa9993bb4d50bb80ee1779aeea816f256.
- PROTOCOL.json SHA-256: 56479ef9049f54df64e61c8b7321113b59284fec291b47d2df9a957132bbb693.
- Provider: ordinary hepta-runtime Colab.
- Request: ndu-ce-moment-anchor-1786-v3-attempt1.
- Command: python run_v3.py --output results_v3.
- Four predeclared fits, two ridge values, one complete finite training law,
  unchanged Newton algorithm and evaluation grids.
- No sampling, warm starts, post-result tuning, package installation, or
  repeated scientific dispatch.

The mean controls reproduce v2 coefficient arrays exactly. The two moment arms
keep the full original eight-coefficient ridge objective, including the fixed
coefficient constant 2609 lambda / 512. Source/protocol hashes and independent
source review are retained separately from numerical results.

## Actual observations

| Parameterization | Ridge | 33-point maximum regret | 4097-point maximum regret | Dense wrong choices |
|---|---:|---:|---:|---:|
| Mean only | 1/64 | 0.2064085832896094 | 0.22383339395918594 | 328 |
| Mean and variance | 1/64 | 0 | 0.0035814361503293942 | 5 |
| Mean only | 1/256 | 0.03210063452056034 | 0.11162194766419609 | 159 |
| Mean and variance | 1/256 | 0 | 0.005014239067063127 | 7 |

All four fits completed and passed the declared numerical checks. All four
choose the correct risky action at zero risk and budget two. At budget one only
the safe action is feasible and regret is zero.

The original 33-point grid misses the remaining mistakes of both moment arms.
The dense grid locates wrong actions at eta in [0.166015625, 0.16796875] for
ridge 1/64 and [0.166015625, 0.1689453125] for ridge 1/256. These are observed
grid ranges, not the complete continuous error intervals.

The original full fitting objective **increases** relative to the mean controls
by 0.05620400394174141 and 0.01037262320381327. The weaker ridge produces larger
observed policy regret in the moment arm. These outcomes and all traces remain
in the delivery.

![Retained dense-grid regret and the remaining errors](CE_MOMENT_ANCHOR_REGRET.svg)

## Runtime and checks

The science process used 3.337432401 seconds wall time including imports,
2.756327 seconds user CPU, 0.053088 seconds system CPU, and a peak Linux RSS of
43,856 KiB. There were 24 Newton updates across four fits. The 512 MiB memory
limit was an address-space limit, not a measured RSS.

Python 3.13.18, NumPy 2.4.6, and mpmath 1.3.0 match the v2 version strings;
matching versions alone do not establish complete binary environment identity.
The normal resource lifecycle reached terminal success, collected the same
request, and released the resource.

The received ZIP contains 36 members and is 378,319 bytes:

17d1efd660beda4034340119a92b8b9be13928d1ab1d4616788cc4f93eb1a035

The independent delivery check verifies CRC/manifest/source bindings, ten
frozen source/protocol files, 78 trace records, and 98,328 saved GRID scalars
without importing the science modules, fitting, or sampling. The raw result
and production coefficients are in results_v3/. The public receipt and verifier
preserve the detailed environment and checks.

The high-precision gradient calculation is a numerical stationarity diagnostic.
It does not provide a proved gradient evaluation error bound. Therefore a
rigorous optimizer-distance bound would need the missing error allowance.
Separately, policy regret of the saved coefficients can be analyzed directly
over the entire risk interval without assuming that the fit is exactly optimal.

## Continuous risk review

An independent reviewer uses the retained IEEE coefficients as exact rational
numbers, isolates all polynomial comparison and derivative roots with Sturm
sequences, and evaluates the fixed true CE with outward rational bounds.
The existing 186-line v2 reviewer is unchanged.

| Moment fit | Exact real-score policy supremum regret interval |
|---|---|
| Ridge 1/64 | [0.00368919728364573108, 0.00368919728365615826] |
| Ridge 1/256 | [0.00515444979607001664, 0.00515444979608043862] |

The predicted switch intervals are [0.16804218074766197332,
0.16804218074766907876] and [0.16904090221017042949,
0.16904090221017753493]. The true positive switch remains approximately
0.1655298012833473. Both predictors therefore switch late.

Conditional binary64 supremum bounds are
[0.00368919727624239945, 0.00368919729105944917] and
[0.00515444978849320204, 0.00515444980365721251], with representable-input
lower-bound witnesses. Each moment comparison polynomial has an interior
derivative root; the analysis does not assume global monotonicity.

These continuous bounds establish positive policy loss, even though the
original 33 evaluation points all show zero. Their floating-point assumptions
and complete coefficient/root records are in independent/.

## Scope

This is a four-fit comparison on known complete terminal laws. It studies critic
parameterization and resulting control decisions; it does not train a natural
media backbone or establish independent content generalization.

For a general NDU driver, the boundary slope is determined by its linear
parameter-sensitivity BSDE. The negative half-variance identity applies to the
specified entropic, fixed-law case. A separate derivation is in
GENERAL_NDU_SENSITIVITY_ZH.md.
