# Original D compilation failures and D2 formatter preparation

Run **46708422809** used qualifier `8378004dc472a8c556829104a23696b08856920d`
and product `5cb7302ff404aa8df0421d9109ffd6f11b8b4f64`.

| Platform       | Original job | Actual outcome                                       | Native package tests |
| -------------- | ------------ | ---------------------------------------------------- | -------------------- |
| Ubuntu 24.04   | 142860912762 | Preflight format passed; fixture build exited 101    | Not reached          |
| macOS 15 Intel | 142860912931 | Preflight format passed; fixture build exited 101    | Not reached          |
| macOS 15 ARM   | 142860912018 | Cancelled with no runner and no steps; cause unknown | Not executed         |

Both executed jobs reported `E0433` at
`hepta-agent-protocol/src/lib.rs:746`: the new production field uses
`serde_json::Value`, while that crate declared `serde_json` only as a
development dependency. The first native build stopped there. This evidence
contains no native package pass count, explicit privileged-parent result,
scoped fix, final format or successful Memory qualification.

The original eight owned temporary-root controls and 24 pure report controls
passed. Both original temporary-root cleanup records report success. Those
controls are not substituted for the native stages that were never reached.

## Preserved original bytes

Each original ZIP has 561 members and a complete 558-file inner manifest.
Every manifest file and all 541 selected raw Git source files were checked
against source tree `117f18b5693996cea58b0c71b1ce78a7b491af01`.
The complete original job logs, readback results, Git source metadata, jobs and
artifact metadata, and original receiver execution record are retained as
lossless gzip containers. `CONTAINERS.json` binds both the compressed bytes and
the original decoded bytes by size, SHA-256 and Git blob identity.

The original artifact-only reader job `1a232d9b93e-50d7-685` returned zero
after checking both failed artifacts. Its exact historical network receiver is
retained in `ORIGINAL_NETWORK_READER.py` for inspection; it is not a new offline
reader and is not run by this evidence stage. The recovered process record
contains the authoritative terminal status and complete output. The original
launch response and signed download URLs are not available in that recovered
record and are not invented.

The original ZIPs have not been rewritten or reduced. Selected source custody
does not establish a complete transitive dependency closure or retained
executable distribution. This stage does not recompile, rerun a model, execute
archive contents, or rerun the already verified original receivers.

## Subsequent source and separate qualification

The dependency correction is `514b657f3cdf0e02632952c194e184a075678982`.
It moves the existing workspace dependency into the production dependency
section without changing the wire shape or owner checks. Product
`66f5a6f035308c2538fd99fe583629ce8c97aaba` also includes the separately reviewed
positive Worker–Agentd–owner composition fixture. Later qualification results
are tracked by their own source epoch and are not supplied by this record of
the original compile failures.

## D2 prepublication formatter evidence

`D2_PREPUBLICATION/` preserves the actual preparation-only formatter records
for the nine candidate files later published in
`674d37b241e814ec241f95dc234a355da1db7fe8`.
Their exact blob identities and lengths were independently matched to the
complete, nontruncated published tree. No native D2 result is included here.

The first local preparation attempt stopped before calling `just fmt`:
importing the pinned formatter emitted a Python bytecode file, so the exact
changed-path check correctly rejected an extra path. That original failure is
retained. The driver then disabled bytecode emission and used a new isolated
tooling baseline with the same nine candidate files.

The actual original `just fmt`, `just fmt --check`, and `git diff --check`
returned zero. All candidate bytes and original tooling bytes remained
unchanged. The project formatter selected **zero language groups** because
these qualification Python, Markdown and JSON files, workflow YAML and nextest
TOML are outside its scoped groups. This is not a full repository formatting
gate. The separate locked Prettier checks are recorded with the candidate
preparation and are not replaced by the zero-group result.

The formatter driver, exact inputs, actual invocation result, original failed
preparation and successful readback are retained unchanged. No project
formatter, native test, privileged fixture or model is rerun to package them.

Only the two exact original ZIP paths are added to the existing blob-size
allowlist. The 512000-byte default and checker remain unchanged; original-byte
identities are bound by the provenance and readback records.
