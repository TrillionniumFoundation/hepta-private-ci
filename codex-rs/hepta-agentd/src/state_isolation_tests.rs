use std::fs;
#[cfg(unix)]
use std::fs::OpenOptions;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;

use super::*;
#[cfg(unix)]
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
#[cfg(unix)]
use codex_hepta_learning_ledger::DurableRunStartJournal;
#[cfg(unix)]
use codex_hepta_learning_ledger::RunStartAdmissionBindingV1;
#[cfg(unix)]
use codex_hepta_learning_ledger::RunStartAuthenticationV1;
#[cfg(unix)]
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
#[cfg(unix)]
use codex_hepta_learning_ledger::RunStartRecordV1;
#[cfg(unix)]
use codex_hepta_learning_ledger::RunStartSnapshotV1;
use codex_hepta_paths::HeptaFleetRoot;
#[cfg(unix)]
use codex_hepta_types::AuthorityPosture;
#[cfg(unix)]
use codex_hepta_types::Digest32;
#[cfg(unix)]
use codex_hepta_types::Generation;
#[cfg(unix)]
use codex_hepta_types::StableId;
#[cfg(unix)]
use ed25519_dalek::Signer;
#[cfg(unix)]
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use crate::AgentdPayload;
use crate::LifecycleSnapshot;
use crate::RunPhase;

#[cfg(target_os = "linux")]
#[path = "state_q24_completed_history_tests.rs"]
mod completed_history;

fn starting_fixture() -> anyhow::Result<(tempfile::TempDir, FleetRegistry, AgentdState)> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    #[cfg(unix)]
    fs::set_permissions(&root, fs::Permissions::from_mode(0o700))?;
    let fleet_path = root.join("fleet");
    let fleet_root = HeptaFleetRoot::parse(fleet_path.clone())?;
    let registry = FleetRegistry::initialize(fleet_root.clone())?;
    let workspace = root.join("workspace");
    fs::create_dir(&workspace)?;
    let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let manifest = AgentManifest::new(
        agent_id.clone(),
        WorkspaceBinding::new(&workspace, &fleet_root)?,
        ResourceBudget::local_default(),
    )?;
    let record = registry.register(manifest)?;
    registry.compare_and_transition(
        &agent_id,
        /*expected_generation*/ 0,
        AgentLifecycle::Starting,
    )?;
    let identity = AgentdIdentity {
        agent_id,
        layout: record.layout.clone(),
        spawn_generation: 1,
        fleet_root: fleet_path,
        workspace,
        resources: record.manifest.resources,
        home_root: record.layout.home_root().to_path_buf(),
        run_root: record.layout.run_root().to_path_buf(),
        control_socket: record.layout.agentd_control_socket().to_path_buf(),
        app_server_socket: record.layout.app_server_socket().to_path_buf(),
    };
    let state = AgentdState::new(identity, registry.clone(), /*event_capacity*/ 16)?;
    Ok((temp, registry, state))
}

pub(super) fn fixture() -> anyhow::Result<(tempfile::TempDir, FleetRegistry, AgentdState)> {
    let fixture = fixture_before_app_server_ready()?;
    fixture.2.mark_app_server_ready()?;
    Ok(fixture)
}

pub(super) fn fixture_before_app_server_ready()
-> anyhow::Result<(tempfile::TempDir, FleetRegistry, AgentdState)> {
    let (temp, registry, state) = starting_fixture()?;
    registry.compare_and_transition(
        &state.identity.agent_id,
        /*expected_generation*/ 1,
        AgentLifecycle::Running,
    )?;
    state.refresh_generation()?;
    Ok((temp, registry, state))
}

#[tokio::test]
async fn serving_agent_survives_unrelated_registry_corruption() {
    let (_temp, registry, state) = fixture().expect("runtime fixture");
    let peer = registry
        .layout()
        .agents_root()
        .join("019153a4-3088-7e03-a56a-9b1964f75dd3");
    fs::create_dir(peer).expect("incomplete peer");
    assert!(registry.load().is_err());
    state
        .refresh_generation()
        .expect("local generation remains valid");
    let response = state
        .response(
            /*request_id*/ 1,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::Lifecycle,
        )
        .await
        .expect("serving control response");
    assert_eq!(
        serde_json::to_value(response.payload).expect("serialize actual lifecycle"),
        serde_json::to_value(AgentdPayload::Lifecycle(LifecycleSnapshot {
            lifecycle: AgentLifecycle::Running,
            app_server_ready: true,
            fenced: false,
        }))
        .expect("serialize expected lifecycle")
    );
}

