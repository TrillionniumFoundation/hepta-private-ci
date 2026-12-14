# Read-only diagnosis of requested T4 versus unavailable CUDA

The public v2 failure receipt records requested accelerator `T4`, terminal state `ERROR`, zero neural runs, and `RuntimeError: CUDA required but unavailable`. The frozen refit source stopped before training after 0.015 seconds; there was no CPU fallback. An available quota or accepted request therefore did not prove a working CUDA environment.

## Source finding

The deployed `batch-private-inputs-nbm-20261204-create-ref-v1` release was read without modification:

| Source | Bytes | SHA-256 |
| --- | ---: | --- |
| `kaggle_create_only.py` | 19,000 | `cf47a57c22447a2b018d9613dc4b52a6b7bfa30eb76a6a0f930a8d5a11f7d5d1` |
| `kaggle_jobs.py` | 66,760 | `5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef` |

The standard launcher selects `CreateOnlyKaggleAdapter`. Its submit implementation sets `enable_gpu` true for an accelerator string that is neither `cpu` nor prefixed by `tpu`, then assigns that input string directly to `machine_shape`. There is no `T4` to `NvidiaTeslaT4` normalization in this path. The values are passed unchanged to `transport.call('submit', values, mutation=True)`; the inspected SDK serialization logic also has no such normalization.

Given `accelerator='T4'`, this source path constructs `enable_gpu=true` and `machine_shape='T4'`. The adapter additionally pins a GPU container image, which alone cannot establish a GPU allocation or usable CUDA runtime.

## Official provider contract

Kaggle's official [kernel metadata documentation](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels_metadata.md) identifies `NvidiaTeslaT4` as the `machine_shape` for GPU T4 ×2. Its [kernel commands documentation](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels.md) uses the same identifier for `--accelerator`. A maintainer response dated September 17, 2026 in [Kaggle issue 1196](https://github.com/Kaggle/kaggle-cli/issues/1196) confirms that mapping.

This is a concrete source-level normalization gap between the router's generic hardware intent and the documented provider identifier.

## Limits and handling

The review did not obtain the failed request's complete wire payload, actual machine metadata, `nvidia-smi`, CUDA driver state, or PyTorch build metadata. The gap is a supported implementation finding and plausible explanation, not a proven unique cause. Image/runtime problems and provider behavior remain possible.

No deployment, quota gate, credential, lease, notebook, or request was changed or submitted by this review. The frozen scientific method is unchanged. Future adapter work must distinguish requested hardware, provider-confirmed allocation, and in-process CUDA verification. Only the last stage establishes GPU execution of this experiment.
