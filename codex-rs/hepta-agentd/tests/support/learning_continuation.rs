//! Feed the preceding NextUse observation into a second frozen operation.
//! B1 and C1 are past experience by this point. They never serve as B2 or C2.
use super::*;
use codex_hepta_agentd::AgentdLearningHandleV1;

fn fresh(binding: &Binding) -> TestResult<Owner> {
    Ok(Owner::initialize(
        tempfile::tempfile()?,
        tempfile::tempfile()?,
        binding.clone(),
    )
    .map_err(|err| format!("new continuation journal {err:?}"))?)
}

pub(super) struct CompletedRound {
    pub(super) storage: tempfile::TempDir,
    pub(super) rule: Digest32,
    pub(super) head: Digest32,
    pub(super) pin: TabularPayloadPinV1,
    pub(super) selected: Digest32,
}

pub(super) async fn second_round(
    lane: &mut AgentdLearningHandleV1,
    host: &mut host::DriverHost,
    control: &mut DurableInferenceControl,
    server: &wiremock::MockServer,
    previous: &Fit,
    done: &Snapshot,
    history: Vec<Capture>,
    scenario: Scenario,
) -> TestResult<CompletedRound> {
    let state = LearningIterationCoordinatorV1::from_snapshot(done.clone())?;
    let selected = state.next_task_bundle().ok_or("previous selection")?;
    let source = history.last().ok_or("last task")?.clone();
    let mut request = done.request.clone();
    request.operation_id = fixture::id(&format!("terminal.next.{}", done.head_digest));
    request.source_run_id = source.binding.observation.run_id.clone();
    request.completed_task_receipt = source.append.event_digest;
    request.selected_bundle = selected.clone();
    request.selected_artifact_digest = selected.components.heads;
    let mut profile = previous.profile.clone();
    profile.artifact_id = fixture::id("read-or-abstain-next");
    profile.generation = selected.generation.next()?;
    let owners = done.owners.clone();
    let rule = terminal_fit_rule_v1(&profile)?;
    let scope =
        FrozenLearningScopeV2::freeze(&request, &owners, LearningUpdateScopeV2::Cell, rule)?;
    let binding = Binding {
        request,
        owners,
        scope,
    };
    let mut wrong = binding.clone();
    wrong.request.selected_artifact_digest = fixture::digest("unrelated-content");
    wrong.scope = FrozenLearningScopeV2::freeze(
        &wrong.request,
        &wrong.owners,
        LearningUpdateScopeV2::Cell,
        rule,
    )?;
    assert_eq!(
        lane.continue_after_use(done.head_digest, fresh(&wrong)?, source.clone())
            .await,
        Err(Error::Rejected(LearningIterationError::ContextMismatch))
    );
    assert_eq!(
        lane.continue_after_use(
            fixture::digest("other-head"),
            fresh(&binding)?,
            source.clone()
        )
        .await,
        Err(Error::Rejected(LearningIterationError::ContextMismatch))
    );
    let mut ports = Fit {
        handle: host.handle.clone(),
        keys: Arc::clone(&host.signing),
        policy: host.policy.clone(),
        profile,
        captures: history,
        frozen: None,
        fitted: None,
        pending: None,
        evaluation: None,
        selection_evidence: None,
        used: None,
        storage: tempfile::Builder::new()
            .prefix("next")
            .tempdir_in(previous.storage.path())?,
        dispatched: Vec::new(),
    };
    let dir = ports.storage.path().to_path_buf();
    let owner = Owner::initialize(
        File::create_new(dir.join("payload"))?,
        File::create_new(dir.join("witness"))?,
        binding.clone(),
    )
    .map_err(|err| format!("fresh journal {err:?}"))?;
    assert_eq!(
        lane.continue_after_use(done.head_digest, owner, source)
            .await,
        Ok(())
    );
    // The source remains the previous C. Additional signed observations
    // are available for fitting only after C completes and before A2 freezes.
    for (i, key) in scenario.probes().iter().enumerate() {
        for action in ["read", "abstain"] {
            let label = format!("probe-{i}-{action}");
            ports
                .captures
                .push(trial(host, control, server, &label, action, key).await?);
        }
    }
    assert_eq!(ports.captures.len(), 5 + 2 * scenario.probes().len());
    assert_eq!(
        lane.drive(&mut ports).await,
        Ok(Progress::Pending(Stage::Evaluation))
    );
    let parent_action = if selected == &done.request.selected_bundle {
        "abstain"
    } else {
        previous.read_candidate()?
    };
    let proposal = ports.read_candidate()?;
    assert_eq!(parent_action, scenario.first());
    assert_eq!(proposal, scenario.final_action());
    let fitted = ports.fitted.as_ref().ok_or("fit")?;
    let model = fitted.trained.artifact();
    let Obs::Training { candidate, .. } = &fitted.observation else {
        return Err("missing second training observation".into());
    };
    assert_eq!(candidate.generation, selected.generation.next()?);
    assert_eq!(candidate.rollback_predecessor, Some(selected.digest()?));
    assert_eq!(
        candidate
            .training_lineage
            .as_ref()
            .ok_or("lineage")?
            .source_bundle,
        selected.digest()?
    );
    let pin = TabularPayloadPinV1 {
        payload_digest: candidate.components.heads,
        artifact_digest: model.artifact_digest,
        objective_digest: model.objective_digest,
        dataset_digest: model.dataset_digest,
        sensor_core_digest: model.sensor_core_digest,
        training_profile_digest: model.training_profile_digest,
        generation: model.generation,
    };
    let candidate_id = candidate.digest()?;
    let loaded =
        LoadedTabularOperatorV1::from_pinned_payload(&std::fs::read(dir.join("candidate"))?, &pin)?;
    let (hits_read, n_read, hits_skip, n_skip) = match scenario {
        Scenario::Stable => (3, 3, 0, 2),
        Scenario::Retain => (1, 2, 2, 3),
        Scenario::Delayed => (1, 2, 1, 3),
        Scenario::Shift => (2, 5, 2, 4),
        Scenario::Matched => (3, 5, 1, 4),
    };
    for (action, hits, count) in [("read", hits_read, n_read), ("abstain", hits_skip, n_skip)] {
        let actual = loaded
            .predict(&ports.profile.sensor_id, &fixture::id(action))?
            .value
            .raw();
        assert_eq!(
            actual,
            (i64::from(hits) * FixedQ32::ONE.raw() + i64::from(count / 2)) / i64::from(count)
        );
    }
    let window = if matches!(scenario, Scenario::Stable) {
        ports
            .begin_pair(("b2-proposal", proposal), ("b2-parent", parent_action))
            .await?
    } else {
        let bytes = std::fs::read(ports.storage.path().join("candidate"))?;
        let runs = ["b2-proposal", "b2-parent"];
        let learned = selected != &done.request.selected_bundle;
        let right = learned.then_some(previous);
        let wrong = (!learned).then_some(previous);
        assert!(ports.begin_models(wrong, runs, &bytes).await.is_err());
        let swapped = std::fs::read(previous.storage.path().join("candidate"))?;
        assert!(ports.begin_models(right, runs, &swapped).await.is_err());
        let bound = ports.begin_models(right, runs, &bytes).await?;
        let (a, b) = bound.actions();
        assert_eq!((a.as_str(), b.as_str()), (proposal, parent_action));
        bound
    };
    let left = trial(
        host,
        control,
        server,
        "b2-proposal",
        proposal,
        scenario.second_key(),
    )
    .await?;
    let right = trial(
        host,
        control,
        server,
        "b2-parent",
        parent_action,
        scenario.second_key(),
    )
    .await?;
    let measured = if strictly_better(
        ScoreUse::Evaluate,
        right.intent.outcome.value.ok_or("right")?,
        left.intent.outcome.value.ok_or("left")?,
    )? {
        LearningEvaluationDispositionV1::Qualified
    } else {
        LearningEvaluationDispositionV1::NoUpdate
    };
    let adopted = matches!(scenario, Scenario::Delayed | Scenario::Shift);
    assert_eq!(
        measured == LearningEvaluationDispositionV1::Qualified,
        adopted
    );
    if !adopted {
        assert_eq!(left.intent.outcome.value, right.intent.outcome.value);
    }
    let decision = window.read_back(&left, &right).await?;
    assert_eq!(decision.0, measured);
    ports.evaluation = Some(decision);
    assert_eq!(
        lane.drive(&mut ports).await,
        Ok(Progress::Pending(Stage::NextUse))
    );
    let mut checkpoint = std::fs::read(dir.join("selection"))?;
    let chosen = if adopted {
        candidate_id
    } else {
        selected.digest()?
    };
    assert_eq!(checkpoint, chosen.as_array());
    let action = if adopted {
        let mut transition = selected.digest()?.as_array().to_vec();
        transition.extend_from_slice(&checkpoint);
        persist(&dir.join("cutover"), &transition)?;
        ports.read_candidate()?
    } else {
        parent_action
    };
    let next = trial(
        host,
        control,
        server,
        "c2-next",
        action,
        scenario.second_key(),
    )
    .await?;
    assert_eq!(
        next.intent.outcome.value == Some(FixedQ32::ONE),
        !matches!(scenario, Scenario::Retain | Scenario::Matched)
    );
    checkpoint.extend_from_slice(next.append.event_digest.as_array());
    persist(&dir.join("checkpoint"), &checkpoint)?;
    ports.used = Some(next);
    let Ok(Progress::Complete(final_state)) = lane.drive(&mut ports).await else {
        return Err("second use not acknowledged".into());
    };
    assert_eq!(final_state.receipts.len(), if adopted { 7 } else { 6 });
    assert_eq!(ports.dispatched.len(), final_state.receipts.len());
    assert_eq!(final_state.request.selected_bundle, *selected);
    assert_ne!(final_state.head_digest, done.head_digest);
    assert_eq!(
        host.records().await?.len(),
        16 + 4 * scenario.probes().len()
    );
    let last = &final_state
        .receipts
        .last()
        .ok_or("missing next use")?
        .observation;
    if adopted {
        assert!(
            matches!(last, Obs::NextUse { candidate_bundle, .. } if *candidate_bundle == chosen)
        );
    } else {
        assert!(
            matches!(last, Obs::RetainedModelNextUse { retained_bundle, .. } if *retained_bundle == chosen)
        );
    }
    Ok(CompletedRound {
        storage: ports.storage,
        selected: chosen,
        pin,
        rule,
        head: final_state.head_digest,
    })
}
