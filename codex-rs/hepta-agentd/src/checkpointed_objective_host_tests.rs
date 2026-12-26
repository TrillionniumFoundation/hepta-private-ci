use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_learning_ledger::checkpointed_run_start::RunStartAdmissionBindingV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartCheckpointOwnerV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartCheckpointV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartJournal;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartSnapshotV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartStoreError;
use tempfile::TempDir;

use super::*;
use crate::AgentRunCoordinator;
use crate::RuntimeComposition;

#[cfg(unix)]
#[path = "checkpointed_objective_recovery_tests.rs"]
mod recovery;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn id(value: &str) -> StableId {
    StableId::new(value).expect("stable id")
}

fn record(
    run_id: &str,
    sequence: u64,
    disposition: RunStartObjectiveDispositionV1,
) -> RunStartRecordV1 {
    let objective = format!("objective:{run_id}").into_bytes();
    RunStartRecordV1 {
        authentication: RunStartAuthenticationV1 {
            issuer_id: id("issuer.objective"),
            key_epoch: 1,
            message_id: id(&format!("message.{run_id}")),
            sequence,
            expires_at_ms: 9_999_999,
            scope_digest: digest("scope"),
            signed_body_digest: digest(&format!("signed:{run_id}")),
            signature: [7; 64],
        },
        admission: RunStartAdmissionBindingV1 {
            profile_id: id("profile.objective"),
            profile_revision: 1,
            profile_digest: digest("profile"),
            supplied_source_digest: digest(&format!("supplied:{run_id}")),
            intent_digest: digest("intent"),
            admitted_source_digest: digest(&format!("source:{run_id}")),
            objective_admission_proof: Some(fixture_admission_proof(
                digest("profile"),
                digest(&format!("source:{run_id}")),
            )),
            observed_at_unix_micros: 1_000_000,
            deadline_unix_micros: 100_000_000,
            authority: codex_hepta_types::AuthorityPosture::DENY_ALL,
        },
        disposition,
        snapshot: RunStartSnapshotV1 {
            run_id: id(run_id),
            objective_digest: Digest32::of_bytes(&objective),
            hard_constraint_digest: digest(&format!("hard:{run_id}")),
            preference_state_digest: digest("preference"),
            model_tuple_digest: digest("model"),
            prompt_registry_digest: digest("prompt"),
            artifact_set_digest: digest("artifact"),
            authority_epoch: 7,
            generation: 3,
            fence_digest: digest("fence"),
        },
        runtime_body_digest: digest(&format!("body:{run_id}")),
        objective_semantic_bytes: objective,
        objective_function_v1_digest: Digest32::of_bytes(b"{\"objectiveId\":\"fixture\"}"),
        objective_function_v1_bytes: b"{\"objectiveId\":\"fixture\"}".to_vec(),
    }
}

#[derive(Clone)]
struct TestCheckpoint(Arc<Mutex<RunStartCheckpointV1>>);

impl TestCheckpoint {
    fn new() -> Self {
        Self(Arc::new(Mutex::new(RunStartCheckpointV1::ZERO)))
    }
}

impl RunStartCheckpointOwnerV1 for TestCheckpoint {
    fn current_checkpoint(&self) -> Result<RunStartCheckpointV1, RunStartStoreError> {
        self.0
            .lock()
            .map(|value| *value)
            .map_err(|_| RunStartStoreError::Poisoned)
    }

    fn compare_and_swap(
        &self,
        expected: RunStartCheckpointV1,
        next: RunStartCheckpointV1,
    ) -> Result<(), RunStartStoreError> {
        let mut current = self.0.lock().map_err(|_| RunStartStoreError::Poisoned)?;
        if *current == next {
            return Ok(());
        }
        if *current != expected || !next.is_well_formed() {
            return Err(RunStartStoreError::RollbackDetected);
        }
        *current = next;
        Ok(())
    }
}

