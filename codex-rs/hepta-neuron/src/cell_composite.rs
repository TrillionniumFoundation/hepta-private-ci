//! Complete action vectors assembled from immutable native Cell heads.
//!
//! Block order and each learning contract's action order define one global order.
//! Every block consumes the same batch; a refusal or abstention returns no decision.
//! Values and uncertainty remain per block. No softmax or block rescaling is applied.
//! The JSON artifact is integer-only and externally digest-pinned. Its declarations
//! do not establish source permission, current registry state, or adoption authority.

use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::CellHeadError;
use crate::CellHeadOutputV1;
use crate::CellHeadV1;
use crate::HeadLearningContractV1;
use crate::HeadLearningErrorV1;
use crate::SharedFeatureBatchV1;

const SCHEMA: &str = "hepta.cell-composite-head.v1";
const MAX_BLOCKS: usize = 16;
const MAX_ARTIFACT_BYTES: usize = 1024 * 1024;

/// One ordered action subset with its original shared-feature learning contract.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCompositeBlockV1 {
    pub contract: HeadLearningContractV1,
    pub head: CellHeadV1,
}

/// A bounded numerical consumer; all parameters remain immutable after validation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCompositeHeadV1 {
    snapshot_digest: Digest32,
    definition_digest: Digest32,
    action_ids: Vec<StableId>,
    blocks: Vec<CellCompositeBlockV1>,
}

/// A complete numerical result. Only evaluation constructs its private fields.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCompositeOutputV1 {
    action_logits_q24: Vec<i64>,
    winner_index: usize,
    block_outputs: Vec<CellHeadOutputV1>,
    decision_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellCompositeErrorV1 {
    EmptySnapshot,
    BlockCount,
    DuplicateCell,
    DuplicateAction,
    ContractMismatch,
    Learning(HeadLearningErrorV1),
    Head { block: usize, error: CellHeadError },
    BlockAbstained(usize),
    ArtifactBounds,
    ArtifactDigest,
    ArtifactEncoding,
    ArtifactVersion,
    ArtifactIdentity,
}

impl fmt::Display for CellCompositeErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for CellCompositeErrorV1 {}

impl CellCompositeHeadV1 {
    /// Bind a snapshot to complete, disjoint action subsets in one semantic space.
    /// Shared prior/objective identities refer to the global action vocabulary.
    pub fn new(
        snapshot_digest: Digest32,
        blocks: Vec<CellCompositeBlockV1>,
    ) -> Result<Self, CellCompositeErrorV1> {
        use CellCompositeErrorV1 as E;
        if snapshot_digest.is_zero() {
            return Err(E::EmptySnapshot);
        }
        if !(1..=MAX_BLOCKS).contains(&blocks.len()) {
            return Err(E::BlockCount);
        }
        let common = &blocks[0].contract;
        let mut cells = BTreeSet::new();
        let mut actions = BTreeSet::new();
        let mut action_ids = Vec::new();
        let mut definition = b"hepta.cell-composite-head.definition.v1\0".to_vec();
        definition.extend_from_slice(snapshot_digest.as_array());
        definition.extend_from_slice(&(blocks.len() as u64).to_be_bytes());
        for block in &blocks {
            block
                .contract
                .require_head(&block.head)
                .map_err(E::Learning)?;
            let mut aligned = block.contract.clone();
            aligned.action_ids.clone_from(&common.action_ids);
            if aligned != *common {
                return Err(E::ContractMismatch);
            }
            if !cells.insert(block.head.cell_id()) {
                return Err(E::DuplicateCell);
            }
            for action in &block.contract.action_ids {
                if !actions.insert(action) {
                    return Err(E::DuplicateAction);
                }
                action_ids.push(action.clone());
            }
            definition.extend_from_slice(block.contract.digest().map_err(E::Learning)?.as_array());
            definition.extend_from_slice(block.head.head_digest().as_array());
        }
        Ok(Self {
            snapshot_digest,
            definition_digest: Digest32::of_bytes(&definition),
            action_ids,
            blocks,
        })
    }

