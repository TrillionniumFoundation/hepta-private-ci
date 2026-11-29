# Recover the existing Renewal generation inputs

This helper restores existing data; it does not train, edit, or evaluate a model.
The complete archive and original protocol have fixed hashes in RECOVERY_SPEC.json.
The spec lists 170 exact output paths/lengths/hashes: five model JSON.gz files,
five historical hidden caches, and 160 generation graphs, totaling 49,906,528 bytes.
The hidden files contain additional historical rows; only the original protocol's
32 GEN slices per fit may be used by the later experiment.

The archive member prefix was unavailable when this draft was prepared. Nothing
guesses it. The bind command verifies the entire 220,137,934-byte archive before
requiring one unique exact path or whole-path suffix for each pinned target.
It rejects duplicate or escaping archive names, symlinks, encrypted entries and
ambiguous matches. BOUND_SPEC.json then contains all 170 actual exact member names.
If any name cannot be bound, extraction remains blocked.

Use a private, owned working directory; obtain the archive through the authorized
file provider. No signed download URL, credential, or raw checkpoint is in this PR.

    python3 -m unittest -v test_recover_inputs
    python3 recover_inputs.py bind --archive evidence.zip --spec RECOVERY_SPEC.json --protocol ORIGINAL_PROTOCOL.json --bound BOUND_SPEC.json
    python3 recover_inputs.py extract --archive evidence.zip --spec RECOVERY_SPEC.json --protocol ORIGINAL_PROTOCOL.json --bound BOUND_SPEC.json --output new_inputs

Extract rechecks the archive and exact binding, reads only the 170 bound members,
checks each decompressed size/hash, and installs only explicitly whitelisted
output paths with create-only hard links. It never calls extractall. Existing
output directories are untouched. A failure after this attempt creates its own
output directory records partial work there; partial files are retained. This is
an owned POSIX research-directory helper, not a hostile same-UID security boundary.

Status at initial publication: Python parsing/tests and real-archive binding on
the replacement executor are NOT_RUN. The earlier 170-file recovery succeeded
before the local environment disconnected; this is a new helper and does not
inherit that execution result. Repository-wide just fmt is unavailable in the
disconnected executor; no Rust source is changed.

## Subsequent actual recovery

On 2026-11-29 the unchanged helper completed the actual pinned-archive recovery
on the replacement research executor. All 170 members and 49,906,528 extracted
bytes matched their declared lengths and SHA-256 values. The five local controls
also passed. ACTUAL_RECOVERY.json records the archive, source, binding and input
receipt hashes, together with the earlier failed attempts. This operation made
zero model forwards, training steps or parameter edits. Subsequent experiments
have separate protocols, output directories and work ledgers. Raw inputs and
provider/host identifiers remain private.
