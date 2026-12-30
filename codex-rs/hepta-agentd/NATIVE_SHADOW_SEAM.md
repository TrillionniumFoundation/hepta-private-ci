# Native execution proposal boundary

The native proposal module accepts `codex_execution_core::ExecutionIntent` and
returns a canonical, digest-bound in-memory proposal. The Codex compatibility
module translates `CodexOperationIntent` once and calls that same native gate.
Both public entrypoint names and the compatibility signature remain unchanged.

## Module ownership

- `src/native_shadow_execution.rs` owns `ShadowExecutionCandidateV1` and
  `propose_native_shadow_execution_v1`. Its inputs and imports use only the
  backend-neutral execution contracts.
- `src/shadow_execution.rs` owns `propose_shadow_execution_v1` and the Codex
  adapter dependency. Native callers need no Codex session, thread or model DTO.
- `src/shadow_execution_tests.rs` keeps the existing native and bridge cases
  together, including canonical digest identity, stale bindings, injected grants,
  predecessor records, missing rollback identity and payload drift.

The gate accepts only current bindings with no predecessor and no Final-use
witness. It validates and hashes the canonical intent through `ExecutionJournal`.
A proposal grants no process, model or device authority and writes no durable
ledger. Physical execution still requires the independent runtime owner's
current authorization, durable receipt and effect reconciliation.

## Verification

Run the repository's complete package checks on the exact combined source:

```sh
cd codex-rs
just fmt
just test -p codex-hepta-agentd
just test -p codex-execution-core
```

These tests cover the proposal boundary. The Agentd crate still includes the
Codex App Server. Production cutover additionally requires independently
observed request, cancellation, timeout, recovery, permission and failure parity
for the same bounded task fixtures. Source review and unit-test results alone do
not establish those physical outcomes.
