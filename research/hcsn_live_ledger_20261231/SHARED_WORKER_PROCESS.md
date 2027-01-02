# Ordinary worker shared durable owner

The ordinary `hepta-infer-worker` CLI now has an explicit opt-in path into the same Agentd durable learning and artifact owners used by terminal capture. The paired flags are `--shared-learning-config` and `--shared-learning-config-digest`. Without the pair, existing invocation behavior is preserved.

The strict `hepta.native-worker.shared-learning.v1` JSON names a pinned owner descriptor, a pinned complete original Decision, a source policy, the existing POSIX Observer endpoint identity and bounded startup/capture timeouts. Files must be absolute, canonical, regular, unaliased and digest-matching. Unknown fields, mismatched agent/generation/run identity, an invalid Decision episode or an incomplete flag pair fail before model dispatch.

The caller composes the actual Agentd runtime, waits for owner activation and health, and waits for the controller's matching `ContextAttached` state. It may wait while the run is admitted; it does not create `RunStart` or reconstruct admission on restart. Before work, the shared owner must reconcile the complete original Generator Decision with its acknowledged historical witness. The existing intelligence worker then executes once and hands the result to durable capture. Physical completion and capture status stay separate. Owner shutdown is drained; an early daemon exit cancels and awaits the worker.

## Qualification

The two changed packages were tested in the original 190-member workspace with Rust 1.96.0. The first run retained 480 passed, 64 failed, one flaky and six skipped. Moving test temporaries off an exhausted quota yielded **540 passed, four failed and six skipped**. Three remaining fixtures required their explicit socket temporary-directory setting; the fourth required a real source-built `codex` CLI. With those inputs supplied and every candidate source byte unchanged, the **four targeted residual tests passed**. This is combined coverage from two runs, not a single 544-pass run or the full workspace suite.

`just fmt`, scoped `just fix` for both actual binaries and the required `just bazel-lock-update` completed. The unrelated Clippy change was retained as evidence and its original bytes restored. Bazel 9 completed on a complete, independently verified workspace copy; `MODULE.bazel.lock` remained byte-identical, so this change does not replace it. Earlier setup failures, a download timeout and an unknown source-recovery job remain in the private evidence record.

The new CLI's parsing, file pinning and identity behavior is covered; existing real Agentd/driver integration also passed. A complete successful live task through this newly composed CLI has not yet been executed. A controller still needs to supply genuine task admission and the Observer still needs to return genuine independent evidence. Restored owners alone do not confer those facts.

## Next boundary

This patch establishes the ordinary caller and a single durable owner. It does not select or consume a new HCSN Model/Parameters artifact. Optional shared parameter production, DatasetIndependent model loading, actual model consumption and independent task outcomes remain separate stages. Hand-constructed parameters must retain their real provenance; the existing backpropagation-only publication helper is not evidence of training them.

Exact source hashes, commands, retained failure counts and qualification boundaries are in `SHARED_WORKER_PROCESS_QUALIFICATION.json`.
