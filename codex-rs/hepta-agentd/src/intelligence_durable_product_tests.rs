use super::*;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use pretty_assertions::assert_eq;

fn durable_fixture() -> (
    tempfile::TempDir,
    Fixture,
    RunStartRecordV1,
    AgentdIntelligenceProductRunnerV1,
) {
    let (value, trust) = signed_fixture();
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(path, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("host-root trust");
    let mut record = crate::objective_runtime::test_run_start_record(
        value.request.run_id.as_str(),
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let compiled = admit_and_compile_objective_v1(
        &value.inputs.objective_envelope,
        &value.inputs.objective_profile,
        &value.inputs.objective_context,
    )
    .expect("actual objective admission")
    .compile_result
    .expect("actual compiled objective");
    record.objective_semantic_bytes =
        codex_hepta_objective::canonical_native_objective_semantic_bytes_v1(&compiled.objective);
    record.snapshot.objective_digest = value.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = value.request.snapshot.authority_epoch();
    record.snapshot.generation = value.request.snapshot.body_generation().get();
    record.snapshot.fence_digest = digest("durable-running-fence");
    record.admission.observed_at_unix_micros = wall_clock_ms().expect("clock") * 1_000;
    record.admission.deadline_unix_micros =
        record.admission.observed_at_unix_micros + value.request.budget.total_micros;
    (directory, value, record, runner)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn durable_preparation_preserves_the_entire_run_projection_and_deadline() {
    let (_directory, value, record, runner) = durable_fixture();
    let outcome = runner
        .prepare_for_run_start(&record, value.request, value.inputs)
        .await
        .expect("actual signed seven-owner preparation");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        panic!("expected the signed path to reach ready");
    };
    let expected = crate::AgentRunSnapshot {
        run_id: record.snapshot.run_id.to_string(),
        request_digest: record.admission.admitted_source_digest.to_string(),
        objective_digest: record.snapshot.objective_digest.to_string(),
        body_digest: record.runtime_body_digest.to_string(),
        artifact_set_digest: record.snapshot.artifact_set_digest.to_string(),
        authority_epoch: record.snapshot.authority_epoch,
        generation: record.snapshot.generation,
        fence_digest: record.snapshot.fence_digest.to_string(),
        deadline_ms: record
            .admission
            .deadline_unix_micros
            .div_ceil(/*rhs*/ 1_000),
    };
    assert_eq!(prepared.run_snapshot(), expected);
    assert_eq!(
        prepared.context_attachment(),
        crate::AgentContextAttachment {
            run_id: expected.run_id,
            request_digest: expected.request_digest,
            objective_digest: expected.objective_digest,
            body_digest: expected.body_digest,
            artifact_set_digest: expected.artifact_set_digest,
            authority_epoch: expected.authority_epoch,
            generation: expected.generation,
            fence_digest: expected.fence_digest,
            deadline_ms: expected.deadline_ms,
            context_digest: prepared.envelope.context_receipt_digest.to_string(),
            compilation_receipt_digest: prepared.envelope.envelope_digest.to_string(),
        }
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn durable_preparation_rejects_an_expired_record_before_owner_work() {
    let (_directory, value, mut record, runner) = durable_fixture();
    record.admission.deadline_unix_micros = wall_clock_ms().expect("clock") * 1_000 - 1;
    record.admission.observed_at_unix_micros = record.admission.deadline_unix_micros - 1_000;
    let outcome = runner
        .prepare_for_run_start(&record, value.request, value.inputs)
        .await;
    assert!(matches!(
        outcome,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn durable_preparation_rejects_a_different_run_identity() {
    let (_directory, value, mut record, runner) = durable_fixture();
    record.snapshot.run_id = id("run.different");
    let outcome = runner
        .prepare_for_run_start(&record, value.request, value.inputs)
        .await;
    assert!(matches!(
        outcome,
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        )),
    ));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
}
