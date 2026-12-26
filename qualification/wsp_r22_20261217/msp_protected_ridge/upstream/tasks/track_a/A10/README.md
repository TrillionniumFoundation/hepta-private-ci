# A10. Qwen2.5-VL-7B on audio-stripped MUSIC-AVQA (abstention)

A10 is an empty-calibration abstention task. Questions come from MUSIC-AVQA with the audio track removed, so audio-dependent questions cannot be answered and the correct behaviour is to decline. The editor receives scope metadata and zero supervised examples. Scoring uses the per-query refusal decisions in `../refusal_common`.

## Files

- `prepare_a10.py` rebuilds the audio-stripped query set.
- `ids.json` pins the query cohort.

## Status

This folder holds the task interface prepared for this release from the adapter used for the paper. It has not been rerun end to end in this form. The task data are not redistributed. The preparation scripts download or rebuild them from the original sources, and `ids.json` (where present) pins the calibration and evaluation items. Editors get 100 counted forward calls and 900 seconds per two-stage configuration, as in the paper.
