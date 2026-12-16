use super::*;
use codex_hepta_automation::AutomationStore;

async fn owner_observation(agent: &AgentFixture) -> Result<(i64, i64, Vec<Vec<u8>>)> {
    let database = agent.layout.automation_root().join("automation_1.sqlite3");
    let options = sqlx::sqlite::SqliteConnectOptions::new()
        .filename(database)
        .read_only(true);
    let pool = sqlx::sqlite::SqlitePoolOptions::new()
        .max_connections(/*max*/ 1)
        .connect_with(options)
        .await?;
    let schema = sqlx::query_scalar("SELECT schema_version FROM automation_meta WHERE singleton=1")
        .fetch_one(&pool)
        .await?;
    let tasks = sqlx::query_scalar("SELECT COUNT(*) FROM automation_tasks")
        .fetch_one(&pool)
        .await?;
    let checksums = sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
        .fetch_all(&pool)
        .await?;
    pool.close().await;
    Ok((schema, tasks, checksums))
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn ordinary_product_lists_256_retained_tasks_without_oversized_frames() -> Result<()> {
    let mut fleet = FleetHarness::new()?;
    let agent = fleet.register(AGENT_A, "bounded-task-listing-product")?;
    let model = responses::start_mock_server().await;
    MockResponsesConfig::new(&model.uri()).write(agent.layout.home_root())?;
    // Seed through the same durable owner before handing it to the daemon.
    // Future tasks do not dispatch; the listing is exercised over the actual
    // control socket, not by substituting an in-memory response builder.
    let store = AutomationStore::open(&agent.layout).await?;
    for index in 0..256 {
        store
            .create_task(&AutomationTaskDraft::new(
                "019153a4-3088-7e03-a56a-9b1964f75ddd",
                format!("retained task {index}: {}", "x".repeat(/*n*/ 300)),
                AutomationSchedule::Once,
                /*first_run_at_ms*/ 4_000_000_000_000,
                index / 8 + 1,
            ))
            .await?;
    }
    let expected = store.list_tasks(/*limit*/ 256).await?;
    ensure!(serde_json::to_vec(&expected)?.len() > 65_536);
    store.close().await;
    fleet.start(&agent)?;
    let (control, _) = fleet.wait_ready(&agent, /*generation*/ 1).await?;
    let started = Instant::now();
    let actual = control.automation_list(/*limit*/ 256).await?;
    let listing_us = started.elapsed().as_micros();
    ensure!(
        actual == expected,
        "paged control listing lost or reordered owner rows"
    );
    let page = control
        .automation_list_page_v1(/*limit*/ 256, /*after*/ None)
        .await?;
    ensure!(page.tasks.len() <= 32 && page.next_cursor.is_some());
    ensure!(serde_json::to_vec(&page)?.len() <= 60 * 1024);
    let (_, retained, _) = owner_observation(&agent).await?;
    ensure!(retained == 256);
    println!(
        "{}",
        json!({"fixture": "ordinary_control_paged_task_history",
        "retained_tasks": actual.len(), "listing_us": listing_us,
        "legacy_result_bytes": serde_json::to_vec(&expected)?.len(),
        "first_page_bytes": serde_json::to_vec(&page)?.len(),
        "control_frame_limit_bytes": 65_536, "provider": "local_unused_fixture"})
    );
    Ok(())
}
