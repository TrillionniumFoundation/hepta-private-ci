//! Frozen contracts for the original CellSplit execution coordinator.
//!
//! A plan digest binds identity only; it grants no authority to execute effects.

use std::collections::BTreeSet;

use ed25519_dalek::Signature;
use ed25519_dalek::VerifyingKey;
use serde::Deserialize;
use serde::Serialize;
use thiserror::Error;

use crate::AcceptanceError;
use crate::durable::canonical_json;
use crate::durable::sha256;

const SCHEMA: &str = "hepta.learning.cell-split.execution-owner.v1";
const MAX_RECORD_BYTES: usize = 64 * 1024;
const STEP_COUNT: usize = 4;

/// These are ordered *committed* owner operations, not digest declarations.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CellSplitExecutionStepV1 {
    ArtifactCas,
    ChildStateMigration,
    CnsRouteCutover,
    SupervisorGenerationFence,
}

impl CellSplitExecutionStepV1 {
    pub const fn index(self) -> usize {
        match self {
            Self::ArtifactCas => 0,
            Self::ChildStateMigration => 1,
            Self::CnsRouteCutover => 2,
            Self::SupervisorGenerationFence => 3,
        }
    }
}

/// Frozen input for one split. The production caller must source these
/// identities and pins from verified Agentd/NDU/registry authority, not users.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CellSplitExecutionPlanV1 {
    pub split_id: String,
    pub scope_digest: String,
    pub parent_generation: u64,
    pub child_generation: u64,
    pub parent_artifact_digest: String,
    pub child_artifact_digest: String,
    pub ndu_snapshot_digest: String,
    pub route_fence_digest: String,
    pub owner_ids: [String; STEP_COUNT],
}

impl CellSplitExecutionPlanV1 {
    fn validate(&self) -> Result<(), CellSplitExecutionErrorV1> {
        let mut distinct_owners = BTreeSet::new();
        if codex_hepta_types::StableId::new(self.split_id.clone()).is_err()
            || self.parent_generation == 0
            || self.parent_generation.checked_add(1) != Some(self.child_generation)
            || self.owner_ids.iter().any(|id| {
                codex_hepta_types::StableId::new(id.clone()).is_err() || !distinct_owners.insert(id)
            })
        {
            return Err(CellSplitExecutionErrorV1::Invalid(
                "identity or generations",
            ));
        }
        for digest in [
            &self.scope_digest,
            &self.parent_artifact_digest,
            &self.child_artifact_digest,
            &self.ndu_snapshot_digest,
            &self.route_fence_digest,
        ] {
            if !valid_digest(digest) {
                return Err(CellSplitExecutionErrorV1::Invalid("unbound digest"));
            }
        }
        Ok(())
    }

    /// Canonical plan digest used to bind external owner ports to the exact
    /// coordinator intent. This is an identity, never an authorization grant.
    pub fn digest(&self) -> Result<String, CellSplitExecutionErrorV1> {
        // Independent effect owners must reject an invalid split plan before
        // pinning its digest or opening a durable mutation namespace.
        self.validate()?;
        Ok(sha256(&canonical_json(self)?))
    }
}

fn valid_digest(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
        && value.bytes().any(|byte| byte != b'0')
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CellSplitExecutionIntentV1 {
    pub schema: String,
    pub plan_digest: String,
    pub step: CellSplitExecutionStepV1,
    pub owner_id: String,
    pub idempotency_key: String,
    pub previous_receipt_digest: String,
}

/// Contains the raw typed operation receipt and its independent signature.
/// Neither a digest nor this envelope alone proves the effect occurred. The
/// port's verify_committed method MUST consult the appropriate real owner.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CellSplitExecutionReceiptV1 {
    pub intent: CellSplitExecutionIntentV1,
    pub owner_sequence: u64,
    pub output_digest: String,
    pub owner_receipt_bytes: Vec<u8>,
    pub owner_signature_bytes: Vec<u8>,
    pub receipt_digest: String,
}

