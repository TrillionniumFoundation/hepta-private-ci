//! Real owners, original short-lived signatures and a real elapsed boundary.
//! No child or environment task runs, and no expired role can enter the effect.
use super::*;
use crate::policy_tool_state_update::with_tool_state_source_v1;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_memory::SourceDraft;
use pretty_assertions::assert_eq;
use serde_json::Value;
use std::cell::Cell;
use std::cell::RefCell;
use std::time::Duration;

#[tokio::test]
async fn actual_tool_role_expiry_after_admission_refuses_final_effect_and_retains_original()
-> Result<()> {
    let temporary = tempfile::tempdir()?;
    let base = std::fs::canonicalize(temporary.path())?;
    let namespace = ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths: ResearchLearningPathsV1 {
            data_directory: base.join("data"),
            custody_directory: base.join("custody"),
        },
        namespace: "research:tool-final-role-time-mechanism".into(),
        purpose_digest: Digest32::of_bytes(b"actual role expiry boundary; no task or learner"),
        objective_digest: Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1"),
        authority_lifetime_ms: 300_000,
        clock_policy: HostAuthorityClockPolicyV1 {
            maximum_anchor_age: Duration::from_secs(300),
            maximum_wall_clock_skew: Duration::from_secs(5),
        },
    })?;
    let (_, identity) = super::tool_tests::tool_profile()?;
    let root = AuthoredToolStateRootV1::initialize(&identity)?;
    let memory = namespace
        .create_tool_state_memory(&root, /*lifetime_ms*/ 120_000)
        .await?;
    let capsule: Value = serde_json::from_slice(include_bytes!(
        "../tests/fixtures/policy_tool_exposure_v2/public-originals.json"
    ))?;
    let raw = capsule["entries"][0]["body_utf8"]
        .as_str()
        .ok_or("original public body")?;
    crate::PolicyEligibleToolExposureV2::from_original_bytes(
        raw.as_bytes(),
        Digest32::of_bytes(raw.as_bytes()),
    )?;
    let now = i64::try_from(namespace.clock.now_unix_ms()? / 1000)?;
    let citation = memory
        .memory
        .append_source(
            &memory.access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::FileObservation,
                event_key: "one-received-historical-public-body".into(),
                content: raw.as_bytes().to_vec(),
                observed_at_unix_seconds: now,
            },
        )
        .await?;
    let record = memory
        .memory
        .create_memory(
            &memory.access,
            &MemoryDraft {
                stable_key: "historical-body-for-time-gate".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: raw.into(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: now,
                    valid_to_unix_seconds: Some(now + 90),
                    citations: vec![citation],
                },
            },
        )
        .await?;
    let purpose = SharedExperiencePurposeV1::Replay {
        parameter_scope: identity.parameter_scope().into(),
        artifact_consumer: memory.consumer.agent_id().clone(),
    };
    let usage = memory
        .memory
        .grant_shared_experience(
            &memory.access,
            &SharedExperienceGrantV1 {
                memory_id: record.id.memory_id,
                memory_revision: record.id.revision,
                consumer: memory.consumer.clone(),
                purpose: purpose.clone(),
                expires_at_unix_seconds: now + 90,
            },
            0,
        )
        .await?;
    let mut original_owner = namespace.create_tool_state_artifacts(&root)?;
    let root_capture = original_owner.publish_authored_tool_root(&root)?;
    root_capture.checked()?;
    let (mut source, lineage) = original_owner.cold_authored_tool_root(&root)?;
    let owner = RefCell::new(original_owner);
    let roles = namespace.tool_state_roles(/*lifetime_ms*/ 5_000)?;
    let effects = Cell::new(0);
    let admitted_final_callbacks = Cell::new(0);
    let outer = memory
        .memory
        .with_current_replay_sources_v1(
            &memory.consumer,
            &purpose,
            &[usage],
            SharedReplayConsumerBudgetV1 {
                maximum_content_bytes: 1024 * 1024,
                maximum_elapsed_micros: 30_000_000,
            },
            |live| {
                with_tool_state_source_v1(
                    live,
                    &mut source,
                    &lineage,
                    (&owner).into(),
                    identity.parameter_scope(),
                    &[],
                    |entry| -> Result<_> {
                        let captured = roles.freeze(entry, &identity);
                        let frozen = captured.checked().map_err(|error| {
                            format!(
                                "initial actual Tool freeze refused: {error}; original={}",
                                captured.report()
                            )
                        })?;
                        let original_report = serde_json::to_vec(captured.report())?;
                        for key in ["original_observation", "original_evaluator"] {
                            let original = &captured.report()[key];
                            assert_eq!(
                                original["expires_at"]
                                    .as_u64()
                                    .ok_or("original expiry")?
                                    .checked_sub(
                                        original["issued_at"]
                                            .as_u64()
                                            .ok_or("original issuance")?
                                    ),
                                Some(5_000)
                            );
                        }
                        let expires = captured.report()["original_observation"]["expires_at"]
                            .as_u64()
                            .ok_or("original signed expiry")?;
                        let scope = frozen.with_current(entry, |current| -> Result<_> {
                            // Pure boundary tests use the exact original grant window;
                            // the role crossing below uses only the real protected clock.
                            assert!(
                                entry
                                    .recheck_immutable_time(u64::try_from(now + 90)? * 1000)
                                    .is_err()
                            );
                            current.with_verified_roles(|gate| -> Result<()> {
                                gate.recheck_observed_time(namespace.clock.now_unix_ms()?)?;
                                admitted_final_callbacks.set(admitted_final_callbacks.get() + 1);
                                let wait = expires
                                    .checked_add(1)
                                    .ok_or("expiry overflow")?
                                    .saturating_sub(namespace.clock.now_unix_ms()?);
                                if wait > 5_001 {
                                    return Err(
                                        "unexpected original test signature lifetime".into()
                                    );
                                }
                                std::thread::sleep(Duration::from_millis(wait));
                                gate.recheck_observed_time(namespace.clock.now_unix_ms()?)?;
                                effects.set(effects.get() + 1);
                                Ok(())
                            })
                        })?;
                        assert!(scope.outcome?.is_err());
                        assert!(scope.source_and_role_postcheck.is_err());
                        // A later expiry does not change the earlier captured freeze fact.
                        assert!(captured.checked().is_ok());
                        assert_eq!(serde_json::to_vec(captured.report())?, original_report);
                        Ok(captured.report().clone())
                    },
                )
            },
        )
        .await?;
    let source_result = outer.outcome?;
    let report=source_result.outcome.map_err(|error|format!("original Tool callback failed: {error}; memory postcheck={:?}; artifact postcheck={:?}; dataset postcheck={:?}",
        outer.source_postcheck,source_result.artifact_postcheck,source_result.dataset_postcheck))?;
    outer.source_postcheck?;
    source_result.artifact_postcheck?;
    source_result.dataset_postcheck?;
    assert_eq!(report["status"], "ORIGINAL_CURRENT_FREEZE");
    assert_eq!(effects.get(), 0);
    assert_eq!(admitted_final_callbacks.get(), 1);
    assert_eq!(owner.borrow().0.owner.registry().records().len(), 1);
    assert!(root_capture.checked().is_ok());
    drop(owner);
    memory.close().await?;
    Ok(())
}
