use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;

use codex_hepta_learning_ledger::checkpointed_run_start::RunStartAdmissionProofV1;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::*;

#[test]
fn configured_profile_change_cannot_rebind_the_existing_run_start_owner() {
    let (temp, _registry, agentd) =
        crate::state::checkpointed_objective_test_fixture().expect("private owner fixture");
    std::fs::set_permissions(
        &agentd.identity().home_root,
        std::fs::Permissions::from_mode(0o700),
    )
    .expect("private owner home");
    let profile_file = agentd.identity().home_root.join("objective-profile.json");
    let checkpoint_file = temp.path().join("objective-profile-checkpoint.json");
    let original = host_profile_json(1);
    std::fs::write(&profile_file, &original).expect("owner profile");
    std::fs::set_permissions(&profile_file, std::fs::Permissions::from_mode(0o600))
        .expect("private profile");
    let host =
        ObjectiveRuntimeHost::open(agentd.identity(), &profile_file, checkpoint_file.clone())
            .expect("initialize real journal and external checkpoint");
    drop(host);
    let checkpoint_before = std::fs::read(&checkpoint_file).expect("checkpoint bytes");
    std::fs::write(&profile_file, host_profile_json(2)).expect("different configured profile");
    let error =
        match ObjectiveRuntimeHost::open(agentd.identity(), &profile_file, checkpoint_file.clone())
        {
            Ok(_) => panic!("configured profile must not silently rebind its existing owner"),
            Err(error) => error,
        };
    assert!(error.to_string().contains("BindingMismatch"));
    assert_eq!(
        std::fs::read(&checkpoint_file).expect("unchanged checkpoint"),
        checkpoint_before
    );
    std::fs::write(&profile_file, original).expect("restore original configured profile");
    ObjectiveRuntimeHost::open(agentd.identity(), &profile_file, checkpoint_file)
        .expect("original owner identity remains recoverable");
}

fn host_profile_json(revision: u64) -> Vec<u8> {
    let resource = |name: &str| {
        serde_json::json!({
            "constraintId": format!("resource.{name}"),
            "axis": format!("resource.{name}.value"),
            "class": "task",
            "q32PerSourceUnit": 1,
            "evidenceSource": "profile.resource"
        })
    };
    let risk = serde_json::json!({
            "evidenceSource": "profile.risk",
            "class": "principal",
            "riskConstraintId": "risk.class",
            "riskAxis": "risk.class.value",
            "lowValueQ32": 0,
            "mediumValueQ32": 1,
            "highValueQ32": 2,
            "criticalValueQ32": 3,
            "rollbackConstraintId": "risk.rollback",
            "rollbackAxis": "risk.rollback.value",
            "rollbackNoneValueQ32": 0,
            "rollbackReversibleValueQ32": 1,
            "rollbackCompensatableValueQ32": 2,
            "rollbackIrreversibleValueQ32": 3,
            "compensationConstraintId": "risk.compensation",
            "compensationAxis": "risk.compensation.value",
            "compensationFalseValueQ32": 0,
            "compensationTrueValueQ32": 1,
            "abstentionConstraintId": "risk.abstention",
            "abstentionAxis": "risk.abstention.value",
            "abstentionRules": [{"sourceRule": "ask", "valueQ32": 1}]
    });
    serde_json::to_vec(&serde_json::json!({
        "profileId": "objective.profile.recovery.v1",
        "profileRevision": revision,
        "expectedInputSchemaDigest": digest("schema").to_string(),
        "expectedNormalizationProfileDigest": digest("normalization").to_string(),
        "principalScopeDigest": digest("principal").to_string(),
        "principalScope": "principal.recovery",
        "allowedLocales": ["en-US"],
        "maximumSourceAgeMicros": 60_000_000,
        "maximumFutureSkewMicros": 1_000_000,
        "deadlineRequired": true,
        "allowedTrustedSourceIdentities": ["adapter.console"],
        "constraints": [],
        "predicates": [],
        "actions": [{"sourceActionClass": "read", "actionId": "action.read"}],
        "softDimensions": [],
        "evidenceRequirements": [],
        "resources": {
            "timeMicros": resource("time"),
            "tokenCount": resource("tokens"),
            "computeMicros": resource("compute"),
            "memoryBytes": resource("memory"),
            "networkBytes": resource("network"),
            "externalEffectCount": resource("effects")
        },
        "risk": risk
    }))
    .expect("strict host profile JSON")
}

