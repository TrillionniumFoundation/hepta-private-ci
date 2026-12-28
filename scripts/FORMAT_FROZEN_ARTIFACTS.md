# Sealed source artifacts and repository formatting

The formatter reads the mandatory .github/format-frozen-artifacts.json policy
before constructing either a scoped formatter batch or the full repository batch.
Each entry names exactly one historical Rust source artifact and records both
SHA-256 and its Git blob identity. Both digests must match the actual ordinary,
single-link file. Missing, changed, linked, or invalid entries stop formatting
before any tool runs.

The initial 13 entries are immutable source snapshots from the calibrated cell
activation qualification attempts 02–04, including two pre-restore files saved
after a scope failure. Their bytes are pinned to the existing source tree at
780177fcc42ea65f4410d14116d9c342ab3dc871. They are evidence of what an earlier
attempt executed or changed. Reformatting them would destroy that evidence.
The original cross-base formatting failure and restoration remain separate
qualification records; this change does not rewrite those records.

This is not an exemption for a directory or for research code. Only exact
registered files are removed from the selected Rust inputs, including inputs
selected by a changed rustfmt configuration. Other qualification Rust code keeps
its normal edition discovery and format checks. A file under an existing Cargo
manifest cannot be registered: active crates, including research crates, remain
subject to normal Cargo and scoped formatting. This ancestor check cannot detect
all external #[path] module references or standalone rustc uses; the exact 13
entries were separately reviewed as historical artifacts.

Do not update an existing digest to make a formatting check pass. Preserve the
recorded artifact. A new immutable artifact needs a separate reviewed entry with
its exact path, original byte identities, and provenance; active implementation
work belongs in the corresponding product or research source instead. A reviewed
policy change is itself a source change, not a proof that modified historical
bytes were executed.

The policy requires a quiescent trusted working tree. Its observed-link checks
and descriptor checks are not a filesystem transaction: a parent directory or
named file replaced concurrently can race the check. The implementation does
not eliminate those races and does not detect every external active-source
reference. It is not an adversarial filesystem attestation or a substitute for
immutable external storage. It cannot prove that an earlier experiment ran.

Regression coverage includes committed changes across a base, preserved 2024
syntax in a manifest-free archive, normal formatting of an active 2024 research
crate, expanded rustfmt scopes, all-mode integrity checks, missing/deleted data,
two recorded digests, links, exact-path constraints, and active crate refusal.
