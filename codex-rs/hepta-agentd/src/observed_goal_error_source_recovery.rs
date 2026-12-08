//! Public, signed cold descriptors. Decoding never grants source access: the
//! original reopened Memory and ledger must re-authenticate every material row.

use super::ObservedGoalErrorDatasetV1;
use super::ObservedGoalErrorSourceOwnerV1;
use super::ObservedGoalErrorSourceReferenceV1;
use crate::ObservedGoalErrorModelV1;
use crate::SemanticPredictionResultV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use std::sync::Arc;

const SCHEMA: &str = "hepta.observed-program-original-source-recovery.v1";

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Snapshot {
    schema: String,
    snapshot_id: String,
    objective: String,
    inclusion_policy: String,
    evaluator: Evidence,
    references: Vec<Reference>,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Evidence {
    evidence_id: String,
    principal_id: String,
    trust: String,
    scope: String,
    objective: String,
    authority_epoch: u64,
    issued_at: u64,
    expires_at: u64,
    payload: String,
    signature: Vec<u8>,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Reference {
    memory_id: String,
    revision: u64,
    content: String,
}

pub(super) fn encode(
    plan: &DatasetFreezePlanV2,
    signed: &SignedLearningEvidenceV1,
    references: &[ObservedGoalErrorSourceReferenceV1],
) -> SemanticPredictionResultV1<Vec<u8>> {
    if signed.role != LearningEvidenceRoleV1::Evaluator {
        return Err("cold snapshot requires the original Evaluator evidence".into());
    }
    Ok(serde_json::to_vec(&Snapshot {
        schema: SCHEMA.into(),
        snapshot_id: plan.snapshot_id.to_string(),
        objective: plan.objective_digest.to_string(),
        inclusion_policy: plan.inclusion_policy_digest.to_string(),
        evaluator: Evidence {
            evidence_id: signed.evidence_id.to_string(),
            principal_id: signed.principal_id.to_string(),
            trust: signed.trust_digest.to_string(),
            scope: signed.scope_digest.to_string(),
            objective: signed.objective_digest.to_string(),
            authority_epoch: signed.authority_epoch,
            issued_at: signed.issued_at,
            expires_at: signed.expires_at,
            payload: signed.payload_digest.to_string(),
            signature: signed.signature.to_vec(),
        },
        references: references
            .iter()
            .map(|reference| Reference {
                memory_id: reference.memory_id.as_str().to_owned(),
                revision: reference.revision,
                content: reference.content_digest.to_string(),
            })
            .collect(),
    })?)
}

impl ObservedGoalErrorDatasetV1 {
    /// Retain these exact bytes with the research publication. They contain
    /// public evidence only, including the original snapshot signature.
    pub fn recovery_descriptor(&self) -> &[u8] {
        &self.recovery_descriptor
    }
}

impl ObservedGoalErrorSourceOwnerV1 {
    pub async fn reopen_dataset(
        self: &Arc<Self>,
        parent: &ObservedGoalErrorModelV1,
        checkpoint: &[u8],
        descriptor: &[u8],
        expected_dataset: Digest32,
    ) -> SemanticPredictionResultV1<ObservedGoalErrorDatasetV1> {
        if descriptor.len() > 65536 || expected_dataset.is_zero() {
            return Err("bounded pinned original snapshot required".into());
        }
        let value: Snapshot = serde_json::from_slice(descriptor)?;
        if value.schema != SCHEMA || !(1..=16).contains(&value.references.len()) {
            return Err("unknown or unbounded original snapshot".into());
        }
        let plan = DatasetFreezePlanV2 {
            snapshot_id: StableId::new(value.snapshot_id)?,
            objective_digest: value.objective.parse()?,
            inclusion_policy_digest: value.inclusion_policy.parse()?,
        };
        let signed = SignedLearningEvidenceV1 {
            evidence_id: StableId::new(value.evaluator.evidence_id)?,
            principal_id: StableId::new(value.evaluator.principal_id)?,
            role: LearningEvidenceRoleV1::Evaluator,
            trust_digest: value.evaluator.trust.parse()?,
            scope_digest: value.evaluator.scope.parse()?,
            objective_digest: value.evaluator.objective.parse()?,
            authority_epoch: value.evaluator.authority_epoch,
            issued_at: value.evaluator.issued_at,
            expires_at: value.evaluator.expires_at,
            payload_digest: value.evaluator.payload.parse()?,
            signature: value
                .evaluator
                .signature
                .try_into()
                .map_err(|_| "signature length")?,
        };
        let references = value
            .references
            .into_iter()
            .map(|reference| {
                Ok(ObservedGoalErrorSourceReferenceV1 {
                    memory_id: reference.memory_id.try_into()?,
                    revision: reference.revision,
                    content_digest: reference.content.parse()?,
                })
            })
            .collect::<SemanticPredictionResultV1<Vec<_>>>()?;
        let dataset = self
            .prepare(parent, checkpoint, plan, &signed, &references)
            .await?;
        if dataset.digest != expected_dataset || dataset.recovery_descriptor != descriptor {
            return Err("original snapshot, material, or canonical descriptor changed".into());
        }
        Ok(dataset)
    }
}