fn state_with(record: RunStartRecordV1) -> (TempDir, ObjectiveHostState) {
    let temp = TempDir::new().expect("temp");
    let mut journal = DurableRunStartStore::open(
        temp.path().join("run-start"),
        digest("binding"),
        16,
        Box::new(TestCheckpoint::new()),
    )
    .expect("create journal");
    journal
        .append_run_start(Digest32::ZERO, record)
        .expect("append record");
    let replay_frontier = replay_frontier(&journal).expect("frontier");
    (
        temp,
        ObjectiveHostState {
            journal,
            replay_frontier,
            canonical: None,
            canonical_sealed: false,
        },
    )
}

#[test]
fn durable_authentication_frontier_allows_only_exact_replay() {
    let first = record("run.1", 7, RunStartObjectiveDispositionV1::Compiled);
    let (_temp, state) = state_with(first.clone());
    assert!(
        require_replay_admission(&state, &first.authentication, &first.snapshot.run_id).is_ok()
    );

    let other = record("run.2", 7, RunStartObjectiveDispositionV1::Compiled);
    assert!(
        require_replay_admission(&state, &other.authentication, &other.snapshot.run_id).is_err()
    );

    let newer = record("run.2", 8, RunStartObjectiveDispositionV1::Compiled);
    assert!(
        require_replay_admission(&state, &newer.authentication, &newer.snapshot.run_id).is_ok()
    );
}

#[test]
fn signed_message_identity_cannot_be_reused_with_a_higher_sequence() {
    let first = record(
        "run.message.first",
        7,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let (_temp, state) = state_with(first.clone());
    let mut other = record(
        "run.message.other",
        8,
        RunStartObjectiveDispositionV1::Compiled,
    );
    other.authentication.message_id = first.authentication.message_id.clone();
    assert!(
        require_replay_admission(&state, &other.authentication, &other.snapshot.run_id).is_err()
    );
    assert!(
        require_replay_admission(&state, &first.authentication, &first.snapshot.run_id).is_ok()
    );
    other.authentication.key_epoch += 1;
    assert!(
        require_replay_admission(&state, &other.authentication, &other.snapshot.run_id).is_ok()
    );
}

#[test]
fn consumed_message_frontier_survives_compaction_and_owner_recovery() {
    let temp = TempDir::new().expect("temp");
    let root = temp.path().join("run-start");
    let checkpoint = TestCheckpoint::new();
    let mut journal = DurableRunStartStore::open(
        root.clone(),
        digest("binding"),
        /*max_records_per_segment*/ 2,
        Box::new(checkpoint.clone()),
    )
    .expect("create journal");
    let first = record(
        "run.message.compacted",
        7,
        RunStartObjectiveDispositionV1::Compiled,
    );
    for value in [
        first.clone(),
        record(
            "run.message.second",
            8,
            RunStartObjectiveDispositionV1::Compiled,
        ),
        record(
            "run.message.active",
            9,
            RunStartObjectiveDispositionV1::Compiled,
        ),
    ] {
        journal
            .append_run_start(journal.head_digest(), value)
            .expect("append");
    }
    assert_eq!(
        journal
            .compact_expired_prefix(100_000_001)
            .expect("compact"),
        1
    );
    assert!(
        journal
            .get(&first.snapshot.run_id)
            .expect("read compacted payload")
            .is_none()
    );
    drop(journal);
    let journal = DurableRunStartStore::open(
        root,
        digest("binding"),
        /*max_records_per_segment*/ 2,
        Box::new(checkpoint),
    )
    .expect("recover checkpointed owner");
    let state = ObjectiveHostState {
        replay_frontier: replay_frontier(&journal).expect("recover replay frontier"),
        journal,
        canonical: None,
        canonical_sealed: false,
    };
    let mut reused = record(
        "run.message.reused",
        10,
        RunStartObjectiveDispositionV1::Compiled,
    );
    reused.authentication.message_id = first.authentication.message_id.clone();
    assert!(
        require_replay_admission(&state, &reused.authentication, &reused.snapshot.run_id).is_err()
    );
    assert!(
        require_replay_admission(&state, &first.authentication, &first.snapshot.run_id).is_ok()
    );
    assert!(
        resolve_authenticated_replay(
            &state,
            &first.authentication,
            &first.snapshot.run_id,
            100_001,
            first.snapshot.generation,
            first.snapshot.fence_digest,
        )
        .is_err()
    );
}

#[test]
fn recovery_rejects_conflicting_durable_message_identities() {
    let first = record(
        "run.message.original",
        7,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let (_temp, mut state) = state_with(first.clone());
    let mut reused = record(
        "run.message.conflicting",
        8,
        RunStartObjectiveDispositionV1::Compiled,
    );
    reused.authentication.message_id = first.authentication.message_id;
    state
        .journal
        .append_run_start(state.journal.head_digest(), reused)
        .expect("raw owner fixture");
    assert!(replay_frontier(&state.journal).is_err());
}

#[test]
fn runtime_consumes_compiled_record_but_not_explicit_abstain() {
    let mut coordinator = AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent.test".to_string(),
        supervisor_generation: 3,
        agentd_generation: 3,
        configuration_digest: digest("config").to_string(),
        ports_digest: digest("ports").to_string(),
        max_active_runs: 16,
    })
    .expect("coordinator");

    let compiled = record("run.1", 1, RunStartObjectiveDispositionV1::Compiled);
    coordinator
        .start_revalidated_checkpointed_run_start(1, &compiled)
        .expect("compiled run");
    assert!(coordinator.run("run.1").is_some());

    let abstain = record("run.2", 2, RunStartObjectiveDispositionV1::ExplicitAbstain);
    assert!(
        coordinator
            .start_revalidated_checkpointed_run_start(1, &abstain)
            .is_err()
    );
    assert!(coordinator.run("run.2").is_none());
}

