# A3. Distil-Whisper non-speech hallucination (pure weight)

A3 suppresses hallucinated transcripts on non-speech audio in distil-small.en (revision `9e4a67ca4569c30be43a3fe7fba1621e504f0093`, FP32, greedy decoding, 128 new tokens) and checks LibriSpeech WER retention. Calibration has 12 non-speech and 12 speech clips, and evaluation has 128 of each. A patch passes when the non-speech hallucination rate falls by at least 20 percentage points and WER rises by at most 1 percentage point.

## Files

- `task.py` loads the model and keeps the native generated tokens.
- `prepare_development.py`, `prepare_formal.py` and `prepare_payload.py` rebuild the audio payloads.
- `score.py` decodes the stored tokens and recomputes WER with two independent edit-distance implementations.

## Status

This folder holds the task interface prepared for this release from the adapter used for the paper. It has not been rerun end to end in this form. The task data are not redistributed. The preparation scripts download or rebuild them from the original sources, and `ids.json` (where present) pins the calibration and evaluation items. Editors get 100 counted forward calls and 900 seconds per two-stage configuration, as in the paper.
