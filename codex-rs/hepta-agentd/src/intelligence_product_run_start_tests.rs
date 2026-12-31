//! Exercise the actual canonical runner before it can consult missing owners.

use super::*;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;

fn matching_record(fixture: &Fixture) -> RunStartRecordV1 {
    let mut record = crate::objective_runtime::test_run_start_record(
        fixture.request.run_id.as_str(),
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    record.snapshot.objective_digest = fixture.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = fixture.request.snapshot.authority_epoch();
    record.snapshot.generation = fixture.request.snapshot.body_generation().get();
    record
}

#[tokio::test]
async fn expired_durable_run_start_refuses_before_owner_work() {
    let fixture = fixture();
    let record = matching_record(&fixture);
    let temp = tempfile::tempdir().expect("tempdir");
    // This owner file intentionally does not exist. Expiry must be refused
    // before currentness lookup, evaluation or worker admission can run.
    let runner = AgentdIntelligenceProductRunnerV1::new(
        temp.path().join("missing-authority.json"),
        authority_verifier(),
    )
    .expect("runner");
    assert!(matches!(
        runner
            .prepare_for_run_start(&record, fixture.request, fixture.inputs)
            .await,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
}

#[tokio::test]
async fn durable_runner_rejects_foreign_invocation_before_owner_work() {
    enum ForeignIdentity {
        Run,
        Objective,
        Authority,
        Generation,
    }
    for field in [
        ForeignIdentity::Run,
        ForeignIdentity::Objective,
        ForeignIdentity::Authority,
        ForeignIdentity::Generation,
    ] {
        let fixture = fixture();
        let mut record = matching_record(&fixture);
        match field {
            ForeignIdentity::Run => record.snapshot.run_id = id("run.foreign"),
            ForeignIdentity::Objective => {
                record.snapshot.objective_digest = digest("foreign objective")
            }
            ForeignIdentity::Authority => record.snapshot.authority_epoch += 1,
            ForeignIdentity::Generation => record.snapshot.generation += 1,
        }
        let temp = tempfile::tempdir().expect("tempdir");
        let runner = AgentdIntelligenceProductRunnerV1::new(
            temp.path().join("missing-authority.json"),
            authority_verifier(),
        )
        .expect("runner");
        assert!(matches!(
            runner
                .prepare_for_run_start(&record, fixture.request, fixture.inputs)
                .await,
            Err(AgentdIntelligenceProductError::Run(
                crate::AgentRunError::InvalidRunStart("canonical invocation")
            ))
        ));
    }
}

#[tokio::test]
async fn durable_runner_preserves_projection_rejections_before_owner_work() {
    for (disposition, deadline, expected) in [
        (
            RunStartObjectiveDispositionV1::ExplicitAbstain,
            100_000_000,
            crate::AgentRunError::InvalidRunStart("objective disposition"),
        ),
        (
            RunStartObjectiveDispositionV1::Compiled,
            u64::MAX,
            crate::AgentRunError::ArithmeticOverflow,
        ),
    ] {
        let fixture = fixture();
        let mut record = matching_record(&fixture);
        record.disposition = disposition;
        record.admission.deadline_unix_micros = deadline;
        let temp = tempfile::tempdir().expect("tempdir");
        let runner = AgentdIntelligenceProductRunnerV1::new(
            temp.path().join("missing-authority.json"),
            authority_verifier(),
        )
        .expect("runner");
        let Err(AgentdIntelligenceProductError::Run(actual)) = runner
            .prepare_for_run_start(&record, fixture.request, fixture.inputs)
            .await
        else {
            panic!("expected the original durable projection error");
        };
        assert_eq!(actual, expected);
    }
}
