# Decision–Replay source relation: frozen implementation and validation

This change adds a typed, signed relation between an existing production Decision and an owner-read Replay source. The Decision's original policy-context support commitment is preserved. A separate Generator attestation binds that Decision to the exact Replay grant, source owner, consumer/workspace, scope, policy revision and frozen dataset.

## Scope and caller contract

The relation is not a new permission, trust root, signature issuer, evidence of empirical learning, or proof of independent user benefit. The caller must obtain current Memory Replay access and exact frozen records from the same activated LedgerWriter. Only that Decision's original Generator identity may attest the relation. The current source and ledger/trust state must be revalidated at training, publication, loading and use.

The public verifier takes the actual SharedExperienceUseV1, the expected FederationConsumerAccess, DatasetSnapshotReceiptV3, records as a Borrow<LedgerRecord> slice, the same owner's activated LearningEvidenceVerifierV1, complete signed relations, and the ledger's current clock value. Borrow supports the real LedgerWriter::read_dataset_records result without deep copying production records.

The verifier rejects absent, repeated, extra and substituted records or relations; legacy Decisions; Recall rather than Replay; changed source policy/revision/owner; consumer or workspace substitution; dataset mismatch; invalid, expired or revoked signatures; and a legally signed relation using different principal/controller/credential/key/scope/epoch from the original Generator. It retains the original Decision support digest. Canonical ordering makes the complete signed relation digest independent of input order.

The Generator signs the domain "hepta.agentd.decision-replay-binding.v1". Aggregate lineage uses "hepta.agentd.decision-replay-bindings.v1". The aggregate binds the activated trust digest and each complete signed relation. Callers must retain the original relations for live revalidation, rather than trusting the aggregate indefinitely.

## Frozen deliverable

The scoped patch contains three paths:

- codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs
- codex-rs/hepta-agentd/tests/decision_replay_binding.rs
- codex-rs/hepta-agentd/src/lib.rs (module and exports)

No Cargo manifest, lockfile, Bazel module, production feature or authority configuration is changed. Final source and patch hashes are recorded in helper-freeze.json.

This isolated source Git projection is 888ea80a3ed1ffcaf732fb09a198672a447e710e, not an upstream commit ancestry claim. The qualified dependencies and original bridge/support sources are based on canonical hepta-private-ci 5a56dcd08da438ee17a79e60ba2001e04d3f7db6. The final native actor integrates separately against the newer canonical checkout and must pass its own complete workspace gate.

Memory requires one read-only consumer() accessor on the already owner-produced SharedExperienceUseV1. CI learning owns that accessor and native integration. It creates no new consumer credential and copies no source policy.

## Executed validation

The private generated Agentd facade compiled the actual module against actual Memory, durable LedgerWriter, activated learning trust and the existing owner fixture. Its integration suite ran through the project test entry point:

    just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline

Durable job 1a229fcf23c-ffbe-619d succeeded with 6 passed, 0 skipped. Nextest run: 9ed06e64-ee55-4c87-a874-3a5fff7d5ff9. The tests cover canonical ordering and unchanged original ledger records; relation cardinality/dataset substitution; original support substitution; actual SQLite grant renewal, Replay scope, owner/consumer identity and withdrawal; evidence signature/role/window; and valid signatures under changed Generator identity or revocation.

Test credentials and source content are explicit qualification fixtures. These are real storage and verifier implementations, not externally supplied user data, production issuer material, or evidence that an unrelated agent has been captured.

Scoped project lint:

    just fix -p codex-hepta-agentd --allow-no-vcs --locked --offline

Durable job 1a229ff0804-ffbe-61a4 succeeded. All source hashes remained identical. Its log includes a pre-existing needless_collect warning in the ignored original benchmark, so this is not a zero-warning claim.

Project formatting:

    just fmt

Durable job 1a22a0992e0-ffbe-61c4 succeeded; git diff --check succeeded. The isolated projection initially lacked the original formatter context; the first fmt attempt failed before changing bytes, and its evidence is retained as attempt1. The successful run used exact original justfile/format.py/just-shell.py Git bytes copied read-only from the canonical checkout. They match the previously recorded original hashes and are not included in the deliverable.

After the six passing tests, the test-only pretty_assertions::assert_eq import was removed to use the crate's existing standard assertion pattern without adding a new dependency or regenerating workspace/Bazel locks. Formatting then changed layout/import ordering. No behavioral production code was changed after the passing tests. No tests were rerun after fix/fmt, following the repository workflow. The final formatted/test-macro-adjusted bytes still require the independent native workspace gate; the earlier six passes are explicitly scoped to their recorded pre-format test bytes.

## Native composition handoff

The native owner must preserve the complete signed relations and digest in its candidate, include them in domain-separated candidate/source-use lineage, and validate them through the same current ledger check used for publication, load and predict. Invalidation must not erase an exact historical acknowledged publication: the existing authenticated read-only ACK recovery may report that receipt inside a rejection, but may not produce a new usable model handle.

The actor must share the exact Arc<IntuitionPolicyLearningSink> selected by the existing production intuition host. It may not open another writer for the same ledger. Memory awaits must occur outside the synchronous writer mutex, and native evidence time must be sampled in Unix milliseconds after mutex acquisition and before actual writer/owner validation. The legacy fixed-time library interface is a separately scoped API.

The new native typed caller and production capture are separate stages. This helper does not create an external-agent capture loop, source consent, Observer evidence, independently useful FinalUse, adoption authority or Chain reward. The reconstructed capture map records those remaining interfaces and required real-owner inputs.