#[tokio::test]
async fn configured_intelligence_runner_is_not_advertised_without_daemon_ingress() {
    let (temp, _registry, state) = fixture().expect("runtime fixture");
    let before = state
        .response(
            /*request_id*/ 1,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::Capabilities,
        )
        .await
        .expect("initial capabilities");
    let signer = ed25519_dalek::SigningKey::from_bytes(&[41; 32]);
    let runner = crate::intelligence_authority_test_support::fixture_runner(
        temp.path().join("intelligence-authority.json"),
        crate::IntelligenceAuthorityVerifierV1 {
            signer_id: "authority.owner".to_string(),
            verifying_key: signer.verifying_key().to_bytes(),
            signer_key_epoch: 1,
        },
    )
    .expect("valid runner");
    if state.intelligence_product.set(Arc::new(runner)).is_err() {
        panic!("attach runner once");
    }

    let response = state
        .response(
            /*request_id*/ 2,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::Capabilities,
        )
        .await
        .expect("capabilities response");
    let AgentdPayload::Capabilities(capabilities) = response.payload else {
        panic!("capabilities payload");
    };
    let AgentdPayload::Capabilities(before) = before.payload else {
        panic!("initial capabilities payload");
    };
    assert_eq!(
        capabilities, before,
        "runner presence must not advertise an unconnected capability"
    );
}

#[test]
fn missing_local_record_immediately_fences_the_serving_agent() {
    let (_temp, _registry, state) = fixture().expect("runtime fixture");
    fs::remove_file(state.identity.layout.agent_config()).expect("remove local manifest");
    assert!(matches!(
        state.refresh_generation(),
        Err(AgentdError::GenerationFenced(_))
    ));
    assert!(state.is_fenced().expect("fenced state"));
}

#[test]
fn targeted_read_preserves_lifecycle_and_resource_fences() {
    let (_temp, registry, state) = fixture().expect("runtime fixture");
    // Separate owners: the original state holds a real prompt-registry lock.
    // A second host of the same directory is not a valid resource-fence fixture.
    let (_changed_temp, _changed_registry, mut changed) = fixture().expect("independent owner");
    changed.identity.resources.turn_queue_capacity += 1;
    assert!(matches!(
        changed.refresh_generation(),
        Err(AgentdError::GenerationFenced(_))
    ));
    registry
        .compare_and_transition(
            &state.identity.agent_id,
            /*expected_generation*/ 2,
            AgentLifecycle::Draining,
        )
        .expect("draining");
    state.refresh_generation().expect("drain remains valid");
    registry
        .compare_and_transition(
            &state.identity.agent_id,
            /*expected_generation*/ 3,
            AgentLifecycle::Stopped,
        )
        .expect("stopped");
    assert!(matches!(
        state.refresh_generation(),
        Err(AgentdError::GenerationFenced(_))
    ));
}

fn digest(byte: char) -> String {
    byte.to_string().repeat(64)
}

fn run_fence(state: &AgentdState, current_generation: u64) -> String {
    let mut material = b"hepta:agentd:objective-fence:v1\0".to_vec();
    material.extend_from_slice(state.identity.agent_id.as_str().as_bytes());
    material.extend_from_slice(&state.identity.spawn_generation.to_be_bytes());
    material.extend_from_slice(&current_generation.to_be_bytes());
    codex_hepta_contracts::Sha256Digest::for_bytes(&material)
        .as_str()
        .to_string()
}

