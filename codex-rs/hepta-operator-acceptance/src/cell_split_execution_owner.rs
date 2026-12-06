//! Frozen contracts for the original CellSplit execution coordinator.
//!
//! A plan digest binds identity only; it grants no authority to execute effects.

use std::collections::BTreeSet;

use serde::Deserialize;
use serde::Serialize;
use thiserror::Error;

use crate::AcceptanceError;
use crate::durable::canonical_json;
use crate::durable::sha256;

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

#[cfg(test)]
#[path = "cell_split_execution_contract_tests.rs"]
mod tests;
