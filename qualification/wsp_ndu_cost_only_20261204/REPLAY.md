# Portable replay and native source boundary

## Read-only archive replay

Run `python verify_bundle.py /absolute/archive/root` with standard-library
Python. The verifier checks every published file hash and all lossless archive
expansions, then copies frozen sources and inputs into a temporary directory.
It reruns the exact graph/interval calculation there, compares all scientific
fields and complete state arrays, restores the original native output there,
and reruns the independent path/fee/output-word/digest verifier. Timings are
excluded from equality; original timing evidence is never overwritten.

Compressed bytes and their logical uncompressed names/hashes are recorded in
ARCHIVE_INDEX.json. Gzip encoder-version differences in a newly reproduced
archive are not scientific mismatches: decompressed contents and exact
arithmetic are compared. The published compressed bytes are themselves pinned.

No Rust execution, model forward, optimizer, cloud connection or production
operation is performed by this portable replay. All rejected and negative
research outcomes remain part of the comparison.

## Actual native build

The observed run directory is
`/home/qian-qi/work/wsp-ndu-cost-only-20261204-v1`; its new binary is
`/home/qian-qi/work/wsp-ndu-path-qualification-20261204-v2/target/debug/wsp-ndu-cost-only-driver`.
The latter reuses only the previous owned target directory. The old
`wsp-ndu-path-driver` binary and all original library/dependency source bytes
were checked unchanged before and after the run. Build manifests, resolved
lock, compiler output, binary digest, native output and durable h receipts are
retained. Do not rerun the exclusive-marker native runner in that historical
directory.

The complete unmodified original library source archive and exact direct
dependency archives are retained in the earlier
[commit-pinned native qualification](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/41c27dc27b09b1088b835f14175aae7c93b0285e/qualification/wsp_ndu_path_composition_20261204/native_successor_v2).
The source ZIP SHA is
`fa949ea920bfe5da44f9a835a57b1fd3cc7e7c107baf654b369a1625d76fdc5a`;
all 117 original members and the exact dependency-file identities are also
listed in the `inputs/PRIOR_*` receipts here.

A native rerun elsewhere needs a fresh identity and directory, those exact
source bytes, Rust 1.95.0, and manifests pointing to the new local source paths.
Rebasing paths changes manifest bytes, so record a new build plan/source seal
and receipt rather than pretending it is the historical build. The logical
NATIVE_FIXTURES.json reconstructed from the archive is the exact completed
experiment input. Preserve its plan identity inside the calculation and record
the new build/execution identity separately. This archive does not claim full
production-workspace tests or full repository CI passed.
