//! Exercise the host endpoints with the same trainer, ledger and panel as
//! the direct test adapter. Only fixture owners construct stage receipts.
use super::*;
use codex_hepta_agentd::AgentdLearningActionV1 as Action;
use codex_hepta_agentd::AgentdLearningInboxV1 as Inbox;
use codex_hepta_agentd::AgentdLearningInboxesV1 as Inboxes;
use codex_hepta_agentd::AgentdLearningStageCallV1 as Call;
use codex_hepta_agentd::AgentdPanelLearningHostV1 as Host;

type Wired = setup::Trained<(Host, Inboxes)>;

async fn installed(
    request: LearningIterationRequestV1,
    turns: u8,
    wait: Duration,
) -> TestResult<(Wired, Owner, Capture)> {
    prepare_scored(request, turns, wait, 1, |_, _| {
        observer::ObserverMode::ExactMatch("read")
    })
    .await
}

async fn prepare_scored(
    request: LearningIterationRequestV1,
    turns: u8,
    wait: Duration,
    questions: usize,
    scoring: impl Fn(usize, &'static str) -> observer::ObserverMode,
) -> TestResult<(Wired, Owner, Capture)> {
    setup::prepare(request, turns, questions, scoring, |config, trust| {
        let mut owners = fixture::owners();
        owners.evidence_trust_digest = trust;
        assert!(Host::install(config, owners.clone(), Duration::ZERO).is_err());
        Ok(Host::install(config, owners, wait)?)
    })
    .await
}

async fn receive(inbox: &mut Inbox, action: Action) -> TestResult<Call> {
    let call = tokio::time::timeout(Duration::from_secs(5), inbox.receive())
        .await?
        .ok_or("owner disconnected")?;
    assert_eq!((call.generation(), call.action()), (2, action));
    Ok(call)
}

async fn start(inbox: &mut Inbox, stage: Stage, ports: &mut Fit) -> TestResult<()> {
    let call = receive(inbox, Action::Start(stage)).await?;
    if let Some(receipt) = ports.start(stage, call.generation(), call.snapshot()).await {
        call.respond(receipt).map_err(|e| format!("reply {e:?}"))?;
    }
    Ok(())
}

pub(super) async fn through_training(
    request: LearningIterationRequestV1,
    turns: u8,
) -> TestResult<Wired> {
    train_scored(request, turns, 1, |_, _| {
        observer::ObserverMode::ExactMatch("read")
    })
    .await
}

pub(in super::super) async fn train_scored(
    request: LearningIterationRequestV1,
    turns: u8,
    questions: usize,
    scoring: impl Fn(usize, &'static str) -> observer::ObserverMode,
) -> TestResult<Wired> {
    let (mut ready, owner, last) =
        prepare_scored(request, turns, Duration::from_secs(5), questions, scoring).await?;
    let (lane, inbox) = &mut ready.lane;
    assert!(matches!(
        lane.try_bind_terminal_v1(owner, last, ready.ports.profile.clone())
            .await,
        Ok(codex_hepta_agentd::AgentdTerminalBindV1::Bound)
    ));
    let ports = &mut ready.ports;
    let (progress, worker) = tokio::join!(lane.drive(), async {
        start(&mut inbox.experience, Stage::Experience, ports).await?;
        start(&mut inbox.dataset, Stage::Dataset, ports).await?;
        start(&mut inbox.training, Stage::Training, ports).await?;
        start(&mut inbox.evaluation, Stage::Evaluation, ports).await
    });
    worker?;
    assert_eq!(progress, Ok(Progress::Pending(Stage::Evaluation)));
    assert!(lane.take_pending_use().is_none());
    Ok(ready)
}

pub(in super::super) async fn select(
    lane: &mut Host,
    inbox: &mut Inboxes,
    ports: &mut Fit,
    expected: LearningEvaluationDispositionV1,
) -> TestResult<Snapshot> {
    let (progress, worker) = tokio::join!(lane.drive(), async {
        let stage = Stage::Evaluation;
        let call = receive(&mut inbox.evaluation, Action::ReadBack(stage)).await?;
        assert_eq!(Some(call.snapshot()), ports.pending.as_ref());
        let reply = ports
            .read_back(stage, call.generation(), call.snapshot())
            .await
            .ok_or("no observed evaluation")?;
        call.respond(reply)
            .map_err(|e| format!("evaluation reply {e:?}"))?;
        if expected == LearningEvaluationDispositionV1::Qualified {
            start(&mut inbox.proposal, Stage::Proposal, ports).await?;
        }
        start(&mut inbox.selection, Stage::Selection, ports).await
    });
    worker?;
    assert_eq!(progress, Ok(Progress::Pending(Stage::NextUse)));
    let Some((Action::Start(Stage::NextUse), next)) = lane.take_pending_use() else {
        return Err("missing durable C reservation".into());
    };
    let state = next.clone();
    assert_eq!(
        lane.take_pending_use(),
        Some((Action::ReadBack(Stage::NextUse), &state))
    );
    Ok(state)
}

async fn lost_reply() -> TestResult<()> {
    let (mut ready, owner, last) =
        installed(test_request(Scenario::Stable), 2, Duration::from_secs(5)).await?;
    let (lane, inbox) = &mut ready.lane;
    let mut wrong_binding = ready.binding.clone();
    wrong_binding.owners.trainer = fixture::id("different.trainer");
    wrong_binding.scope = FrozenLearningScopeV2::freeze(
        &wrong_binding.request,
        &wrong_binding.owners,
        LearningUpdateScopeV2::Cell,
        terminal_fit_rule_v1(&ready.ports.profile)?,
    )?;
    let wrong = Owner::initialize(tempfile::tempfile()?, tempfile::tempfile()?, wrong_binding)
        .map_err(|err| format!("independent owner {err:?}"))?;
    assert_eq!(
        lane.bind(wrong, last.clone()).await,
        Err(Error::Rejected(LearningIterationError::ContextMismatch))
    );
    // A different Selection owner changes neither the training profile nor
    // the stage being tested. The endpoint set must still match in full.
    let mut wrong_routes = ready.binding.clone();
    wrong_routes.owners.selector = fixture::id("wrong.selector");
    wrong_routes.scope = FrozenLearningScopeV2::freeze(
        &wrong_routes.request,
        &wrong_routes.owners,
        LearningUpdateScopeV2::Cell,
        terminal_fit_rule_v1(&ready.ports.profile)?,
    )?;
    let wrong_selection =
        Owner::initialize(tempfile::tempfile()?, tempfile::tempfile()?, wrong_routes)
            .map_err(|err| format!("other selection {err:?}"))?;
    assert!(matches!(
        lane.try_bind_terminal_v1(wrong_selection, last.clone(), ready.ports.profile.clone())
            .await,
        Err(Error::Rejected(LearningIterationError::ContextMismatch))
    ));
    let wrong_run = Owner::initialize(
        tempfile::tempfile()?,
        tempfile::tempfile()?,
        ready.binding.clone(),
    )
    .map_err(|err| format!("other run {err:?}"))?;
    let mut stale = last.clone();
    assert_ne!(
        last.binding.run.generation,
        last.binding.observation.spawn_generation
    );
    stale.binding.run.generation = stale.binding.observation.spawn_generation;
    assert_eq!(
        lane.bind(wrong_run, stale).await,
        Err(Error::Rejected(LearningIterationError::ContextMismatch))
    );
    assert_eq!(lane.drive().await, Err(Error::Unreserved));
    assert_eq!(lane.bind(owner, last).await, Ok(()));
    let stage = Stage::Experience;
    let held = tokio::select! {
        progress = lane.drive() => panic!("premature progress {progress:?}"),
        grant = receive(&mut inbox.experience, Action::Start(stage)) => grant?,
    };
    let frozen = held.snapshot().clone();
    let original = ready
        .ports
        .start(stage, held.generation(), &frozen)
        .await
        .ok_or("missing experience")?;
    assert_eq!(held.respond(original.clone()), Err(Error::Unavailable));

    let (result, review) = tokio::join!(lane.drive(), async {
        let lookup = receive(&mut inbox.experience, Action::ReadBack(stage)).await?;
        assert_eq!(lookup.snapshot(), &frozen);
        let mut stale = original.clone();
        stale.predecessor = fixture::digest("other-journal");
        assert_eq!(lookup.respond(stale), Ok(()));
        TestResult::Ok(())
    });
    review?;
    assert_eq!(
        result,
        Err(Error::Rejected(LearningIterationError::StalePredecessor))
    );
    let (result, review) = tokio::join!(lane.drive(), async {
        let lookup = receive(&mut inbox.experience, Action::ReadBack(stage)).await?;
        assert_eq!(lookup.snapshot(), &frozen);
        assert_eq!(lookup.respond(original), Ok(()));
        let next = receive(&mut inbox.dataset, Action::Start(Stage::Dataset)).await?;
        let state = next.snapshot().clone();
        drop(next);
        TestResult::Ok(state)
    });
    let dataset = review?;
    assert_eq!(result, Ok(Progress::Pending(Stage::Dataset)));
    assert_eq!(ready.ports.dispatched, vec![stage]);
    let (result, review) = tokio::join!(lane.drive(), async {
        let query = receive(&mut inbox.dataset, Action::ReadBack(Stage::Dataset)).await?;
        TestResult::Ok(query.snapshot().clone())
    });
    assert_eq!(review?, dataset);
    assert_eq!(result, Ok(Progress::Pending(Stage::Dataset)));
    ready.host.shutdown().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cancelled_stage_reconciles_without_reissuing() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(lost_reply()).await
}

async fn timed_out_owner() -> TestResult<()> {
    let (mut ready, owner, last) = installed(
        test_request(Scenario::Stable),
        2,
        Duration::from_millis(100),
    )
    .await?;
    let (lane, inbox) = &mut ready.lane;
    assert_eq!(lane.bind(owner, last).await, Ok(()));
    let stage = Stage::Experience;
    // No consumer: the queued Start expires, then the full queue fails closed.
    assert_eq!(lane.drive().await, Ok(Progress::Pending(stage)));
    assert_eq!(lane.drive().await, Ok(Progress::Pending(stage)));
    let receive = inbox.experience.receive();
    tokio::pin!(receive);
    tokio::select! {
        _ = &mut receive => return Err("expired work handed out".into()),
        _ = tokio::time::sleep(Duration::from_millis(5)) => {}
    }
    let (result, seen) = tokio::join!(lane.drive(), async {
        let active = tokio::time::timeout(Duration::from_secs(2), receive)
            .await?
            .ok_or("mailbox closed")?;
        TestResult::Ok(active.action())
    });
    assert_eq!(seen?, Action::ReadBack(stage));
    assert_eq!(result, Ok(Progress::Pending(stage)));
    assert!(ready.ports.dispatched.is_empty());
    ready.host.shutdown().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn late_receiver_obtains_only_readback() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(timed_out_owner())
        .await
}
