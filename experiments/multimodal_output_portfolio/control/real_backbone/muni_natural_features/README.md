# Frozen natural-image feature pilot

This directory restores the exact source files already staged in the original native task at `muni-natural-quality-v2/sources`. All eighteen files were recovered by their original Git blob and full byte/SHA identities. The 2026-12-17 materialization parsed Python syntax only; it did not import Torch or execute the scientific plan.

The former repository path retained the v2 runner candidate and recovery audits under [muni_natural_quality/audit](../muni_natural_quality/audit/). This working source set makes the existing pilot directly reviewable without extracting source text from those audit archives. No original file is silently replaced and no model weights enter Git.

## Fixed scientific question

Eight fixed natural images pass through the exact CLIP ViT-L/14 visual class and weights, then the original MUNI image encoder and flow decoder. The complete plan has 36 batch runs: three fixed noise seeds, posterior mean or sampled context, matched or cyclically shifted context, and 1/7/25 Euler steps. It preserves all outcomes, including unfavorable results.

The declared dense operation total is 1,083,095,433,216 mathematical MAC including the CLIP forward and gallery products. Actual calls and shapes must match. This number is not hardware throughput and excludes separately timed non-MAC work.

The targets are available input image features, so identity-copy is an attainable ceiling. This is a descriptive feature-generation mechanism pilot; it does not test pixel generation, held-out population generalization or NDU-controlled natural multimodal training.

## Source and execution identities

- [PROTOCOL.md](PROTOCOL.md) is the original 331-line scientific contract.
- [run_quality.py](run_quality.py) is the exact v2 source `d2a7a385eaf417c589adf3a409b2e927ae3f52fa`, SHA-256 `95d20d3bd4fe4cba7f57fdfcf202137037de87b336c7bdbac69eaa7f51faf804`. It records actual CLIP-forward completion and checks shared paired inputs before/after every plan.
- [preflight.json](preflight.json) is the unchanged historical preflight. Its runner identity is the original v1 source; it is not mislabelled as a v2 execution receipt.
- [source_stage_original.json](recovery_20261217/source_stage_original.json) records the original v2 staging and preservation of v1, with no science observed.
- [materialization.json](recovery_20261217/materialization.json) independently binds all restored bytes and parses the current v2 sources without importing them.
- The pinned upstream CLIP files retain their complete MIT license in [CLIP_LICENSE](upstream/CLIP_LICENSE).

The current continuation reuses the prospectively chosen CPU reference route: one CPU thread, native CLIP construction followed by float32 CPU conversion, MUNI float32, 4 GiB MemoryMax, 300 seconds source and 360 seconds outer execution. The original normal Colab exact-large-file admission was unavailable under its inspected contract; this is not a claim about all providers or all Kaggle configurations.

The exact remote config and route evidence are retained under [recovery_20261217](recovery_20261217/). The existing successful MUNI inventory is reused. A separately supervised checkpoint transport recovery is still required before admission; current state is recorded in [the asset audit](../muni_natural_quality/audit/clip_recovery_20261217/RANGE_RECOVERY_PROTOCOL.md).

## Dependency order

A fresh `admit_quality.py --config ... --output ...` must verify the complete fixed assets, original upstream code, all eight image decodes, installed packages, available memory and the new output path. Only a complete admission can authorize `run_quality.py --admission ... --output ...` under its unchanged resource contract.

At this materialization, the continuation has no new natural feature result. A transport completion is not a scientific completion, and an incomplete subset of the 36 plans is retained as incomplete. The current owner is the parent research task; archived acquisition documents preserve their historical owner and request identifiers.
