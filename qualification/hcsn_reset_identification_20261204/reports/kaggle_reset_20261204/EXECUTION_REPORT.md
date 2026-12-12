# Kaggle reset-mixture execution and artifact receipt

Task: `hcsn-reset-mixture-20261204-v1`; account `qiqian`; kernel `149695046`, version `1`.
Original frozen launch: 12321 bytes, SHA256 `53512e15da6b83934ce686fe4bdad408a78882acd49dfce19670467e61b4899f`.
Requested T4, 900-second execution budget, private notebook, internet disabled. One submit, no account rotation, no CPU fallback.

## Actual execution

The returned task artifact reports Tesla T4, PyTorch 2.11.0+cu130, CUDA 13.0, two visible devices; the frozen code uses the default CUDA device. Its GPU squared-sum computation returns 22898104320, equal to the exact sum of squares of integers 0 through 4095. The entry wall time through writing the observation archive is 16.974856619 seconds. This includes preparation and all 24 small identification runs and is not a large-model training speed measurement.

All 24 candidates passed the producer's internal quality check. Independent scientific acceptance is separately recorded by the pre-sealed validator in `/tmp/hcsn_20261204/editing_literature/gpu_validation/CLOUD_VALIDATION.json`; the transport checks here are not a substitute for that analysis.

## Queue and lifecycle

- Provider submission acknowledgement: 2026-12-05 02:36:24 UTC (Dec 4, 21:36:24 America/New_York).
- Last observed QUEUED: 02:52:21 UTC.
- First observed COMPLETE: 02:54:34 UTC.
- Artifacts verified and retained, resources reconciled: 02:55:17 UTC.

Polling only brackets the transition; these observations do not identify exact queue exit or kernel start time. The approximately 18-minute acceptance-to-first-completion interval is distinct from the program's 16.975-second entry wall time.

Final router state `COLLECTED`, provider state `COMPLETE`, `compute_succeeded=true`, and lifecycle event `complete_and_resources_reconciled` establish the terminal lifecycle receipt. The router control lease is also zero, but it was zero while the provider was queued, so that field alone is not evidence that a GPU allocation ended. This task allocated no Colab runtime. No other jobs or resources were stopped.

## Exact retained outputs

| File | Bytes | SHA256 |
| --- | ---: | --- |
| result.json | 93335 | e1b47060984aed17fad8059face4624ce8a222bb8b8c2d5d3dcf75e454fd7ed7 |
| observations.npz | 451296 | eeb484be33aff34cd43c9bdeaa189bc11106f3d524a58c80f863f6894331548e |
| hepta-execution-manifest.json | 341 | ea5033119f7eb9ab87fd3f8144818d4256539dc16c75c84a1d34199193e5520f |
| stdout.log | 1571 | ab583ef8f0b14e3d8d47275c56e7cbc12d544b1fd80c4cbf181cae22ad3fb22d |

Original bytes reside under `artifacts/`. `artifact_file_info_receipts.json`, `artifact_chunk_receipts.json` and `artifact_transfer_verification.json` bind each byte range to an immutable remote version and independently verify every chunk and complete-file hash against the collection manifest.

The report retains the original CPU-only historical fullphase failures separately. This successful current route does not explain those failures retrospectively. Account token-introspection metadata has been excluded from publishable provider/quota observations; no credential values were copied.
