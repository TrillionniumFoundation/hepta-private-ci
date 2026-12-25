# Retained Source NDU Stem research

This directory preserves the complete codex-rs/hepta-ndu/research/native_stem_abcd
tree from Source commit 16d1daa65192b152b232d3536f0a87d1fea7b11f.
The ZIP contains all 366 files at their original repository paths, with exact
bytes and Git modes. source-files.json pins every member and the complete ZIP.

The Current parent did not activate this research tree. Its reviewed ordinary
non-Rust history merges explicitly retained source history without activating
superseded research. This consolidation keeps that boundary and retains the
later Source audit, syntax, CSV, and original-test changes as a complete package.
It does not introduce a production NDU implementation, activate a Rust feature,
or establish a new numerical result.

source-deltas.json records all 23 modify/delete conflicts and the one Source
test that the initial automatic merge had left without its sibling validator.
That test is retained in the ZIP with verification/run.py and the full source
tree. No individual original test or source file is omitted.

original-entrypoints.json records the original Python test definitions and
decorators. The archived README, requirements, protocols, original commands,
time limits, and recorded results retain their original meanings. Their
original external run directories, R10 archive pin, expanded packet, and saved
fit outputs are not manufactured by this package. Restoring the source tree
alone does not supply those external inputs or requalify the historical results.

The ZIP is stored as two bounded, ordered pieces under
source16d-native-stem-abcd.zip.parts. Each piece is at most 500,000 bytes;
the unchanged repository blob-size limit remains 512,000 bytes. The manifest
pins both pieces and the complete reconstructed ZIP. Restore it into a new
private file with the existing checked repository helper:

    python scripts/restore_blob_parts.py archive/branch-convergence-20261113/retained-16d1/ndu-native-stem-abcd/source16d-native-stem-abcd.zip.parts/manifest.json --output /absolute/private/source16d-native-stem-abcd.zip

The helper verifies size, order, SHA-256 and Git identity before publishing,
and refuses to replace an existing output. Restoring the ZIP executes no
archived source or training. No allowlist or size-budget exception is added.

To inspect an original file, read its member from the restored ZIP and compare its
length and SHA-256 with source-files.json. For isolated source restoration,
use a new private directory, preserve the stored repository-relative paths,
and verify every member before use. Do not execute archived training as an
automatic extraction or build step.

No historical model training, model evaluation, or archived scientific result
was rerun to create this package. Rust package qualification is separate.
