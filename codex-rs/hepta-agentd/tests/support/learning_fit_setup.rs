//! Shared A sequence through the first durable evaluation reservation.
use super::*;

pub(super) struct Trained {
    pub(super) server: wiremock::MockServer,
    pub(super) host: host::DriverHost,
    pub(super) lane: codex_hepta_agentd::AgentdLearningHandleV1,
    pub(super) control: DurableInferenceControl,
    pub(super) binding: Binding,
    pub(super) ports: Fit,
}

pub(super) async fn through_training(
    mut request: LearningIterationRequestV1,
    expected_turns: u8,
) -> TestResult<Trained> {
    let server = responses::start_mock_server().await;
    let mut handle = None;
    let mut host =
        host::DriverHost::start_configured(&server.uri(), expected_turns, |mut config, _, _| {
            handle = Some(config.install_terminal_learning()?);
            assert!(matches!(
                config.install_terminal_learning(),
                Err(codex_hepta_agentd::AgentdError::Invalid(_))
            ));
            Ok(config)
        })
        .await?;
    let mut lane = handle.ok_or("host lane")?;
    let mut control = DurableInferenceControl::open(host.root.path().join("driver"), 16)?;
    let a1 = trial(
        &mut host,
        &mut control,
        &server,
        "capture-first",
        "read",
        "read",
    )
    .await?;
    let a2 = trial(
        &mut host,
        &mut control,
        &server,
        "a-abstain",
        "abstain",
        "read",
    )
    .await?;
    request.agent_id = fixture::id(host.identity.agent_id.as_str());
    request.source_run_id = a2.binding.observation.run_id.clone();
    request.completed_task_receipt = a2.append.event_digest;
    request.envelope.objective_digest = host.signing.verifier.objective_digest();
    request.envelope.expiry_unix_seconds = owners::now_ms()? / 1000 + 120;
    let mut owners = fixture::owners();
    owners.evidence_trust_digest = host.signing.verifier.trust_digest();
    let profile = TerminalCellProfileV1 {
        artifact_id: fixture::id("read-or-abstain"),
        producer_id: owners.trainer.clone(),
        generation: request.selected_bundle.generation.next()?,
        sensor_id: fixture::id("terminal"),
        objective_digest: request.envelope.objective_digest,
        run_snapshot_digest: host.original.decision.run_snapshot_digest,
        unit_profile_digest: a2.intent.outcome.unit_profile_digest,
        action_ids: host.original.decision.candidate_ids.clone(),
        minimum_samples_per_action: 1,
    };
    let scope = FrozenLearningScopeV2::freeze(
        &request,
        &owners,
        LearningUpdateScopeV2::Cell,
        terminal_fit_rule_v1(&profile)?,
    )?;
    let binding = Binding {
        request,
        owners,
        scope,
    };
    let mut ports = Fit {
        handle: host.handle.clone(),
        keys: Arc::clone(&host.signing),
        policy: host.policy.clone(),
        profile,
        captures: vec![a1, a2.clone()],
        frozen: None,
        fitted: None,
        pending: None,
        evaluation: None,
        used: None,
        storage: tempfile::tempdir()?,
        dispatched: Vec::new(),
    };
    let directory = ports.storage.path().to_path_buf();
    let owner = Owner::initialize(
        File::create_new(directory.join("payload"))?,
        File::create_new(directory.join("witness"))?,
        binding.clone(),
    )
    .expect("initialize");
    assert_eq!(lane.bind(owner, a2).await, Ok(()));
    assert_eq!(
        lane.drive(&mut ports).await,
        Ok(Progress::Pending(Stage::Evaluation))
    );
    Ok(Trained {
        server,
        host,
        lane,
        control,
        binding,
        ports,
    })
}