#[derive(Debug, Error)]
pub enum CellSplitExecutionErrorV1 {
    #[error("cell split owner rejected input: {0}")]
    Invalid(&'static str),
    #[error("cell split step has an ambiguous outcome; reconcile against the real owner")]
    Ambiguous,
    #[error("cell split external owner failed: {0}")]
    External(String),
    #[error(transparent)]
    Durable(#[from] AcceptanceError),
    #[error(transparent)]
    Io(#[from] std::io::Error),
    #[error(transparent)]
    Codec(#[from] serde_json::Error),
}

/// Domain-separated signature payload shared with real external effect owners.
/// It binds the step, exact idempotency key, owner result and observed sequence.
/// A signature is not enough: read-after-write owner verification stays required.
pub fn cell_split_execution_signing_payload_v1(
    receipt: &CellSplitExecutionReceiptV1,
) -> Result<Vec<u8>, CellSplitExecutionErrorV1> {
    let mut unsigned = receipt.clone();
    unsigned.owner_signature_bytes.clear();
    unsigned.receipt_digest.clear();
    let mut payload = b"hepta.learning.cell-split.committed-effect.v1\0".to_vec();
    payload.extend_from_slice(&canonical_json(&unsigned)?);
    Ok(payload)
}

fn receipt_digest(
    receipt: &CellSplitExecutionReceiptV1,
) -> Result<String, CellSplitExecutionErrorV1> {
    let mut unsealed = receipt.clone();
    unsealed.receipt_digest.clear();
    Ok(sha256(&canonical_json(&unsealed)?))
}

/// The digest used for the durable coordinator chain commits the signed outer
/// receipt, not the original CNS runtime's independently signed inner bytes.
pub fn cell_split_execution_receipt_digest_v1(
    receipt: &CellSplitExecutionReceiptV1,
) -> Result<String, CellSplitExecutionErrorV1> {
    receipt_digest(receipt)
}

fn make_intent(
    plan: &CellSplitExecutionPlanV1,
    plan_digest: &str,
    step: CellSplitExecutionStepV1,
    predecessor: &str,
) -> CellSplitExecutionIntentV1 {
    let idempotency_key =
        sha256(format!("{SCHEMA}\0{plan_digest}\0{}\0{predecessor}", step.index()).as_bytes());
    CellSplitExecutionIntentV1 {
        schema: SCHEMA.to_string(),
        plan_digest: plan_digest.to_string(),
        step,
        owner_id: plan.owner_ids[step.index()].clone(),
        idempotency_key,
        previous_receipt_digest: predecessor.to_string(),
    }
}

pub(crate) fn validate_receipt(
    intent: &CellSplitExecutionIntentV1,
    receipt: &CellSplitExecutionReceiptV1,
) -> Result<(), CellSplitExecutionErrorV1> {
    if &receipt.intent != intent
        || receipt.owner_sequence == 0
        || !valid_digest(&receipt.output_digest)
        || !valid_digest(&receipt.receipt_digest)
        || receipt.owner_receipt_bytes.is_empty()
        || receipt.owner_signature_bytes.len() != 64
        || receipt.output_digest != sha256(&receipt.owner_receipt_bytes)
        || receipt.owner_receipt_bytes.len() > MAX_RECORD_BYTES / 2
        || canonical_json(receipt)?.len() > MAX_RECORD_BYTES
        || receipt.owner_signature_bytes.len() > 4096
        || receipt.receipt_digest != receipt_digest(receipt)?
    {
        return Err(CellSplitExecutionErrorV1::Invalid(
            "unverified operation receipt",
        ));
    }
    Ok(())
}

/// Validate one signed CNS predecessor receipt against the frozen CellSplit
/// plan and its independently pinned CNS effect-owner key. This checks the
/// outer coordinator receipt; the original CNS runtime receipt and current
/// serving route must additionally be verified by the live CNS/Supervisor
/// owner before a successor effect is authorized.
pub fn verify_cell_split_cns_step_receipt_v1(
    plan: &CellSplitExecutionPlanV1,
    receipt: &CellSplitExecutionReceiptV1,
    pinned_cns_key: &VerifyingKey,
) -> Result<(), CellSplitExecutionErrorV1> {
    let plan_digest = plan.digest()?;
    let predecessor = &receipt.intent.previous_receipt_digest;
    if !valid_digest(predecessor) || pinned_cns_key.is_weak() {
        return Err(CellSplitExecutionErrorV1::Invalid(
            "untrusted CNS predecessor receipt",
        ));
    }
    let expected = make_intent(
        plan,
        &plan_digest,
        CellSplitExecutionStepV1::CnsRouteCutover,
        predecessor,
    );
    validate_receipt(&expected, receipt)?;
    let signature = Signature::from_slice(&receipt.owner_signature_bytes)
        .map_err(|_| CellSplitExecutionErrorV1::Invalid("invalid CNS owner signature"))?;
    pinned_cns_key
        .verify_strict(
            &cell_split_execution_signing_payload_v1(receipt)?,
            &signature,
        )
        .map_err(|_| CellSplitExecutionErrorV1::Invalid("untrusted CNS owner signature"))
}

#[cfg(test)]
#[path = "cell_split_execution_contract_tests.rs"]
mod tests;
