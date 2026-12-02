use super::*;
use codex_hepta_automation::CircuitActivationStateV2;
use codex_hepta_automation::CircuitActivationV2;
use codex_hepta_automation::CircuitRunV2;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

async fn setup(run_id: &str) -> TestResult<(Fixture, AutomationStore, CircuitDefinitionV2)> {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await?;
    let definition = definition();
    store
        .register_circuit_definition_v2(&definition, 99)
        .await?;
    store
        .start_circuit_run_v2(
            run_id,
            &definition,
            &digest("clock-input"),
            &fleet_lease(&definition),
            100,
        )
        .await?;
    Ok((fixture, store, definition))
}

async fn snapshot(
    store: &AutomationStore,
    run_id: &str,
) -> TestResult<(CircuitRunV2, CircuitActivationV2)> {
    Ok((
        store.circuit_run_v2(run_id).await?.ok_or("missing run")?,
        store
            .circuit_activation_v2(run_id, 1)
            .await?
            .ok_or("missing activation")?,
    ))
}

#[tokio::test]
async fn claim_rejects_a_clock_before_creation_without_mutation_and_accepts_equal_time()
-> TestResult {
    let (_fixture, store, _) = setup("claim-clock").await?;
    let before = snapshot(&store, "claim-clock").await?;
    assert!(matches!(
        store
            .claim_next_circuit_activation_v2("claim-clock", &fence(), 99, 10)
            .await,
        Err(TaskFlowError::StaleFence)
    ));
    assert_eq!(snapshot(&store, "claim-clock").await?, before);
    let claimed = store
        .claim_next_circuit_activation_v2("claim-clock", &fence(), 100, 10)
        .await?
        .ok_or("missing claim")?;
    assert_eq!(claimed.state, CircuitActivationStateV2::Claimed);
    assert_eq!(claimed.created_at_ms, 100);
    assert_eq!(claimed.updated_at_ms, 100);
    assert_eq!(snapshot(&store, "claim-clock").await?.0.updated_at_ms, 100);
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn new_completion_requires_current_clocks_but_exact_result_replay_is_read_only() -> TestResult
{
    let (_fixture, store, definition) = setup("complete-clock").await?;
    let old = fence();
    let claimed = store
        .claim_next_circuit_activation_v2("complete-clock", &old, 110, 5)
        .await?
        .ok_or("missing claim")?;
    let result = completion(
        "clock-observed",
        Some("e-observe-decide"),
        CircuitNodeRoleV2::Observe,
        &definition.route_policy_digest,
    );
    let before = snapshot(&store, "complete-clock").await?;
    assert!(matches!(
        store
            .complete_circuit_activation_v2("complete-clock", 1, &old, &result, 109)
            .await,
        Err(TaskFlowError::StaleFence)
    ));
    assert_eq!(snapshot(&store, "complete-clock").await?, before);

    let mut current = old.clone();
    current.generation += 1;
    current.fencing_token = "clock-recovery-fence".into();
    store
        .claim_circuit_reconciliation_v2(
            "complete-clock",
            1,
            &claimed.input_digest,
            &current,
            120,
            20,
        )
        .await?;
    let recovered = snapshot(&store, "complete-clock").await?;
    assert_eq!(recovered.0.updated_at_ms, 120);
    assert_eq!(recovered.1.updated_at_ms, 110);
    assert!(matches!(
        store
            .complete_circuit_activation_v2("complete-clock", 1, &current, &result, 119)
            .await,
        Err(TaskFlowError::StaleFence)
    ));
    assert_eq!(snapshot(&store, "complete-clock").await?, recovered);
    let completed = store
        .complete_circuit_activation_v2("complete-clock", 1, &current, &result, 120)
        .await?;
    assert_eq!(completed.completed.updated_at_ms, 120);
    let successor = store
        .claim_next_circuit_activation_v2("complete-clock", &current, 130, 10)
        .await?
        .ok_or("missing successor")?;
    let before_replay = snapshot(&store, "complete-clock").await?;
    // This timestamp precedes both the retained result and the newer run clock.
    // Replay changes no durable timestamp and grants no new dispatch.
    let replay = store
        .complete_circuit_activation_v2("complete-clock", 1, &current, &result, 109)
        .await?;
    assert_eq!(replay.completed, completed.completed);
    assert_eq!(replay.next_activation, None);
    assert_eq!(snapshot(&store, "complete-clock").await?, before_replay);
    assert_eq!(
        store
            .circuit_activation_v2("complete-clock", successor.activation_id)
            .await?,
        Some(successor)
    );
    for (owner, now) in [(&old, 121), (&current, 140)] {
        assert!(matches!(
            store
                .complete_circuit_activation_v2("complete-clock", 1, owner, &result, now)
                .await,
            Err(TaskFlowError::StaleFence)
        ));
    }
    assert_eq!(snapshot(&store, "complete-clock").await?, before_replay);
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn legacy_backdated_updates_do_not_hide_either_creation_time() -> TestResult {
    // Earlier versions could persist updated_at before created_at. Construct
    // those historical rows directly, then exercise the actual owner APIs.
    for operation in ["claim", "complete", "reconcile"] {
        for future_creation in ["run", "activation"] {
            let run_id = format!("legacy-{operation}-{future_creation}");
            let (fixture, store, definition) = setup(&run_id).await?;
            let owner = fence();
            if operation != "claim" {
                store
                    .claim_next_circuit_activation_v2(&run_id, &owner, 100, 100)
                    .await?
                    .ok_or("missing claim")?;
            }
            let sqlite_home =
                AbsolutePathBuf::from_absolute_path(fixture.layout.automation_root())?;
            let pool = SqliteConfig::from_sqlite_home(sqlite_home)
                .open_durable_evidence_pool(store.path())
                .await?;
            for (statement, created) in [
                (
                    "UPDATE circuit_v2_runs SET created_at_ms = ?, updated_at_ms = 90
                     WHERE owner_agent_id = ? AND run_id = ?",
                    if future_creation == "run" { 100 } else { 90 },
                ),
                (
                    "UPDATE circuit_v2_activations SET created_at_ms = ?, updated_at_ms = 90
                     WHERE owner_agent_id = ? AND run_id = ?",
                    if future_creation == "activation" {
                        100
                    } else {
                        90
                    },
                ),
            ] {
                sqlx::query(statement)
                    .bind(created)
                    .bind(AGENT_ID)
                    .bind(&run_id)
                    .execute(&pool)
                    .await?;
            }
            pool.close().await;
            let before = snapshot(&store, &run_id).await?;
            let rejected = match operation {
                "claim" => store
                    .claim_next_circuit_activation_v2(&run_id, &owner, 95, 10)
                    .await
                    .is_err(),
                "complete" => store
                    .complete_circuit_activation_v2(
                        &run_id,
                        1,
                        &owner,
                        &completion(
                            "legacy-result",
                            Some("e-observe-decide"),
                            CircuitNodeRoleV2::Observe,
                            &definition.route_policy_digest,
                        ),
                        95,
                    )
                    .await
                    .is_err(),
                "reconcile" => store
                    .claim_circuit_reconciliation_v2(
                        &run_id,
                        1,
                        &before.1.input_digest,
                        &owner,
                        95,
                        10,
                    )
                    .await
                    .is_err(),
                _ => unreachable!(),
            };
            assert!(rejected, "{operation} before {future_creation} creation");
            assert_eq!(snapshot(&store, &run_id).await?, before);
            store.close().await;
        }
    }
    Ok(())
}
