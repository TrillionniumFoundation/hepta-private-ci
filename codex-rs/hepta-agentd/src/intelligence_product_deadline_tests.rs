use super::*;
use pretty_assertions::assert_eq;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn prepared_run_preserves_the_shorter_budget_until_actual_admission() -> anyhow::Result<()> {
    let (mut fixture, trust) = signed::signed_fixture();
    fixture.request.budget = CanonicalBudgetV1 {
        total_micros: 5_000_000,
        objective_micros: 500_000,
        utility_micros: 500_000,
        neural_micros: 500_000,
        prompt_micros: 500_000,
        intuition_micros: 500_000,
        context_micros: 500_000,
        evaluation_micros: 500_000,
    };
    let mut record = crate::objective_runtime::test_run_start_record(
        fixture.request.run_id.as_str(),
        /*sequence*/ 1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    record.snapshot.objective_digest = fixture.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = fixture.request.snapshot.authority_epoch();
    record.snapshot.generation = fixture.request.snapshot.body_generation().get();
    let observed = crate::intelligence_run_start::wall_clock_micros()?;
    let original_window_micros = 30_000_000;
    record.admission.observed_at_unix_micros = observed;
    record.admission.deadline_unix_micros = observed
        .checked_add(original_window_micros)
        .ok_or_else(|| anyhow::anyhow!("bounded original deadline"))?;
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros.div_ceil(1_000);
    let original_record = record.clone();
    let directory = authority_test_directory()?;
    let authority = directory.path().join("authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(authority, authority_verifier())?.with_evaluation_trust(trust)?;
    let outcome = runner
        .prepare_for_run_start(&record, fixture.request, fixture.inputs)
        .await?;
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        anyhow::bail!("signed owner fixture must prepare successfully");
    };
    let cutoff = prepared
        .run_start_deadline
        .ok_or_else(|| anyhow::anyhow!("durable preparation cutoff"))?;
    let delayed = prepared.clone();
    assert_eq!(delayed.run_start_deadline, Some(cutoff));
    assert_eq!(
        prepared.run_snapshot().deadline_ms,
        record.admission.deadline_unix_micros.div_ceil(1_000),
    );

    // Use the same final consumer invoked by State after current authorization.
    // This fixture verifies retained time/projection, not raw-record authentication.
    let mut immediate = product_test_coordinator();
    let live = prepared.admit_revalidated_run_start(&mut immediate, &record, wall_clock_ms()?)?;
    assert_eq!(live.phase, crate::RunPhase::ContextAttached);
    tokio::time::sleep_until(tokio::time::Instant::from_std(cutoff)).await;

    // The original durable window is still live; only the shorter retained
    // canonical budget has elapsed. No run or context may now be published.
    crate::intelligence_run_start::require_original_run_start_time(&record)?;
    let mut after_wait = product_test_coordinator();
    assert!(matches!(
        delayed.admit_revalidated_run_start(&mut after_wait, &record, wall_clock_ms()?),
        Err(AgentdIntelligenceProductError::TimedOut),
    ));
    assert_eq!(after_wait.run(record.snapshot.run_id.as_str()), None);
    assert_eq!(after_wait.active_run_count(), 0);
    assert_eq!(record, original_record);
    Ok(())
}
