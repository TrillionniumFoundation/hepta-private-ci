//! Shared A sequence through the first durable evaluation reservation.
use super::*;

pub(super) struct Trained<L = codex_hepta_agentd::AgentdLearningHandleV1> {
    pub(super) server: wiremock::MockServer,
    pub(super) host: host::DriverHost,
    pub(super) lane: L,
    pub(super) control: DurableInferenceControl,
    pub(super) binding: Binding,
    pub(super) ports: Fit,
}

pub(super) async fn through_training(
    request: LearningIterationRequestV1,
    expected_turns: u8,
) -> TestResult<Trained> {
    train_questions(request, expected_turns, &["read"]).await
}

pub(super) async fn train_questions(
    request: LearningIterationRequestV1,
    expected_turns: u8,
    labels: &[&'static str],
) -> TestResult<Trained> {
    train_scored(request, expected_turns, labels.len(), |j, _| {
        observer::ObserverMode::ExactMatch(labels[j])
    })
    .await
}

pub(super) async fn train_scored(
    request: LearningIterationRequestV1,
    expected_turns: u8,
    questions: usize,
    scoring: impl Fn(usize, &'static str) -> observer::ObserverMode,
) -> TestResult<Trained> {
    let (mut ready, owner, last) =
        prepare(request, expected_turns, questions, scoring, |config, _| {
            Ok(config.install_terminal_learning()?)
        })
        .await?;
    assert_eq!(ready.lane.bind(owner, last).await, Ok(()));
    assert_eq!(
        ready.lane.drive(&mut ready.ports).await,
        Ok(Progress::Pending(Stage::Evaluation))
    );
    Ok(ready)
}

pub(super) async fn prepare<L>(
    mut request: LearningIterationRequestV1,
    expected_turns: u8,
    questions: usize,
    scoring: impl Fn(usize, &'static str) -> observer::ObserverMode,
    install: impl FnOnce(&mut codex_hepta_agentd::AgentdConfig, Digest32) -> TestResult<L>,
) -> TestResult<(Trained<L>, Owner, Capture)> {
    let server = responses::start_mock_server().await;
    let mut handle = None;
    let mut host = host::DriverHost::start_configured(
        &server.uri(),
        expected_turns,
        |mut config, _, signing| {
            handle = Some(install(&mut config, signing.verifier.trust_digest())?);
            assert!(matches!(
                config.install_terminal_learning(),
                Err(codex_hepta_agentd::AgentdError::Invalid(_))
            ));
            Ok(config)
        },
    )
    .await?;
    let lane = handle.ok_or("host lane")?;
    let capacity = if questions > 1 { 32 } else { 16 };
    let mut control = DurableInferenceControl::open(host.root.path().join("driver"), capacity)?;
    let mut captures = Vec::new();
    for j in 0..questions {
        let left = if j == 0 {
            "capture-first".to_owned()
        } else {
            format!("a-read-{j}")
        };
        let right = if j == 0 {
            "a-abstain".to_owned()
        } else {
            format!("a-abstain-{j}")
        };
        for (name, action) in [(left, "read"), (right, "abstain")] {
            let capture = match scoring(j, action) {
                observer::ObserverMode::ExactMatch(label) => {
                    trial(&mut host, &mut control, &server, &name, action, label).await?
                }
                deferred @ observer::ObserverMode::DeferredMatch { .. } => {
                    observed_trial(&mut host, &mut control, &server, &name, action, deferred)
                        .await?
                }
                _ => return Err("expected binary observation".into()),
            };
            captures.push(capture);
        }
    }
    let last = captures.last().ok_or("no training observations")?.clone();
    request.agent_id = fixture::id(host.identity.agent_id.as_str());
    request.source_run_id = last.binding.observation.run_id.clone();
    request.completed_task_receipt = last.append.event_digest;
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
        unit_profile_digest: last.intent.outcome.unit_profile_digest,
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
    let ports = Fit {
        handle: host.handle.clone(),
        keys: Arc::clone(&host.signing),
        policy: host.policy.clone(),
        profile,
        captures,
        frozen: None,
        fitted: None,
        pending: None,
        evaluation: None,
        selection_evidence: None,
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
    .map_err(|err| format!("initialize {err:?}"))?;
    Ok((
        Trained {
            server,
            host,
            lane,
            control,
            binding,
            ports,
        },
        owner,
        last,
    ))
}
