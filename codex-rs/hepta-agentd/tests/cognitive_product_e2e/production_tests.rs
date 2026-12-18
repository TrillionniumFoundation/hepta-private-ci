//! Exercise the ordinary production writer through real Agentd processes and physical sends.

use std::time::Instant;

#[path = "production_supervisor.rs"]
mod supervisor;
use supervisor::ExternalProductionSupervisor;

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use serde_json::json;

use super::AGENT_A;
use super::COGNITIVE_NAMESPACE;
use super::MockResponsesConfig;
use super::ProductClient;
use super::agent_generation;
use super::assert_memory_source;
use super::assert_no_cognitive_reference;
use super::assert_physical_request_count_stable;
use super::assert_projection_receipt;
use super::assert_single_memory_reference;
use super::assert_single_memory_reference_with_channels;
use super::attachment_text;
use super::final_sse;
use super::project_deadline_facts;
use super::read_kg_sqlite_evidence_at;
use super::responses;
use super::support::fleet::FleetHarness;
use super::tool_output;
use super::tool_sse;
use super::wait_inactive;

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn real_agentd_production_memory_mutations_survive_process_restart() -> Result<()> {
    const ORIGINAL: &str = "Project Aurora deadline is Friday.";
    const CORRECTED: &str = "Project Aurora deadline is Monday.";
    const FORGET_REASON: &str = "Project Aurora deadline memory should be forgotten.";
    const ORIGINAL_ALIAS: &str = "Luminous Initiative";
    const CORRECTED_ALIAS: &str = "Radiant Initiative";
    const SUPERSEDED_ALIAS_QUERY: &str = "Luminous";
    const REMEMBER_CALL: &str = "remember-aurora";
    const CORRECT_CALL: &str = "correct-aurora";
    const FORGET_CALL: &str = "forget-aurora";

    let mut fleet = FleetHarness::new()?;
    let agent = fleet.register(AGENT_A, "workspace-a")?;
    let model = responses::start_mock_server().await;
    MockResponsesConfig::new(&model.uri()).write(agent.layout.home_root())?;
    let mut authority = ExternalProductionSupervisor::initialize_new_owner(&agent).await?;
    let initial_spawn = authority.publish_next_spawn(&fleet, &agent)?;
    ensure!(initial_spawn == 1);
    fleet.start_with_production_writer_bootstrap(
        &agent,
        authority.path(),
        authority.signer(),
        &authority.verifying_key_hex(),
    )?;
    let (control, initial_health) = fleet.wait_ready(&agent, initial_spawn).await?;
    let initial_snapshot = control.production_writer_recovery_snapshot().await?;
    authority.verify_snapshot(&initial_snapshot)?;
    ensure!(
        control.production_writer_recovery_snapshot().await? == initial_snapshot,
        "read-only recovery control changed the owner cut"
    );
    ensure!(
        fleet
            .control_client(&agent, initial_spawn + 1)?
            .production_writer_recovery_snapshot()
            .await
            .is_err(),
        "a foreign spawn generation obtained a production recovery cut"
    );
    let mut writer_database_path = initial_snapshot.database_path;
    let mut product = ProductClient::connect(&agent, &control).await?;

    let thread_a = product.start_thread(&agent.workspace).await?;
    let remember = responses::mount_sse_sequence(
        &model,
        vec![
            tool_sse(
                "remember-response",
                REMEMBER_CALL,
                "remember",
                json!({
                    "stable_key": "project-aurora-deadline",
                    "content": ORIGINAL,
                    "scope": "workspace_private",
                    "kg": project_deadline_facts(ORIGINAL_ALIAS, "Friday")
                }),
            ),
            final_sse("remember-final"),
        ],
    )
    .await;
    product.run_turn(&thread_a, ORIGINAL).await?;
    assert_physical_request_count_stable(&remember, 2, "remember").await?;
    let remember_requests = remember.requests();
    let remember_tool = remember_requests[0]
        .tool_by_name(COGNITIVE_NAMESPACE, "remember")
        .context("the real ToolRegistry did not advertise cognitive remember")?;
    ensure!(
        remember_tool["parameters"]["properties"]["kg"]["properties"]["entities"]["type"]
            == "array"
            && remember_tool["parameters"]["properties"]["kg"]["properties"]["relations"]["type"]
                == "array",
        "the physical ToolRegistry schema omitted structured cognitive KG facts"
    );
    assert_no_cognitive_reference(&remember_requests[0])?;
    assert_no_cognitive_reference(&remember_requests[1])?;
    let remembered = tool_output(&remember, REMEMBER_CALL)?;
    ensure!(remembered["schema_version"] == 2);
    ensure!(remembered["operation"] == "remembered");
    ensure!(remembered["memory"]["revision"] == 1);
    ensure!(remembered["memory"]["verification"] == "verified");
    ensure!(remembered["memory"]["lifecycle"]["state"] == "active");
    let memory_id = remembered["memory"]["memory_id"]
        .as_str()
        .context("remember output omitted memory_id")?
        .to_string();
    let remember_source_id = remembered["source"]["source_id"]
        .as_str()
        .context("remember output omitted source_id")?
        .to_string();
    ensure!(remembered["source"]["revision"] == 1);
    let remember_projection = assert_projection_receipt(&remembered, 1, 3, 2, 1, 2, 1)?;

    product.shutdown().await?;
    let first_accepted_cut = control.production_writer_recovery_snapshot().await?;
    authority.retain_accepted_cut(&first_accepted_cut)?;
    ensure!(
        control.production_writer_recovery_snapshot().await? == first_accepted_cut,
        "owner changed after external cut acknowledgement and before interruption"
    );
    // Keep abrupt termination: no writer release or store close precedes it.
    fleet.supervisor.kill(&agent.agent_id)?;
    wait_inactive(&mut fleet, &agent.agent_id).await?;
    let before_restart = read_kg_sqlite_evidence_at(
        &agent,
        &writer_database_path,
        &memory_id,
        1,
        &remember_source_id,
    )
    .await?;
    ensure!(before_restart.generation == 1);
    ensure!(before_restart.fact_count == 3);
    ensure!(before_restart.entity_count == 2);
    ensure!(before_restart.relation_count == 1);
    ensure!(before_restart.node_count == 2);
    ensure!(before_restart.edge_count == 1);
    ensure!(
        before_restart.fact_set_sha256 == remember_projection.fact_set_sha256
            && before_restart.input_heads_sha256 == remember_projection.input_heads_sha256
            && before_restart.output_sha256 == remember_projection.output_sha256
            && before_restart.generation_sha256 == remember_projection.generation_sha256
            && before_restart.publication_sha256 == remember_projection.publication_sha256,
        "physical remember output did not bind the persisted physical and canonical KG receipt digests"
    );

    let previous_generation = agent_generation(&fleet, &agent.agent_id)?;
    authority.wait_for_natural_expiry().await?;
    let expected_restart_spawn = authority.publish_next_spawn(&fleet, &agent)?;
    fleet.supervisor.restart(&agent.agent_id, Instant::now())?;
    let (restarted_control, restarted_health) =
        fleet.wait_new_spawn(&agent, previous_generation).await?;
    let restarted_snapshot = restarted_control
        .production_writer_recovery_snapshot()
        .await?;
    authority.verify_snapshot(&restarted_snapshot)?;
    ensure!(restarted_snapshot.spawn_generation == expected_restart_spawn);
    ensure!(
        restarted_snapshot.database_path != writer_database_path,
        "recovery did not materialize a separately verified owner generation"
    );
    writer_database_path = restarted_snapshot.database_path;
    ensure!(
        restarted_health.process_id != initial_health.process_id,
        "Agentd restart reused the original process"
    );
    let after_restart = read_kg_sqlite_evidence_at(
        &agent,
        &writer_database_path,
        &memory_id,
        1,
        &remember_source_id,
    )
    .await?;
    ensure!(
        after_restart == before_restart,
        "immutable facts or the current KG receipt drifted across Agentd restart"
    );

    let mut product = ProductClient::connect(&agent, &restarted_control).await?;
    let thread_b = product.start_thread(&agent.workspace).await?;
    ensure!(
        !ORIGINAL.contains(ORIGINAL_ALIAS),
        "KG alias accidentally appeared in memory content"
    );
    let after_restart_recall =
        responses::mount_sse_sequence(&model, vec![final_sse("after-restart-recall-final")]).await;
    product.run_turn(&thread_b, ORIGINAL_ALIAS).await?;
    assert_physical_request_count_stable(&after_restart_recall, 1, "post-restart KG recall")
        .await?;
    let after_restart_request = after_restart_recall.single_request();
    assert_single_memory_reference_with_channels(
        &after_restart_request,
        &memory_id,
        1,
        ORIGINAL,
        &["entity_fts", "graph_one_hop", "recency"],
    )?;
    assert_memory_source(&after_restart_request, &memory_id, &remember_source_id)?;

    let correct = responses::mount_sse_sequence(
        &model,
        vec![
            tool_sse(
                "correct-response",
                CORRECT_CALL,
                "correct",
                json!({
                    "memory_id": memory_id,
                    "expected_revision": 1,
                    "content": CORRECTED,
                    "kg": project_deadline_facts(CORRECTED_ALIAS, "Monday")
                }),
            ),
            final_sse("correct-final"),
        ],
    )
    .await;
    product.run_turn(&thread_b, CORRECTED).await?;
    assert_physical_request_count_stable(&correct, 2, "correct").await?;
    let correct_requests = correct.requests();
    assert_single_memory_reference(&correct_requests[0], &memory_id, 1, ORIGINAL)?;
    assert_no_cognitive_reference(&correct_requests[1])?;
    let corrected = tool_output(&correct, CORRECT_CALL)?;
    ensure!(corrected["operation"] == "corrected");
    ensure!(corrected["memory"]["revision"] == 2);
    let corrected_source_id = corrected["source"]["source_id"]
        .as_str()
        .context("correct output omitted source_id")?
        .to_string();
    ensure!(corrected["source"]["revision"] == 1);
    let corrected_projection = assert_projection_receipt(&corrected, 2, 3, 2, 1, 2, 1)?;
    ensure!(
        read_kg_sqlite_evidence_at(
            &agent,
            &writer_database_path,
            &memory_id,
            2,
            &corrected_source_id
        )
        .await?
            == corrected_projection,
        "correction tool output did not match the current persisted KG receipt"
    );

    let corrected_cut = restarted_control
        .production_writer_recovery_snapshot()
        .await?;
    authority.retain_accepted_cut(&corrected_cut)?;
    ensure!(
        restarted_control
            .production_writer_recovery_snapshot()
            .await?
            == corrected_cut,
        "read-only correction acknowledgement changed the owner cut"
    );

    let old_alias = responses::mount_sse_sequence(&model, vec![final_sse("old-alias-final")]).await;
    product.run_turn(&thread_b, SUPERSEDED_ALIAS_QUERY).await?;
    assert_physical_request_count_stable(&old_alias, 1, "superseded alias lookup").await?;
    let old_alias_request = old_alias.single_request();
    assert_single_memory_reference_with_channels(
        &old_alias_request,
        &memory_id,
        2,
        CORRECTED,
        &["recency"],
    )?;
    ensure!(
        !attachment_text(&old_alias_request)?.contains(ORIGINAL),
        "superseded content reached a later physical send"
    );

    ensure!(
        !CORRECTED.contains(CORRECTED_ALIAS),
        "corrected KG alias accidentally appeared in memory content"
    );
    let new_alias = responses::mount_sse_sequence(&model, vec![final_sse("new-alias-final")]).await;
    product.run_turn(&thread_b, CORRECTED_ALIAS).await?;
    assert_physical_request_count_stable(&new_alias, 1, "corrected alias lookup").await?;
    let new_alias_request = new_alias.single_request();
    assert_single_memory_reference_with_channels(
        &new_alias_request,
        &memory_id,
        2,
        CORRECTED,
        &["entity_fts", "graph_one_hop", "recency"],
    )?;
    assert_memory_source(&new_alias_request, &memory_id, &corrected_source_id)?;

    let forget = responses::mount_sse_sequence(
        &model,
        vec![
            tool_sse(
                "forget-response",
                FORGET_CALL,
                "forget",
                json!({
                    "memory_id": memory_id,
                    "expected_revision": 2,
                    "reason": FORGET_REASON
                }),
            ),
            final_sse("forget-final"),
        ],
    )
    .await;
    product.run_turn(&thread_b, FORGET_REASON).await?;
    assert_physical_request_count_stable(&forget, 2, "forget").await?;
    let forget_requests = forget.requests();
    assert_single_memory_reference(&forget_requests[0], &memory_id, 2, CORRECTED)?;
    assert_no_cognitive_reference(&forget_requests[1])?;
    let forgotten = tool_output(&forget, FORGET_CALL)?;
    ensure!(forgotten["operation"] == "forgotten");
    ensure!(forgotten["memory"]["revision"] == 3);
    ensure!(forgotten["memory"]["lifecycle"]["state"] == "tombstoned");
    let forgotten_source_id = forgotten["source"]["source_id"]
        .as_str()
        .context("forget output omitted source_id")?;
    ensure!(forgotten["source"]["revision"] == 1);
    let forgotten_projection = assert_projection_receipt(&forgotten, 3, 0, 0, 0, 0, 0)?;
    ensure!(
        read_kg_sqlite_evidence_at(
            &agent,
            &writer_database_path,
            &memory_id,
            3,
            forgotten_source_id
        )
        .await?
            == forgotten_projection,
        "forget tool output did not match the current persisted empty KG projection"
    );

    let forgotten_cut = restarted_control
        .production_writer_recovery_snapshot()
        .await?;
    authority.retain_accepted_cut(&forgotten_cut)?;
    ensure!(
        restarted_control
            .production_writer_recovery_snapshot()
            .await?
            == forgotten_cut,
        "read-only tombstone acknowledgement changed the owner cut"
    );

    let after_forget =
        responses::mount_sse_sequence(&model, vec![final_sse("after-forget-final")]).await;
    product.run_turn(&thread_b, CORRECTED_ALIAS).await?;
    assert_physical_request_count_stable(&after_forget, 1, "post-forget lookup").await?;
    assert_no_cognitive_reference(&after_forget.single_request())?;

    product.shutdown().await?;
    let final_accepted_cut = restarted_control
        .production_writer_recovery_snapshot()
        .await?;
    authority.retain_accepted_cut(&final_accepted_cut)?;
    ensure!(
        restarted_control
            .production_writer_recovery_snapshot()
            .await?
            == final_accepted_cut,
        "owner changed after the tombstone cut acknowledgement and before interruption"
    );
    fleet.supervisor.kill(&agent.agent_id)?;
    wait_inactive(&mut fleet, &agent.agent_id).await?;
    let previous_generation = agent_generation(&fleet, &agent.agent_id)?;
    authority.wait_for_natural_expiry().await?;
    let expected_restart_spawn = authority.publish_next_spawn(&fleet, &agent)?;
    fleet.supervisor.restart(&agent.agent_id, Instant::now())?;
    let (final_control, final_health) = fleet.wait_new_spawn(&agent, previous_generation).await?;
    let final_snapshot = final_control.production_writer_recovery_snapshot().await?;
    authority.verify_snapshot(&final_snapshot)?;
    ensure!(final_snapshot.spawn_generation == expected_restart_spawn);
    ensure!(
        final_snapshot.database_path != writer_database_path,
        "recovery did not materialize a separately verified owner generation"
    );
    writer_database_path = final_snapshot.database_path;
    ensure!(
        final_health.process_id != restarted_health.process_id,
        "the post-forget restart reused the previous process"
    );
    ensure!(
        read_kg_sqlite_evidence_at(
            &agent,
            &writer_database_path,
            &memory_id,
            3,
            forgotten_source_id
        )
        .await?
            == forgotten_projection,
        "the durable tombstone or empty KG receipt changed across the post-forget restart"
    );
    let mut final_product = ProductClient::connect(&agent, &final_control).await?;
    let final_thread = final_product.start_thread(&agent.workspace).await?;
    let final_recall =
        responses::mount_sse_sequence(&model, vec![final_sse("post-forget-restart-final")]).await;
    final_product
        .run_turn(&final_thread, CORRECTED_ALIAS)
        .await?;
    assert_physical_request_count_stable(&final_recall, 1, "post-forget restart lookup").await?;
    assert_no_cognitive_reference(&final_recall.single_request())?;
    final_product.shutdown().await?;
    Ok(())
}
