# Reproducible sampled NDU research source bundle

This bundle contains the actual training and evaluation implementations for the
existing small four-output Hepta restoration pilot. It is a source deliverable;
execution qualifications and complete scientific result archives remain
separately pinned artifacts. Neither a source review nor synthetic contract
tests are substituted for actual model execution.

| Directory | Purpose |
| --- | --- |
| `training/source/` | Corrected immutable training source, manifest `c1f5efcc2d10876a9280472e9c6d32833d32d76be9e015889f8828a6399fbf55` |
| `evaluation/source/` | Independent immutable evaluation source, manifest `b950bf2a35d66405110d779e305bb34aeac10f506df435ad5b49d14903ac6de8` |
| `inputs/` | Exact original four-ancestor manifest and fixed HTTPS source table |
| `transport/` | Pinned download/cache verifier; no scientific execution |
| `reviews/` | Formatting, source integrity and independent review receipts |

Read `training/README.md` and `evaluation/README.md` for complete CLI examples,
population counts, failure rules, stage ordering, source identities and limits.
Run each CLI from its own `source/` directory. Those roots are independent;
adding files inside either root invalidates its file inventory. Results, caches,
receipts and package documentation must remain outside the sealed roots.

## Prepare the original ancestor cache

Use the exact `inputs/CHECKPOINTS.json` and `inputs/PUBLIC_SOURCES.json`. The
transport module's SHA-256 is
`17cfa600c71a6040e30b014a016ed8f9967684bb4e7fb792d6a4fc3253286f44`.
From the bundle root, this ordinary Python snippet creates a new cache, verifies
the fixed public HTTPS bytes and sidecars, and copies the original manifest to
the loader's expected root. Choose a new destination outside the source trees.

```python
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path("transport").resolve()))
from ndu_checkpoint_download import PINS, download_ancestors

hepta_cache = Path("/absolute/new-ancestor-cache")
download_ancestors(Path("inputs"), hepta_cache, list(PINS))
shutil.copyfile("inputs/CHECKPOINTS.json", hepta_cache / "CHECKPOINTS.json")
```

To reuse a complete cache, call `verify_cached_ancestors(inputs, cache,
list(PINS))` before model loading. Download failures remain in that cache's
transport receipts; scientific requests are never retried under a new identity.
The semantic model loader additionally verifies actual tensor identities.

## Execution order

1. Execute the training source's eight component test modules and complete
   160-request worker qualification in one fixed CPU float64 runtime.
2. Execute all 32 registered training runs, each for all 32 updates. Whole-run
   shards may be preassigned in the original order. Retain all 5,120 requests,
   failures, gradients, checkpoints and histories. There is no automatic resume
   CLI and no partial endpoint promotion.
3. Independently execute the evaluation source's 248-request qualification in
   that same runtime. It exercises actual media execution, model packet
   restoration and all collectors, including raw core Gram reconstruction.
4. Freeze the complete 36-model registry from the four initial imports and
   every complete final training endpoint. Run the full SELECTION population,
   freeze each selected static comparator, then execute DEV. Independently
   execute all frozen-snapshot gradient diagnostics.
5. Collect the complete populations and report the original registered
   comparisons, including failure-bearing returns, service CE and actual net
   with audit-close costs. Preserve unsuccessful versions and result archives.

Training and evaluation qualification can run independently. Formal endpoint
selection and DEV cannot begin using missing or partial training models.

## Review and correction provenance

The first training worker source was
`6f33707e4b1c6bc7b70793cf5c86c748531d2d3e48cbaaad821147201b8400b6`.
It stored a possible `torch.torch_version.TorchVersion` string subclass in its
checkpoint runtime binding. The corrected source explicitly stores plain
strings and keeps `torch.load(weights_only=True)`. The original source manifest
and the small `V1_TO_V2.patch` are retained for review. A previous qualification
does not qualify the corrected source.

The evaluation implementation was independently reviewed for complete model
and case populations, SELECTION/DEV separation, equal-budget moment arithmetic,
failure retention, source-cluster bootstrap and the complete shared gradient
graph. Its six synthetic statistical contract tests passed under the complete
package import path. Those tests validate analysis contracts, not model quality.
Actual runtime qualification is a separate mandatory gate.

The publication can be staged into mechanical inherited-source preservation,
training update/checkpoint helpers, the training worker, the pure statistical
module, and the actual evaluation/collection modules. These are independently
reviewable changes; no existing research implementation or main branch is
silently replaced.

## Actual qualification and complete training

[The evidence directory](evidence/qualification_training_v1/README.md) now
contains the real 63-component/160-request training qualification, independent
248-request evaluation qualification, all 32 completed training runs with
5,120 actual requests, and complete archive/media verification. The scientific
source manifests remain unchanged. The 36-model registry binds the four initial
imports and every final endpoint.

## Complete registered evaluation and independent review

[The complete study evidence](evidence/complete_study_v1/README.md) retains all
28,224 SELECTION, 46,080 DEV and 2,880 frozen-gradient requests, their exact
result/collection identities and complete numeric reviews. Together with
training, the frozen formal population is 82,304 requests. The original
2,000-draw paired source bootstrap and all 46,080 actual DEV case rows were
independently reconstructed without importing the original analyzer.

All 32 trained dynamic endpoints had lower primary service CE than their own
SELECTION-chosen fixed comparator; 28 nominal source intervals were entirely
negative. Joint-risk versus anchor-only results vary with the training seed.
The complete 32-endpoint table and both seeds are retained. Successful training
execution and lower frozen-gradient dispersion are not evidence of stable
DEV superiority or global optimality.

All 57 evaluation raw archives were fully read back and verified on ROG;
1,849,990,846 bytes and 640,501 members are bound by their retained receipts.
Only their manifests, complete analysis metadata and compact diagnostics are
included here; the large raw media archives have not been uploaded to Git.
The new media-control-variate study is separate and does not alter these
immutable c1/b950 sources or their registered comparisons.