#[tokio::test]
async fn mixed_historical_proofs_recover_current_runs_without_profile_migration() {
    let (temp, registry, previous) =
        crate::state::checkpointed_objective_test_fixture().expect("owner fixture");
    let identity = previous.identity().clone();
    drop(previous);
    let agentd =
        AgentdState::new(identity, registry, /*event_capacity*/ 16).expect("restarted owner");
    agentd
        .refresh_generation()
        .expect("current Fleet generation");
    std::fs::set_permissions(
        &agentd.identity().home_root,
        std::fs::Permissions::from_mode(0o700),
    )
    .expect("private owner home");
    let cognitive =
        codex_hepta_cognitive_store::DurableCognitiveStore::open(&agentd.identity().layout)
            .await
            .expect("cognitive owner");
    agentd
        .attach_cognitive_store(Arc::new(cognitive))
        .expect("attach cognitive owner");
    agentd
        .mark_runtime_prerequisites_ready()
        .expect("owner prerequisites");
    agentd.mark_app_server_ready().expect("ready");

    let signer = SigningKey::from_bytes(&[81; 32]);
    let trust_file = agentd
        .identity()
        .home_root
        .join("objective-upgrade-trust.json");
    let public_key_hex = signer
        .verifying_key()
        .as_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect::<String>();
    std::fs::write(
        &trust_file,
        serde_json::to_vec(&serde_json::json!({
            "schema_version": 1,
            "agent_id": agentd.identity().agent_id.as_str(),
            "issuer_id": "adapter.console",
            "key_epoch": 1,
            "public_key_hex": public_key_hex,
            "revoked": false,
            "thread_ids": ["checkpointed-recovery-test-route"]
        }))
        .expect("trust JSON"),
    )
    .expect("write trust");
    std::fs::set_permissions(&trust_file, std::fs::Permissions::from_mode(0o600))
        .expect("private trust");
    let evidence = codex_hepta_evidence::HeptaEvidenceStore::open(
        &codex_state::SqliteConfig::from_sqlite_home(
            codex_utils_absolute_path::AbsolutePathBuf::from_absolute_path(
                &agentd.identity().home_root,
            )
            .expect("owner home"),
        ),
    )
    .await
    .expect("evidence owner");
    let frontier = evidence
        .authbus_replay_frontier_digest()
        .await
        .expect("initial frontier");
    drop(evidence);
    let authbus_checkpoint = temp.path().join("objective-upgrade-replay-checkpoint.json");
    std::fs::write(
        &authbus_checkpoint,
        serde_json::to_vec(&serde_json::json!({
            "schema_version": 1,
            "agent_id": agentd.identity().agent_id.as_str(),
            "generation": 1,
            "digest": frontier.to_string()
        }))
        .expect("checkpoint JSON"),
    )
    .expect("write checkpoint");
    std::fs::set_permissions(&authbus_checkpoint, std::fs::Permissions::from_mode(0o600))
        .expect("private checkpoint");
    let ingress = crate::authbus_ingress::TextIngress::open(
        agentd.identity(),
        trust_file,
        authbus_checkpoint,
    )
    .await
    .expect("AuthBus owner");
    assert!(agentd.authbus.set(Arc::new(ingress)).is_ok());

    let profile =
        ValidatedAdmissionProfileV1::new(crate::intelligence_product::test_objective_profile())
            .expect("frozen current profile");
    let key = profile.reuse_key();
    let now_ms = authbus_ingress::now_ms().expect("clock");
    let generation = agentd.current_generation().expect("generation");
    let checkpoint = TestCheckpoint::new();
    let owned_root = Arc::new(
        owned_root::ObjectiveRunStartOwnedRoot::open(agentd.identity(), key.profile_digest)
            .expect("explicit owned root"),
    );
    let root = owned_root.path().to_path_buf();
    let owner_binding = owned_root.binding();
    let mut journal = DurableRunStartStore::open(
        root.clone(),
        owner_binding,
        /*max_records_per_segment*/ 4,
        Box::new(checkpoint.clone()),
    )
    .expect("RunStart owner");
    // These owner-authored records exercise proof filtering after store open.
    // They do not simulate changing the configured profile: real Host::open
    // additionally binds the journal and external checkpoint to its digest.
    for (run_id, sequence, compiler_contract, profile_revision) in [
        (
            "run.upgrade.old-compiler",
            1,
            digest("previous-compiler-contract"),
            key.profile_revision,
        ),
        (
            "run.upgrade.current",
            2,
            key.compiler_contract_digest,
            key.profile_revision,
        ),
        (
            "run.upgrade.old-profile",
            3,
            key.compiler_contract_digest,
            key.profile_revision + 1,
        ),
    ] {
        let mut durable = record(run_id, sequence, RunStartObjectiveDispositionV1::Compiled);
        durable.admission.profile_id = profile.profile().profile_id.clone();
        durable.admission.profile_revision = profile_revision;
        durable.admission.profile_digest = key.profile_digest;
        durable.admission.observed_at_unix_micros = now_ms * 1_000;
        durable.admission.deadline_unix_micros = (now_ms + 60_000) * 1_000;
        let mut proof_bytes = b"hepta.objective.admission-proof.v1".to_vec();
        for identity in [
            digest("historical-envelope"),
            key.profile_digest,
            digest("historical-context"),
            compiler_contract,
            durable.admission.admitted_source_digest,
        ] {
            proof_bytes.extend_from_slice(identity.as_array());
        }
        durable.admission.objective_admission_proof = Some(
            RunStartAdmissionProofV1::from_canonical_bytes(
                &proof_bytes,
                Digest32::of_bytes(&proof_bytes),
            )
            .expect("historical integrity proof"),
        );
        durable.snapshot.generation = generation;
        durable.snapshot.fence_digest = objective_fence(agentd.identity(), generation);
        let claims = SignedMessageClaims {
            issuer_id: id("adapter.console"),
            key_epoch: Generation::new(1).expect("key epoch"),
            message_id: durable.authentication.message_id.clone(),
            subject_id: id(agentd.identity().agent_id.as_str()),
            scope_digest: objective_scope(agentd.identity()),
            payload_digest: durable.authentication.signed_body_digest,
            sequence,
            expires_at_ms: now_ms + 300_000,
        };
        durable.authentication.issuer_id = claims.issuer_id.clone();
        durable.authentication.scope_digest = claims.scope_digest;
        durable.authentication.expires_at_ms = claims.expires_at_ms;
        durable.authentication.signature = signer.sign(&claims.signing_bytes()).to_bytes();
        journal
            .append_run_start(journal.head_digest(), durable)
            .expect("durable publication");
    }
    drop(journal);
    let journal = DurableRunStartStore::open(
        root,
        owner_binding,
        /*max_records_per_segment*/ 4,
        Box::new(checkpoint),
    )
    .expect("recover mixed history");
    let host = ObjectiveRuntimeHost {
        owned_root,
        profile_digest: key.profile_digest,
        profile,
        state: Mutex::new(ObjectiveHostState {
            replay_frontier: replay_frontier(&journal)
                .expect("recover authenticated replay frontier"),
            journal,
            canonical: None,
            canonical_sealed: false,
        }),
    };
    host.reconcile(&agentd, generation, now_ms)
        .expect("upgrade must not block current recovery");
    assert_eq!(agentd.active_run_count().expect("active runs"), 1);
    host.reconcile(&agentd, generation, now_ms)
        .expect("idempotent current recovery");
    assert_eq!(agentd.active_run_count().expect("active runs"), 1);
    let state = host.state.lock().expect("objective owner");
    for run_id in ["run.upgrade.old-compiler", "run.upgrade.old-profile"] {
        let retained = state
            .journal
            .get(&id(run_id))
            .expect("read history")
            .expect("retained old proof");
        assert!(require_current_admission_proof(&retained.admission, &host.profile).is_err());
        assert!(require_replay_admission(&state, &retained.authentication, &id(run_id)).is_ok());
    }
    let current = state
        .journal
        .get(&id("run.upgrade.current"))
        .expect("read current")
        .expect("current proof");
    require_current_admission_proof(&current.admission, &host.profile)
        .expect("current proof remains live");
    assert!(
        agentd
            .start_checkpointed_run_start_record(current)
            .expect("current run identity")
            .idempotent
    );
}