#[test]
fn legacy_record_without_protocol_identity_is_rejected_at_final_use() {
    let mut coordinator = AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent.test".to_string(),
        supervisor_generation: 3,
        agentd_generation: 3,
        configuration_digest: digest("config").to_string(),
        ports_digest: digest("ports").to_string(),
        max_active_runs: 16,
    })
    .expect("coordinator");
    let mut legacy = record("run.legacy", 12, RunStartObjectiveDispositionV1::Compiled);
    legacy.objective_function_v1_digest = Digest32::ZERO;
    legacy.objective_function_v1_bytes.clear();
    assert!(
        coordinator
            .start_revalidated_checkpointed_run_start(1, &legacy)
            .is_err()
    );
}

#[cfg(unix)]
#[test]
fn recovered_authentication_rejects_revoked_and_stale_owner_trust() {
    use std::os::unix::fs::PermissionsExt;

    use codex_hepta_authbus::SignedMessageClaims;
    use codex_hepta_contracts::AgentId;
    use codex_hepta_fleet::AgentManifest;
    use codex_hepta_fleet::FleetRegistry;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_fleet::WorkspaceBinding;
    use codex_hepta_paths::HeptaFleetRoot;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;

    use crate::AgentdIdentity;
    use crate::authbus_trust::TextTrust;

    let temp = tempfile::tempdir().expect("temp");
    let root = temp.path().canonicalize().expect("canonical root");
    let fleet = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
    let registry = FleetRegistry::initialize(fleet.clone()).expect("registry");
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).expect("workspace");
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent id");
    let manifest = AgentManifest::new(
        agent.clone(),
        WorkspaceBinding::new(&workspace, &fleet).expect("workspace binding"),
        ResourceBudget::local_default(),
    )
    .expect("manifest");
    let registered = registry.register(manifest).expect("register");
    let identity = AgentdIdentity {
        agent_id: agent,
        spawn_generation: 1,
        fleet_root: fleet.as_path().to_path_buf(),
        workspace,
        resources: registered.manifest.resources,
        home_root: registered.layout.home_root().to_path_buf(),
        run_root: registered.layout.run_root().to_path_buf(),
        control_socket: registered.layout.agentd_control_socket().to_path_buf(),
        app_server_socket: registered.layout.app_server_socket().to_path_buf(),
        layout: registered.layout,
    };
    std::fs::set_permissions(&identity.home_root, std::fs::Permissions::from_mode(0o700))
        .expect("private home");

    let key = SigningKey::from_bytes(&[83; 32]);
    let trust_path = identity.home_root.join("objective-trust.json");
    let write_trust = |key_epoch: u64, revoked: bool| {
        let public_key_hex = key
            .verifying_key()
            .as_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();
        let json = serde_json::json!({
            "schema_version": 1,
            "agent_id": identity.agent_id.as_str(),
            "issuer_id": "issuer.objective",
            "key_epoch": key_epoch,
            "public_key_hex": public_key_hex,
            "revoked": revoked,
            "thread_ids": ["thread.objective"]
        });
        std::fs::write(&trust_path, serde_json::to_vec(&json).expect("trust json"))
            .expect("write trust");
        std::fs::set_permissions(&trust_path, std::fs::Permissions::from_mode(0o600))
            .expect("private trust");
    };

    let now_ms = 10_000;
    let mut durable = record("run.trust", 21, RunStartObjectiveDispositionV1::Compiled);
    let claims = SignedMessageClaims {
        issuer_id: id("issuer.objective"),
        key_epoch: codex_hepta_types::Generation::new(1).expect("epoch"),
        message_id: id("message.run.trust"),
        subject_id: StableId::new(identity.agent_id.as_str()).expect("subject"),
        scope_digest: objective_scope(&identity),
        payload_digest: digest("signed:run.trust"),
        sequence: 21,
        expires_at_ms: now_ms + 60_000,
    };
    durable.authentication = RunStartAuthenticationV1 {
        issuer_id: claims.issuer_id.clone(),
        key_epoch: claims.key_epoch.get(),
        message_id: claims.message_id.clone(),
        sequence: claims.sequence,
        expires_at_ms: claims.expires_at_ms,
        scope_digest: claims.scope_digest,
        signed_body_digest: claims.payload_digest,
        signature: key.sign(&claims.signing_bytes()).to_bytes(),
    };

    write_trust(/*key_epoch*/ 1, /*revoked*/ false);
    let current = TextTrust::load(&trust_path, &identity).expect("current trust");
    assert!(
        authentication_is_current(&durable, &current, &identity, now_ms)
            .expect("current authentication")
    );

    write_trust(/*key_epoch*/ 1, /*revoked*/ true);
    let revoked = TextTrust::load(&trust_path, &identity).expect("revoked trust");
    assert!(
        !authentication_is_current(&durable, &revoked, &identity, now_ms)
            .expect("revoked authentication")
    );

    write_trust(/*key_epoch*/ 2, /*revoked*/ false);
    let stale = TextTrust::load(&trust_path, &identity).expect("rotated trust");
    assert!(
        !authentication_is_current(&durable, &stale, &identity, now_ms)
            .expect("stale authentication")
    );
}

