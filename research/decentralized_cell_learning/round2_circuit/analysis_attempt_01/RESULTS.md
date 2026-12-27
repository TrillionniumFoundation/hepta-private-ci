# Physical Circuit: observed results

This report is generated from retained native outputs.

| Arm | Correct / 2,318 | Accuracy | Median process ms | CPU ms | Router / child calls per query |
| --- | ---: | ---: | ---: | ---: | --- |
| pooled | 530 | 22.865% | 138.911 | 124.768 | 0 / 4 |
| fixed | 530 | 22.865% | 123.958 | 118.855 | 0 / 4 |
| random | 378 | 16.307% | 248.168 | 237.009 | 0 / 4 |
| dense_mean | 470 | 20.276% | 380.874 | 350.620 | 0 / 20 |
| learned_lazy | 512 | 22.088% | 511.869 | 491.854 | 4 / 4 |
| learned_eager | 512 | 22.088% | 841.579 | 756.936 | 4 / 20 |

Development-only adoption: **pooled**.
Label-aware expert correctness ceiling: 899/2318, not a deployable router.

Every native score in all 36 executions equals the independent Python-integer reference; all lazy/eager selected outputs and action digests match exactly. All original-source clusters and language breakdowns are retained in RESULTS.json and per_source.csv.
