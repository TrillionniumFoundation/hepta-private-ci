//! Internal fixture. The selected Cell never grants authority. Real Agentd turns
//! use the test issuer and the same loopback Responses service on both sides.
use super::*;
use std::io::Read;
use std::os::unix::net::SocketAddr;
use std::time::Duration;
use std::time::Instant;

use app_test_support::MockResponsesConfig;
use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use core_test_support::responses;
use tokio_util::sync::CancellationToken;

#[path = "native_capture_effect.rs"]
mod effect;
#[path = "fleet.rs"]
mod fleet;

const FIRST: &str = "b04-initial";
const NEXT: &str = "b04-replacement";
const STOP: &str = "b04-withdrawn";
const STILL_STOP: &str = "b04-still-withdrawn";

struct Active<'a> {
    ledger: &'a log::LedgerWriter,
    model: &'a mut PublishedSharedTerminalModelV1,
    selected: &'a mut art::RevalidatingCandidate,
}

struct Dispatch<'a> {
    owner: &'a art::LearningArtifactOwnerService,
    host: &'a AgentdSharedReplayHostV1,
    policy: &'a art::ArtifactSelectionVerifierV1,
    trust: &'a art::ArtifactOwnerTrustV1,
    trusted: &'a art::TrustedArtifactSelectorV1,
}