#[test]
fn sub_millisecond_deadline_never_extends_final_use() {
    assert!(deadline_is_expired(1_000_001, 1_000));
    assert!(!deadline_is_expired(1_001_000, 1_000));
}

#[test]
fn product_ingress_uses_the_registered_protocol_capacity() {
    assert_eq!(
        AuthBusObjectiveBody::MAX_SOURCE_ENVELOPE_JSON_BYTES,
        32 * 1024
    );
    assert_eq!(
        AuthBusObjectiveBody::MAX_CANONICAL_BODY_JSON_BYTES,
        48 * 1024
    );
}

#[test]
fn compiled_admission_exposes_exact_execution_binding_but_abstain_does_not() {
    let compiled = record("run.binding", 31, RunStartObjectiveDispositionV1::Compiled);
    let binding = objective_execution_binding(&compiled, "compiled").expect("compiled binding");
    assert_eq!(
        binding.request_digest,
        compiled.admission.admitted_source_digest.to_string()
    );
    assert_eq!(
        binding.objective_digest,
        compiled.snapshot.objective_digest.to_string()
    );
    assert_eq!(
        binding.body_digest,
        compiled.runtime_body_digest.to_string()
    );
    assert_eq!(
        binding.artifact_set_digest,
        compiled.snapshot.artifact_set_digest.to_string()
    );
    assert_eq!(binding.authority_epoch, compiled.snapshot.authority_epoch);
    assert_eq!(binding.generation, compiled.snapshot.generation);
    assert_eq!(
        binding.fence_digest,
        compiled.snapshot.fence_digest.to_string()
    );
    assert_eq!(binding.deadline_ms, 100_000);

    assert!(objective_execution_binding(&compiled, "canonical_ready").is_none());
    let abstain = record(
        "run.abstain.binding",
        32,
        RunStartObjectiveDispositionV1::ExplicitAbstain,
    );
    assert!(objective_execution_binding(&abstain, "explicit_abstain").is_none());
}

