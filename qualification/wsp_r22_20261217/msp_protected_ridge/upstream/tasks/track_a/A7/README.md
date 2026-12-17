# A7. CLIP ViT-L/14 long-caption retrieval (pure architecture)

A7 evaluates CLIP ViT-L/14 retrieval on 5,000 long-description DOCCI pairs, calibrated on 50 Urban1K pairs, and checks retention on 128 COCO images with 640 short captions. It adapts the positional stretching of Long-CLIP. A patch passes when image-to-text and text-to-image retrieval both strictly improve and the COCO image and text embeddings stay exactly unchanged.

## Files

- `task.py` returns the native CLIP model with a shared counting point on both encoders.
- `prepare_a7_docci.py` and `stage_payload.py` rebuild the DOCCI, Urban1K and COCO inputs.
- `score.py` recomputes both retrieval directions and the COCO retention check.

## Status

This folder holds the task interface prepared for this release from the adapter used for the paper. It has not been rerun end to end in this form. The task data are not redistributed. The preparation scripts download or rebuild them from the original sources, and `ids.json` (where present) pins the calibration and evaluation items. Editors get 100 counted forward calls and 900 seconds per two-stage configuration, as in the paper.
