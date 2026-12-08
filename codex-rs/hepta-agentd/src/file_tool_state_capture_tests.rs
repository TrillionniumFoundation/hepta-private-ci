//! Original actual signatures survive a real journal failure after key.sign.
//! These fixtures execute no tool, child, fit or numerical model.
use super::*;
use crate::EventMemoryProcessConfigV1;
use crate::authored_tool_state_root::AuthoredToolStateRootV1;
use crate::policy_tool_state_codec::PolicyToolStateIdentityV1;
use crate::policy_tool_state_codec::{self as codec};
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use crate::policy_tool_state_update::with_tool_state_source_v1;
use crate::research_learning_namespace::NewResearchLearningNamespaceV1;
use crate::research_learning_namespace::ResearchLearningNamespaceV1;
use crate::research_learning_namespace::ResearchLearningPathsV1;
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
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
use std::cell::RefCell;
use std::os::unix::fs::DirBuilderExt;
use std::time::Duration;

fn replace_journal(path: &std::path::Path) -> Result<()> {
    std::fs::rename(path, path.with_extension("original-retained"))?;
    std::fs::DirBuilder::new().mode(0o700).create(path)?;
    Ok(())
}
fn identity() -> Result<PolicyToolStateIdentityV1> {
    let value: Value = serde_json::from_slice(include_bytes!(
        "../tests/fixtures/policy_tool_state_process/request-migrate-v1.json"
    ))?;
    let expected = value["expected_identity"].clone();
    let config = PolicyToolStateProcessConfigV1::new(EventMemoryProcessConfigV1 {
        python: "/no-signature-test-worker".into(),
        project_root: "/no-signature-test-child".into(),
        python_sha256: codec::text(&expected["runtime"]["executable_sha256"])?.parse()?,
        runtime_sha256: Digest32::of_bytes(&codec::canonical(&expected["runtime"])?),
        source_pins: expected["project_module_sha256"]
            .as_object()
            .ok_or("complete producer identity")?
            .iter()
            .map(|(path, hash)| Ok((PathBuf::from(path), codec::text(hash)?.parse()?)))
            .collect::<Result<_>>()?,
        maximum_elapsed: Duration::from_secs(25),
    })?;
    PolicyToolStateIdentityV1::from_process(&config, expected)
}

async fn failed_signing(role: &str) -> Result<()> {
    let temporary = tempfile::tempdir()?;
    let base = std::fs::canonicalize(temporary.path())?;
    let custody = base.join("custody");
    let namespace = ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths: ResearchLearningPathsV1 {
            data_directory: base.join("data"),
            custody_directory: custody.clone(),
        },
        namespace: format!("research:retained-tool-{role}-signature"),
        purpose_digest: Digest32::of_bytes(b"actual failed signature persistence"),
        objective_digest: Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1"),
        authority_lifetime_ms: 300_000,
        clock_policy: HostAuthorityClockPolicyV1 {
            maximum_anchor_age: Duration::from_secs(300),
            maximum_wall_clock_skew: Duration::from_secs(5),
        },
    })?;
    let identity = identity()?;
    let root = AuthoredToolStateRootV1::initialize(&identity)?;
    let memory = namespace.create_tool_state_memory(&root, 120_000).await?;
    let raw: Value = serde_json::from_slice(include_bytes!(
        "../tests/fixtures/policy_tool_exposure_v2/public-originals.json"
    ))?;
    let body = codec::text(&raw["entries"][0]["body_utf8"])?;
    let now = i64::try_from(namespace.clock().now_unix_ms()? / 1000)?;
    let citation = memory
        .memory
        .append_source(
            &memory.access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::FileObservation,
                event_key: "original-tool-body".into(),
                content: body.as_bytes().to_vec(),
                observed_at_unix_seconds: now,
            },
        )
        .await?;
    let created = memory
        .memory
        .create_memory(
            &memory.access,
            &MemoryDraft {
                stable_key: "original-tool-body".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: body.into(),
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
                memory_id: created.id.memory_id,
                memory_revision: created.id.revision,
                consumer: memory.consumer.clone(),
                purpose: purpose.clone(),
                expires_at_unix_seconds: now + 90,
            },
            0,
        )
        .await?;
    let mut owner = namespace.create_tool_state_artifacts(&root)?;
    let published = owner.publish_authored_tool_root(&root)?;
    published.checked()?;
    let (mut artifact, lineage) = owner.cold_authored_tool_root(&root)?;
    let owner = RefCell::new(owner);
    let mut roles = namespace.tool_state_roles(60_000)?;
    let unique = Arc::get_mut(&mut roles).ok_or("new roles unexpectedly shared")?;
    let signer = if role == "observer" {
        &mut unique.observer
    } else {
        &mut unique.evaluator
    };
    let journal = custody.join(format!("{role}-journal"));
    signer.after_signature = Some(SignatureHook {
        path: journal.clone(),
        run: replace_journal,
    });
    let returned = memory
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
                    &mut artifact,
                    &lineage,
                    (&owner).into(),
                    identity.parameter_scope(),
                    &[],
                    |entry| roles.freeze(entry, &identity),
                )
            },
        )
        .await?;
    let source = returned.outcome?;
    let captured = source.outcome;
    let report = captured.report();
    assert!(captured.checked().is_err());
    assert_eq!(report["status"], "ORIGINAL_RETAINED_USE_REFUSED");
    let field = if role == "observer" {
        "original_observation"
    } else {
        "original_evaluator"
    };
    let payload = if role == "observer" {
        "observation_payload_utf8"
    } else {
        "freeze_payload_utf8"
    };
    let actual = if role == "observer" {
        &roles.observer
    } else {
        &roles.evaluator
    };
    let record: wire::Record = serde_json::from_value(report[field].clone())?;
    let original = record.claimed(actual)?;
    assert_eq!(
        original.payload_digest,
        Digest32::of_bytes(codec::text(&report[payload])?.as_bytes())
    );
    actual.key.verifying_key().verify_strict(
        &original.signing_bytes(),
        &ed25519_dalek::Signature::from_bytes(&original.signature),
    )?;
    let state = &report[format!("{field}_signing_return")];
    assert_eq!(state["capture_returned"], true);
    assert_eq!(state["current_check_passed"], false);
    assert_eq!(
        state["journal_resolution"],
        "UNKNOWN_DURABILITY; RECONCILE ORIGINAL INTENT"
    );
    assert!(report["complete_descriptor_utf8"].is_null());
    assert!(report["dataset_sha256"].is_null());
    assert_eq!(report["original_evaluator"].is_null(), role == "observer");
    let operation = original
        .evidence_id
        .as_str()
        .strip_prefix("custody-original:")
        .ok_or("original operation identity")?;
    let original_dir = journal.with_extension("original-retained").join(operation);
    assert!(original_dir.join("INTENT.json").is_file());
    assert_eq!(
        std::fs::read(original_dir.join("PAYLOAD.bin"))?,
        codec::text(&report[payload])?.as_bytes()
    );
    assert!(!original_dir.join("SIGNED.json").exists());
    assert_eq!(std::fs::read_dir(&journal)?.count(), 0);
    returned.source_postcheck?;
    source.artifact_postcheck?;
    source.dataset_postcheck?;
    assert!(published.checked().is_ok());
    drop(owner);
    memory.close().await?;
    Ok(())
}

#[tokio::test]
async fn original_tool_observer_signature_survives_post_sign_journal_failure() -> Result<()> {
    failed_signing("observer").await
}
#[tokio::test]
async fn original_tool_evaluator_signature_survives_post_sign_journal_failure() -> Result<()> {
    failed_signing("evaluator").await
}