#[test]
fn exact_publication_replay_retains_original_result_without_new_admission() {
    let first = record(
        "run.replay.original",
        7,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let (_temp, mut state) = state_with(first.clone());
    let original = state
        .journal
        .index_entry(&first.snapshot.run_id)
        .unwrap()
        .unwrap()
        .clone();
    let later = record(
        "run.replay.later",
        8,
        RunStartObjectiveDispositionV1::ExplicitAbstain,
    );
    state
        .journal
        .append_run_start(state.journal.head_digest(), later)
        .unwrap();
    state.replay_frontier = replay_frontier(&state.journal).unwrap();
    let head = state.journal.head_digest();

    // The original observation is at 1s. A later clock must not readmit the
    // already-durable source or change a previously published decision.
    for now_ms in [1_001, 10_000, 99_999] {
        require_replay_admission(&state, &first.authentication, &first.snapshot.run_id).unwrap();
        match resolve_authenticated_replay(
            &state,
            &first.authentication,
            &first.snapshot.run_id,
            now_ms,
            first.snapshot.generation,
            first.snapshot.fence_digest,
        )
        .unwrap()
        .unwrap()
        {
            ObjectiveReplayPublication::Run {
                publication,
                record,
            } => {
                assert_eq!(*record, first);
                assert_eq!(
                    publication,
                    codex_hepta_learning_ledger::checkpointed_run_start::RunStartAppendReceipt {
                        disposition: RunStartAppendDisposition::IdempotentReplay,
                        sequence: original.sequence,
                        record_digest: original.record_digest,
                        chain_digest: original.chain_digest,
                    }
                );
            }
            ObjectiveReplayPublication::Conflict { .. } => panic!("run became a conflict"),
        }
        assert_eq!(state.journal.head_digest(), head);
    }
}

#[test]
fn exact_publication_replay_rejects_every_authentication_substitution() {
    let first = record(
        "run.replay.auth",
        7,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let (_temp, state) = state_with(first.clone());
    let mut variants = vec![first.authentication.clone(); 8];
    variants[0].issuer_id = id("issuer.other");
    variants[1].key_epoch += 1;
    variants[2].message_id = id("message.other");
    variants[3].sequence += 1;
    variants[4].expires_at_ms += 1;
    variants[5].scope_digest = digest("other-scope");
    variants[6].signed_body_digest = digest("modified-source-body");
    variants[7].signature[0] ^= 1;
    for authentication in variants {
        assert!(
            resolve_authenticated_replay(
                &state,
                &authentication,
                &first.snapshot.run_id,
                10_000,
                first.snapshot.generation,
                first.snapshot.fence_digest,
            )
            .is_err()
        );
    }
    assert!(require_replay_admission(&state, &first.authentication, &id("run.other")).is_err());
}

#[test]
fn exact_publication_replay_cannot_extend_deadline_generation_or_fence() {
    let first = record(
        "run.replay.current",
        7,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let (_temp, state) = state_with(first.clone());
    for (now_ms, generation, fence) in [
        (
            100_000,
            first.snapshot.generation,
            first.snapshot.fence_digest,
        ),
        (
            10_000,
            first.snapshot.generation + 1,
            first.snapshot.fence_digest,
        ),
        (10_000, first.snapshot.generation, digest("other-fence")),
    ] {
        assert!(
            resolve_authenticated_replay(
                &state,
                &first.authentication,
                &first.snapshot.run_id,
                now_ms,
                generation,
                fence,
            )
            .is_err()
        );
    }
    let mut short_auth = record(
        "run.replay.expired-auth",
        9,
        RunStartObjectiveDispositionV1::ExplicitAbstain,
    );
    short_auth.authentication.expires_at_ms = 2_000;
    let (_temp, state) = state_with(short_auth.clone());
    assert!(
        resolve_authenticated_replay(
            &state,
            &short_auth.authentication,
            &short_auth.snapshot.run_id,
            2_000,
            short_auth.snapshot.generation,
            short_auth.snapshot.fence_digest,
        )
        .is_err()
    );
}

#[test]
fn exact_conflict_replay_retains_terminal_outcome_without_recompilation() {
    let first = record(
        "run.replay.seed",
        1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let (_temp, mut state) = state_with(first.clone());
    let mut authentication = first.authentication.clone();
    authentication.sequence = 2;
    authentication.message_id = id("message.conflict");
    let run_id = id("run.replay.conflict");
    let conflict_bytes = b"immutable-objective-conflict".to_vec();
    let conflict_digest = Digest32::of_bytes(&conflict_bytes);
    let head = state.journal.head_digest();
    state
        .journal
        .append_objective_conflict(
            head,
            codex_hepta_learning_ledger::checkpointed_run_start::RunStartConflictRecordV1 {
                authentication: authentication.clone(),
                admission: first.admission,
                run_id: run_id.clone(),
                runtime_body_digest: first.runtime_body_digest,
                conflict_digest,
                conflict_receipt_bytes: conflict_bytes,
            },
        )
        .unwrap();
    state.replay_frontier = replay_frontier(&state.journal).unwrap();
    let head = state.journal.head_digest();
    match resolve_authenticated_replay(&state, &authentication, &run_id, 99_999, 3, digest("fence"))
        .unwrap()
        .unwrap()
    {
        ObjectiveReplayPublication::Conflict {
            conflict_digest: actual,
        } => assert_eq!(actual, conflict_digest),
        ObjectiveReplayPublication::Run { .. } => panic!("conflict resurrected as a run"),
    }
    assert_eq!(state.journal.head_digest(), head);
}

// Historical integrity evidence for the owner-store fixture, not an opaque
// compiler admission capability. Production obtains these bytes from the compiler.
fn fixture_admission_proof(
    profile: codex_hepta_types::Digest32,
    source: codex_hepta_types::Digest32,
) -> codex_hepta_learning_ledger::checkpointed_run_start::RunStartAdmissionProofV1 {
    let mut bytes = b"hepta.objective.admission-proof.v1".to_vec();
    for identity in [
        codex_hepta_types::Digest32::of_bytes(b"fixture-envelope"),
        profile,
        codex_hepta_types::Digest32::of_bytes(b"fixture-context"),
        codex_hepta_types::Digest32::of_bytes(b"fixture-compiler-contract"),
        source,
    ] {
        bytes.extend_from_slice(identity.as_array());
    }
    let digest = codex_hepta_types::Digest32::of_bytes(&bytes);
    codex_hepta_learning_ledger::checkpointed_run_start::RunStartAdmissionProofV1::from_canonical_bytes(&bytes, digest)
        .unwrap_or_else(|error| panic!("fixture proof: {error:?}"))
}

#[test]
fn legacy_or_cross_bound_admission_proof_never_enters_runtime() {
    let mut coordinator = AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent.test".to_string(),
        supervisor_generation: 3,
        agentd_generation: 3,
        configuration_digest: digest("config").to_string(),
        ports_digest: digest("ports").to_string(),
        max_active_runs: 16,
    })
    .expect("coordinator");
    let mut missing = record(
        "run.missing-proof",
        12,
        RunStartObjectiveDispositionV1::Compiled,
    );
    missing.admission.objective_admission_proof = None;
    assert!(
        coordinator
            .start_revalidated_checkpointed_run_start(1, &missing)
            .is_err()
    );
    assert!(coordinator.run("run.missing-proof").is_none());
    let mut mismatched = record(
        "run.mismatched-proof",
        13,
        RunStartObjectiveDispositionV1::Compiled,
    );
    mismatched.admission.admitted_source_digest = digest("substitution");
    assert!(
        coordinator
            .start_revalidated_checkpointed_run_start(1, &mismatched)
            .is_err()
    );
    assert!(coordinator.run("run.mismatched-proof").is_none());
}

fn coordinator_for_projection() -> AgentRunCoordinator {
    AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent.test".to_string(),
        supervisor_generation: 3,
        agentd_generation: 3,
        configuration_digest: digest("config").to_string(),
        ports_digest: digest("ports").to_string(),
        max_active_runs: 16,
    })
    .expect("coordinator")
}

