//! Two actual frozen Python workers with native import/ModelUpdate/Artifact
//! owners. These are count-state mechanics, not new programme executions.
use super::super::update::ImportedCountAttemptV1;
use super::*;
use crate::event_memory_process::CapturedEventMemoryUpdateV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;

#[path = "imported_count_tests_fixture.rs"]
mod fixture;
#[path = "imported_count_publisher_tests_support.rs"]
mod publisher;

#[tokio::test]
#[ignore = "new actual native realm, two frozen count workers, real Artifact publication and scope revocation"]
async fn actual_count_update_publishes_cold_restores_and_refuses_live_revocation()
-> ImportResult<()> {
    let fixture = fixture::CountFixture::create(&PathBuf::from(std::env::var(
        "HEPTA_IMPORTED_COUNT_UPDATE_REALM",
    )?))
    .await?;
    let r = &fixture.realm;
    let attempt = |name: &str| -> ImportResult<_> {
        Ok(ImportedCountAttemptV1 {
            transaction_id: StableId::new(format!("count-native:{name}"))?,
            model_lease_id: format!("count-native-{name}-model-update"),
            directory: r.root.join(name),
            lease_lifetime_ms: 60_000,
            replay_budget: fixture::update_budget(),
        })
    };
    let mut first = r
        .source
        .update_initial_counts(
            &fixture.dataset,
            &fixture.config,
            &fixture.identity,
            ImportedCountModeV1::Identity,
            &fixture.order,
            &r.admin,
            attempt("initial")?,
        )
        .await?;
    for result in [
        &first.model_postcheck,
        &first.provenance_postcheck,
        &first.memory_postcheck,
    ] {
        result.as_ref().map_err(ToString::to_string)?;
    }
    // Raw Captured fields are descriptive, not execution authority. Even a
    // self-consistently rehashed edit must fail the private actual-return pin.
    let process = first.process.as_mut().map_err(|error| error.to_string())?;
    let (stdout, terminal) = (process.stdout.clone(), process.terminal.clone());
    process.stdout.push(b' ');
    let mut rewritten: Value = serde_json::from_slice(&process.terminal)?;
    rewritten["stdout_sha256"] = Value::String(Digest32::of_bytes(&process.stdout).to_string());
    process.terminal = serde_json::to_vec(&rewritten)?;
    process.completed(&fixture.config)?;
    assert!(first.original_process().is_err());
    let process = first.process.as_mut().map_err(|error| error.to_string())?;
    process.stdout = stdout;
    process.terminal = terminal;
    let first_process = first.original_process()?;
    let completed = first_process.completed(&fixture.config)?;
    let state: Value = serde_json::from_slice(completed.checkpoint())?;
    let mut cells: Vec<[u64; 6]> = state["derived"]["cells"]
        .as_object()
        .ok_or("actual count cells")?
        .values()
        .map(|cell| {
            let mut values = [0; 6];
            for (i, key) in [
                "count",
                "errors",
                "exposure",
                "unknown",
                "conflicted",
                "withdrawn",
            ]
            .into_iter()
            .enumerate()
            {
                values[i] = cell[key].as_u64().ok_or("actual nonnegative state count")?;
            }
            Ok(values)
        })
        .collect::<ImportResult<_>>()?;
    cells.sort();
    assert_eq!(
        cells,
        vec![
            [1, 0, 1, 0, 0, 0],
            [1, 0, 1, 0, 0, 0],
            [1, 0, 2, 0, 0, 1],
            [1, 1, 1, 0, 0, 0]
        ]
    );
    assert_eq!(state["derived"]["recorded_operations"], 5);
    assert_eq!(
        state["derived"]["withdrawn_operations"]
            .as_array()
            .ok_or("withdrawn operations")?
            .len(),
        1
    );
    assert_eq!(
        state["journal"].as_array().ok_or("original journal")?.len(),
        6
    );
    assert_eq!(state["qualified_risk"], Value::Null);
    crate::cell_semantic_process::write_new(
        &r.root.join("COMPLETED-CHECKPOINT.json"),
        completed.checkpoint(),
    )?;
    let recovered = CapturedEventMemoryUpdateV1::recover(
        &fixture.config,
        &r.root.join("initial/worker"),
        &first_process.request,
    )?;
    assert_eq!(
        (
            &recovered.request,
            &recovered.stdout,
            &recovered.stderr,
            &recovered.terminal,
            &recovered.preparation
        ),
        (
            &first_process.request,
            &first_process.stdout,
            &first_process.stderr,
            &first_process.terminal,
            &first_process.preparation
        )
    );
    assert_eq!(
        recovered.completed(&fixture.config)?.checkpoint(),
        completed.checkpoint()
    );

    let publisher = publisher::CountPublisher::new(
        &r.root.join("actual-artifact"),
        r.clock.now_unix_ms()? / 1000,
    )?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    let material = r
        .source
        .prepare_count_artifact(
            &first,
            &fixture.dataset,
            &fixture.config,
            StableId::new("imported-count-checkpoint-1")?,
            publisher.config.writer_lease.producer_id.clone(),
            fixture::update_budget(),
        )
        .await?;
    let request = publisher.request(
        &owner,
        material.manifest().clone(),
        material.payload().to_vec(),
        "publish-imported-count-1",
        r.clock.now_unix_ms()? / 1000,
    )?;
    let signed_head = request.signed_current_head.clone();
    let publication = r
        .source
        .publish_count_artifact(
            &material,
            &fixture.dataset,
            &mut owner,
            request,
            fixture::update_budget(),
        )
        .await?;
    publication.provenance_postcheck?;
    publication.memory_postcheck?;
    let receipt = publication.outcome?;
    assert!(!receipt.authority.grants_any());
    let mut cold = publisher.cold_source(
        &owner,
        &material.manifest().artifact_id,
        signed_head,
        r.clock.now_unix_ms()? / 1000,
    )?;
    let restored = r
        .source
        .update_restored_counts(
            &fixture.dataset,
            &mut cold,
            &owner,
            &material,
            &fixture.config,
            &fixture.identity,
            ImportedCountModeV1::Identity,
            &fixture.order,
            &r.admin,
            attempt("restored")?,
        )
        .await?;
    restored.prior_postcheck?;
    restored.artifact_postcheck?;
    restored.provenance_postcheck?;
    restored.memory_postcheck?;
    let second = restored.outcome?;
    for result in [
        &second.model_postcheck,
        &second.provenance_postcheck,
        &second.memory_postcheck,
    ] {
        result.as_ref().map_err(ToString::to_string)?;
    }
    let second_process = second.process.as_ref().map_err(ToString::to_string)?;
    let second_completed = second_process.completed(&fixture.config)?;
    assert_eq!(second_completed.checkpoint(), completed.checkpoint());
    let request: Value = serde_json::from_slice(&second_process.request)?;
    assert_eq!(
        request["prior_checkpoint"]["utf8"]
            .as_str()
            .ok_or("complete actual prior")?
            .as_bytes(),
        completed.checkpoint()
    );
    let original: Value = serde_json::from_slice(&first_process.stdout)?;
    let next: Value = serde_json::from_slice(&second_process.stdout)?;
    assert_ne!(original["pid"], next["pid"]);
    assert_eq!(
        (&next["before"], &next["after"]),
        (&original["after"], &original["after"])
    );
    let summary = serde_json::json!({"schema":"hepta.actual-imported-count-native-chain.v1","initial_pid":original["pid"],"restored_pid":next["pid"],
        "initial_terminal_sha256":Digest32::of_bytes(&first_process.terminal).to_string(),"restored_terminal_sha256":Digest32::of_bytes(&second_process.terminal).to_string(),
        "checkpoint_sha256":completed.checkpoint_digest().to_string(),"dataset_sha256":fixture.dataset.digest().to_string(),
        "model_update_processes":2,"state_changing_updates":1,"idempotent_restores":1,"native_received_sources":6,"original_suites":5,"original_solve_calls":20,
        "new_program_executions":0,"model_forwards":0,"independent_science_n":0,"qualified_risk":null,"adoption_status":"NO_ADOPTION"});
    crate::cell_semantic_process::write_new(
        &r.root.join("CHAIN.json"),
        &serde_json::to_vec(&summary)?,
    )?;

    // The cached proofs are used only within real live owners. Revoking the
    // actual Memory lease during this callback must close its next check while
    // retaining the callback's original result and separate failed postchecks.
    let refused=r.source.with_current_dataset(&fixture.dataset,fixture::update_budget(),|entry| -> ImportResult<_> {
        entry.check_current()?;
        let revoke=r.admin.revoke("count-dev-memory-lease",1,Digest32::of_bytes(b"native-cache-currentness-test").into_array())?;
        let rejection=entry.check_current().expect_err("revoked actual owner remained usable");
        crate::cell_semantic_process::write_new(&r.root.join("LIVE-REVOCATION.json"),&serde_json::to_vec(&serde_json::json!({
            "original_revocation":revoke,"actual_current_rejection":rejection.to_string(),"callback_result":"retained after revocation"}))?)?;
        Ok("retained after revocation")
    }).await?;
    assert_eq!(refused.outcome?, "retained after revocation");
    assert!(refused.provenance_postcheck.is_err());
    assert!(refused.memory_postcheck.is_err());
    assert!(r.admin.read_revocation("count-dev-memory-lease")?.is_some());
    File::open(&r.root)?.sync_all()?;
    println!(
        "native_received_sources=6 actual_count_children=2 idempotent_restore=1 original_program_reruns=0 independent_science_n=0 adoption=NO_ADOPTION"
    );
    fixture.realm.close().await
}
