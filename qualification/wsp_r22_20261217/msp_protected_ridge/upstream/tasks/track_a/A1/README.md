# A1. RemoteCLIP EuroSAT adaptation (pure weight)

A1 adapts RemoteCLIP (ViT-B-32) to EuroSAT land-cover classification with 16-shot closed-form adaptation in the style of Tip-Adapter, and checks that RSICD image-text retrieval is retained. A patch passes when EuroSAT accuracy improves by at least 10 percentage points and retrieval in each direction drops by at most 1 percentage point. The EuroSAT splits of A1 and A6 are disjoint.

## Files

- `task.py` loads the released checkpoint and the public calibration inputs and exposes the model to the editor.
- `stage_payload.py`, `prepare_formal.py` and `intake.py` rebuild the calibration and evaluation payloads.
- `score.py` recomputes classification and two-way retrieval from raw outputs, aligned by item id.

## Status

This folder holds the task interface prepared for this release from the adapter used for the paper. It has not been rerun end to end in this form. The task data are not redistributed. The preparation scripts download or rebuild them from the original sources, and `ids.json` (where present) pins the calibration and evaluation items. Editors get 100 counted forward calls and 900 seconds per two-stage configuration, as in the paper.