    pub fn action_ids(&self) -> &[StableId] {
        &self.action_ids
    }

    pub fn snapshot_digest(&self) -> Digest32 {
        self.snapshot_digest
    }

    /// Semantic identity, independent of equivalent JSON whitespace or key order.
    pub fn definition_digest(&self) -> Digest32 {
        self.definition_digest
    }

    /// Execute every native head on the identical immutable feature batch.
    /// The first global action wins an exact tie, including ties at negative scores.
    pub fn evaluate(
        &self,
        batch: &SharedFeatureBatchV1,
    ) -> Result<CellCompositeOutputV1, CellCompositeErrorV1> {
        let mut block_outputs = Vec::with_capacity(self.blocks.len());
        let mut action_logits_q24 = Vec::with_capacity(self.action_ids.len());
        let mut decision = b"hepta.cell-composite-head.decision.v1\0".to_vec();
        decision.extend_from_slice(self.definition_digest.as_array());
        let request = batch.request_id().as_str().as_bytes();
        decision.extend_from_slice(&(request.len() as u64).to_be_bytes());
        decision.extend_from_slice(request);
        decision.extend_from_slice(&(batch.cell_ids().len() as u64).to_be_bytes());
        for cell in batch.cell_ids() {
            let raw = cell.as_str().as_bytes();
            decision.extend_from_slice(&(raw.len() as u64).to_be_bytes());
            decision.extend_from_slice(raw);
        }
        for (block, value) in self.blocks.iter().enumerate() {
            let output = value
                .head
                .evaluate(batch)
                .map_err(|error| CellCompositeErrorV1::Head { block, error })?;
            if output.abstain {
                return Err(CellCompositeErrorV1::BlockAbstained(block));
            }
            action_logits_q24.extend_from_slice(&output.action_logits_q24);
            decision.extend_from_slice(output.action_digest.as_array());
            block_outputs.push(output);
        }
        let mut winner_index = 0;
        for index in 1..action_logits_q24.len() {
            if action_logits_q24[index] > action_logits_q24[winner_index] {
                winner_index = index;
            }
        }
        Ok(CellCompositeOutputV1 {
            action_logits_q24,
            winner_index,
            block_outputs,
            decision_digest: Digest32::of_bytes(&decision),
        })
    }

    /// Serialize complete integer parameters and ordered metadata; performs no I/O.
    pub fn to_artifact(&self) -> Result<Vec<u8>, CellCompositeErrorV1> {
        let common = &self.blocks[0].contract;
        let manifest = CompositeManifest {
            schema: SCHEMA.to_owned(),
            snapshot_sha256: self.snapshot_digest.to_string(),
            encoder_sha256: common.encoder_digest.to_string(),
            feature_schema_sha256: common.feature_schema_digest.to_string(),
            normalization_sha256: common.normalization_digest.to_string(),
            target_units_sha256: common.target_units_digest.to_string(),
            objective_sha256: common.objective_digest.to_string(),
            prior_sha256: common.prior_digest.to_string(),
            generation: common.generation.get(),
            feature_width: common.feature_width,
            blocks: self
                .blocks
                .iter()
                .map(|block| BlockManifest {
                    cell_id: block.head.cell_id().as_str().to_owned(),
                    action_ids: block
                        .contract
                        .action_ids
                        .iter()
                        .map(ToString::to_string)
                        .collect(),
                    head_sha256: block.head.head_digest().to_string(),
                    weights_q24: block.head.weights_q24().to_vec(),
                    bias_q24: block.head.bias_q24().to_vec(),
                    abstain_threshold_q24: block.head.abstain_threshold_q24(),
                })
                .collect(),
        };
        let bytes =
            serde_json::to_vec(&manifest).map_err(|_| CellCompositeErrorV1::ArtifactEncoding)?;
        if bytes.len() > MAX_ARTIFACT_BYTES {
            return Err(CellCompositeErrorV1::ArtifactBounds);
        }
        Ok(bytes)
    }

