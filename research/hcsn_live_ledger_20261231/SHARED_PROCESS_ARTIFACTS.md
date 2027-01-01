# Shared process artifact owner

This stage supplies the artifact recovery input for the colocated ordinary-learning host. `load_shared_terminal_artifact_owner_v1` consumes a pinned strict JSON descriptor and constructs the original `LearningArtifactOwnerService`. It creates no key, signature, artifact kind substitution or selection authority. Agentd main and the ordinary worker still require the following composition stage.

## Explicit initialization and recovery

The descriptor binds agent, generation, workspace, canonical existing artifact root, storage binding, original artifact trust and signed writer lease, and the exact existing withdrawal snapshot/receipt. All signature verification and owner fencing remain in the original artifact implementation. The JSON is bounded to 1 MiB and unknown fields/modes are rejected.

The recovery mode is explicit:

- **Genesis** requires an existing empty root. It is not accepted for a directory containing prior owner state.
- **Resume** requires the complete independently retained signed CURRENT floor. The loader calls the original anchored owner recovery. A failure never falls back to Genesis.

The existing owner can create its standard subdirectories before rejecting a bad lease. This is not a claim that every rejected bootstrap is free of filesystem effects. The host must supply fresh external descriptor/trust/withdrawal pins; this loader does not discover external withdrawals or add a live refresh service. Existing per-operation owner gates remain necessary.

## Qualification

The actual original 190-member workspace and its unchanged manifests/dependency graph were used with Rust 1.96.0. The scoped Agentd library selection passed **49 tests, 246 skipped, one binary**. `just fmt` and scoped `just fix` completed. Five production source files remained byte-identical after testing; Clippy removed one redundant `signer.clone()` in a JSON test fixture. Exact before/after hashes and the mechanical change are retained; tests were not rerun after fix, following AGENTS. The unrelated existing compaction Clippy edit was separately retained and restored.

The added positive test executes the native artifact owner's real publication, closes the owner, restores from the exact signed CURRENT and checks the recovered Model kind and verified registry head. It also rejects a second writer, altered CURRENT signature and reinterpretation of old history as Genesis. The rejection test checks changed withdrawal bytes, missing Resume evidence and generation substitution before owner initialization.

The published test payload is an explicitly synthetic seven-byte fixture. It qualifies mechanical Model publication/recovery; it is not an HCSN weight bank, parameter proposal, adoption or scientific quality result. Signed fixture authorities are not external production actors.

Exact source and log hashes appear in `SHARED_PROCESS_ARTIFACTS_QUALIFICATION.json`. Process selection, same-live-Memory binding, supervised worker lifecycle, task-level owner signals, external evaluation and model adoption remain separate work.
