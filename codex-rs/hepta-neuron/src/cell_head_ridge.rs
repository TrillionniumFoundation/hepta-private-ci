//! Candidate-only bridge from anchored ridge statistics to an immutable Cell head.
//!
//! CellHead V1 has no action IDs, feature schema, normalization, or target units.
//! The host must authenticate those meanings against its actual semantic owner
//! before supplying a declaration here. A digest pins that declaration; this
//! module neither authenticates an owner nor supplies a production owner adapter.
//! The resulting successor requires independent evaluation and owner adoption.

use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::AnchoredHeadPriorV1;
use crate::AnchoredHeadRidgeErrorV1;
use crate::AnchoredHeadSolutionV1;
use crate::CellHeadError;
use crate::CellHeadV1;
use crate::HeadLearningContractV1;
use crate::HeadStatisticsV1;
use crate::canonical_cell_head_digest_v1;
use crate::solve_anchored_head_ridge_v1;

/// Explicit input from the host adapter, not evidence of ownership by itself.
/// The referenced owner record must bind this exact head to the contract's
/// ordered action IDs and feature/target meanings. Owner currentness and source
/// permission must be rechecked by the host before adoption, outside this module.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadLearningDeclarationV1 {
    pub semantic_owner_record_digest: Digest32,
    pub source_head_digest: Digest32,
    pub contract: HeadLearningContractV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadRidgeErrorV1 {
    InvalidDeclaration,
    SourceHeadMismatch,
    ContractMismatch,
    GenerationOverflow,
    Ridge(AnchoredHeadRidgeErrorV1),
    Head(CellHeadError),
}

impl fmt::Display for CellHeadRidgeErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for CellHeadRidgeErrorV1 {}

impl AnchoredHeadPriorV1 {
    /// Extract actual action rows and biases. The caller supplies their meanings;
    /// this does not infer action IDs from numerical row positions.
    pub fn from_cell_head(
        source: &CellHeadV1,
        action_ids: Vec<StableId>,
        lambda_q24: i64,
    ) -> Result<Self, AnchoredHeadRidgeErrorV1> {
        if action_ids.len() != source.action_width() {
            return Err(AnchoredHeadRidgeErrorV1::InvalidPrior);
        }
        let parameters = source
            .weights_q24()
            .chunks_exact(source.input_width())
            .zip(source.bias_q24())
            .take(source.action_width())
            .flat_map(|(weights, bias)| weights.iter().copied().chain([*bias]))
            .collect();
        Self::new(source.input_width(), action_ids, lambda_q24, parameters)
    }
}

/// Read-only candidate; constructing it does not mutate a head, owner, or ledger.
#[derive(Clone, Debug, PartialEq)]
pub struct CellHeadRidgeCandidateV1 {
    declaration: CellHeadLearningDeclarationV1,
    head: CellHeadV1,
    solution: AnchoredHeadSolutionV1,
    candidate_digest: Digest32,
    maximum_delta_l2_q24: u64,
}

impl CellHeadRidgeCandidateV1 {
    pub fn declaration(&self) -> &CellHeadLearningDeclarationV1 {
        &self.declaration
    }

    pub fn head(&self) -> &CellHeadV1 {
        &self.head
    }

    pub fn solution(&self) -> &AnchoredHeadSolutionV1 {
        &self.solution
    }

    pub fn candidate_digest(&self) -> Digest32 {
        self.candidate_digest
    }

    pub fn maximum_delta_l2_q24(&self) -> u64 {
        self.maximum_delta_l2_q24
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

/// Produce a generation + 1 action-head candidate under one explicit declaration.
/// Value/uncertainty rows, abstention threshold, encoder, and cell identity are
/// retained. Their suitability after the edit still needs independent evaluation.
/// No action permutation is inferred: statistics must already match declaration
/// order, using `HeadStatisticsV1::merge_permuted` explicitly when appropriate.
pub fn propose_cell_head_ridge_v1(
    source: &CellHeadV1,
    declaration: &CellHeadLearningDeclarationV1,
    statistics: &HeadStatisticsV1,
    lambda_q24: i64,
    maximum_delta_l2_q24: u64,
) -> Result<CellHeadRidgeCandidateV1, CellHeadRidgeErrorV1> {
    use CellHeadRidgeErrorV1 as E;
    if declaration.semantic_owner_record_digest.is_zero()
        || declaration.source_head_digest.is_zero()
    {
        return Err(E::InvalidDeclaration);
    }
    if source.head_digest() != declaration.source_head_digest {
        return Err(E::SourceHeadMismatch);
    }
    let contract = &declaration.contract;
    contract
        .require_head(source)
        .map_err(|_| E::ContractMismatch)?;
    if statistics.contract() != contract {
        return Err(E::ContractMismatch);
    }
    let generation = Generation::new(
        source
            .generation()
            .get()
            .checked_add(1)
            .ok_or(E::GenerationOverflow)?,
    )
    .map_err(|_| E::GenerationOverflow)?;
    let prior =
        AnchoredHeadPriorV1::from_cell_head(source, contract.action_ids.clone(), lambda_q24)
            .map_err(E::Ridge)?;
    let solution =
        solve_anchored_head_ridge_v1(statistics, &prior, maximum_delta_l2_q24).map_err(E::Ridge)?;

    let input_width = source.input_width();
    let mut weights = source.weights_q24().to_vec();
    let mut bias = source.bias_q24().to_vec();
    for (action, parameters) in solution
        .action_parameters_q24
        .chunks_exact(input_width + 1)
        .enumerate()
    {
        weights[action * input_width..(action + 1) * input_width]
            .copy_from_slice(&parameters[..input_width]);
        bias[action] = parameters[input_width];
    }
    let head_digest = canonical_cell_head_digest_v1(
        source.cell_id(),
        generation,
        source.encoder_digest(),
        input_width,
        source.action_width(),
        &weights,
        &bias,
        source.abstain_threshold_q24(),
    );
    let head = CellHeadV1::new(
        source.cell_id().clone(),
        generation,
        source.encoder_digest(),
        head_digest,
        input_width,
        source.action_width(),
        weights,
        bias,
        source.abstain_threshold_q24(),
    )
    .map_err(E::Head)?;
    let mut bytes = b"hepta.cell-head.ridge-successor.v1\0".to_vec();
    for digest in [
        declaration.semantic_owner_record_digest,
        declaration.source_head_digest,
        solution.contract_digest,
        solution.candidate_digest,
        head_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    Ok(CellHeadRidgeCandidateV1 {
        declaration: declaration.clone(),
        head,
        solution,
        candidate_digest: Digest32::of_bytes(&bytes),
        maximum_delta_l2_q24,
    })
}

#[cfg(test)]
#[path = "cell_head_ridge_tests.rs"]
mod tests;
