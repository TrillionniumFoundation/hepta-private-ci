# A6. SatMAE++ on 13-band EuroSAT (joint)

A6 evaluates the RGB deployment wrapper of SatMAE++ (fMoW-RGB release) on 13-band EuroSAT. The 10-class readout is rebuilt in every cold stage from the same 160 calibration images, and evaluation uses 320 official test images. A patch passes when it beats both the original model and the best single-mechanism patch by at least 2 percentage points while keeping RGB-only outputs exactly unchanged.

## Files

- `task.py` provides the loaders, backbone and prediction interface used by the cold worker.
- `prepare_panel.py`, `prepare_official_test.py`, `prepare_torchgeo_once.py` and `prepare_payload.py` rebuild the inputs.
- `score.py` recomputes accuracy and the RGB retention check by item id.

## Status

This folder holds the task interface prepared for this release from the adapter used for the paper. It has not been rerun end to end in this form. The task data are not redistributed. The preparation scripts download or rebuild them from the original sources, and `ids.json` (where present) pins the calibration and evaluation items. Editors get 100 counted forward calls and 900 seconds per two-stage configuration, as in the paper.
