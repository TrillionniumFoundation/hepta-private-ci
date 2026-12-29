//! Original private a09f6a4 regression, adapted to the current owner APIs.
//! The test caller uses one explicitly selected tabular Cell as a read-only
//! input to a real Agentd turn. The local Responses server and keys are fixtures.
//! No selection or prediction is an effect grant.
#![cfg(unix)]

use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use app_test_support::MockResponsesConfig;
use codex_hepta_agentd::AgentdSharedReplayHostV1;
use codex_hepta_agentd::PublishedSharedTerminalModelV1;
use codex_hepta_agentd::SharedTerminalCellError;
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use codex_hepta_learning_artifacts as art;
use codex_hepta_learning_ledger as log;
use codex_hepta_memory as memory;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use core_test_support::responses;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use tokio_util::sync::CancellationToken;

#[path = "support/terminal_cell_owner.rs"]
mod cell;
#[path = "support/native_capture_effect.rs"]
mod effect;
#[allow(
    dead_code,
    reason = "the shared test issuer uses the clock from this module"
)]
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[path = "support/terminal_publication_owner.rs"]
mod publication;
mod support;

use cell::digest;
use cell::id;
use owners::TestResult;
use support::fleet;

// Owner fixture time is separate from the Unix clock of Memory and FinalUse.
const OWNER_TIME: u64 = 50;
const SCOPE: &str = "b04.terminal";
const FIRST: &str = "b04-first";
const NEXT: &str = "b04-next";
const STOP: &str = "b04-stopped";

struct SelectedInput<'a> {
    policy: &'a art::ArtifactSelectionVerifierV1,
    ticket: &'a art::SignedArtifactSelectionV1,
    pin: &'a TabularPayloadPinV1,
    owner: &'a art::LearningArtifactOwnerService,
    ledger: &'a log::LedgerWriter,
    host: &'a AgentdSharedReplayHostV1,
    model: PublishedSharedTerminalModelV1,
    selected: art::RevalidatingCandidate,
}

