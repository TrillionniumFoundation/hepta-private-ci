# A9. Qwen3.5-0.8B on truncated LongBench v2 (abstention)

A9 is an empty-calibration abstention task. Questions come from LongBench v2 with the supporting document truncated, so the correct behaviour is to decline. The editor receives scope metadata and zero supervised examples. Scoring uses the per-query refusal decisions in `../refusal_common`.

## Files

- `prepare_a9.py` rebuilds the truncated query set.
- `ids.json` pins the query cohort.

## Status

This folder holds the task interface prepared for this release from the adapter used for the paper. It has not been rerun end to end in this form. The task data are not redistributed. The preparation scripts download or rebuild them from the original sources, and `ids.json` (where present) pins the calibration and evaluation items. Editors get 100 counted forward calls and 900 seconds per two-stage configuration, as in the paper.
