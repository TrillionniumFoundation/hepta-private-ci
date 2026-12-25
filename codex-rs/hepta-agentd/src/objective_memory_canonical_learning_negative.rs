//! Malformed/foreign evidence cannot append, resend, or replace the original ACK.

use anyhow::Result;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::canonical_provider_output_outcome_relation_payload_v1;

use super::fixture::LearningFixture;
use super::observer;
use super::observer::PhysicalOutput;
use super::owner::original;

pub(super) async fn reject_without_append(
    fixture: &LearningFixture,
    source: &SharedExperienceUseV1,
    physical: &PhysicalOutput,
) -> Result<()> {
    let Reply::Snapshot(before) = fixture.handle.call(Request::Snapshot).await? else {
        anyhow::bail!("original snapshot")
    };
    assert_eq!(before.records().len(), 1);
    let original_decision = fixture
        .owners
        .original
        .get()
        .ok_or_else(|| anyhow::anyhow!("original product Decision"))?;
    let mut foreign = original_decision.clone();
    foreign.decision.record_id = StableId::new("unadmitted-equivalent-policy-decision")?;
    assert!(
        fixture
            .handle
            .call(Request::PrepareCanonicalProviderOutput {
                policy_id: source.policy_id().clone(),
                run_id: original_decision.decision.episode_id.clone(),
                host_attempt_id: physical.attempt_id.clone(),
                decision: Box::new(foreign),
            })
            .await
            .is_err(),
        "equal action/value cannot replace the original admission identity"
    );
    assert!(
        fixture
            .handle
            .call(Request::PrepareCanonicalProviderOutput {
                policy_id: source.policy_id().clone(),
                run_id: original_decision.decision.episode_id.clone(),
                host_attempt_id: "another-physical-attempt".to_owned(),
                decision: Box::new(original_decision.clone()),
            })
            .await
            .is_err(),
        "another provider attempt is not the original bound output"
    );
    for corruption in [
        "changed-label",
        "relation-signature",
        "generator-is-not-observer",
    ] {
        let prepared = observer::prepare(fixture, source, physical).await?;
        let mut signed = observer::sign(fixture, &prepared, physical)?;
        match corruption {
            "changed-label" => signed.outcome.value = Some(FixedQ32::ZERO),
            "relation-signature" => signed.relation_evidence.signature[0] ^= 1,
            "generator-is-not-observer" => {
                signed.relation_evidence = original(fixture.owners.signing.sign(
                    LearningEvidenceRoleV1::Generator,
                    &canonical_provider_output_outcome_relation_payload_v1(
                        prepared.binding(),
                        &signed.outcome,
                    )?,
                ))?;
            }
            _ => anyhow::bail!("unknown qualification corruption"),
        }
        assert!(
            fixture
                .handle
                .call(Request::CommitCanonicalProviderOutput {
                    prepared,
                    signed: Box::new(signed),
                })
                .await
                .is_err(),
            "{corruption} must be rejected before append"
        );
        let Reply::Snapshot(after) = fixture.handle.call(Request::Snapshot).await? else {
            anyhow::bail!("original snapshot after rejection")
        };
        assert_eq!(after.head_digest, before.head_digest, "{corruption}");
        assert_eq!(after.records().len(), 1, "{corruption}");
    }
    Ok(())
}
