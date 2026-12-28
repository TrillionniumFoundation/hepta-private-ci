//! Deterministic real-registry mutation between actual fit and outcome write.
//! Every observation and entry is delegated to the original production adapter.
use super::*;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use pretty_assertions::assert_eq;
type Observation = CellHeadTrainingAuthorizationReadbackV1;
type E = CellHeadTrainingErrorV1;
#[derive(Default)]
struct State {
    round: usize,
    failure: Option<String>,
}
impl State {
    fn advance(&mut self, admin: &AuthorityLeaseRegistry) {
        self.round += 1;
        if self.round == 3
            && let Err(error) = admin.revoke(MODEL_LEASE, /*expected_revision*/ 1, [65; 32])
        {
            self.failure = Some(error.to_string());
        }
    }
}
struct OriginalAtBoundary<'a> {
    original: &'a mut dyn CellHeadDualTrainingCurrentGuardV1,
    admin: &'a AuthorityLeaseRegistry,
    state: &'a mut State,
}
impl CellHeadDualTrainingCurrentGuardV1 for OriginalAtBoundary<'_> {
    fn observe_all(
        &mut self,
        usage: &CellHeadDualTrainingUseV1<'_>,
    ) -> CellHeadDualTrainingCurrentObservationsV1 {
        self.state.advance(self.admin);
        self.original.observe_all(usage)
    }
}
struct OriginalOwnerAtBoundary<'a, A> {
    original: A,
    admin: &'a AuthorityLeaseRegistry,
    state: State,
}
impl<A: CellHeadDualTrainingAuthorizationOwnerV1> CellHeadDualTrainingCurrentGuardV1
    for OriginalOwnerAtBoundary<'_, A>
{
    fn observe_all(
        &mut self,
        usage: &CellHeadDualTrainingUseV1<'_>,
    ) -> CellHeadDualTrainingCurrentObservationsV1 {
        self.state.advance(self.admin);
        self.original.observe_all(usage)
    }
}
impl<A: CellHeadDualTrainingAuthorizationOwnerV1> CellHeadDualTrainingAuthorizationOwnerV1
    for OriginalOwnerAtBoundary<'_, A>
{
    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadDualTrainingUseV1<'_>,
        consume: impl FnOnce(Observation, &mut dyn CellHeadDualTrainingCurrentGuardV1) -> T,
    ) -> Result<T, E> {
        let Self {
            original,
            admin,
            state,
        } = self;
        original.with_model_update(usage, |observed, guard| {
            let mut boundary = OriginalAtBoundary {
                original: guard,
                admin,
                state,
            };
            consume(observed, &mut boundary)
        })
    }
}

#[tokio::test]
async fn dual_native_original_model_revokes_after_fit_before_durable_record() -> TestResult {
    let n = Numerical::new(/*width*/ 1024)?;
    let native = Native::new(
        "after-fit-before-record",
        &n,
        Documents::Actual,
        Window::Stable,
    )
    .await?;
    let mut learner = n.learner()?;
    let request = n.request(&learner)?;
    let (mut journal, preview) = native
        .preview(&learner, &request, Hook::ObserveOnly)
        .await?;
    let model = native.context.issue_model(
        cell_head_dual_model_update_binding_v1(&preview)?,
        Duration::from_secs(60),
    )?;
    let started = Instant::now();
    let output = native
        .owner
        .with_dual_replay(native.replay_request(), |entry| {
            let mut authorization = OriginalOwnerAtBoundary {
                original: entry.authorization(&model),
                admin: &native.context.admin,
                state: State::default(),
            };
            let result = journal
                .admit(&mut learner, &request, &mut authorization)?
                .run_with(|_| "must not enter")?;
            Ok((result, authorization.state))
        })
        .await?;
    let wall = started.elapsed();
    output.memory_postcheck?;
    output
        .current_postcheck
        .ok_or("Current postcheck missing")??;
    let (result, state) = output.outcome?;
    assert!(state.failure.is_none());
    assert_eq!(state.round, 4);
    assert_eq!(result.storage, Ok(()));
    assert_eq!(result.qualification, Err(E::ModelUpdateDenied));
    assert!(result.consumer.is_none());
    assert!(result.recorded_outcome.before_fit.model_update.is_ok());
    assert_eq!(
        result.recorded_outcome.before_record.model_update,
        Err(E::ModelUpdateDenied)
    );
    assert!(
        result
            .recorded_outcome
            .attempt
            .as_ref()
            .is_some_and(|a| a.fit_attempted && a.numerical.is_some())
    );
    report(
        &native,
        "AFTER_FIT_BEFORE_RECORD.json",
        &result,
        wall,
        Duration::ZERO,
    )?;
    let CellHeadDualTrainingStatusV1::OutcomeRecorded { outcome, .. } =
        journal.readback(&request)?
    else {
        return Err("missing attempted outcome".into());
    };
    assert_eq!(*outcome, result.recorded_outcome);
    drop(journal);
    native.close().await?;
    Ok(())
}
