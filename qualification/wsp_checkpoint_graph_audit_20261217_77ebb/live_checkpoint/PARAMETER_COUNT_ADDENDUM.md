# Base tensor scalar count versus model parameters

Date: 2026-12-17. This addendum corrects the naming of one count in the frozen live checkpoint report and `LIVE_ADAPTER_COMPARISON_v2.json`; it changes no checkpoint bytes or scientific result.

The base safetensors header contains **170 named tensors and 321,908,998 tensor scalar elements**. The frozen JSON field `parameter_count: 321908998` and the report's matching “参数” wording must be read as this header-derived tensor scalar total, not a measured `named_parameters()` count.

The header includes a tensor named `temperature`, dtype `F32`, shape `[3]`, data offsets `[0, 12]`. A read-only inspection of the actual installed Laya package on Pocket4 found:

```python
self.register_buffer("temperature", torch.ones(3))
```

This is line 596 of `/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202/lib/python3.14/site-packages/laya/common.py`. The file is 49,542 bytes, SHA-256 `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f`. The declaration uses the default persistent-buffer behavior; it does not create three `nn.Parameter` objects. Read-only receipt: Mac durable process `1a2844ee00d-774e-22f6`, request digest `65fbd9784f8d15f75a27fa630e82980dca67c0290339b2806de3b1b2fdd169d7`.

| Quantity | Value | Measurement scope |
|---|---:|---|
| Safetensors named tensors | 170 | Actual base file header |
| Safetensors tensor scalar elements | 321,908,998 | Sum of all header shapes, including buffers |
| Persistent `temperature` buffer scalar elements | 3 | Actual header plus installed `register_buffer` source |
| Tensor scalar elements excluding that buffer | 321,908,995 | Exact subtraction; consistent with the model README parameter count |

We did not instantiate or load the full model and did not enumerate `named_parameters()` in the running process. Thus **321,908,995 is the header scalar total excluding the identified temperature buffer**, not a newly executed runtime parameter enumeration. The distinction avoids counting the calibration buffer as trainable model weights. Adapter parameter counts are separately measured from the small actual adapter files and are unaffected.

Base file SHA-256: `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204`.
Header SHA-256: `22ab94329063133fdd2944997b906bb6076d2cfd3e43eb05d7ea92187e9c3984`.
The original live evidence archive remains pinned separately. The source-cause follow-up archive will preserve the new installed-source receipt without rewriting that archive.