    /// Check a separately supplied artifact pin before decoding. Floating values,
    /// non-finite encodings, duplicate JSON fields and unknown fields are rejected.
    pub fn from_artifact(
        bytes: &[u8],
        expected_sha256: Digest32,
    ) -> Result<Self, CellCompositeErrorV1> {
        use CellCompositeErrorV1 as E;
        if bytes.is_empty() || bytes.len() > MAX_ARTIFACT_BYTES {
            return Err(E::ArtifactBounds);
        }
        if expected_sha256.is_zero() || Digest32::of_bytes(bytes) != expected_sha256 {
            return Err(E::ArtifactDigest);
        }
        let manifest: CompositeManifest =
            serde_json::from_slice(bytes).map_err(|_| E::ArtifactEncoding)?;
        if manifest.schema != SCHEMA {
            return Err(E::ArtifactVersion);
        }
        if !(1..=MAX_BLOCKS).contains(&manifest.blocks.len()) {
            return Err(E::BlockCount);
        }
        let common = HeadLearningContractV1 {
            encoder_digest: parse_digest(&manifest.encoder_sha256)?,
            feature_schema_digest: parse_digest(&manifest.feature_schema_sha256)?,
            normalization_digest: parse_digest(&manifest.normalization_sha256)?,
            target_units_digest: parse_digest(&manifest.target_units_sha256)?,
            objective_digest: parse_digest(&manifest.objective_sha256)?,
            prior_digest: parse_digest(&manifest.prior_sha256)?,
            generation: Generation::new(manifest.generation).map_err(|_| E::ArtifactIdentity)?,
            feature_width: manifest.feature_width,
            action_ids: Vec::new(),
        };
        let mut blocks = Vec::with_capacity(manifest.blocks.len());
        for (block, raw) in manifest.blocks.into_iter().enumerate() {
            let mut contract = common.clone();
            contract.action_ids = raw
                .action_ids
                .into_iter()
                .map(StableId::new)
                .collect::<Result<_, _>>()
                .map_err(|_| E::ArtifactIdentity)?;
            let head = CellHeadV1::new(
                StableId::new(raw.cell_id).map_err(|_| E::ArtifactIdentity)?,
                common.generation,
                common.encoder_digest,
                parse_digest(&raw.head_sha256)?,
                common.feature_width,
                contract.action_ids.len(),
                raw.weights_q24,
                raw.bias_q24,
                raw.abstain_threshold_q24,
            )
            .map_err(|error| E::Head { block, error })?;
            blocks.push(CellCompositeBlockV1 { contract, head });
        }
        Self::new(parse_digest(&manifest.snapshot_sha256)?, blocks)
    }
}

impl CellCompositeOutputV1 {
    pub fn action_logits_q24(&self) -> &[i64] {
        &self.action_logits_q24
    }

    pub fn winner_index(&self) -> usize {
        self.winner_index
    }

    pub fn block_outputs(&self) -> &[CellHeadOutputV1] {
        &self.block_outputs
    }

    pub fn decision_digest(&self) -> Digest32 {
        self.decision_digest
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct CompositeManifest {
    schema: String,
    snapshot_sha256: String,
    encoder_sha256: String,
    feature_schema_sha256: String,
    normalization_sha256: String,
    target_units_sha256: String,
    objective_sha256: String,
    prior_sha256: String,
    generation: u64,
    feature_width: usize,
    blocks: Vec<BlockManifest>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct BlockManifest {
    cell_id: String,
    action_ids: Vec<String>,
    head_sha256: String,
    weights_q24: Vec<i64>,
    bias_q24: Vec<i64>,
    abstain_threshold_q24: i64,
}

fn parse_digest(value: &str) -> Result<Digest32, CellCompositeErrorV1> {
    let digest: Digest32 = value
        .parse()
        .map_err(|_| CellCompositeErrorV1::ArtifactIdentity)?;
    if digest.is_zero() {
        return Err(CellCompositeErrorV1::ArtifactIdentity);
    }
    Ok(digest)
}

#[cfg(test)]
#[path = "cell_composite_tests.rs"]
mod tests;
