# Publication scope and source identity

This directory contains diagnostics, public aggregate results, exact action/state contribution records and method notes. It contains no E6 model, learned feature matrix, full world snapshot, model NPZ, private runtime path or test PMF input.

The recorded results retain the identities of the source that executed them. `bellman_gap.py`, `verify_bellman_gap.py` and `replay_training_attribution.py` are copied byte-for-byte. `check_teacher_equivalence.py` was made portable for publication: two hardcoded local directory constants were replaced with required `--ls159-root` and `--run-root` CLI arguments. Its mathematical operations are unchanged. `TEACHER_EQUIVALENCE.json` keeps the executed source identity; the publication manifest records the portable version separately. This is a documented source-location adaptation, not a new experimental result.

The diagnostics need the original authorized LS159 source and frozen run inputs. They never generate or select a replacement candidate. A reported mathematical identity or negative quality result is not authorization to deploy a model change.
