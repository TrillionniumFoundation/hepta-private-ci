# Independent normalized-BP follow-up

This adds one independently identified arm to study the proposal-size mismatch
in the original comparison. It restarts from the original166-value warm start.
It is a fixed-physics, upper32 update experiment on already exposed development
data; it does not establish from-scratch or independent-test performance.

The pinned parent is `f3f73e2a24371ddea2d72e50733649bb4c50d298`.
`SOURCES.json` binds every inherited Rust source and the exact original inputs.
Modules are imported in place with `#[path]`; no frozen implementation is copied.
The original driver, full166/input VJP,32 effective coordinates,134 frozen raw
parameters,24 rounds of32 examples,80-step sequences, and eight-point selection
are reused unchanged. Candidate order remains
`[-1,-.5,-.25,-.125,1,.5,.25,.125]`, with the original gain legality and CE/accuracy gates.

The single algorithm change is `D=-.01*(g/maxabs(g))` for a nonzero finite
effective gradient. Zero stays zero; nonfinite gradients abort. Division occurs
before multiplication, avoiding premature underflow for subnormal gradients.
The original direction cap remains and has no effect on the normalized result.
`GRADIENT.json` retains the actual full166/effective32 gradient;
`NORMALIZATION.json` records the transformed proposal gradient and scale.
The inherited `DIRECTION.json` reason describes the gradient source; the
normalization receipt and invocation specify the additional transformation.

Preflight runs in the **original** binary, so its finite-difference comparison
continues to use the actual gradient. The normalized binary accepts only the
training arm. Its `SUMMARY.json` uses stage `normalized_bp_search`; original
endpoint fields are under `details.inherited_training`. Each stage retains its
work counters, rejected candidates, partial failures and timing scopes.

Build and run logic tests without accessing scientific datasets:

```sh
python3 tools/hcsn/reflected_normalized_bp_20261222/run.py --out /tmp/hcsn-normalized-build
```

For one scientific execution, add `--initializer`, `--fit`, and `--development`
with the original input paths and a fresh output directory. `--rustc` selects
the compiler. The script verifies all identities, builds generic binaries,
runs tests, qualifies the original gradient, then runs the normalized arm.
It preserves logs/receipts and never silently retries a failed experiment.
Input extraction, allocation, transfer and compilation are outside the inherited
training-window timing; process wall times are recorded separately.

## Observed build qualification

An isolated source-only qualification completed on the configured desktop host
with Rust 1.95.0. The repository's `just fmt` returned zero; the original,
normalized, and test binaries compiled without stderr output. All eight tests
passed: six new normalization checks and two inherited CE checks. The retained
[execution receipt](qualification/EXECUTION.json),
[source identity](qualification/IDENTITY.json), and
[test output](qualification/tests.stdout) bind that observation. The identity
records the pre-qualification README; executable Rust source hashes match the
formatted source committed here. No scientific input paths were supplied to
this qualification, and it did not run a training arm.

The historical build receipt is retained as
[BUILD_RECEIPT.json](qualification/BUILD_RECEIPT.json). Its original bytes and
SHA-256 are preserved. The [rename record](qualification/RECEIPT_RENAME.json)
maps the former `BUILD.json` name recorded by the unchanged execution receipt
to this path. The historical source identity, including the original producer
hash, also remains unchanged. New runs write `BUILD_RECEIPT.json` so the
repository's `BUILD.*` Starlark formatter does not parse a JSON receipt. This
filename correction does not represent a new build qualification.

An earlier combined build/training request returned an MCP transport timeout
without a job ID. Its status is being recovered separately; missing output
files do not prove that the original request failed or never started. That
request has not been replayed or counted as a completed experiment.

Compare scientific results against the preserved original arms and distinguish
arithmetic correctness from task quality. A same-host rerun is needed for a
direct timing comparison. The intended fit protocol uses 768 distinct rows
from the first 1,000 fit rows, not all 5,999 available rows; its 256-row selection
panel is a training subset. Each sequence contains eight original observations,
each repeated ten times for 80 numerical steps. Development data are already
exposed and do not constitute an untouched independent test set.
