# Complete F32 numeric-bank admission to native HIA

This module admits the frozen 64-hypothesis, 896-F32 numeric bank to the actual local HIA `regime_q30_step` kernel with explicitly zero redraw. It has its own archive-bound state schema and runtime identity. It does not alter or inherit the earlier 106-call qualification.

The implementation consumes every prior, transition, emission, and readout word. Transitions/emissions must have canonical symmetric exact-Q16 coefficients, the hazard is at most one half, and the readout must be the canonical plus/minus sum. Every positive F32 prior entry contributes to one exact rational normalization before Q30 flooring. The admission record exposes all normalized fractions, integer words, residuals, and any positive prior entries rounded to zero.

## Completed finite qualification

Evidence is in `evidence/numeric-bank-native-run01`. Its protocol was written before the first native call, including complete candidate/fixture identities, source hashes, observations, numerical gates and the earlier qualification manifest.

| Item | Actual result |
|---|---|
| Frozen candidate | `dyadic_static_spike.npz`, SHA `377d21750d76ea04e1ac6e82856f2210d4d58d8ae8d402005fd8d161df71d278` |
| Complete model identity | `ecd42dad76d0127df1bbaf4de5ffc53c93fde481a3dc71e5b6ddcf20a0c6605a` |
| Complete 896-F32 identity | `3daf9dbfc9619ded705926d274b54887919a0395dd453db27c931e5780a37650` |
| Owned native calls | 81: 64 candidate steps, 16 asymmetric-prior fixture steps, 1 cold continuation |
| Independent Fraction integer mismatches | 0 |
| Largest F64 component discrepancy | `1.5771608206094356e-6`, gate `2e-6` |
| Largest F64 L1 discrepancy | `1.4225034530809595e-5`, gate `3e-5` |
| Largest canonical-readout discrepancy | `3.0048252557257626e-6`, gate `1e-5` |
| Largest Q30 mass deficit | 71 units, allowed maximum 127 for K=64 |
| Sign disagreements in the declared sequences | 0 |
| Model/archive/config/runtime rejections before invocation | 6 |
| Admission/state unit tests | 5 passed; raw logs retained |
| Native source SHA | `2fc92207795454483acd47a00f98c1c401515359ba74adb6d7116136a26e1ec5` |
| Main and cold native image SHA | `d0287a3fe8045bd93b15839fce40674ebc1dc4cdcc2c7e1f58e370bc0cafeb04` |
| New bound runtime identity | `059a0c9dcbcf2069b69d2dd8415389b2c618428146e0126316f208bcdb98e132` |
| Protocol SHA | `fa76fd5f531449869d2ea9ae43a5b939c0a7fbfefa153a827c01248d3a65539e` |
| Previous qualification | Full declared source/evidence manifest unchanged |

The 81 count covers owned-lease invocations. The small installation admission workloads are separately retained in each build receipt; they are not included in that count. Both main and cold owned leases were closed with no active or blocked entries.

The actual route was a local Python-hosted HIAAgentService emitting and executing x86_64 machine code from Hepta source pin `4959d90065628ef211531e7272e74d4f980d11b3`. There is no Python numerical-update fallback. The independent Python Fraction routine is an oracle. Host decoding and summation produce the canonical readout report from returned integer state.

Elapsed wall time was 49.56 seconds including two builds, admission, invocation journals and process startup. This is not a kernel speed measurement or a GPU/NPU result. The run used zero scientific task samples, zero gradient/optimizer steps, and no production model adoption.

## Reproduce from a complete checkpoint

Run the following from the recovered repository root, using fresh output/work directories:

```bash
python -B -m tools.hcsn.numeric_bank_native_20261231.qualify \
  --hepta-root /path/to/Hepta-at-4959d90065628ef211531e7272e74d4f980d11b3 \
  --weights evidence/dyadic-spike-frozen/dyadic_static_spike.npz \
  --output evidence/numeric-bank-native-new-run \
  --work /tmp/hcsn-numeric-bank-native-new-run
```

The complete checkpoint retains the prior native source/evidence as well, because the protocol explicitly verifies that its 106-call record remains unchanged and exercises a real old checkpoint rejection.

The admitted floating model and the finite integer machine are distinct numerical objects. Arbitrarily small positive priors can become zero under Q30 flooring, and zero redraw cannot revive an extinct hypothesis. The finite results above do not imply an all-horizon error bound. The Chinese ABI/numerics note supplies a local same-input error bound and a positive-normalizer induction, with those limits explicit. Scientific quality evaluation remains on the F64 log-state model. This is not a completed general Foundation Model, full HCSN Temporal integration, multimodal organ, device operator or autonomous RSI system.
