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
    .expect("new continuation journal"))
}

pub(super) struct CompletedRound {
    pub(super) storage: tempfile::TempDir,
    pub(super) rule: Digest32,
    pub(super) head: Digest32,
}

pub(super) async fn second_round(
    lane: &mut AgentdLearningHandleV1,
    host: &mut host::DriverHost,
    control: &mut DurableInferenceControl,
    server: &wiremock::MockServer,
    previous: &Fit,
    done: &Snapshot,
    history: Vec<Capture>,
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
        evaluation: None,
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
    .expect("fresh journal");
    assert_eq!(
        lane.continue_after_use(done.head_digest, owner, source)
            .await,
        Ok(())
    );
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
    assert_eq!(proposal, parent_action);
    let left = trial(host, control, server, "b2-proposal", proposal, "read").await?;
    let right = trial(host, control, server, "b2-parent", parent_action, "read").await?;
    assert_eq!(left.intent.outcome.value, right.intent.outcome.value);
    let measured = if strictly_better(
        ScoreUse::Evaluate,
        right.intent.outcome.value.ok_or("right")?,
        left.intent.outcome.value.ok_or("left")?,
    )? {
        LearningEvaluationDispositionV1::Qualified
    } else {
        LearningEvaluationDispositionV1::NoUpdate
    };
    ports.evaluation = Some((
        measured,
        Digest32::of_parts(&[
            b"terminal-held-out-v1",
            left.append.event_digest.as_array(),
            right.append.event_digest.as_array(),
        ]),
    ));
    assert_eq!(
        lane.drive(&mut ports).await,
        Ok(Progress::Pending(Stage::NextUse))
    );
    let mut checkpoint = std::fs::read(dir.join("selection"))?;
    assert_eq!(checkpoint, selected.digest()?.as_array());
    let next = trial(host, control, server, "c2-next", parent_action, "read").await?;
    checkpoint.extend_from_slice(next.append.event_digest.as_array());
    persist(&dir.join("checkpoint"), &checkpoint)?;
    ports.used = Some(next);
    let Ok(Progress::Complete(final_state)) = lane.drive(&mut ports).await else {
        return Err("second use not acknowledged".into());
    };
    assert_eq!(final_state.receipts.len(), 6);
    assert_eq!(final_state.request.selected_bundle, *selected);
    assert_ne!(final_state.head_digest, done.head_digest);
    assert_eq!(host.records().await?.len(), 16);
    assert!(matches!(&final_state.receipts[5].observation,
        Obs::RetainedModelNextUse { retained_bundle, .. } if *retained_bundle==selected.digest()?));
    Ok(CompletedRound {
        storage: ports.storage,
        rule,
        head: final_state.head_digest,
    })
}
