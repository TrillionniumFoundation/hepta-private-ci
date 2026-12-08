//! Real current-cut Memory/Artifact transactions, not a simulated live entry.
use super::*;
use crate::policy_tool_state_dataset::with_policy_tool_state_dataset_v1;
use crate::{PolicyEligibleToolExposureV2, PolicyToolStageReadEvidenceV2, PolicyToolStageReadInputsV2};
use pretty_assertions::assert_eq;
use serde_json::Value;

const PUBLIC: &[u8] = include_bytes!("../tests/fixtures/policy_tool_exposure_v2/public-originals.json");
const AUDIT: &[u8] = include_bytes!("../tests/fixtures/policy_tool_exposure_v2/historical-stage-window-originals.json");

async fn tool_sources(c: &Context, owner: &HostCurrentCutMemoryV1) -> TestResult<(SharedExperienceGrantV1, Vec<SharedExperienceUseV1>, PolicyToolStageReadEvidenceV2)> {
    let capsule: Value = serde_json::from_slice(PUBLIC)?;
    let audit: Value = serde_json::from_slice(AUDIT)?;
    let now = (c.clock.now_unix_ms()? / 1000) as i64;
    let mut uses = Vec::new();
    let mut last = None;
    for index in [0, 4, 5, 6] {
        let body = capsule["entries"][index]["body_utf8"].as_str().ok_or("original public body")?;
        let key = format!("tool-public-original-{index}");
        let source = SourceDraft { content:body.as_bytes().to_vec(), ..c.source(&key)? };
        let citation = owner.append_source(&c.access(), &source).await?;
        let memory = owner.create_memory(&c.access(), &MemoryDraft { stable_key:key,
            revision:MemoryRevisionDraft { scope:CognitiveScope::AgentPrivate, content:body.into(),
                verification:MemoryVerification::Verified, lifecycle:MemoryLifecycleState::Active,
                valid_from_unix_seconds:now, valid_to_unix_seconds:Some(now+60), citations:vec![citation] } }).await?;
        let grant = SharedExperienceGrantV1 { memory_id:memory.id.memory_id, memory_revision:memory.id.revision,
            consumer:FederationConsumerAccess::new(c.layout.agent_id().clone(), c.scope.consumer_workspace_sha256.clone()),
            purpose:SharedExperiencePurposeV1::Replay { parameter_scope:c.scope.replay_parameter_scope.clone(), artifact_consumer:c.layout.agent_id().clone() },
            expires_at_unix_seconds:now+60 };
        uses.push(owner.grant_shared_experience(&c.access(), &grant, 0).await?);
        last = Some(grant);
    }
    let sources = (4..7).map(|i| {
        let raw = capsule["entries"][i]["body_utf8"].as_str().unwrap().as_bytes();
        PolicyEligibleToolExposureV2::from_original_bytes(raw, Digest32::of_bytes(raw))
    }).collect::<crate::SemanticPredictionResultV1<Vec<_>>>().map_err(|e| -> Box<dyn std::error::Error> { e })?;
    let attempts: [&[u8]; 3] = std::array::from_fn(|i| audit["loop_attempts"][i]["utf8"].as_str().unwrap().as_bytes());
    let window = PolicyToolStageReadEvidenceV2::from_historical_originals(PolicyToolStageReadInputsV2 {
        sources:[&sources[0], &sources[1], &sources[2]], attempts, attempt_sha256:attempts.map(Digest32::of_bytes),
        expected_plan_sha256:"afc1b8b40af4902945938fc8b851f4f10622ea8b638a5913f4a54b7aee7a7f21".parse()?,
    }).map_err(|e| -> Box<dyn std::error::Error> { e })?;
    Ok((last.ok_or("actual grants")?, uses, window))
}

