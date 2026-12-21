# Native numerical interoperability: retained desktop execution

This directory retains the fresh desktop execution after the cloud temporary
workspace disconnected. The frozen simulator driver and protocol are unchanged.
Its complete source traces live in `../evidence`; the independent verifier checks
those traces before this bridge calls the native Rust executable.

## Result

All 100 fits across seeds 620190 through 620209 passed. The matrix made 202 actual
native calls: one pooled and one four-shard fit per model, then two malformed-input
controls. Every Q24 action parameter exactly equals the archived simulator fit.
The bridge independently recomputes all Q72 normal residuals and checks exact
pooled/sharded JSON equality and preservation of value/uncertainty parameters.
Both duplicate-source-row and out-of-range-target controls were rejected.

The 56,320 rows count row instances accumulated over all fit inputs; they are not
56,320 independent source observations. Each archived input retains a stable source
identity, source file/content binding, encoded numerical row and exact parent.
These are synthetic public simulator records, with no Memory Replay grant,
production installation or useful-work reward authority.

## Build provenance

The binary uses unchanged Rust source from commit
`69be5a4083944f4bed5c1cc6077933b006afd23b`. Its SHA256 is
`2760da05e70658059cbd5fa6993900fd33f88c249fb1e0e9387e62867c318298`.
The isolated workspace includes hepta-neuron, hepta-infer-core and hepta-types.
Only workspace membership and unused workspace patch tables were changed.
The retained source manifest covers 222 files; the post-build audit found no
unexpected source changes. Offline resolution retained 27 of the original 1,525
packages, each with the same name, version, source and checksum. The resulting
subset lock is retained. Cargo built the existing head_ridge_fit example with
Rust 1.95.0, --offline --locked and the original dev-small profile. This is an
isolated functional build, not full-workspace CI or an unchanged full Cargo.lock.

`build/` contains exact source hashes, subset workspace/lock, build commands,
compiler identity and original build output. The source and binary remain in the
operator build directory; binary and target output are not committed here.

## Cost definitions

`timing-summary.json` separates source preparation, independent verification and
native calls. Each native call includes input JSON serialization, a cold process,
native parsing, moment accumulation, solving, output transport and process exit.
It excludes source loading, row encoding, archive compression, independent
verification, native-output checks, compilation and transfer. The full bridge
wall time includes those local preparation/check phases but excludes build and
transfer. `execution/` also records the outer simulation and bridge process times;
`build/build-provenance.json` records compilation separately.

These wall times do not establish a training-kernel speedup over NumPy or BP.
The fixed five-feature affine policy class and synthetic environment remain the
bounds of this result. This is not native end-to-end agent inference or training.

## Failures and evidence identity

The first desktop simulation launch stopped before entering the driver because
threadpoolctl was missing. Its error is retained under execution/recovery_failures.
The actual threadpoolctl 3.6.0 package was installed in an isolated task directory;
its installation output is retained. The fresh run used NumPy 1.26.4 and the
unmodified driver's thread limits. No replacement no-op was used.

An earlier cloud run printed a successful summary but its temporary raw evidence
became unavailable. execution/cloud-interruption.json records that observation
separately. It is excluded from this retained execution's proof and timing claims.
The recovered bridge was validated again with the enhanced independent verifier;
all 12 environment, summary-rejection and bridge behavior tests passed.

`artifact-manifest.json` hashes every evidence file present when this directory was
assembled, except itself. The 100 input gzip files and 100 result JSON files retain
actual requests and raw pooled/sharded outputs; controls.json retains malformed
request outcomes. Future failed executions must keep their original output and
use a fresh directory for any corrected rerun.