#[tokio::test]
async fn live_checkpointed_host_rejects_another_state_and_profile_before_mutation() {
    let (temp, _registry, agentd) =
        crate::state::checkpointed_objective_test_fixture().expect("private owner");
    std::fs::set_permissions(
        &agentd.identity().home_root,
        std::fs::Permissions::from_mode(0o700),
    )
    .expect("private home");
    let profile_file = agentd
        .identity()
        .home_root
        .join("checkpointed-profile.json");
    std::fs::write(&profile_file, host_profile_json(1)).expect("profile");
    std::fs::set_permissions(&profile_file, std::fs::Permissions::from_mode(0o600))
        .expect("private profile");
    let checkpoint_file = temp.path().join("checkpointed-owner.json");
    let mut host =
        ObjectiveRuntimeHost::open(agentd.identity(), &profile_file, checkpoint_file.clone())
            .expect("actual checkpointed host");
    let checkpoint_before = std::fs::read(&checkpoint_file).expect("checkpoint");
    let head_before = host.state.lock().expect("owner").journal.head_digest();
    let (_other_temp, _other_registry, other) =
        crate::state::checkpointed_objective_test_fixture().expect("other owner");
    let error = host
        .reconcile(&other, other.identity().spawn_generation, 0)
        .expect_err("directory liveness must not authorize another State");
    assert!(error.to_string().contains("owned root identity changed"));
    let request = AuthBusObjectiveIngress {
        issuer_id: "adapter.console".into(),
        key_epoch: 1,
        message_id: "request.other-state".into(),
        sequence: 1,
        expires_at_ms: 0,
        signature_hex: String::new(),
        body: AuthBusObjectiveBody {
            spawn_generation: other.identity().spawn_generation,
            run_id: "run.other-state".into(),
            objective_revision: 1,
            source_envelope_json: String::new(),
            runtime_body_digest: String::new(),
            preference_state_digest: String::new(),
            model_tuple_digest: String::new(),
            prompt_registry_digest: String::new(),
            artifact_set_digest: String::new(),
            authority_epoch: 1,
            frozen_credit_v1: None,
        },
    };
    let error = match host
        .submit(&other, request, other.identity().spawn_generation)
        .await
    {
        Ok(_) => panic!("a different State must not reach publication"),
        Err(error) => error,
    };
    assert!(error.to_string().contains("owned root identity changed"));
    assert!(
        host.owned_root
            .require_identity(agentd.identity(), host.profile_digest)
            .is_ok()
    );
    host.profile_digest = digest("another configured profile");
    assert!(
        host.reconcile(&agentd, agentd.identity().spawn_generation, 0)
            .is_err(),
        "the selected profile must remain bound to the actual owned root"
    );
    assert_eq!(
        host.state.lock().expect("owner").journal.head_digest(),
        head_before
    );
    assert_eq!(
        std::fs::read(&checkpoint_file).expect("checkpoint"),
        checkpoint_before
    );
}
