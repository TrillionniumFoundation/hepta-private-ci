# Independent runtime review: three defects reproduced and closed

The targeted rerun passed for `runtime.py` SHA-256
`f71a83f5652c8f44ca300deee3ddf84d405d2db791e20c9fcc9bd83d3fe22fe2`.
The previously reviewed revision was
`2d9ec4abfe7312108ef4347a82b647f3c70eeedd5139be50722b7cd53a078049`.
The reviewer did not edit the runtime. The original defects and observations
remain in `review_v1.md` and `review_v1.json`; `review_v2.json` records the
corrected implementation's actual targeted observations.

| Defect | Previous observation | Corrected observation |
|---|---|---|
| Mixed Python bool/float feature list | Boolean identity was lost during array coercion; invalid input reached inference and advanced revision | Original input validation rejects it, model calls remain zero, and state/revision/steps remain unchanged |
| Boolean snapshot generation | JSON false was accepted as equal to integer generation 0 | Strict integer generation validation rejects it before any state commit |
| File changes between checksum and decoding | Restore decoded overwritten boundary 0.875 despite a manifest pinning 0.25 | Restore hashes one bounded immutable bytes payload and decodes that same BytesIO; even after an observed in-place overwrite to 0.875, restored boundary remains the pinned 0.25 |

Reproduce only these three checks from the repository root:

```sh
python research/hcsn_direct_programmed_20261227/runtime_review/review_regressions.py
```

The script exercises the actual `StemSession` methods using numerical-free
stand-ins. It uses no Torch, real model weights, GPU inference or fitting.
The third check deliberately changes the file immediately before decoding,
verifies that the disk bytes and checksum really changed, and verifies that
the checked immutable payload is still the one restored. The script also
requires that the runtime source hash remain unchanged during the checks.

These results close the three reported wrapper defects. They are separate
from the root task's actual three-scale GPU roundtrip qualification. The API
remains an isolated explicit-feature research adapter with no CellOwner,
production adoption or effect authority. This targeted rerun is not a blanket
claim about concurrency, arbitrary runtime environments or production security.
