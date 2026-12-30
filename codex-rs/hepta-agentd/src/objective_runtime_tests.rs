use std::fs::OpenOptions;

use codex_hepta_learning_ledger::RunStartAdmissionBindingV1;
use codex_hepta_learning_ledger::RunStartSnapshotV1;
use tempfile::TempDir;

use super::*;
use crate::AgentRunCoordinator;
use crate::RuntimeComposition;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn id(value: &str) -> StableId {
    StableId::new(value).expect("stable id")
}

pub(crate) fn record(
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

fn state_with(record: RunStartRecordV1) -> (TempDir, ObjectiveHostState) {
    let temp = TempDir::new().expect("temp");
    let path = temp.path().join("journal");
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(path)
        .expect("journal");
    let mut journal =
        DurableRunStartJournal::create(file, digest("binding"), /*max_records*/ 16)
            .expect("create journal");
    journal
        .append(Digest32::ZERO, record)
        .expect("append record");
    let highest_sequences = replay_frontier(&journal).expect("frontier");
    (
        temp,
        ObjectiveHostState {
            journal,
            highest_sequences,
            notes_cursor: 0,
        },
    )
}

#[cfg(unix)]
pub(crate) fn current_host_with(
    mut record: RunStartRecordV1,
) -> (
    TempDir,
    std::sync::Arc<ObjectiveRuntimeHost>,
    RunStartRecordV1,
) {
    let profile = crate::intelligence_product::test_objective_profile();
    let profile_digest = profile.digest().expect("valid profile");
    record.admission.profile_digest = profile_digest;
    let (temp, state) = state_with(record.clone());
    let host = ObjectiveRuntimeHost {
        profile,
        profile_digest,
        state: Mutex::new(state),
        #[cfg(target_os = "linux")]
        original_run_start_retention: None,
    };
    (temp, std::sync::Arc::new(host), record)
}

#[cfg(unix)]
impl ObjectiveRuntimeHost {
    /// Publish a fresh signed fixture run in this host's real durable journal.
    pub(crate) fn publish_fresh_test_run(
        &self,
        previous: &RunStartRecordV1,
        run_id: &str,
        identity: &AgentdIdentity,
        key: &ed25519_dalek::SigningKey,
    ) -> RunStartRecordV1 {
        use ed25519_dalek::Signer;

        let mut record = previous.clone();
        record.snapshot.run_id = id(run_id);
        assert_ne!(record.snapshot.run_id, previous.snapshot.run_id);
        record.authentication.message_id = id(&format!("message.{run_id}"));
        record.authentication.sequence = previous
            .authentication
            .sequence
            .checked_add(1)
            .expect("fresh fixture sequence");
        record.authentication.signed_body_digest = digest(&format!("signed:{run_id}"));
        let claims = SignedMessageClaims {
            issuer_id: record.authentication.issuer_id.clone(),
            key_epoch: Generation::new(record.authentication.key_epoch).unwrap(),
            message_id: record.authentication.message_id.clone(),
            subject_id: id(identity.agent_id.as_str()),
            scope_digest: record.authentication.scope_digest,
            payload_digest: record.authentication.signed_body_digest,
            sequence: record.authentication.sequence,
            expires_at_ms: record.authentication.expires_at_ms,
        };
        record.authentication.signature = key.sign(&claims.signing_bytes()).to_bytes();
        let mut state = self.state.lock().unwrap();
        assert_eq!(record.admission.profile_digest, self.profile_digest);
        require_replay_admission(&state, &record.authentication, &record.snapshot.run_id)
            .expect("fresh signed fixture admission");
        let before = state.journal.head_digest();
        state.journal.append(before, record.clone()).unwrap();
        assert_ne!(state.journal.head_digest(), before);
        state.highest_sequences = replay_frontier(&state.journal).unwrap();
        state
            .journal
            .get(&record.snapshot.run_id)
            .unwrap()
            .expect("published fresh fixture record")
            .clone()
    }
}

#[cfg(unix)]
#[tokio::test]
async fn current_read_survives_unrelated_durable_run_admission() {
    use crate::state::TestObjectiveClockCase as ClockCase;
    use crate::state::test_current_objective_fixture as fixture;
    use ed25519_dalek::Signer;

    let f = fixture(ClockCase::Current)
        .await
        .expect("current objective fixture");
    let proof = f.state.checked_current_objective("run.current").unwrap();
    let mut other = f.record.clone();
    other.snapshot.run_id = id("run.other");
    other.authentication.message_id = id("message.run.other");
    other.authentication.sequence += 1;
    let claims = SignedMessageClaims {
        issuer_id: other.authentication.issuer_id.clone(),
        key_epoch: Generation::new(other.authentication.key_epoch).unwrap(),
        message_id: other.authentication.message_id.clone(),
        subject_id: proof.snapshot().subject_id.clone(),
        scope_digest: other.authentication.scope_digest,
        payload_digest: other.authentication.signed_body_digest,
        sequence: other.authentication.sequence,
        expires_at_ms: other.authentication.expires_at_ms,
    };
    other.authentication.signature = f.key.sign(&claims.signing_bytes()).to_bytes();
    let host = f.state.objective_runtime.get().unwrap();
    let mut state = host.state.lock().unwrap();
    let before = state.journal.head_digest();
    state.journal.append(before, other.clone()).unwrap();
    assert_ne!(state.journal.head_digest(), before);
    drop(state);
    f.state.start_current_run_start_record(&other).unwrap();
    f.state.revalidate_current_objective(&proof).unwrap();
    assert_eq!(f.state.active_run_count().unwrap(), 2);
}

#[test]
fn durable_authentication_frontier_allows_only_exact_replay() {
    let first = record(
        "run.1",
        /*sequence*/ 7,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let (_temp, state) = state_with(first.clone());
    assert!(
        require_replay_admission(&state, &first.authentication, &first.snapshot.run_id).is_ok()
    );

    let other = record(
        "run.2",
        /*sequence*/ 7,
        RunStartObjectiveDispositionV1::Compiled,
    );
    assert!(
        require_replay_admission(&state, &other.authentication, &other.snapshot.run_id).is_err()
    );

    let newer = record(
        "run.2",
        /*sequence*/ 8,
        RunStartObjectiveDispositionV1::Compiled,
    );
    assert!(
        require_replay_admission(&state, &newer.authentication, &newer.snapshot.run_id).is_ok()
    );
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

    let compiled = record(
        "run.1",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    coordinator
        .start_revalidated_run_start(/*now_ms*/ 1, &compiled)
        .expect("compiled run");
    assert!(coordinator.run("run.1").is_some());

    let abstain = record(
        "run.2",
        /*sequence*/ 2,
        RunStartObjectiveDispositionV1::ExplicitAbstain,
    );
    assert!(
        coordinator
            .start_revalidated_run_start(/*now_ms*/ 1, &abstain)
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
    let mut legacy = record(
        "run.legacy",
        /*sequence*/ 12,
        RunStartObjectiveDispositionV1::Compiled,
    );
    legacy.objective_function_v1_digest = Digest32::ZERO;
    legacy.objective_function_v1_bytes.clear();
    assert!(
        coordinator
            .start_revalidated_run_start(/*now_ms*/ 1, &legacy)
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
    let mut durable = record(
        "run.trust",
        /*sequence*/ 21,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let claims = SignedMessageClaims {
        issuer_id: id("issuer.objective"),
        key_epoch: codex_hepta_types::Generation::new(/*value*/ 1).expect("epoch"),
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
fn frozen_credit_preview_requires_a_final_admitting_disposition() {
    use crate::AgentdIntelligenceAdmittedOutcomeV1;
    use crate::intuition_policy_service::finish_canonical_admission;

    for outcome in [
        AgentdIntelligenceAdmittedOutcomeV1::Abstained,
        AgentdIntelligenceAdmittedOutcomeV1::SlowPath,
    ] {
        let admission = finish_canonical_admission(Ok(outcome), /*policy_receipt*/ None)
            .expect("development outcome");
        assert!(!permits_frozen_credit_preview(admission.disposition()));
    }
    for nonadmitted in ["explicit_abstain", "unknown_future_disposition"] {
        assert!(!permits_frozen_credit_preview(nonadmitted));
    }
    for admitted in ["compiled", "canonical_ready"] {
        assert!(permits_frozen_credit_preview(admitted));
    }
}

#[path = "objective_history_tests.rs"]
mod history;