#[tokio::test]
async fn actual_current_sources_form_conditional_proposal_and_real_revocation_blocks_reentry() -> TestResult {
    let c = Context::new()?;
    let memory = c.initialize().await?;
    let (grant, uses, window) = tool_sources(&c, &memory).await?;
    // This existing native fixture publishes explicitly authored constant bytes.
    // We test read composition, not a useful learned prior or Python child fit.
    let (_, _, mut source) = setup(&c)?;
    let calls = std::cell::Cell::new(0);
    let result = memory.with_current_replay_sources_v1(&grant.consumer, &grant.purpose, &uses, artifact_replay_budget(), |live| -> TestResult<_> {
        Ok(source.with_current_source(live, |artifact| -> TestResult<_> {
            let denied = with_policy_tool_state_dataset_v1(artifact, "different-scope", &[&window], |_| panic!("wrong scope entered"));
            let error = match denied { Ok(_) => return Err("wrong scope accepted".into()), Err(error) => error };
            assert!(error.downcast_ref::<crate::policy_tool_state_dataset::PolicyToolStateDatasetAdmissionErrorV1>().is_some());
            let output = with_policy_tool_state_dataset_v1(artifact, &c.scope.replay_parameter_scope, &[&window], |entry| {
                calls.set(calls.get()+1);
                entry.check_current().unwrap();
                assert!(entry.require_artifact_lineage().is_err());
                (entry.public_inputs().to_vec(), entry.signing_payload().to_vec())
            }).map_err(|e| -> Box<dyn std::error::Error> { e })?;
            output.source_postcheck.map_err(|e| -> Box<dyn std::error::Error> { e })?;
            assert_eq!(output.proposal_digest, Digest32::of_bytes(&output.outcome.1));
            let public: Value = serde_json::from_slice(&output.outcome.0)?;
            let proposal: Value = serde_json::from_slice(&output.outcome.1)?;
            let actual = public["sources"].as_array().unwrap().iter().map(|e|e["body_utf8"].as_str().unwrap().to_owned()).collect::<std::collections::BTreeSet<_>>();
            assert_eq!(actual, uses.iter().map(|usage|usage.memory().content.clone()).collect());
            assert_eq!(public["stage_windows"].as_array().unwrap().len(), 1);
            assert_eq!(proposal["complete_public_inputs_utf8"], std::str::from_utf8(&output.outcome.0)?);
            assert_eq!(proposal["immutable_artifact_pin"]["manifest"]["content_digest"], artifact.spec().manifest.content_digest.to_string());
            assert!(proposal["sources"].as_array().unwrap().iter().all(|m|m.get("citations_sha256").is_some()));
            assert!(!std::str::from_utf8(&output.outcome.0)?.contains("citations_sha256"));
            Ok(())
        })?)
    }).await?;
    result.source_postcheck?;
    let artifact = result.outcome?;
    artifact.source_postcheck?; artifact.outcome?;
    memory.revoke_shared_experience(&c.access(), &uses[0]).await?;
    assert!(memory.with_current_replay_sources_v1(&grant.consumer, &grant.purpose, &uses, artifact_replay_budget(), |_| calls.set(999)).await.is_err());
    assert_eq!(calls.get(), 1);
    memory.close().await;
    Ok(())
}

#[tokio::test]
async fn actual_authority_revocation_retains_callback_but_fails_dataset_postcheck() -> TestResult {
    let c = Context::new()?;
    let memory = c.initialize().await?;
    let (grant, uses, window) = tool_sources(&c, &memory).await?;
    let (_, _, mut source) = setup(&c)?;
    let result = memory.with_current_replay_sources_v1(&grant.consumer, &grant.purpose, &uses, artifact_replay_budget(), |live| -> TestResult<_> {
        Ok(source.with_current_source(live, |artifact| {
            with_policy_tool_state_dataset_v1(artifact, &c.scope.replay_parameter_scope, &[&window], |entry| {
                c.admin.revoke(LEASE, 1, [9; 32]).unwrap();
                assert!(entry.check_current().is_err());
                "original conditional-state callback result"
            })
        })?)
    }).await?;
    assert!(result.source_postcheck.is_err());
    let artifact = result.outcome?;
    assert!(artifact.source_postcheck.is_err());
    let dataset = artifact.outcome.map_err(|e| -> Box<dyn std::error::Error> { e })?;
    assert_eq!(dataset.outcome, "original conditional-state callback result");
    assert!(dataset.source_postcheck.is_err());
    memory.close().await;
    Ok(())
}