impl Dispatch<'_> {
    // Reconstruct the signed ticket from the retained public pins and disk.
    // Absence of a model is not a denial. It is a test error unless the owner
    // actually rejected this signed selection for a revoked artifact first.
    async fn submit(
        &self,
        request_id: &str,
        probe: &reopen::Probe,
        active: Option<Active<'_>>,
        driver: &AppServerModelDriver,
        control: &mut DurableInferenceControl,
    ) -> TestResult<Option<TabularOperatorPredictionV1>> {
        let current = self.owner.current_registry_view(OWNER_TIME)?;
        let mut ticket = selection_fields(probe.fresh, &current, self.trust, self.trusted)?;
        ticket.registry_head_digest = Digest32::from_array(probe.floor);
        ticket.current_witness_digest = Digest32::from_array(probe.ticket_witness);
        let expected = ticket.signing_bytes();
        let mut historical = vec![0; expected.len()];
        let mut file = File::open(probe.root.join(ticket_file(probe.fresh)))?;
        file.read_exact(&mut historical)?;
        assert_eq!(historical, expected);
        file.read_exact(&mut ticket.signature)?;
        assert_eq!(file.read(&mut [0_u8; 1])?, 0);
        ed25519_dalek::VerifyingKey::from_bytes(&self.trusted.verifying_key)?.verify_strict(
            &historical,
            &ed25519_dalek::Signature::from_bytes(&ticket.signature),
        )?;
        historical.extend_from_slice(&ticket.signature);
        assert_eq!(
            Digest32::of_bytes(&historical).into_array(),
            probe.selection
        );
        let verified = match self.policy.verify(&ticket, &current, OWNER_TIME) {
            Err(art::ArtifactSelectionError::CurrentHeadMismatch) => {
                assert!(!probe.fresh);
                assert_eq!(
                    current.registry().state(&ticket.artifact_id),
                    Some(art::ArtifactState::Revoked)
                );
                assert!(!current.registry().is_eligible(&ticket.artifact_id));
                return Ok(None);
            }
            other => other?,
        };
        assert_eq!(verified.selection_digest().into_array(), probe.selection);
        assert_eq!(verified.authority(), AuthorityPosture::DENY_ALL);
        let input = active.ok_or("accepted a selection without fresh dispatch materials")?;
        assert_eq!(
            verified.artifact_id(),
            &input.selected.spec().manifest.artifact_id
        );
        let pin = TabularPayloadPinV1 {
            payload_digest: Digest32::from_array(probe.payload),
            artifact_digest: Digest32::from_array(probe.artifact),
            objective_digest: Digest32::from_array(probe.objective),
            dataset_digest: Digest32::from_array(probe.dataset),
            sensor_core_digest: Digest32::from_array(probe.sensor),
            training_profile_digest: Digest32::from_array(probe.profile),
            generation: Generation::new(1)?,
        };
        let sensor = id("b04-state");
        let action = id("read");
        let prediction = self
            .host
            .predict_published(
                input.model,
                input.ledger,
                self.owner,
                &sensor,
                &action,
                OWNER_TIME,
            )
            .await?;
        let from_selection = input.selected.with_current(
            self.owner.current_registry_view(OWNER_TIME)?,
            |bytes| {
                let decoded = LoadedTabularOperatorV1::from_pinned_payload(bytes, &pin)?;
                decoded.predict(&sensor, &action)
            },
        )??;
        assert_eq!(prediction, from_selection);
        assert_eq!(prediction.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(prediction.artifact_id, ticket.artifact_id);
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
async fn ordinary_reopens_revoked_then_dispatches_clean_selection() -> TestResult<()> {
    let identity = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
    let agent_id = AgentId::parse(identity).map_err(|error| error.to_string())?;
    let mut fleet = fleet::FleetHarness::with_socket_budget(Some(&agent_id))?;
    let agent = fleet.register(identity, "b04-consumer")?;
    SocketAddr::from_pathname(agent.layout.agentd_control_socket())?;
    SocketAddr::from_pathname(agent.layout.app_server_socket())?;
    SocketAddr::from_pathname(agent.layout.matrixd_control_socket())?;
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
    let consumer = memory::FederationConsumerAccess::new(
        agent.agent_id.clone(),
        memory::workspace_binding_digest(&agent.workspace),
    );
    let open_host = |store: &Arc<memory::CognitiveStore>| {
        AgentdSharedReplayHostV1::new(
            Arc::clone(store),
            consumer.clone(),
            SCOPE.into(),
            agent.agent_id.clone(),
        )
    };
    let host = open_host(&source)?;
    let fixture = Fixture {
        source: &source,
        access: &access,
        agent: &agent.agent_id,
        consumer: &consumer,
        host: &host,
        root: root.path(),
        workspace: &agent.workspace,
    };
    let old_files = cell::Fixture::new();
    let mut ledger = old_files.writer();
    let (replay, candidate) = fixture.train(&mut ledger, None).await?;
    let artifact = candidate.artifact();
    let files = publication::PublicationFixture::new(artifact.producer_id.clone());
    let mut owner = art::LearningArtifactOwnerService::open(files.config.clone())?;
    let publish = files.request(&owner, artifact, candidate.source_use_digest());
    let first = host
        .publish(candidate.clone(), &ledger, &mut owner, publish.clone())
        .await?;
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
    let policy = art::ArtifactSelectionVerifierV1::new(
        art::ArtifactSelectionTrustV1 {
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: trust.withdrawal_scope_digest,
            minimum_authority_epoch: 1,
            selectors: vec![trusted.clone()],
        },
        trust,
    )?;
    let selector = (&policy, &trusted, &test_key);
    let mut live = fixture
        .consume(PublicationSelection {
            files: &files,
            owner: &owner,
            request: &publish,
            publication: first,
            candidate: &candidate,
            replay: &replay,
            ledger: &ledger,
            selector,
            fresh: false,
        })
        .await?;
    fleet.start(&agent)?;
    let (_, before) = fleet.wait_ready(&agent, /*generation*/ 1).await?;
    assert!(before.ready && !before.fenced);
    let effect_root = root.path().join("effect");
    let issuer_temp = if SocketAddr::from_pathname(effect_root.join("issuer.sock")).is_err() {
        Some(fleet::private_socket_temp(root.path())?)
    } else {
        None
    };
    let (authorizer, issuer) = if let Some(temp) = &issuer_temp {
        SocketAddr::from_pathname(temp.path().join("issuer.sock"))?;
        effect::start_with_socket_directory(
            &effect_root,
            temp.path(),
            agent.agent_id.to_string(),
            /*expected_claims*/ 2,
        )
        .await?
    } else {
        effect::start(
            &effect_root,
            agent.agent_id.to_string(),
            /*expected_claims*/ 2,
        )
        .await?
    };
    let authorizer = Arc::new(authorizer);
    let make_driver = |generation| -> TestResult<AppServerModelDriver> {
        Ok(AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: agent.layout.agentd_control_socket().to_path_buf(),
            agent_id: agent.agent_id.clone(),
            generation,
            model: "gpt-5.2".to_owned(),
            timeout: Duration::from_secs(20),
        })?
        .with_turn_start_authorizer(authorizer.clone()))
    };
    let first_driver = make_driver(1)?;
    let journal = root.path().join("ordinary.journal");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
    let first_dispatch = Dispatch {
        owner: &owner,
        host: &host,
        policy: &policy,
        trust,
        trusted: &trusted,
    };
    let first = first_dispatch
        .submit(
            FIRST,
            &live.probe,
            Some(Active {
                ledger: &ledger,
                model: &mut live.model,
                selected: &mut live.selected,
            }),
            &first_driver,
            &mut control,
        )
        .await?
        .ok_or("A unavailable before withdrawal")?;
    assert_eq!(first.value, FixedQ32::ONE);
    assert_eq!(first.artifact_id, artifact.artifact_id);
    let saved = control.native_record(FIRST).ok_or("missing A")?.clone();
    assert_eq!(saved.request.worker_generation, 1);
    assert_eq!(observed.requests().len(), 1);
    eprintln!("B04_ADOPTION step=initial_dispatched");
    drop(first_driver);
    drop(control);

    // The source-host input is a controlled same-scope notice, not an
    // authenticated external source outbox or production withdrawal.
    let mut withdrawals = owner.withdrawal_registry().clone();
    let notice = withdrawals.append(art::DatasetWithdrawalNoticeV1 {
        notice_id: id("b04.dataset.withdrawal"),
        dataset_digest: artifact.dataset_digest,
        source_tombstone_digest: digest("b04.synthetic-tombstone"),
        authority_id: id("source-owner"),
        credential_chain_digest: digest("source-credential"),
        signing_key_digest: digest("source-key"),
        authority_epoch: 1,
        issued_at: OWNER_TIME,
    })?;
    let durable = art::write_dataset_withdrawal_snapshot_beneath(
        root.path(),
        "withdrawals.snapshot",
        &withdrawals,
        files.config.storage_binding,
    )?;
    assert_eq!(durable.records, 1);
    assert_eq!(durable.head_digest, withdrawals.head_digest());
    let restore = || -> TestResult<art::DatasetWithdrawalRegistry> {
        Ok(art::read_dataset_withdrawal_snapshot(
            File::open(root.path().join("withdrawals.snapshot"))?,
            durable,
        )?)
    };
    owner.install_withdrawal_frontier(withdrawals)?;
    let request = art::DatasetRevocationRequest {
        operation_id: id("b04.revoke.dataset"),
        dataset_digest: artifact.dataset_digest,
        source_revocation_digest: notice.event_digest,
        evaluator_id: id("owner-authority"),
    };
    let head_before = &publish.signed_current_head;
    let prepared = owner.prepare_dataset_revocation(&request, OWNER_TIME)?;
    let preview = prepared.summary();
    assert_eq!(preview.before_head, head_before.witness.head_digest);
    assert_ne!(preview.after_head, preview.before_head);
    assert_eq!(preview.direct_artifacts, vec![artifact.artifact_id.clone()]);
    assert_eq!(
        (preview.appended, preview.already_revoked, preview.replayed),
        (1, 0, 0)
    );
    assert_eq!(preview.authority, AuthorityPosture::DENY_ALL);
    assert_current(
        &files,
        &owner.current_registry_view(OWNER_TIME)?,
        head_before,
    )?;
    let head_issuer = SigningKey::from_bytes(&[9; 32]);
    let mut after = head_before.clone();
    after.witness.generation = Generation::new(2)?;
    after.witness.predecessor_head_digest = preview.before_head;
    after.witness.head_digest = preview.after_head;
    after.signature = head_issuer.sign(&after.signing_bytes()).to_bytes();
    let ack = owner.publish_dataset_revocation(request.clone(), after.clone(), OWNER_TIME)?;
    let revoked = owner.current_registry_view(OWNER_TIME)?;
    assert_current(&files, &revoked, &after)?;
    assert_eq!(revoked.receipt(), ack.registry_receipt);
    assert_eq!(
        revoked.registry().state(&artifact.artifact_id),
        Some(art::ArtifactState::Revoked)
    );
    source.revalidate_shared_experience(&replay).await?;
    let mut consumed = false;
    let refused = live.selected.with_current(revoked, |_| consumed = true);
    assert!(matches!(
        refused,
        Err(art::PinnedCandidateLoadError::Ineligible)
    ));
    assert!(!consumed);
    let refused = host
        .predict_published(
            &mut live.model,
            &ledger,
            &owner,
            &id("b04-state"),
            &id("read"),
            OWNER_TIME,
        )
        .await;
    assert!(matches!(
        refused,
        Err(SharedTerminalCellError::Publication(
            SharedTerminalPublicationErrorV1::Pin(art::PinnedCandidateLoadError::Ineligible)
        ))
    ));
    drop(owner);
    let old_dataset = artifact.dataset_digest;
    let old_id = artifact.artifact_id.clone();
    let Live {
        ticket,
        model,
        selected,
        probe: old_probe,
    } = live;
    drop((ticket, model, selected, candidate, ledger, replay));
    drop(publish);
    drop(host);
    drop(source);
    eprintln!("B04_ADOPTION step=withdrawal_persisted");

    fleet.supervisor.stop(&agent.agent_id, Instant::now())?;
    tokio::time::timeout(Duration::from_secs(20), async {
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
            tokio::time::sleep(Duration::from_millis(25)).await;
        }
    })
    .await??;
    fleet.supervisor.restart(&agent.agent_id, Instant::now())?;
    let (_, resumed) = fleet
        .wait_new_spawn(&agent, /*previous_generation*/ 1)
        .await?;
    assert_ne!(before.process_id, resumed.process_id);
    assert!(resumed.ready && !resumed.fenced);
    let generation = fleet
        .supervisor
        .snapshot(&agent.agent_id)
        .and_then(|s| s.spawn_generation)
        .ok_or("no successor generation")?;
    assert!(generation > 1);
    let driver = make_driver(generation)?;
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
    assert_eq!(control.native_record(FIRST), Some(&saved));
    assert!(control.native_record(NEXT).is_none());
    assert!(control.native_record(STOP).is_none());
    eprintln!("B04_ADOPTION step=worker_restarted");
    let source = Arc::new(memory::CognitiveStore::open(&layout).await?);
    let host = open_host(&source)?;
    let fixture = Fixture {
        source: &source,
        access: &access,
        agent: &agent.agent_id,
        consumer: &consumer,
        host: &host,
        root: root.path(),
        workspace: &agent.workspace,
    };
    let purpose = memory::SharedExperiencePurposeV1::Replay {
        parameter_scope: SCOPE.into(),
        artifact_consumer: agent.agent_id.clone(),
    };
    let replay = source
        .read_shared_experience(&consumer, &old_probe.policy, &purpose)
        .await?;
    assert_eq!(replay.policy_revision(), old_probe.revision);
    source.revalidate_shared_experience(&replay).await?;
    let mut config = files.config.clone();
    config.required_current_head = Some(after.clone());
    config.withdrawal_registry = restore()?;
    let mut owner = art::LearningArtifactOwnerService::open(config)?;
    let head = owner.current_registry_view(OWNER_TIME)?;
    assert_current(&files, &head, &after)?;
    assert_eq!(head.receipt(), ack.registry_receipt);
    assert!(owner.withdrawal_registry().is_withdrawn(old_dataset));
    assert_eq!(old_probe.launch(head.receipt().head_digest)?.value, None);
    let blocked = Dispatch {
        owner: &owner,
        host: &host,
        policy: &policy,
        trust,
        trusted: &trusted,
    };
    assert_eq!(
        blocked
            .submit(STOP, &old_probe, None, &driver, &mut control)
            .await?,
        None
    );
    assert!(control.native_record(STOP).is_none());
    assert_eq!(control.native_record(FIRST), Some(&saved));
    assert_eq!(observed.requests().len(), 1);
    eprintln!("B04_ADOPTION step=old_denied_after_restart");

    let clean_files = cell::Fixture::new();
    let mut clean_ledger = clean_files.writer();
    let (new_replay, clean) = fixture.train(&mut clean_ledger, Some(&replay)).await?;
    let artifact_b = clean.artifact();
    assert_ne!(artifact_b.dataset_digest, old_dataset);
    assert_ne!(artifact_b.artifact_id, old_id);
    assert_ne!(new_replay.policy_id(), replay.policy_id());
    source.revalidate_shared_experience(&new_replay).await?;
    assert!(
        !owner
            .withdrawal_registry()
            .is_withdrawn(artifact_b.dataset_digest)
    );
    let mut replacement = files.request(&owner, artifact_b, clean.source_use_digest());
    assert_eq!(
        replacement.expected_registry_predecessor_head,
        after.witness.head_digest
    );
    assert_eq!(
        replacement.admission.withdrawal_head_digest,
        durable.head_digest
    );
    next_registration(&owner, &mut replacement, &head_issuer)?;
    let output = host
        .publish(
            clean.clone(),
            &clean_ledger,
            &mut owner,
            replacement.clone(),
        )
        .await?;
    drop(owner);

    let mut final_config = files.config.clone();
    final_config.required_current_head = Some(replacement.signed_current_head.clone());
    final_config.withdrawal_registry = restore()?;
    let final_owner = art::LearningArtifactOwnerService::open(final_config)?;
    let latest = final_owner.current_registry_view(OWNER_TIME)?;
    assert_current(&files, &latest, &replacement.signed_current_head)?;
    assert_eq!(
        latest.registry().state(&old_id),
        Some(art::ArtifactState::Revoked)
    );
    assert!(latest.registry().is_eligible(&artifact_b.artifact_id));
    assert!(final_owner.withdrawal_registry().is_withdrawn(old_dataset));
    let mut fresh = fixture
        .consume(PublicationSelection {
            files: &files,
            owner: &final_owner,
            request: &replacement,
            publication: output,
            candidate: &clean,
            replay: &new_replay,
            ledger: &clean_ledger,
            selector,
            fresh: true,
        })
        .await?;
    assert_ne!(old_probe.selection, fresh.probe.selection);
    assert_ne!(old_probe.support, fresh.probe.support);
    assert_ne!(old_probe.dataset, fresh.probe.dataset);
    assert_ne!(old_probe.artifact, fresh.probe.artifact);
    assert_ne!(old_probe.floor, fresh.probe.floor);
    assert_eq!(old_probe.launch(latest.receipt().head_digest)?.value, None);
    eprintln!("B04_ADOPTION step=replacement_selected");
    let recovered = Dispatch {
        owner: &final_owner,
        host: &host,
        policy: &policy,
        trust,
        trusted: &trusted,
    };
    assert_eq!(
        recovered
            .submit(STILL_STOP, &old_probe, None, &driver, &mut control)
            .await?,
        None
    );
    assert!(control.native_record(STILL_STOP).is_none());
    assert!(control.native_record(NEXT).is_none());
    assert_eq!(observed.requests().len(), 1);
    eprintln!("B04_ADOPTION step=old_still_denied");
    let next = recovered
        .submit(
            NEXT,
            &fresh.probe,
            Some(Active {
                ledger: &clean_ledger,
                model: &mut fresh.model,
                selected: &mut fresh.selected,
            }),
            &driver,
            &mut control,
        )
        .await?
        .ok_or("B denied after new selection")?;
    assert_eq!(next.artifact_id, artifact_b.artifact_id);
    assert_eq!(next.value, FixedQ32::ZERO);
    assert_ne!(next.value, first.value);
    let second = control.native_record(NEXT).ok_or("missing B")?.clone();
    assert_eq!(second.request.worker_generation, generation);
    assert_ne!(
        second.request.worker_generation,
        saved.request.worker_generation
    );
    issuer.await??;
    let requests = observed.requests();
    assert_eq!(requests.len(), 2);
    for (request, (label, raw)) in requests
        .iter()
        .zip([(FIRST, first.value.raw()), (NEXT, next.value.raw())])
    {
        let expected = format!("Report the fixture observation {label} read {raw}.");
        assert!(
            request
                .message_input_texts("user")
                .iter()
                .any(|part| part.contains(&expected))
        );
    }
    drop(control);
    let control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
    assert_eq!(control.native_record(FIRST), Some(&saved));
    assert_eq!(control.native_record(NEXT), Some(&second));
    assert!(control.native_record(STOP).is_none());
    assert!(control.native_record(STILL_STOP).is_none());
    let sends = provider
        .received_requests()
        .await
        .ok_or("capture is disabled")?
        .into_iter()
        .filter(|request| request.url.path().ends_with("/responses"))
        .count();
    assert_eq!(sends, 2);
    eprintln!("B04_ADOPTION step=replacement_dispatched");
    Ok(())
}