#[tokio::test]
async fn daemon_control_owns_the_run_lifecycle_and_advertises_it() {
    let (_temp, _registry, state) = run_admission_tests::ready_fixture().await;

    let capabilities = state
        .response(
            /*request_id*/ 10,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::Capabilities,
        )
        .await
        .expect("capabilities");
    let AgentdPayload::Capabilities(capabilities) = capabilities.payload else {
        panic!("expected capabilities payload");
    };
    assert!(capabilities.capabilities.iter().any(|capability| {
        capability.id == crate::AGENTD_RUN_LIFECYCLE_CAPABILITY_ID
            && capability.major == crate::AGENTD_RUN_LIFECYCLE_CAPABILITY_MAJOR
            && capability.minor == crate::AGENTD_RUN_LIFECYCLE_CAPABILITY_MINOR
    }));

    let snapshot = crate::AgentRunSnapshot {
        run_id: "run.control.1".to_string(),
        request_digest: digest('1'),
        objective_digest: digest('2'),
        body_digest: digest('3'),
        artifact_set_digest: digest('4'),
        authority_epoch: 7,
        generation: 2,
        fence_digest: run_fence(&state, /*current_generation*/ 2),
        deadline_ms: u64::MAX - 1,
    };
    let mut stale_generation = snapshot.clone();
    stale_generation.run_id = "run.control.stale-generation".to_string();
    stale_generation.generation = 1;
    assert!(
        state
            .response(
                /*request_id*/ 11,
                /*spawn_generation*/ 1,
                crate::AgentdMethod::RunStart {
                    snapshot: stale_generation,
                },
            )
            .await
            .is_err()
    );

    let mut stale_fence = snapshot.clone();
    stale_fence.run_id = "run.control.stale-fence".to_string();
    stale_fence.fence_digest = digest('f');
    assert!(
        state
            .response(
                /*request_id*/ 11,
                /*spawn_generation*/ 1,
                crate::AgentdMethod::RunStart {
                    snapshot: stale_fence,
                },
            )
            .await
            .is_err()
    );

    let started = state
        .response(
            /*request_id*/ 11,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunStart {
                snapshot: snapshot.clone(),
            },
        )
        .await
        .expect("start run");
    let AgentdPayload::RunReceipt(started) = started.payload else {
        panic!("expected run receipt");
    };
    assert_eq!(started.phase, crate::AgentRunPhase::Admitted);
    assert_eq!(started.revision, 1);

    let attached = state
        .response(
            /*request_id*/ 12,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunAttachContext {
                expected_revision: started.revision,
                attachment: crate::AgentContextAttachment {
                    run_id: snapshot.run_id.clone(),
                    request_digest: snapshot.request_digest.clone(),
                    objective_digest: snapshot.objective_digest.clone(),
                    body_digest: snapshot.body_digest.clone(),
                    artifact_set_digest: snapshot.artifact_set_digest.clone(),
                    authority_epoch: snapshot.authority_epoch,
                    generation: snapshot.generation,
                    fence_digest: snapshot.fence_digest.clone(),
                    deadline_ms: snapshot.deadline_ms,
                    context_digest: digest('5'),
                    compilation_receipt_digest: digest('6'),
                },
            },
        )
        .await
        .expect("attach context");
    let AgentdPayload::RunReceipt(attached) = attached.payload else {
        panic!("expected run receipt");
    };
    assert_eq!(attached.phase, crate::AgentRunPhase::ContextAttached);
    assert_eq!(attached.revision, 2);

    let dispatched = state
        .response(
            /*request_id*/ 13,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunMarkDispatched {
                run_id: snapshot.run_id.clone(),
                expected_revision: attached.revision,
            },
        )
        .await
        .expect("mark dispatched");
    let AgentdPayload::RunReceipt(dispatched) = dispatched.payload else {
        panic!("expected run receipt");
    };
    assert_eq!(dispatched.phase, crate::AgentRunPhase::Dispatched);
    assert_eq!(dispatched.revision, 3);

    state.mark_draining().expect("begin local drain");
    assert!(
        state
            .response(
                /*request_id*/ 14,
                /*spawn_generation*/ 1,
                crate::AgentdMethod::RunStart {
                    snapshot: crate::AgentRunSnapshot {
                        run_id: "run.control.2".to_string(),
                        ..snapshot.clone()
                    },
                },
            )
            .await
            .is_err()
    );

    let status = state
        .response(
            /*request_id*/ 15,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunStatus {
                run_id: snapshot.run_id.clone(),
            },
        )
        .await
        .expect("run remains queryable during drain");
    let AgentdPayload::RunStatus {
        run: Some(draining),
    } = status.payload
    else {
        panic!("expected draining run status");
    };
    assert_eq!(draining.phase, crate::AgentRunPhase::Cancelling);
    assert_eq!(draining.cancel_reason.as_deref(), Some("agentd_shutdown"));

    let terminal = state
        .response(
            /*request_id*/ 16,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunObserveTerminal {
                run_id: snapshot.run_id,
                expected_revision: draining.revision,
                phase: crate::AgentRunPhase::Succeeded,
                terminal_observed: true,
            },
        )
        .await
        .expect("terminal observation during drain");
    let AgentdPayload::RunReceipt(terminal) = terminal.payload else {
        panic!("expected terminal receipt");
    };
    assert_eq!(terminal.phase, crate::AgentRunPhase::Succeeded);
    assert!(terminal.terminal_observed);
    assert_eq!(state.active_run_count().expect("active runs"), 0);

    let released = state
        .response(
            /*request_id*/ 17,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunReleaseClosed {
                run_id: terminal.run_id.clone(),
                expected_revision: terminal.revision,
            },
        )
        .await
        .expect("release closed run");
    let AgentdPayload::RunReceipt(released) = released.payload else {
        panic!("expected released run receipt");
    };
    assert_eq!(released.phase, crate::AgentRunPhase::Succeeded);
    assert_eq!(released, terminal);
    let journal_path = state.identity.home_root.join("runtime-codex-effects.jsonl");
    let journal_before = state
        .runs
        .lock()
        .expect("retained run owner")
        .effect_journal_bytes_for_test(&journal_path)
        .expect("released durable run history");

    let status = state
        .response(
            /*request_id*/ 18,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunStatus {
                run_id: released.run_id.clone(),
            },
        )
        .await
        .expect("status after release");
    let AgentdPayload::RunStatus { run } = status.payload else {
        panic!("expected run status");
    };
    assert_eq!(run, Some(released.clone()));
    let duplicate = state
        .response(
            /*request_id*/ 19,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunReleaseClosed {
                run_id: released.run_id.clone(),
                expected_revision: released.revision,
            },
        )
        .await
        .expect("idempotent release of the same closed run");
    let AgentdPayload::RunReceipt(duplicate) = duplicate.payload else {
        panic!("expected duplicate release receipt");
    };
    let mut expected = released;
    expected.idempotent = true;
    assert_eq!(duplicate, expected);
    assert_eq!(state.active_run_count().expect("active runs"), 0);
    assert_eq!(state.unresolved_run_count().expect("unresolved runs"), 0);
    assert_eq!(
        state
            .runs
            .lock()
            .expect("retained run owner")
            .effect_journal_bytes_for_test(&journal_path)
            .expect("retained durable run history"),
        journal_before
    );
}

