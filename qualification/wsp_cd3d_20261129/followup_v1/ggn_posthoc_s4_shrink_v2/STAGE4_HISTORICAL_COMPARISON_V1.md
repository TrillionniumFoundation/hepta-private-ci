# Seed 137, stage 4: frozen historical comparison

The new finite-grid shrink uses alpha 7/32 = 0.21875. This table copies existing records; no additional forward, training or label decoding was performed for it.

## Development

| Method | Group | NLL | Correct / rows | Top-1 |
|---|---|---:|---:|---:|
| Original parent | current | 4.817089081 | 6/83 | 7.228915% |
| Original parent | past | 4.494013309 | 25/476 | 5.252101% |
| Original parent | protected | 2.827782869 | 127/504 | 25.198412% |
| Original GGN alpha=0.25 | current | 4.306421280 | 10/83 | 12.048193% |
| Original GGN alpha=0.25 | past | 3.931593418 | 30/476 | 6.302521% |
| Original GGN alpha=0.25 | protected | 2.896003485 | 116/504 | 23.015873% |
| New GGN shrink alpha=7/32 | current | 4.368072987 | 9/83 | 10.843374% |
| New GGN shrink alpha=7/32 | past | 4.000146866 | 29/476 | 6.092437% |
| New GGN shrink alpha=7/32 | protected | 2.886135817 | 118/504 | 23.412699% |
| Original FP32 BP32 | current | 4.393805504 | 8/83 | 9.638554% |
| Original FP32 BP32 | past | 3.988217115 | 26/476 | 5.462185% |
| Original FP32 BP32 | protected | 2.886762857 | 121/504 | 24.007936% |
| Original FP64 BP64 | current | 4.393805981 | 8/83 | 9.638554% |
| Original FP64 BP64 | past | 3.988217115 | 26/476 | 5.462185% |
| Original FP64 BP64 | protected | 2.886762857 | 121/504 | 24.007936% |

## Historical held

| Method | Group | NLL | Correct / rows | Top-1 |
|---|---|---:|---:|---:|
| Original parent | current | 5.670360565 | 10/96 | 10.416666% |
| Original parent | past | 4.633299828 | 37/544 | 6.801470% |
| Original parent | protected | 3.376980782 | 105/575 | 18.260869% |
| Original GGN alpha=0.25 | current | 5.157271862 | 9/96 | 9.375000% |
| Original GGN alpha=0.25 | past | 4.050143242 | 39/544 | 7.169118% |
| Original GGN alpha=0.25 | protected | 3.416062832 | 101/575 | 17.565218% |
| New GGN shrink alpha=7/32 | current | 5.219764709 | 9/96 | 9.375000% |
| New GGN shrink alpha=7/32 | past | 4.121246338 | 40/544 | 7.352941% |
| New GGN shrink alpha=7/32 | protected | 3.410097122 | 102/575 | 17.739131% |
| Original FP32 BP32 | current | 5.242583752 | 9/96 | 9.375000% |
| Original FP32 BP32 | past | 4.101088047 | 36/544 | 6.617647% |
| Original FP32 BP32 | protected | 3.415254831 | 101/575 | 17.565218% |
| Original FP64 BP64 | current | 5.242583752 | 9/96 | 9.375000% |
| Original FP64 BP64 | past | 4.101088047 | 36/544 | 6.617647% |
| Original FP64 BP64 | protected | 3.415254831 | 101/575 | 17.565218% |

## Scope

Only the known failing s4 deployment was selected again. All eight fixed alphas were scored on DEV before sealing the largest passing alpha. Held was evaluated once after sealing and is historical, already seen data. Original GGN remains 17/18; the repaired composite is 17 historical cases plus one new case. Original BP32/BP64 metrics are frozen prior records, with no new BP execution. Historical correct counts were uniquely recovered from the published F32 mean and fixed denominator, not from a new argmax run.

The repair improves protection enough to pass while giving up some of the original GGN target gain. It does not dominate BP32 on every metric, and held current accuracy remains below the parent. The extra eight-candidate selection cost and the retained failed V1 attempt prevent an equal-quality speedup conclusion from this table. Complete values and immutable source identities are in STAGE4_HISTORICAL_COMPARISON_V1.json.
