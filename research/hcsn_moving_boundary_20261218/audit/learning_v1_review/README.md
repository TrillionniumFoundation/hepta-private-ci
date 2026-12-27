# Independent audit of the original learning_v1 run

`LEARNING_FINAL_REVIEW.md` and its JSON companion audit all 12 model results
and three original NPZ datasets. They refer to published result commit
`2ef7c1c4f3665026ac72dd252260b18191c0015b` and execution source commit
`f3bbaf91883be02325e7e2bb22c63b5dc2193f45`, not later cached-kernel runs.

The review used Python's standard library to read NPZ arrays, check Git blob
hashes and SHA256 identities, recompute saved prediction metrics, inspect
validation selection, and independently evaluate the simple scalar baselines.
It did not run training, Torch, NumPy, or moving-boundary quadrature.

The original review script is preserved byte for byte in
`frozen_source/audit_learning_final_original.py`. It originally read base64
payloads obtained through the GitHub connector after the executor reset. Those
large duplicate payloads are not committed because the same immutable source
and result objects are already published in Git.

The portable `audit_learning_final.py` changes only file acquisition/imports:
it locates this repository from `__file__`, reads the pinned objects with
`git show`, and verifies the blob identities in `publication_metadata.json`.
Every other function/class AST matches the original auditor. Required pinned
Git objects must be locally available; absence raises a clear error instead of
silently reading current mutable files. It can be invoked from any directory:

```sh
python /absolute/path/to/repo/research/hcsn_moving_boundary_20261218/audit/learning_v1_review/audit_learning_final.py
```

This regenerates the small machine-readable audit in this directory. Source
and result Git objects are only read. The existing Markdown review explains
the scope, original timing limits, model-selection details, and the difference
between numerical reference risk and exact probabilistic truth.
