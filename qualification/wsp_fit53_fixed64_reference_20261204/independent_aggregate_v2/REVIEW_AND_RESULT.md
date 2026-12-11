# Independent audit of the recovered fixed-64 evaluation

The second independent arithmetic audit passed **19,580 checks in 0.195294388 seconds** (0.19201102 CPU seconds). Its output is `output/RESULT.json`, SHA-256 `ed9b6ac2c6601acc238f9f4654faa92fd10556e6f8cf68025485bb30bb1c17eb`; plan `dd85cd83f72e717cda861ba645bcaf2496e9da2502399164e5033d838ab831cc`; execution receipt `eb870da650593e6ee63da62ad8289b23c1a676d533f1bf414e6faf48b3b001f4`.

It verified the recovered source seal, all eight actual model file identities, reference/protocol/history identities, 64 public schedules and logged mixed-radix/entropy arithmetic, 256 native call receipts, 512 model/world summaries, 576 exact paired value intervals, 18 simultaneous confidence intervals, and every aggregate negative/unresolved-state count. It did not import producer code, execute a model, invoke a native reader, fit parameters, draw new schedules, or write the producer directory. Remote raw response contents were not rehashed in this compact audit: their recorded sizes/digests were checked against the complete manifest. The separate producer readback audit covers those raw contents.

## Numerical findings

All mean values below compare against the recovered original trained model, not the historically derived Q baseline. They describe this existing 32+32 sample; the predeclared simultaneous population intervals remain wide and include zero.

| Fixed model | IID mean gain | OOD mean gain | IID independently negative states | OOD independently negative states |
|---|---:|---:|---:|---:|
| trained Q + compiled B | +0.002141763 | +0.026794126 | 1,157 / 14,886 | 619 / 14,381 |
| derived Q + trained B | +0.019642344 | +0.020844840 | 504 / 14,886 | 161 / 14,381 |
| derived Q + compiled B | −0.002882684 | +0.040811153 | 1,257 / 14,886 | 565 / 14,381 |
| compiled Q + trained B | −0.187997672 | −0.103087764 | 2,016 / 14,886 | 2,419 / 14,381 |
| compiled Q + compiled B | **−0.190416281** | **−0.101013305** | **2,531 / 14,886** | **2,687 / 14,381** |
| derived Q + gradient B | +0.013024299 | +0.034974802 | 907 / 14,886 | 348 / 14,381 |
| gradient Q + compiled B | −0.175384921 | −0.046052527 | 2,304 / 14,886 | 1,851 / 14,381 |

Combined compiled B/Q has a strictly negative root gain on 25 IID and 19 OOD worlds. The frozen direct-value subtraction statistics leave 3 and 8 roots unresolved respectively. The already-recorded coupled delta resolves these as nonnegative (including exact zeros), so its diagnostic counts are 25 negative / 7 nonnegative and 19 negative / 13 nonnegative. All 18 coupled-root contrast diagnostics have zero unresolved roots. This does **not** remove unresolved counterfactual states, and the frozen STATISTICS file is unchanged.

For combined B/Q the simultaneous intervals are IID [−1.9207376390, 1.5399050771] and OOD [−2.2182757920, 2.0162491829]. Thus neither a positive population benefit nor a negative population effect is certified at that prespecified confidence level. Individual negative worlds and states are nevertheless real counterexamples to universal preservation on this fixed evidence.

## Explicit arithmetic correction

The v1 independent audit failed because it required the producer's coupled Decimal100 root band to lie within the **unrounded exact** subtraction of its value-band endpoints. Twenty-four primary model/world bands extend by at most 9e−101 due to the producer's declared outward 100-digit subtraction. V2 independently implements that directed decimal quantization using integer division and exact fractions. It checks containment in that exact rounded envelope and intersection with the unrounded difference, without a tolerance. The v1 code, plan, failure receipt and stderr remain immutable in `../fixed64_aggregate_independent_v1/`. No producer data or scientific result was changed.

## Provenance and interpretation limits

The recovered records identify a 22:04:22 UTC design seal, a 22:06:50 execution freeze and a 22:07:21–22:08:13 evaluation. The actor initiating that original seal and run remains unknown to this audit. Hash-consistent records do not establish an externally authenticated entropy source or independent sampling initiation. The later review/design successor cannot be called the original prospective seal. The 512 unavailable historical schedules remain a disclosed uncertainty.

The same compiled B/Q candidate passed all-state comparison on the two old disclosed worlds under the **same independent reference law**, according to `runtime_wsp/reference-law-native/qualification/fit53-fixed-reference-20261204/evidence/ACTUAL_RESULT_V1.json`: root gains approximately +0.1277451214 and +0.5245301361. The new negative result therefore cannot be explained solely by replacing the learned environment law with the reference law. Finite-domain action compilation, exact margin feasibility and a nearly minimum L1 patch do not themselves imply preservation on unseen schedules. The matched gradient Q solution also has negative sample mean gains, despite satisfying the original action constraints; continued optimization of the old hinge is not an evidenced remedy.

These are fixed synthetic-reference policy values. They are not Q32 clipped NDU values, real trading returns, production admission, or a claim that a native NDU guard exists.