#[cfg(unix)]
#[tokio::test]
async fn current_durable_run_start_requires_live_owner_trust() -> anyhow::Result<()> {
    let (temp, registry, previous) = fixture().expect("runtime fixture");
    let identity = previous.identity.clone();
    drop(previous);
    let state =
        AgentdState::new(identity, registry, /*event_capacity*/ 16).expect("restarted owner");
    state.refresh_generation().expect("current generation");
    fs::set_permissions(&state.identity.home_root, fs::Permissions::from_mode(0o700))
        .expect("private home");

    let cognitive =
        codex_hepta_cognitive_store::DurableCognitiveStore::open(&state.identity.layout)
            .await
            .expect("cognitive owner");
    state
        .attach_cognitive_store(Arc::new(cognitive))
        .expect("attach cognitive owner");
    state
        .mark_runtime_prerequisites_ready()
        .expect("owner prerequisites");
    state
        .mark_app_server_ready()
        .expect("ready after owner initialization");
    let key = SigningKey::from_bytes(&[77; 32]);
    let trust_file = state.identity.home_root.join("run-start-trust.json");
    let write_trust = |revoked: bool| {
        let public_key_hex = key
            .verifying_key()
            .as_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();
        let value = serde_json::json!({
            "schema_version": 1,
            "agent_id": state.identity.agent_id.as_str(),
            "issuer_id": "issuer:run-start",
            "key_epoch": 1,
            "public_key_hex": public_key_hex,
            "revoked": revoked,
            "thread_ids": ["run-start-test-route"]
        });
        fs::write(&trust_file, serde_json::to_vec(&value).expect("trust json"))
            .expect("write trust");
        fs::set_permissions(&trust_file, fs::Permissions::from_mode(0o600)).expect("private trust");
    };
    write_trust(false);
    // External replay checkpoint admission requires a canonical, symlink-free parent.
    let checkpoint_file = temp
        .path()
        .canonicalize()
        .expect("canonical checkpoint fixture parent")
        .join("run-start-replay-checkpoint.json");
    // The external fixture witness is captured from the canonical empty owner,
    // never invented from a label or recaptured from a suspect backup.
    let evidence = codex_hepta_evidence::HeptaEvidenceStore::open(
        &codex_state::SqliteConfig::from_sqlite_home(
            codex_utils_absolute_path::AbsolutePathBuf::from_absolute_path(
                &state.identity.home_root,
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
    let checkpoint = serde_json::json!({
        "schema_version": 1,
        "agent_id": state.identity.agent_id.to_string(),
        "generation": 1,
        "digest": frontier.to_string(),
    });
    fs::write(
        &checkpoint_file,
        serde_json::to_vec(&checkpoint).expect("checkpoint json"),
    )
    .expect("write checkpoint");
    fs::set_permissions(&checkpoint_file, fs::Permissions::from_mode(0o600))
        .expect("private checkpoint");
    let ingress = crate::authbus_ingress::TextIngress::open(
        state.identity(),
        trust_file.clone(),
        checkpoint_file,
    )
    .await
    .expect("open trust");
    state
        .authbus
        .set(Arc::new(ingress))
        .map_err(|_| ())
        .expect("attach trust");

    let now_ms = crate::authbus_ingress::now_ms().expect("clock");
    let scope = objective_run_scope(state.identity());
    let signed_body_digest = Digest32::of_bytes(b"signed objective body");
    let claims = SignedMessageClaims {
        issuer_id: StableId::new("issuer:run-start").expect("issuer"),
        key_epoch: Generation::new(/*value*/ 1).expect("key epoch"),
        message_id: StableId::new("message:run-start:1").expect("message"),
        subject_id: StableId::new(state.identity.agent_id.as_str()).expect("subject"),
        scope_digest: scope,
        payload_digest: signed_body_digest,
        sequence: 1,
        expires_at_ms: now_ms + 300_000,
    };
    let objective_bytes = b"compiled objective".to_vec();
    let objective_protocol_bytes = b"objective protocol v1".to_vec();
    let run_id = StableId::new("run.durable.current").expect("run id");
    let record = RunStartRecordV1 {
        authentication: RunStartAuthenticationV1 {
            issuer_id: claims.issuer_id.clone(),
            key_epoch: claims.key_epoch.get(),
            message_id: claims.message_id.clone(),
            sequence: claims.sequence,
            expires_at_ms: claims.expires_at_ms,
            scope_digest: claims.scope_digest,
            signed_body_digest,
            signature: key.sign(&claims.signing_bytes()).to_bytes(),
        },
        admission: RunStartAdmissionBindingV1 {
            profile_id: StableId::new("profile.run-start").expect("profile"),
            profile_revision: 1,
            profile_digest: Digest32::of_bytes(b"profile"),
            supplied_source_digest: Digest32::of_bytes(b"source"),
            intent_digest: Digest32::of_bytes(b"intent"),
            admitted_source_digest: Digest32::of_bytes(b"admitted source"),
            observed_at_unix_micros: now_ms * 1_000,
            deadline_unix_micros: (now_ms + 60_000) * 1_000,
            authority: AuthorityPosture::DENY_ALL,
        },
        disposition: RunStartObjectiveDispositionV1::Compiled,
        snapshot: RunStartSnapshotV1 {
            run_id: run_id.clone(),
            objective_digest: Digest32::of_bytes(&objective_bytes),
            hard_constraint_digest: Digest32::of_bytes(b"hard"),
            preference_state_digest: Digest32::of_bytes(b"preference"),
            model_tuple_digest: Digest32::of_bytes(b"model"),
            prompt_registry_digest: Digest32::of_bytes(b"prompt"),
            artifact_set_digest: Digest32::of_bytes(b"artifacts"),
            authority_epoch: 7,
            generation: 2,
            fence_digest: objective_run_fence(state.identity(), /*current_generation*/ 2)
                .parse()
                .expect("fence digest"),
        },
        runtime_body_digest: Digest32::of_bytes(b"body"),
        objective_semantic_bytes: objective_bytes,
        objective_function_v1_digest: Digest32::of_bytes(&objective_protocol_bytes),
        objective_function_v1_bytes: objective_protocol_bytes,
    };
    let journal_path = temp.path().join("run-start-current.journal");
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&journal_path)
        .expect("journal file");
    let mut journal = DurableRunStartJournal::create(
        file,
        Digest32::of_bytes(b"agentd run-start owner"),
        /*max_records*/ 4,
    )
    .expect("create journal");
    journal
        .append(Digest32::ZERO, record)
        .expect("append run start");

    let admitted = state
        .start_current_run_start(&journal, &run_id)
        .expect("current signed durable admission");
    assert_eq!(admitted.phase, RunPhase::Admitted);
    assert_eq!(admitted.generation, 2);
    let retained = journal
        .get(&run_id)?
        .ok_or_else(|| anyhow::anyhow!("original run start"))?;
    assert!(state.require_current_policy_run_start(retained).is_ok());
    let mut elapsed = retained.clone();
    elapsed.admission.deadline_unix_micros = now_ms
        .checked_mul(1_000)
        .ok_or_else(|| anyhow::anyhow!("fixture deadline overflow"))?;
    assert!(matches!(
        state.require_current_policy_run_start(&elapsed),
        Err(AgentdError::Protocol(message)) if message.contains("InvalidDeadline")
    ));

    write_trust(true);
    assert!(state.require_current_policy_run_start(retained).is_err());
    let second_id = StableId::new("run.durable.revoked").expect("run id");
    let mut second = journal
        .get(&run_id)
        .expect("journal")
        .expect("first record")
        .clone();
    second.snapshot.run_id = second_id.clone();
    second.authentication.message_id = StableId::new("message:run-start:2").expect("message");
    second.authentication.sequence = 2;
    let second_claims = SignedMessageClaims {
        issuer_id: second.authentication.issuer_id.clone(),
        key_epoch: Generation::new(second.authentication.key_epoch).expect("key epoch"),
        message_id: second.authentication.message_id.clone(),
        subject_id: StableId::new(state.identity.agent_id.as_str()).expect("subject"),
        scope_digest: second.authentication.scope_digest,
        payload_digest: second.authentication.signed_body_digest,
        sequence: second.authentication.sequence,
        expires_at_ms: second.authentication.expires_at_ms,
    };
    second.authentication.signature = key.sign(&second_claims.signing_bytes()).to_bytes();
    let predecessor = journal.head_digest();
    journal
        .append(predecessor, second)
        .expect("append revoked candidate");
    assert!(state.start_current_run_start(&journal, &second_id).is_err());
    assert!(
        state
            .runs
            .lock()
            .expect("runs")
            .run(second_id.as_str())
            .is_none()
    );
    Ok(())
}

#[tokio::test]
async fn final_use_revalidation_rejects_stale_spawn_generation_before_store_access() {
    let (_temp, _registry, state) = fixture().expect("runtime fixture");
    let result = state
        .response(
            /*request_id*/ 9,
            /*stale spawn_generation*/ /*spawn_generation*/ 0,
            crate::AgentdMethod::CognitiveContextRevalidate {
                snapshot_digest: "11".repeat(32),
                read_digest: "22".repeat(32),
                omitted_records: 0,
                items: Vec::new(),
                plan: None,
            },
        )
        .await;
    assert!(matches!(result, Err(AgentdError::GenerationFenced(_))));
}

#[cfg(not(unix))]
#[test]
fn private_owner_trust_refuses_unsupported_platform_ownership() {
    let (_temp, _registry, state) = fixture().expect("runtime fixture");
    let path = state.identity.home_root.join("run-start-trust.json");
    let error = crate::authbus_trust::read_private_owner_file(&path, state.identity(), 16_384)
        .expect_err("Unix ownership proof must not be synthesized on another platform");
    let AgentdError::Invalid(message) = error else {
        panic!("unsupported ownership checks must reject configuration");
    };
    assert_eq!(
        message,
        "AuthBus text: private owner configuration currently requires Unix ownership checks"
    );
}

#[tokio::test]
async fn async_generation_observation_retains_fresh_lifecycle_and_local_fences()
-> anyhow::Result<()> {
    let (_temp, registry, state) = fixture()?;
    state.refresh_generation_async().await?;
    registry.compare_and_transition(
        &state.identity.agent_id,
        /*expected_generation*/ 2,
        AgentLifecycle::Draining,
    )?;
    state.refresh_generation_async().await?;
    let observed = {
        let runtime = state.runtime.lock().map_err(poisoned_state)?;
        (
            runtime.current_generation,
            runtime.lifecycle,
            runtime.admission_open,
        )
    };
    assert_eq!(observed, (3, AgentLifecycle::Draining, false));
    fs::remove_file(state.identity.layout.agent_config())?;
    assert!(matches!(
        state.refresh_generation_async().await,
        Err(AgentdError::GenerationFenced(_))
    ));
    assert!(state.is_fenced()?);
    Ok(())
}

#[tokio::test]
async fn delayed_generation_observation_cannot_undo_a_newer_drain() -> anyhow::Result<()> {
    let (_temp, registry, state) = fixture()?;
    let prior = registry.load_agent(&state.identity.agent_id)?;
    registry.compare_and_transition(
        &state.identity.agent_id,
        /*expected_generation*/ 2,
        AgentLifecycle::Draining,
    )?;
    state.refresh_generation_async().await?;
    let before = {
        let runtime = state.runtime.lock().map_err(poisoned_state)?;
        (
            runtime.current_generation,
            runtime.lifecycle,
            runtime.admission_open,
        )
    };
    assert!(matches!(
        state.apply_generation_observation(before.0, Ok(prior)),
        Err(AgentdError::GenerationFenced(_))
    ));
    let after = {
        let runtime = state.runtime.lock().map_err(poisoned_state)?;
        (
            runtime.current_generation,
            runtime.lifecycle,
            runtime.admission_open,
        )
    };
    assert_eq!(after, before);
    assert_eq!(after, (3, AgentLifecycle::Draining, false));
    Ok(())
}

#[tokio::test]
async fn overlapping_generation_observations_preserve_newer_readiness_and_drain()
-> anyhow::Result<()> {
    let (_temp, registry, state) = starting_fixture()?;
    let cognitive = CognitiveStore::open(&state.identity.layout).await?;
    state.attach_cognitive_store(Arc::new(cognitive))?;
    state.mark_runtime_prerequisites_ready()?;
    state.mark_app_server_ready()?;

    for (next_lifecycle, expected_generation, expected_ready) in [
        (AgentLifecycle::Running, 2, true),
        (AgentLifecycle::Draining, 3, false),
    ] {
        // Stop the first refresh at the exact read/apply boundary. A second
        // refresh observes and applies the real durable successor first.
        let generation_before_read = state
            .runtime
            .lock()
            .map_err(poisoned_state)?
            .current_generation;
        let prior = registry.load_agent(&state.identity.agent_id)?;
        registry.compare_and_transition(
            &state.identity.agent_id,
            generation_before_read,
            next_lifecycle,
        )?;
        state.refresh_generation_async().await?;
        let before = {
            let runtime = state.runtime.lock().map_err(poisoned_state)?;
            (
                runtime.current_generation,
                runtime.lifecycle,
                runtime.app_server_ready,
                runtime.required_ports_ready,
                runtime.admission_open,
                runtime.fenced,
            )
        };
        assert_eq!(
            before,
            (
                expected_generation,
                next_lifecycle,
                expected_ready,
                expected_ready,
                expected_ready,
                false,
            )
        );

        // Overlap does not excuse an identity/resource mismatch. These checks
        // must precede the no-mutation branch for an older valid generation.
        let mut invalid = prior.clone();
        invalid.manifest.resources.turn_queue_capacity += 1;
        assert!(matches!(
            state.apply_generation_observation(generation_before_read, Ok(invalid)),
            Err(AgentdError::GenerationFenced(_))
        ));
        assert_eq!(
            state.apply_generation_observation(generation_before_read, Ok(prior))?,
            GenerationObservationOutcome::Superseded
        );
        // The actual refresh must complete a fresh owner read before success.
        state.refresh_generation_async().await?;
        let after = {
            let runtime = state.runtime.lock().map_err(poisoned_state)?;
            (
                runtime.current_generation,
                runtime.lifecycle,
                runtime.app_server_ready,
                runtime.required_ports_ready,
                runtime.admission_open,
                runtime.fenced,
            )
        };
        assert_eq!(after, before);
    }
    Ok(())
}

#[tokio::test(flavor = "current_thread")]
async fn queued_generation_observation_does_not_hide_a_durable_regression() -> anyhow::Result<()> {
    let (_temp, registry, state) = starting_fixture()?;
    let held = Arc::clone(&state.generation_reads)
        .acquire_many_owned(u32::try_from(generation_read::CAPACITY)?)
        .await?;
    let observation = state.refresh_generation_async();
    tokio::pin!(observation);
    // Poll the actual public refresh through its watermark capture. All read
    // permits are held, so it must stop before starting its owner observation.
    std::future::poll_fn(|context| {
        assert!(matches!(
            std::future::Future::poll(observation.as_mut(), context),
            std::task::Poll::Pending
        ));
        std::task::Poll::Ready(())
    })
    .await;

    let running = registry.compare_and_transition(
        &state.identity.agent_id,
        /*expected_generation*/ 1,
        AgentLifecycle::Running,
    )?;
    // The synchronous observer applies the successor while the original async
    // refresh remains queued. It does not use the async read permits.
    state.refresh_generation()?;
    let generation = running.generation;
    fs::remove_file(
        state
            .identity
            .run_root
            .join(format!("lifecycle-{generation:020}.json")),
    )?;
    let regressed = registry.load_agent(&state.identity.agent_id)?;
    assert_eq!(
        (
            regressed.lifecycle.generation,
            regressed.lifecycle.lifecycle
        ),
        (1, AgentLifecycle::Starting)
    );

    drop(held);
    // This SAME future first reads Starting with its old watermark, receives
    // Superseded, then must read again with Running as its watermark and fail.
    // Treating Superseded as success would make this assertion fail.
    assert!(matches!(
        observation.await,
        Err(AgentdError::GenerationFenced(message))
            if message == "agent lifecycle observation predates the applied generation"
    ));
    assert!(matches!(
        state.refresh_generation(),
        Err(AgentdError::GenerationFenced(message))
            if message == "agent lifecycle observation predates the applied generation"
    ));
    let runtime = state.runtime.lock().map_err(poisoned_state)?;
    assert_eq!(
        (runtime.current_generation, runtime.lifecycle),
        (generation, AgentLifecycle::Running)
    );
    Ok(())
}

#[tokio::test]
async fn late_readiness_cannot_reopen_a_draining_agent() -> anyhow::Result<()> {
    for trigger in ["local_running", "local_starting", "supervisor"] {
        let (_temp, registry, previous) = fixture()?;
        let identity = previous.identity.clone();
        drop(previous);
        let state = AgentdState::new(identity, registry.clone(), /*event_capacity*/ 16)?;
        let cognitive =
            codex_hepta_cognitive_store::DurableCognitiveStore::open(&state.identity.layout)
                .await?;
        state.attach_cognitive_store(Arc::new(cognitive))?;
        state.mark_runtime_prerequisites_ready()?;
        if trigger != "local_starting" {
            state.refresh_generation_async().await?;
        }
        state.mark_app_server_ready()?;
        {
            let runtime = state.runtime.lock().map_err(poisoned_state)?;
            assert!(runtime.app_server_ready);
            assert!(runtime.required_ports_ready);
            assert!(runtime.critical_stores_ready);
            assert!(runtime.revocation_ready);
            assert_eq!(runtime.admission_open, trigger != "local_starting");
        }

        if trigger == "supervisor" {
            registry.compare_and_transition(
                &state.identity.agent_id,
                /*expected_generation*/ 2,
                AgentLifecycle::Draining,
            )?;
            state.refresh_generation_async().await?;
        } else {
            state.mark_draining()?;
        }
        // An already queued readiness callback may arrive after drain starts.
        state.mark_app_server_ready()?;
        // In the starting case, this is also a late, valid Running observation.
        state.refresh_generation_async().await?;
        let generation = {
            let runtime = state.runtime.lock().map_err(poisoned_state)?;
            assert_eq!(
                (
                    runtime.app_server_ready,
                    runtime.required_ports_ready,
                    runtime.admission_open,
                ),
                (false, false, false),
                "{trigger}",
            );
            runtime.current_generation
        };

        let response = state
            .response(
                /*request_id*/ 30,
                /*spawn_generation*/ 1,
                crate::AgentdMethod::Lifecycle,
            )
            .await?;
        let AgentdPayload::Lifecycle(lifecycle) = response.payload else {
            anyhow::bail!("lifecycle response expected");
        };
        assert!(!lifecycle.app_server_ready, "{trigger}");
        assert!(
            state
                .response(
                    /*request_id*/ 31,
                    /*spawn_generation*/ 1,
                    crate::AgentdMethod::RunStart {
                        snapshot: crate::AgentRunSnapshot {
                            run_id: format!("run.late-ready.{trigger}"),
                            request_digest: digest('1'),
                            objective_digest: digest('2'),
                            body_digest: digest('3'),
                            artifact_set_digest: digest('4'),
                            authority_epoch: 7,
                            generation,
                            fence_digest: run_fence(&state, generation),
                            deadline_ms: u64::MAX - 1,
                        },
                    },
                )
                .await
                .is_err(),
            "{trigger}",
        );
    }
    Ok(())
}

#[cfg(unix)]
pub(super) fn fixture_with_constructor(
    construct: impl FnOnce(AgentdIdentity, FleetRegistry, usize) -> Result<AgentdState, AgentdError>,
) -> anyhow::Result<(tempfile::TempDir, FleetRegistry, AgentdState)> {
    let fixture = fixture_before_app_server_ready_with_constructor(construct)?;
    fixture.2.mark_app_server_ready()?;
    Ok(fixture)
}

#[cfg(unix)]
pub(super) fn fixture_before_app_server_ready_with_constructor(
    construct: impl FnOnce(AgentdIdentity, FleetRegistry, usize) -> Result<AgentdState, AgentdError>,
) -> anyhow::Result<(tempfile::TempDir, FleetRegistry, AgentdState)> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    #[cfg(unix)]
    fs::set_permissions(&root, fs::Permissions::from_mode(0o700))?;
    let fleet_path = root.join("fleet");
    let fleet_root = HeptaFleetRoot::parse(fleet_path.clone())?;
    let registry = FleetRegistry::initialize(fleet_root.clone())?;
    let workspace = root.join("workspace");
    fs::create_dir(&workspace)?;
    let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let manifest = AgentManifest::new(
        agent_id.clone(),
        WorkspaceBinding::new(&workspace, &fleet_root)?,
        ResourceBudget::local_default(),
    )?;
    let record = registry.register(manifest)?;
    registry.compare_and_transition(
        &agent_id,
        /*expected_generation*/ 0,
        AgentLifecycle::Starting,
    )?;
    let identity = AgentdIdentity {
        agent_id,
        layout: record.layout.clone(),
        spawn_generation: 1,
        fleet_root: fleet_path,
        workspace,
        resources: record.manifest.resources,
        home_root: record.layout.home_root().to_path_buf(),
        run_root: record.layout.run_root().to_path_buf(),
        control_socket: record.layout.agentd_control_socket().to_path_buf(),
        app_server_socket: record.layout.app_server_socket().to_path_buf(),
    };
    let state = construct(identity, registry.clone(), /*event_capacity*/ 16)?;
    registry.compare_and_transition(
        &state.identity.agent_id,
        /*expected_generation*/ 1,
        AgentLifecycle::Running,
    )?;
    state.refresh_generation()?;
    Ok((temp, registry, state))
}

#[path = "state_run_admission_tests.rs"]
mod run_admission_tests;
