# A4. DINOv2 high-norm outlier tokens on ADE20K (pure architecture)

A4 removes high-norm outlier patch tokens from DINOv2 ViT-g/14 features on ADE20K, following the idea of test-time registers. It uses 32 calibration and 64 held-out images, FP32 and batch size 8, with a norm threshold of 150. A patch passes when high-norm patches fall by at least 90 percent, overall mIoU strictly improves, and mIoU on the original normal patches drops by at most 0.005.

## Files

- `task.py` wraps the accepted batched adapter and keeps raw patch predictions and norms for scoring.
- `prepare_a4_inputs.py` and `prepare_payload.py` rebuild the calibration and evaluation inputs.
- `score.py` recomputes the metrics from the original and candidate outputs on the same device.

## Status

This folder holds the task interface prepared for this release from the adapter used for the paper. It has not been rerun end to end in this form. The task data are not redistributed. The preparation scripts download or rebuild them from the original sources, and `ids.json` (where present) pins the calibration and evaluation items. Editors get 100 counted forward calls and 900 seconds per two-stage configuration, as in the paper.
