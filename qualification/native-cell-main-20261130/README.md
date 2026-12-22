# Native Cell and readout integration on current main

Base: `d28e19fb275915ec6336ca8c0e2a4d87ad871975`.
Mechanical donor: `48ad021075fbd44663a8166468a151fc28359ed3` (#7559).

## Why this integration is scoped

The complete candidate and main have diverged. Their actual three-way merge
reports 291 conflicts. This change moves the native Cell/readout dependency
closure onto main while retaining main's existing SharedEncoder, affine
CellHead, continuous-time planner, metrics, sparse population, multimodal, and
temporal-credit modules. It does not replace the main tree with the candidate.

The mechanical closure contains 24 original source/test files: the Cell
prepare/infer/decide/commit and update contracts, diagonal Q24 readout fitting
and loading, a bounded file journal with an independent durable witness, and
their complete test-module dependencies. Two tests receive explicit infer-core
request/receipt imports because main does not import those types into its root
module. Cargo manifests, lockfiles, existing runtime adapters, and public
interfaces remain intact.

## Two reproduced runtime defects repaired during integration

1. `infer_cell_with_clock` used the owned request entry instead of main's
   borrowed feature entry. The repair uses the original feature allocation and
   canonical borrowed-request digest. Red/green tests retain the two clock
   samples, actual host-wait accounting, deadline checks, pending request, and
   read-only recovery. A view-capable control with a rejecting owned entry now
   works, with zero owned calls.
2. Cell preparation could contact its encoder/model for an impossible successor
   checkpoint and reject only during the later sparse transition. Actual older
   time, equal time, and objective-drift cases each consumed one model call and
   left pending admission. The repair extracts the existing private sparse
   frontier checks and reuses them before encoding/admission. The numerical
   kernel repeats the same checks. These cases now have zero encoder/model
   calls and no new pending admission. Existing invalid pending records are not
   automatically rewritten or cleared.

## Actual validation

The original full Cargo workspace and lockfile were used, selecting the entire
changed package with `just test --locked -p codex-hepta-neuron --retries 0`.
Final integration: **215 tests passed, zero skipped**, wrapper elapsed 8.524 s.
This is the complete Neuron package, not all tests in every workspace package.
Rust 1.96.0 and nextest 0.9.152 were used with the original test profile.

The archive also retains the initial offline dependency-resolution failure,
missing-import compile failures, and both original failing regression controls.
It does not replace those failures with the later successful result.

After the tests, original `just fix -p codex-hepta-neuron`, `just fmt`, and
`just fmt --check` all exited zero. Clippy made no source fix. No tests followed
the final formatting. The 27 exact tested source files and 27 final source
files are both archived with independent SHA-256 identities. All 89 data
members were reopened and checked against the archive manifest.

## Capability and remaining boundaries

This adds an executable, bounded diagonal readout learner and immutable cold
loader, Cell state transitions, and genuine file/witness recovery mechanics to
main's source line. The original CPU tests exercise arithmetic, state and cost
accounting, concurrent-writer refusal, exact replay, and crash recovery.

The diagonal reconstruction family is distinct from main's dense affine
`CellHeadV1`. It does not train the shared encoder or establish a connection
between those two model families. Concrete inference controls and host-resource
facts in the tests remain explicitly controlled fixtures. This PR does not
wire a production daemon to an external inference owner, obtain authorized
cross-user training data, prove independent learning benefit, activate a
candidate, grant FinalUse, settle useful-work rewards, or establish a new
foundation model. Hosted platform and required checks on the published commit
remain separate gates.

## Restoring the original evidence file

The complete `EXECUTION.tar.gz` is retained byte for byte in Git commit
`026777d3aad11328f6f952fdfa2b46a72806befa`. The current checkout stores
`retained_file.json`, which pins its original path, mode, Git blob, byte length
and SHA-256. Original README bytes remain the prefix above this addendum;
historical metadata and its original success and failure observations are
unchanged. Historical README hashes refer to that original prefix.

From the repository root, restore the original path with:

```sh
python3 scripts/restore_retained_file.py \
  --pin qualification/native-cell-main-20261130/retained_file.json \
  --output qualification/native-cell-main-20261130/EXECUTION.tar.gz
```

This command reads only local inputs and validates the complete file before
creating the output exclusively. It does not extract or execute the archive.
For a shallow checkout or source ZIP without the pinned objects, append either
`--source-repository /path/to/complete/local/repository` or
`--artifact-file /path/to/the/original/EXECUTION.tar.gz` to the command. Missing
objects cause an explicit refusal; no network fetch is attempted. Existing
corrupt local files are refused instead of falling back to another source, and
an existing output is never overwritten. A restored historical archive does
not establish qualification for a later source revision.