#[test]
fn checkpointed_deadline_floor_does_not_change_default_rounding() {
    let mut record = record(
        "run.fractional",
        40,
        RunStartObjectiveDispositionV1::Compiled,
    );
    record.admission.deadline_unix_micros = 1_000_001;
    let original = record.clone();
    let projected = runtime_projection(&record).expect("validated runtime projection");
    assert_eq!(projected.admission.deadline_unix_micros, 1_000_001);
    assert_eq!(record, original);
    let mut default = coordinator_for_projection();
    default
        .start_revalidated_run_start(999, &projected)
        .expect("unchanged default");
    assert_eq!(default.run("run.fractional").unwrap().deadline_ms, 1_001);
    let mut checkpointed = coordinator_for_projection();
    checkpointed
        .start_revalidated_checkpointed_run_start(999, &record)
        .expect("explicit admission");
    assert_eq!(
        checkpointed.run("run.fractional").unwrap().deadline_ms,
        1_000
    );
    assert_eq!(
        objective_execution_binding(&record, "compiled")
            .unwrap()
            .deadline_ms,
        1_000
    );
    assert!(
        coordinator_for_projection()
            .start_revalidated_checkpointed_run_start(1_000, &record)
            .is_err()
    );
    assert!(
        coordinator_for_projection()
            .start_revalidated_run_start(1_000, &projected)
            .is_ok()
    );
}

