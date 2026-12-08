use super::*;

#[path = "current_artifact_replay_source_tests.rs"]
mod artifact_tests;

#[path = "policy_tool_artifact_lineage_tests.rs"]
mod tool_artifact_lineage_tests;

async fn granted(
    c: &Context,
    owner: &HostCurrentCutMemoryV1,
) -> TestResult<(SharedExperienceGrantV1, SharedExperienceUseV1)> {
    let citation = owner
        .append_source(&c.access(), &c.source("external-original-bytes")?)
        .await?;
    let now = (c.clock.now_unix_ms()? / 1000) as i64;
    let memory = owner
        .create_memory(
            &c.access(),
            &MemoryDraft {
                stable_key: "explicit-legacy-source".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: "original external bytes; no native Dataset claim".into(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: now,
                    valid_to_unix_seconds: Some(now + 60),
                    citations: vec![citation],
                },
            },
        )
        .await?;
    let request = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id,
        memory_revision: memory.id.revision,
        consumer: FederationConsumerAccess::new(
            c.layout.agent_id().clone(),
            c.scope.consumer_workspace_sha256.clone(),
        ),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: c.scope.replay_parameter_scope.clone(),
            artifact_consumer: c.layout.agent_id().clone(),
        },
        expires_at_unix_seconds: now + 60,
    };
    let usage = owner
        .grant_shared_experience(&c.access(), &request, 0)
        .await?;
    Ok((request, usage))
}
fn budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 16384,
        maximum_elapsed_micros: 5_000_000,
    }
}

#[tokio::test]
async fn live_source_reads_original_granted_memory_then_rejects_withdrawal() -> TestResult {
    let c = Context::new()?;
    let owner = c.initialize().await?;
    let (request, usage) = granted(&c, &owner).await?;
    let calls = std::cell::Cell::new(0);
    let first = owner
        .with_current_replay_sources_v1(
            &request.consumer,
            &request.purpose,
            std::slice::from_ref(&usage),
            budget(),
            |entry| {
                entry.check_current().unwrap();
                calls.set(calls.get() + 1);
                assert_eq!(entry.sources().len(), 1);
                assert_eq!(entry.sources()[0].usage(), &usage);
                entry.sources()[0].usage().memory().content.clone()
            },
        )
        .await?;
    first.source_postcheck?;
    assert_eq!(
        first.outcome,
        "original external bytes; no native Dataset claim"
    );
    owner.revoke_shared_experience(&c.access(), &usage).await?;
    assert!(
        owner
            .with_current_replay_sources_v1(
                &request.consumer,
                &request.purpose,
                &[usage],
                budget(),
                |_| calls.set(999)
            )
            .await
            .is_err()
    );
    assert_eq!(calls.get(), 1);
    owner.close().await;
    Ok(())
}

#[tokio::test]
async fn changed_independent_cut_retains_callback_result_and_fences_later_reads() -> TestResult {
    let c = Context::new()?;
    let owner = c.initialize().await?;
    let (request, usage) = granted(&c, &owner).await?;
    let result = owner
        .with_current_replay_sources_v1(
            &request.consumer,
            &request.purpose,
            std::slice::from_ref(&usage),
            budget(),
            |entry| {
                entry.check_current().unwrap();
                let prior = c.cut.load(CUT_OWNER).unwrap();
                let pending = prior
                    .next(CutPhase::Pending {
                        previous: prior.anchor().unwrap().clone(),
                        operation: Sha256Digest::for_bytes(b"independent-cut-change-during-read"),
                    })
                    .unwrap();
                c.cut.compare_and_set(CUT_OWNER, &prior, &pending).unwrap();
                assert!(entry.check_current().is_err());
                "read-result-retained"
            },
        )
        .await?;
    assert_eq!(result.outcome, "read-result-retained");
    assert!(result.source_postcheck.is_err());
    assert!(
        owner
            .with_current_replay_sources_v1(
                &request.consumer,
                &request.purpose,
                &[usage],
                budget(),
                |_| panic!("fenced owner entered")
            )
            .await
            .is_err()
    );
    owner.close().await;
    Ok(())
}

#[tokio::test]
async fn authority_revocation_inside_live_entry_is_not_hidden_by_sqlite_lock() -> TestResult {
    let c = Context::new()?;
    let owner = c.initialize().await?;
    let (request, usage) = granted(&c, &owner).await?;
    let result = owner
        .with_current_replay_sources_v1(
            &request.consumer,
            &request.purpose,
            &[usage],
            budget(),
            |entry| {
                c.admin.revoke(LEASE, 1, [9; 32]).unwrap();
                assert!(entry.check_current().is_err());
                17
            },
        )
        .await?;
    assert_eq!(result.outcome, 17);
    assert!(result.source_postcheck.is_err());
    owner.close().await;
    Ok(())
}
