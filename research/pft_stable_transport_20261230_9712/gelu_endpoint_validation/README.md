# Rational validation of the frozen GELU endpoints

This bundle contains a separate endpoint validation of the original twelve stored candidates. It neither fits candidates nor replays a native model. The previous step audit remains false with 68/70 strict recorded lower-bound comparisons. Both explicit anchored real graphs pass all twelve final physical-regularized objective comparisons; this does not change the previous 0/6 historical-group prediction counts.

## Files and identities

- `source/validate_gelu_endpoints.py` implements integer dyadic dot products, exact physical regularization, two anchored head profiles, interval centered target loss, and outward public conversion.
- `source/rational_gelu_intervals.py` is the unchanged reviewed Fraction GELU helper, SHA `68b6d5e3aabb6a446dfbd5adad132055331586df2c176f4e53cde4563f6a7dd6`.
- `source/audit_gelu_results.py` is the unchanged prior input-binding and exact-storage-budget helper, SHA `756b5f93dc0aedba6690df799e90e30bfab52aef235114e2e5de1994d4655c86`.
- `GELU_ENDPOINT_VALIDATION_PROTOCOL.json` freezes the two graph definitions, original candidate identities, weight/regularizer semantics, 600-second calculation limit, and interval precision.
- `GELU_ENDPOINT_SYNTHETIC_CONTROLS.json` records arithmetic negative controls performed before reading the real endpoint inputs.
- `results/GELU_ENDPOINT_INTERVALS.json`, the 24-row CSV, and the Chinese report are public summaries. No rational numerator/denominator witness is included in the public bundle.

## Reproduction

Use the original frozen runner bundle (ZIP SHA `09c4e1d9547d2072c21544f1cd9dbaf681293a9813fa7c5f08938d85bb102d20`) and the authorized original private NPZ, original fit directory, original native result, and unchanged negative step audit. No external model weights or datasets are downloaded by this validator.

`python source/validate_gelu_endpoints.py --help` lists required arguments. They are the original audit's input/protocol/source-root/fit/native identity arguments, plus `--previous-audit`, `--previous-audit-sha256`, `--validation-protocol`, and `--validation-protocol-sha256`. Use a fresh `--out` directory. The validation protocol supplies the frozen validator SHA; the validator checks its own source and both helpers before and after the calculation. Set OPENBLAS_NUM_THREADS=1 and OMP_NUM_THREADS=1 when launching Python; linear algebra used for the proof is integer/Fraction arithmetic.

The original step-audit SHA is `3fcbffbe37be4379905030179462de99df5fe34b8354cd16e9572ae73609ceb3`. The endpoint protocol SHA is `f0026b1254e3a664c480f389e082d67fff71678a11e520103df6e3623f56aad3`. Full original candidate and input hashes are in that protocol. A timeout or failed candidate is retained as unresolved; all prescribed rows remain represented.

The private output `GELU_ENDPOINT_WITNESSES.private.json` has mode 0600 and contains exact baseline/candidate data-loss intervals, physical squared norms, lambda, regularized gain intervals, and per-group/per-row bounds. The public result contains outward decimal and binary64 endpoints, with exact Fraction conversion checks, plus the private-file SHA. Keep the private file with the authorized private input artifacts.

## Scope

Both profiles share fixed `h1`, `z4`, and `h3` reference anchors. The main head is the exact stored base-plus-LoRA product; the secondary head uses the frozen F64 merged-head bits. Each has its own baseline. This is not an interval execution of the complete native network. The penalty uses actual stored physical differences, not a silently substituted QR-coordinate penalty. Public positive endpoint bounds do not repair the two earlier floating-step failures, prove unseen quality, select a deployment candidate, or recover an entire model's weights.
