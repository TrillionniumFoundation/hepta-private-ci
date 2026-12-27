# Saved T6 objective: stationarity and global value-gap analysis

These are separate, bounded post-hoc analyses of the three disclosed old
regressions. They use the original saved training inputs and exact binary64
coefficients. No new data, parameter training or native-image calls were made.
The original T6 protocol, code, observations and stop events remain unchanged.

## Read the results

- [hepta-cell-222d-t6-stationarity-review.md](hepta-cell-222d-t6-stationarity-review.md)
  derives constrained and lattice residuals, a conditional rejection bound,
  local strict-curvature bounds and the actual endpoint gaps. It also specifies
  a future interior-peak experiment that has **not been executed**.
- [hepta-cell-222d-t6-global-static-review.md](hepta-cell-222d-t6-global-static-review.md)
  extends the local result to the complete tied scalar parameter interval by
  proving strict concavity with a complete partition of negative-curvature
  intervals. The unique continuous maximum has a gap below the original
  exact `1e-12` acceptance floor for each saved endpoint.
- [hepta-cell-222d-t6-static-math-review.md](hepta-cell-222d-t6-static-math-review.md)
  contains the independent algebra, input-identity, coverage and result review.

The original reports retain their original local artifact references. All
delivered files are enumerated with repository-relative names in
[MANIFEST.json](MANIFEST.json). The large global result is stored as
[hepta-cell-222d-t6-global-static-review.json.gz](hepta-cell-222d-t6-global-static-review.json.gz).
It expands byte-for-byte to the original 2,895,651-byte JSON with SHA256
`7a48c4aa8ca35b8b916c9c90b8f60b26ba19a06882d5a7dd7580c751a2f0fc6c`.

## Scope and history

The saved endpoints still have nonzero derivatives and strictly positive
one-Q32-step improvements. The result establishes a global value gap below
the old acceptance precision, not equality to an exact stationary point or
identification of the unique Q32 maximizer. It applies to `theta0=theta1`
and the three saved training objectives. The fresh 24-family ties and the
retained assessment regression remain unchanged.

The executed local and global scripts are preserved exactly, including their
original paths. Their plans, full numerical records, validation and cost logs
are included. Re-running a full search would constitute another analysis with
its own costs; it must not overwrite these records. A separate portable
read-only verifier re-evaluates the final partition without repeating the
search or training process. Its implementation, original validation records,
full recomputed output and damaged-input cases are in
[portable](portable), with command-line instructions in
[REPRODUCE.md](../../REPRODUCE.md#recompute-the-saved-global-proof-partition).
