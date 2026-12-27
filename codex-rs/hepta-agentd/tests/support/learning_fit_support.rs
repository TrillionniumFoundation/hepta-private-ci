//! Exercise the optional coverage guard with actual paired terminal data.
//! Keep the existing unguarded scenarios as independent controls.
use super::*;
use codex_hepta_agentd::AgentdTerminalBindV1 as Status;

pub(super) async fn paired(scenario: Scenario) -> TestResult<setup::Trained> {
    let turns = 8 + 2 * u8::try_from(scenario.probes().len())?;
    let (mut ready, owner, last) = setup::prepare(
        test_request(scenario),
        turns,
        1,
        |_, _| observer::ObserverMode::ExactMatch("read"),
        |config, _| Ok(config.install_terminal_learning()?),
    )
    .await?;
    let original = ready.ports.profile.clone();
    let mut twice = original.clone();
    twice.minimum_samples_per_action = 2;
    let path = ready.ports.storage.path();
    let open = |name| File::create_new(path.join(name));
    let mut strict = ready.binding.clone();
    strict.request.operation_id = fixture::id("iteration:twice");
    strict.scope = FrozenLearningScopeV2::freeze(
        &strict.request,
        &strict.owners,
        LearningUpdateScopeV2::Cell,
        terminal_fit_rule_v1(&twice)?,
    )?;
    let deferred = Owner::initialize(open("sparse")?, open("sparse-witness")?, strict)
        .map_err(|e| format!("deferred journal {e:?}"))?;
    let saved = || std::fs::read(path.join("sparse-witness"));
    let before = saved()?;
    let status = ready
        .lane
        .try_bind_terminal_v1(deferred, last.clone(), twice)
        .await
        .map_err(|e| format!("deferred binding {e:?}"))?;
    let Status::Deferred {
        owner: unused,
        ledger_head,
        shortfalls,
    } = status
    else {
        return Err("expected deficit on both actions".into());
    };
    assert_eq!(ledger_head, last.append.chain_digest);
    assert_eq!(shortfalls.len(), 2);
    assert_eq!(shortfalls[0].action_id, fixture::id("abstain"));
    assert_eq!(shortfalls[1].action_id, fixture::id("read"));
    assert!(
        shortfalls
            .iter()
            .all(|item| item.at_most == 1 && item.required == 2)
    );
    assert_eq!(before, saved()?);
    assert!(std::fs::read(path.join("sparse"))?.is_empty());
    // An easier profile cannot be substituted into the same journal.
    assert!(matches!(
        ready
            .lane
            .try_bind_terminal_v1(*unused, last.clone(), original.clone())
            .await,
        Err(Error::Rejected(LearningIterationError::UpdateScopeMismatch))
    ));
    assert_eq!(before, saved()?);
    assert!(matches!(
        ready.lane.drive(&mut ready.ports).await,
        Err(Error::Unreserved)
    ));
    assert!(ready.ports.dispatched.is_empty());
    assert!(matches!(
        ready.lane.try_bind_terminal_v1(owner, last, original).await,
        Ok(Status::Bound)
    ));
    assert_eq!(
        ready.lane.drive(&mut ready.ports).await,
        Ok(Progress::Pending(Stage::Evaluation))
    );
    Ok(ready)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn terminal_support_allows_adoption_and_recovery() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise_with_support_check(Scenario::Stable, true))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn terminal_support_allows_retention_and_recovery() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise_with_support_check(Scenario::Retain, true))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn terminal_support_allows_second_generation_and_recovery() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise_with_support_check(Scenario::Shift, true))
        .await
}
