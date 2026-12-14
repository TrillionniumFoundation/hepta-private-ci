# Original frozen neural result review

Result SHA-256: `4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138`. Executable: `9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804`.

The six runs completed on Tesla T4 in 28.7536 seconds (PyTorch 2.14.1+cu130). Both cores have 11,512 generator parameters and the original critic has 1,661 parameters. This is a small synthetic reconstruction/control experiment.

## Main negative result

All six validation-selected best fixed paths are empty. Across both modes and all three seeds, all 384 IID feedback requests immediately STOP. Their output quality equals the no-refinement baseline, but the extra critic costs 1,632 MACs, a 15.74% increase over 10,368 baseline MACs. Its net-value loss is approximately 0.00089005, exactly the accounting penalty for that extra call.

On OOD, only two of 192 Hepta cases refine one image branch (seed37); all other Hepta and ordinary cases immediately STOP. Feedback loses to validation-selected fixed in all three seeds for both cores. IID gains over equal rotation therefore reflect avoidance of harmful refinements; they do not establish value beyond the strong static baseline.

| Core | Split | Fixed net | Feedback net | Feedback minus fixed |
|---|---|---:|---:|---:|
| hepta | test | 0.58907014 | 0.58818009 | -0.00089006 |
| hepta | ood | 0.52366598 | 0.52280480 | -0.00086119 |
| ordinary | test | 0.58811047 | 0.58722045 | -0.00089002 |
| ordinary | ood | 0.52210108 | 0.52121105 | -0.00089004 |

## Core ablation

Hepta minus ordinary feedback net differences in seed order 11,23,37:

- IID: +0.00253564, -0.00076741, +0.00111067; mean +0.00095963.
- OOD: -0.00254720, +0.00550121, +0.00182724; mean +0.00159375.

The signs differ by seed. Three seeds and four OOD clean factor combinations cannot establish broad architecture superiority. No uncertainty claim should treat repeated noisy factor instances as independent semantic tasks.

## Accounting and interpretation

Independent verification covered 3,072 strategy/request entries: zero budget exceedances, zero trace-to-cost discrepancies and zero discrepancies against executed Linear forward-hook totals. The hard cap is dense MAC accounting only; it is not a full FLOP or latency bound.

The original critic distills privileged target-wise future-max labels. The objective is risk-neutral terminal joint utility minus a dense-MAC price, not entropic or recursive NDU. Generator training uses averaged normalized reconstruction losses. Oracle results use target information unavailable online; their higher values do not prove an achievable deployable improvement.

Serial latency consists of three repetitions of one request, not p95. The first Hepta training measurement is much longer than later ones; setup, kernel warmup and execution-order effects were not isolated. These short observations do not support a broad hardware speed claim.

The separately frozen causal matched-control experiment was declared before reading these results. No executable or hyperparameter was changed in response to this outcome.
