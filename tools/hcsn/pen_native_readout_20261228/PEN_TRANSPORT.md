# Transporting the frozen Pen readout

This standalone experiment packages fixed HCSNPD01 bytes for a Cell test.
The selection service must supply the expected native SHA-256 digest as 32
bytes. Identity of the complete release and its environment, provenance,
activation, evaluation and consensus remain separate responsibilities.

Use Python 3.11 or newer. In this folder run both commands.

```sh
python3 -B -m unittest test_pen_transport
python3 -BO -m unittest test_pen_transport
```

## Layout

The 8-byte native magic is constant. The remaining bytes are little-endian
float32 parameters. The body carries 2,174 values including the feature
extractor and phase table. The head carries 480 class weights in original
row order followed by ten intercepts. The code does no tensor math or
model validation beyond identity, container layout and finite scalars.
Use the native scalar loader on the reassembled model before evaluation.

| File | Role | Bytes including header |
| --- | --- | ---: |
| base.safetensors | Base | 8776 |
| zz-head.safetensors | Adapter | 2032 |
| Whole model in one base.safetensors | Base | 10736 |

The two-file version costs 72 additional payload bytes on a cold read.
Once the exact body is available a complete head update saves 8,704 payload
bytes. Per-file requests, manifest lengths, connection setup, cache reads
and verification remain additional costs. When both files change, the
one-file representation has the smaller payload. The two-file layout and
the one-file layout need their own release plans.

```python
from pen_transport import Release, split

a = split(parent_bytes, parent_pin)
b = split(candidate_bytes, candidate_pin)
new_files = b.changed(a)
available = a.files() | new_files
reconstructed = Release(
    available["base.safetensors"], available["zz-head.safetensors"]
).restore(candidate_pin)
```

Retain the original version until a new version has been accepted under
its own policy. A complete local file comparison gives a transfer plan.
It provides no evidence about third-party storage or model quality.