#[test]
fn checkpointed_projection_rejects_missing_or_cross_bound_proof() {
    let record = record(
        "run.proof-projection",
        41,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let original_proof = record.admission.objective_admission_proof.clone();
    let projected = runtime_projection(&record).expect("valid projection");
    assert_eq!(
        projected.authentication.signature,
        record.authentication.signature
    );
    assert_eq!(
        projected.objective_function_v1_bytes,
        record.objective_function_v1_bytes
    );
    assert_eq!(record.admission.objective_admission_proof, original_proof);
    let mut missing = record.clone();
    missing.admission.objective_admission_proof = None;
    assert!(runtime_projection(&missing).is_err());
    let mut mixed = record;
    mixed.admission.admitted_source_digest = digest("other source");
    assert!(runtime_projection(&mixed).is_err());
}

#[test]
fn execution_binding_is_checked_against_the_actual_floor_admission_receipt() {
    let value = record(
        "run.execution.receipt",
        1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let mut coordinator = coordinator_for_projection();
    let receipt = coordinator
        .start_revalidated_checkpointed_run_start(1_000, &value)
        .expect("actual compatibility admission");
    let binding = execution_binding_for_receipt(&value, &receipt).expect("same snapshot");
    assert_eq!(
        binding.deadline_ms,
        value.admission.deadline_unix_micros / 1_000
    );
    assert_eq!(
        binding.request_digest,
        value.admission.admitted_source_digest.to_string()
    );
    assert_eq!(binding.body_digest, value.runtime_body_digest.to_string());
    assert_eq!(
        binding.artifact_set_digest,
        value.snapshot.artifact_set_digest.to_string()
    );
    let mut changed = receipt;
    changed.deadline_ms += 1;
    assert!(execution_binding_for_receipt(&value, &changed).is_err());
}