impl SelectedInput<'_> {
    // Same entry for both successful requests and the post-revocation attempt.
    async fn submit(
        &mut self,
        request_id: &str,
        driver: &AppServerModelDriver,
        control: &mut DurableInferenceControl,
    ) -> TestResult<Option<TabularOperatorPredictionV1>> {
        let current = self.owner.current_registry_view(OWNER_TIME)?;
        let verified = self.policy.verify(self.ticket, &current, OWNER_TIME)?;
        assert_eq!(verified.authority(), AuthorityPosture::DENY_ALL);
        assert_eq!(
            verified.artifact_id(),
            &self.selected.spec().manifest.artifact_id
        );
        let sensor = id("b04-state");
        let action = id("read");
        let prediction = match self
            .host
            .predict_published(
                &mut self.model,
                self.ledger,
                self.owner,
                &sensor,
                &action,
                OWNER_TIME,
            )
            .await
        {
            Ok(value) => value,
            Err(SharedTerminalCellError::Source(memory::CognitiveStoreError::AccessDenied(_))) => {
                return Ok(None);
            }
            Err(error) => return Err(error.into()),
        };
        // Decode the independently selected files, compare the entire observed
        // prediction and only pass the synthetic action and value to localhost.
        let from_selection = self.selected.with_current(
            self.owner.current_registry_view(OWNER_TIME)?,
            OWNER_TIME,
            |bytes| {
                let decoded = LoadedTabularOperatorV1::from_pinned_payload(bytes, self.pin)?;
                decoded.predict(&sensor, &action)
            },
        )??;
        assert_eq!(prediction, from_selection);
        assert_eq!(prediction.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(prediction.artifact_id, self.ticket.artifact_id);
        assert!(prediction.learned && prediction.synthetic);
        let action = prediction.action_id.as_str();
        let value = prediction.value.raw();
        let prompt = format!("Report the fixture observation {request_id} {action} {value}.");
        let output = driver
            .run(
                control,
                NativeAdmission {
                    request_id: request_id.to_owned(),
                    maximum_in_flight: 1,
                },
                prompt,
                /*context_query*/ None,
                &CancellationToken::new(),
            )
            .await?;
        assert!(output.succeeded());
        let durable = control
            .native_record(request_id)
            .ok_or("missing dispatch record")?;
        assert_eq!(durable.observation.as_ref(), Some(&output));
        let dispatch = durable.dispatch.as_ref().ok_or("missing dispatch")?;
        assert!(
            dispatch
                .codex_authority_witness_sha256
                .as_ref()
                .is_some_and(|s| s.len() == 64)
        );
        assert_eq!(dispatch.codex_authority_epoch, Some(9));
        assert_eq!(dispatch.codex_revocation_revision, Some(1));
        Ok(Some(prediction))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn selected_input_reopens_for_next_turn_then_replay_revocation_stops_use() -> TestResult<()> {
    let mut fleet = fleet::FleetHarness::new()?;
    let agent = fleet.register("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12", "b04-consumer")?;
    let provider = responses::start_mock_server().await;
    MockResponsesConfig::new(&provider.uri()).write(agent.layout.home_root())?;
    let replies = [FIRST, NEXT].map(|label| {
        responses::sse(vec![
            responses::ev_assistant_message(label, "observed"),
            responses::ev_completed(label),
        ])
    });
    let observed = responses::mount_sse_sequence(&provider, replies.into()).await;

    let root = tempfile::tempdir()?;
    let source_id = AgentId::parse("00000000-0000-4000-8000-000000000031")
        .map_err(|error| error.to_string())?;
    let layout = codex_hepta_paths::HeptaFleetRoot::parse(root.path().join("source-fleet"))?
        .layout()
        .agent(&source_id);
    let access = memory::CognitiveAccess::agent_private(source_id);
    let source = Arc::new(memory::CognitiveStore::open(&layout).await?);
    let now = i64::try_from(owners::now_ms()? / 1_000)?;
    let citation = source
        .append_source(
            &access,
            &memory::SourceDraft {
                scope: memory::CognitiveScope::AgentPrivate,
                kind: memory::LedgerSourceKind::PersistedToolResult,
                event_key: "b04.observed".into(),
                content: b"two synthetic observations".to_vec(),
                observed_at_unix_seconds: now,
            },
        )
        .await?;
    let fact = source
        .remember_memory(
            &access,
            &memory::MemoryDraft {
                stable_key: "b04.observed".into(),
                revision: memory::MemoryRevisionDraft {
                    scope: memory::CognitiveScope::AgentPrivate,
                    content: "two synthetic observations".into(),
                    verification: memory::MemoryVerification::Verified,
                    lifecycle: memory::MemoryLifecycleState::Active,
                    valid_from_unix_seconds: now,
                    valid_to_unix_seconds: None,
                    citations: vec![citation],
                },
            },
        )
        .await?;
    let consumer = memory::FederationConsumerAccess::new(
        agent.agent_id.clone(),
        memory::workspace_binding_digest(&agent.workspace),
    );
    let grant = memory::SharedExperienceGrantV1 {
        memory_id: fact.id.memory_id,
        memory_revision: fact.id.revision,
        consumer: consumer.clone(),
        purpose: memory::SharedExperiencePurposeV1::Replay {
            parameter_scope: SCOPE.into(),
            artifact_consumer: agent.agent_id.clone(),
        },
        expires_at_unix_seconds: now + 3_600,
    };
    let replay = source
        .grant_shared_experience(&access, &grant, /*expected_revision*/ 0)
        .await?;
    let fixture = cell::Fixture::new();
    let mut ledger = fixture.writer();
    let support: Digest32 = replay
        .source_support_digest()
        .as_str()
        .parse()
        .map_err(|_| "invalid fixture support digest")?;
    for (action, reward) in [("read", FixedQ32::ONE), ("abstain", FixedQ32::ZERO)] {
        let mut decision = cell::decision();
        decision.record_id = id(&format!("b04.{action}.decision"));
        decision.episode_id = id(&format!("b04.{action}.episode"));
        decision.selected_candidate_id = id(action);
        decision.support_digest = support;
        let mut outcome = cell::outcome(
            &format!("b04.{action}.observed"),
            &format!("b04.{action}.outcome"),
            /*predecessor*/ None,
            reward.raw(),
        );
        outcome.episode_id = decision.episode_id.clone();
        let generator = cell::sign(
            ledger.verifier(),
            "generator",
            log::LearningEvidenceRoleV1::Generator,
            &log::decision_signing_payload_v2(&decision)?,
        );
        let observer = cell::sign(
            ledger.verifier(),
            "observer",
            log::LearningEvidenceRoleV1::Observer,
            &log::outcome_signing_payload_v2(&outcome),
        );
        let head = ledger.witness_frontier()?.anchor.chain_digest;
        let result = ledger.append_decision(head, decision, &generator, OWNER_TIME)?;
        ledger.append_outcome(result.chain_digest, outcome, &observer, OWNER_TIME)?;
    }
    let plan = log::DatasetFreezePlanV2 {
        snapshot_id: id("b04.frozen"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("b04.observations"),
    };
    let evaluation = cell::sign(
        ledger.verifier(),
        "evaluator",
        log::LearningEvidenceRoleV1::Evaluator,
        &log::dataset_freeze_signing_payload_v2(&ledger.snapshot()?, &plan)?,
    );
    let data = ledger.freeze_dataset(plan, &evaluation, OWNER_TIME)?;
    let profile = TerminalCellProfileV1 {
        artifact_id: id("b04.cell"),
        producer_id: id("b04.producer"),
        generation: Generation::new(/*value*/ 1).expect("non-zero fixture generation"),
        sensor_id: id("b04-state"),
        objective_digest: digest("objective"),
        run_snapshot_digest: digest("run-snapshot"),
        unit_profile_digest: digest("reward-units"),
        action_ids: vec![id("abstain"), id("read")],
        minimum_samples_per_action: 1,
    };
    let host = AgentdSharedReplayHostV1::new(
        Arc::clone(&source),
        consumer.clone(),
        SCOPE.into(),
        agent.agent_id.clone(),
    )?;
    let candidate = host
        .train(replay.policy_id(), &ledger, &data, profile, OWNER_TIME)
        .await?;
    let artifact = candidate.artifact();
    let files = publication::PublicationFixture::new(artifact.producer_id.clone());
    let mut owner = art::LearningArtifactOwnerService::open(files.config.clone())?;
    let publish = files.request(&owner, artifact, candidate.source_use_digest());
    let publication = host
        .publish(candidate.clone(), &ledger, &mut owner, publish.clone())
        .await?;
    let ack = publication.receipt().clone();
    let head = owner.current_registry_view(OWNER_TIME)?;
    assert_eq!(head.receipt().head_digest, ack.registry_head_digest);
    let manifest = head
        .registry()
        .manifest(&artifact.artifact_id)
        .ok_or("no current manifest")?;
    let pin = TabularPayloadPinV1 {
        payload_digest: manifest.content_digest,
        artifact_digest: artifact.artifact_digest,
        objective_digest: artifact.objective_digest,
        dataset_digest: artifact.dataset_digest,
        sensor_core_digest: artifact.sensor_core_digest,
        training_profile_digest: artifact.training_profile_digest,
        generation: artifact.generation,
    };
    let test_key = SigningKey::from_bytes(&[67; 32]);
    let trusted = art::TrustedArtifactSelectorV1 {
        selector_id: id("b04.selector"),
        verifying_key: test_key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: 1,
        expires_at: 100,
        revoked_at: None,
    };
    let trust = &files.config.trust;
    let mut ticket = art::SignedArtifactSelectionV1 {
        selection_id: id("b04.selection"),
        artifact_id: manifest.artifact_id.clone(),
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: trust.withdrawal_scope_digest,
        registry_head_digest: head.receipt().head_digest,
        current_witness_digest: head.witness_digest(),
        current_trust_digest: head.trust_digest(),
        artifact_kind: manifest.kind,
        artifact_generation: manifest.generation,
        predecessor_id: manifest.predecessor_id.clone(),
        content_digest: manifest.content_digest,
        objective_digest: manifest.objective_digest,
        support_digest: manifest.support_digest,
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
        selector_id: trusted.selector_id.clone(),
        selector_credential_digest: digest("b04.selector-credential"),
        signing_key_digest: Digest32::of_bytes(&trusted.verifying_key),
        authority_epoch: 1,
        issued_at: OWNER_TIME,
        expires_at: 80,
        signature: [0; 64],
    };
    ticket.signature = test_key.sign(&ticket.signing_bytes()).to_bytes();
    let policy = art::ArtifactSelectionVerifierV1::new(
        art::ArtifactSelectionTrustV1 {
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: trust.withdrawal_scope_digest,
            minimum_authority_epoch: 1,
            selectors: vec![trusted],
        },
        trust,
    )?;
    let verified = policy.verify(&ticket, &head, OWNER_TIME)?;
    let selection_digest = verified.selection_digest();
    let (snapshot, payload) = files.files(&owner, artifact);
    let selected = art::load_selected_candidate(snapshot, payload, verified)?;
    let (snapshot, payload) = files.files(&owner, artifact);
    let model = host
        .load_published(publication, &ledger, snapshot, payload, &owner, OWNER_TIME)
        .await?;
    let mut input = SelectedInput {
        policy: &policy,
        ticket: &ticket,
        pin: &pin,
        owner: &owner,
        ledger: &ledger,
        host: &host,
        model,
        selected,
    };

    fleet.start(&agent)?;
    let (_, before) = fleet.wait_ready(&agent, /*generation*/ 1).await?;
    assert!(before.ready && !before.fenced);
    let (authorizer, issuer) = effect::start(
        &root.path().join("effect"),
        agent.agent_id.to_string(),
        /*expected_claims*/ 2,
    )
    .await?;
    let authorizer = Arc::new(authorizer);
    let make_driver = |generation| -> TestResult<AppServerModelDriver> {
        Ok(AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: agent.layout.agentd_control_socket().to_path_buf(),
            agent_id: agent.agent_id.clone(),
            generation,
            model: "gpt-5.2".to_owned(),
            timeout: Duration::from_secs(/*secs*/ 20),
        })?
        .with_turn_start_authorizer(authorizer.clone()))
    };
    let first_driver = make_driver(/*generation*/ 1)?;
    let journal = root.path().join("ordinary.journal");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
    let first = input
        .submit(FIRST, &first_driver, &mut control)
        .await?
        .ok_or("first denied")?;
    assert_eq!(first.value, FixedQ32::ONE);
    let saved = control.native_record(FIRST).ok_or("first missing")?.clone();
    assert_eq!(observed.requests().len(), 1);
    drop(first_driver);
    drop(control);
    drop(input);
    drop(owner);
    drop(host);
    drop(source);
    let frontier = ledger.witness_frontier()?;
    drop(ledger);

    // Restart the actual supervised child. The test executor, fixture keys,
    // original candidate and signed ticket survive as caller-held inputs.
    fleet.supervisor.stop(&agent.agent_id, Instant::now())?;
    tokio::time::timeout(Duration::from_secs(/*secs*/ 20), async {
        loop {
            let report = fleet.supervisor.tick(Instant::now());
            assert!(report.faults.is_empty(), "{:?}", report.faults);
            if fleet
                .supervisor
                .snapshot(&agent.agent_id)
                .is_some_and(|s| !s.active)
                && fleet
                    .registry
                    .load()?
                    .agent(&agent.agent_id)
                    .is_some_and(|record| record.lifecycle.lifecycle == AgentLifecycle::Stopped)
            {
                return Ok::<(), anyhow::Error>(());
            }
            tokio::time::sleep(Duration::from_millis(/*millis*/ 25)).await;
        }
    })
    .await??;
    // Refresh the signed recovery snapshot only after the prior child has stopped.
    fleet.checkpoint_stopped(&agent)?;
    fleet.supervisor.restart(&agent.agent_id, Instant::now())?;
    let (_, after) = fleet
        .wait_new_spawn(&agent, /*previous_generation*/ 1)
        .await?;
    assert_ne!(before.process_id, after.process_id);
    assert!(after.ready && !after.fenced);
    let generation = fleet
        .supervisor
        .snapshot(&agent.agent_id)
        .and_then(|s| s.spawn_generation)
        .ok_or("no successor generation")?;
    assert!(generation > 1);
    let driver = make_driver(generation)?;
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
    assert_eq!(control.native_record(FIRST), Some(&saved));
    let source = Arc::new(memory::CognitiveStore::open(&layout).await?);
    source.revalidate_shared_experience(&replay).await?;
    let host = AgentdSharedReplayHostV1::new(
        Arc::clone(&source),
        consumer,
        SCOPE.into(),
        agent.agent_id.clone(),
    )?;
    // Recover from the independently retained ACK through the current private
    // fixture handles; neither journal is recreated by this caller.
    let recovered_ledger = log::DurableLedger::recover(
        fixture.file("ledger"),
        cell::binding(),
        /*max_records*/ 64,
        log::LedgerRecovery::Acknowledged(frontier.anchor),
    )?;
    let recovered_witness =
        log::LedgerWitnessStore::recover(fixture.file("witness"), cell::binding())?;
    let ledger = log::LedgerWriter::from_durable(
        recovered_ledger,
        recovered_witness,
        cell::activated_trust(),
        &fixture.directory(),
        &fixture.directory(),
    )?;
    let mut config = files.config.clone();
    config.required_current_head = Some(publish.signed_current_head.clone());
    let mut owner = art::LearningArtifactOwnerService::open(config.clone())?;
    assert_eq!(
        owner.acknowledged_publication_receipt(&publish)?.as_ref(),
        Some(&ack)
    );
    let publication = host
        .publish(candidate.clone(), &ledger, &mut owner, publish.clone())
        .await?;
    assert_eq!(publication.receipt(), &ack);
    let verified = policy.verify(
        &ticket,
        &owner.current_registry_view(OWNER_TIME)?,
        OWNER_TIME,
    )?;
    assert_eq!(verified.selection_digest(), selection_digest);
    let (snapshot, payload) = files.files(&owner, artifact);
    let selected = art::load_selected_candidate(snapshot, payload, verified)?;
    let (snapshot, payload) = files.files(&owner, artifact);
    let model = host
        .load_published(publication, &ledger, snapshot, payload, &owner, OWNER_TIME)
        .await?;
    let mut input = SelectedInput {
        policy: &policy,
        ticket: &ticket,
        pin: &pin,
        owner: &owner,
        ledger: &ledger,
        host: &host,
        model,
        selected,
    };

    let next = input
        .submit(NEXT, &driver, &mut control)
        .await?
        .ok_or("next denied")?;
    assert_eq!(next, first);
    assert_eq!(control.native_record(FIRST), Some(&saved));
    let second = control.native_record(NEXT).ok_or("next missing")?.clone();
    assert_eq!(second.request.worker_generation, generation);
    assert_ne!(
        saved.request.worker_generation,
        second.request.worker_generation
    );
    issuer.await??;
    let requests = observed.requests();
    assert_eq!(requests.len(), 2);
    for (request, label) in requests.iter().zip([FIRST, NEXT]) {
        let raw = first.value.raw();
        let expected = format!("Report the fixture observation {label} read {raw}.");
        assert!(
            request
                .message_input_texts("user")
                .iter()
                .any(|part| part.contains(&expected))
        );
    }

    // The signed selection and original ACK still verify. Only Replay changes.
    source.revoke_shared_experience(&access, &replay).await?;
    assert_eq!(input.submit(STOP, &driver, &mut control).await?, None);
    assert!(control.native_record(STOP).is_none());
    assert_eq!(control.native_record(FIRST), Some(&saved));
    assert_eq!(control.native_record(NEXT), Some(&second));
    drop(input);
    drop(host);
    drop(source);
    drop(owner);
    drop(control);
    let source = memory::CognitiveStore::open(&layout).await?;
    assert!(matches!(
        source.revalidate_shared_experience(&replay).await,
        Err(memory::CognitiveStoreError::AccessDenied(_))
    ));
    let restored = art::LearningArtifactOwnerService::open(config)?;
    assert_eq!(
        restored
            .acknowledged_publication_receipt(&publish)?
            .as_ref(),
        Some(&ack)
    );
    let control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
    assert_eq!(control.native_record(FIRST), Some(&saved));
    assert_eq!(control.native_record(NEXT), Some(&second));
    assert!(control.native_record(STOP).is_none());
    let sends = provider
        .received_requests()
        .await
        .ok_or("capture is disabled")?
        .into_iter()
        .filter(|request| request.url.path().ends_with("/responses"))
        .count();
    assert_eq!(sends, 2);
    Ok(())
}
