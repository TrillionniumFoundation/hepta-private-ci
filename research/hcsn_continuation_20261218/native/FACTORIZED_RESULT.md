# Factorized transport: retained values and gradients, reduced allocated memory

The frozen factorized transport experiment passed all **133 records** on an
actual Colab Tesla T4. The result supports replacing the dense implementation
on the tested common accepted domain while preserving its FP64 values and
derivatives. The main measured benefit is reduced allocated memory. The
predefined paired timing ratios are close to one.

This is a comparison of two implementations of the same finite transport
map: two neurons, 128 quadrature nodes, horizons of 8 and 16 steps. It is
not a public-task learning result or an architecture-level comparison.

## Frozen identity and lifecycle

- Published source commit: `547c56d2c7dc2d6c64e9a1d0eb575b2e23eda048`.
- Source: `causal_network/factorized_run_v1/hcsn_factorized_job_v1.py`,
  82,699 bytes, SHA256
  `482044bb36371695ccca9ee0026c606c5ee507281edfd49488661d6d8cbba5be`.
- Embedded scientific payload SHA256:
  `553d33d6c42eb04bf520542d8d2958f671470d9607363fa5f9e8f43acf1b312a`.
- Cloud request: `hcsn-causal-factorized-t4-20261218-v1`.
- One scientific submission; one task-owned runtime release. Final official
  state is `COLLECTED`, with cloud execution stopped and release confirmed at
  `2026-12-19T02:12:55.346919+00:00`.
- Allocation cap: 600 seconds. Source scientific budget: 480 seconds.
  Reported scientific elapsed time: **39.398478198 seconds**.
- Environment: Tesla T4, 15,637,086,208 GPU bytes, Torch `2.14.1+cu130`,
  CUDA `13.0`, NumPy `2.4.6`, Python `3.13.18`, one CPU thread.

`factorized_controller_evidence_v1.json` preserves source staging, plan,
execute, and collection identities and durable terminal receipts. An
inspection during execution received `ACCOUNT_OR_REQUEST_BUSY`; the official
execute subsequently completed normally. Intermittent read connections were
retried against the original operator job IDs. Science was never replayed.

## Independent numerical qualification

`verify_factorized.py` rechecks the raw JSON/NPZ and the frozen payload
without Torch or another cloud execution. The exact expected record set is:

- 120 numerical records covering both dense and factorized backends on CPU
  and CUDA, full physical/controller/input gradients, batch checks, complete
  state and chunk composition, and warm-state leaf gradients.
- Seven domain rejection controls, including the exponent bound, invalid
  refractory grid, and invalid warm-state shape, dtype, finiteness, sign,
  and fixed padding.
- Six paired CUDA forward/backward timing and memory cases.

The verifier binds 88 saved expected arrays directly to the retained
independent oracle payload. The other numerical checks compare complete
chunk or warm-state behavior between the qualified implementations.
All raw numerical arrays are finite. Maximum absolute numerical gradient
error is **1.0880185641326534e-14**; maximum absolute numerical value error
is **3.9968028886505635e-15**.

This preserves gradients through both volatility parameters, the other
physical/controller coordinates, the input sequence, and every warm-state
leaf in the tested fixtures. The factorized exponent guard rejects values
outside its accepted range of 80; equivalence applies on the shared accepted
domain and does not erase that additional domain restriction.

## Paired time and memory observations

Each case has two warmups per backend and seven alternating-order paired
repeats. The time statistic below is `median(dense_time_i / factorized_time_i)`.
Each execution rebuilds the differentiable zero-drift kernel and parameter
views. The timing includes guarded forward and backward; transfers, setup,
garbage collection, and artifact serialization are outside the timed interval.

Memory values are medians of peak allocated bytes above the synchronized
per-arm baseline, converted to MiB. Absolute allocated peak and reserved
cache bytes remain available in the raw artifacts and recomputed JSON.

| Steps | Batch | Median paired dense/factorized time | Dense incremental peak MiB | Factorized incremental peak MiB | Incremental-memory ratio |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 1 | 0.9663 | 14.434 | 2.960 | 4.88 |
| 8 | 8 | 0.9801 | 83.751 | 4.161 | 20.13 |
| 8 | 32 | 1.0205 | 321.424 | 10.249 | 31.36 |
| 16 | 1 | 0.9957 | 29.734 | 3.120 | 9.53 |
| 16 | 8 | 1.0558 | 170.129 | 6.292 | 27.04 |
| 16 | 32 | 1.0239 | 651.482 | 18.309 | 35.58 |

At 16 steps and batch 32, incremental allocated peak falls from 683,128,832
to 19,198,464 bytes, a 97.19% reduction. Absolute allocated peak falls from
750,249,984 to 86,319,616 bytes. Reserved allocator cache is a separate
measurement and remained retained across paired arms. This experiment does
not measure process RSS or whole-device memory usage.

The paired time ratios span 0.9663–1.0558. This run does not establish a
substantial speed advantage. The memory reduction is the relevant measured
improvement to carry into the next frozen learning experiment.

## Retained artifacts

| Artifact | Bytes | SHA256 |
| --- | ---: | --- |
| `factorized_results.json` | 65,303 | 73039cd0d2852900f8484e8ddaed2cd992d2e95b6e41fac8d2908e69ff0a5057 |
| `factorized_arrays.npz` | 247,318 | 1d27708018fa150d3112e87b6f4f71f46abb5cc388c051c4e9621a1d04d56efd |
| `stdout.log` | 7,729 | d9266122f3ff858faa65a88672fd02296b9460d2a65381deddd31fe5e2ceb6e6 |
| `stderr.log` | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |

All four exact files are in `factorized_v1_artifacts/`. The official receipt
projection is `factorized_router_projection_v1.json`; verified lifecycle and
artifact identity are in `factorized_collection_v1.json`; independently
recomputed results are in `factorized_independent_recompute_v1.json`.

To recheck the saved experiment from the repository root:

```sh
python -B research/hcsn_continuation_20261218/native/verify_factorized.py
```
