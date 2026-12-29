//! Immutable proposals produced by explicit parameter construction.
//!
//! This contract records a program or constraint specification instead of a
//! training dataset. It never dispatches an optimizer, changes the live state,
//! publishes an artifact, or grants adoption or effect authority. The artifacts
//! owner must still resolve and validate the candidate and its evidence bytes.
//! Zero optimizer steps do not imply data independence: a specification selected
//! using examples or outcome traces must retain that provenance in its records.

use std::collections::BTreeSet;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellKernelV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;

const MAX_EDITABLE_PARAMETERS: usize = 1024;

/// The declared construction algorithm. This label carries no qualification.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellConstructionMethodV1 {
    AnalyticAssignment,
    EqualityConstrainedSolve,
    ProgramCompilation,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellConstructionBudgetV1 {
    pub maximum_specification_bytes: u64,
    pub maximum_materialized_bytes: u64,
    pub maximum_elapsed_micros: u64,
    pub maximum_working_bytes: u64,
}

/// The exact owner read-set and immutable inputs for one construction proposal.
/// A source checkpoint of None is only valid before any checkpoint exists.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellConstructionRequestV1 {
    pub proposal_id: StableId,
    pub scope: CellScopeV1,
    pub definition_digest: Digest32,
    pub base_bundle_digest: Digest32,
    pub source_frontier: Digest32,
    pub source_writer_epoch: u64,
    pub source_revision: u64,
    pub source_checkpoint_digest: Option<Digest32>,
    pub from_generation: Generation,
    pub candidate_generation: Generation,
    pub method: CellConstructionMethodV1,
    pub specification_digest: Digest32,
    pub specification_bytes: u64,
    pub constructor_digest: Digest32,
    pub target_schema_digest: Digest32,
    pub qualification_profile_digest: Digest32,
    pub editable_parameters: Vec<StableId>,
    pub editable_mask_digest: Digest32,
    pub budget: CellConstructionBudgetV1,
}

/// A bounded candidate, not an admitted parameter bundle.
///
/// Receipt digests bind separately retained construction and qualification
/// records. Their presence does not prove that a constructor is honest or that
/// a model has task quality; the existing publication/adoption owner must
/// inspect those records and the actual payload before using the candidate.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellConstructionCandidateV1 {
    pub request_digest: Digest32,
    pub candidate_generation: Generation,
    pub candidate_artifact_digest: Digest32,
    pub construction_record_digest: Digest32,
    pub qualification_receipt_digest: Digest32,
    pub changed_parameters: Vec<StableId>,
    pub materialized_bytes: u64,
    pub elapsed_micros: u64,
    pub peak_working_bytes: u64,
    pub optimizer_steps: u64,
    pub backward_calls: u64,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellConstructionOutcomeV1 {
    NoCandidate,
    Candidate(Box<CellConstructionCandidateV1>),
}

/// A constructor consumes the bound program or constraints and returns an
/// immutable proposal. Implementations must retain actual source, payload and
/// evidence bytes; they must not change the observed Cell owner or run training.
pub trait CellConstructionPortV1 {
    fn propose(
        &mut self,
        request: &CellConstructionRequestV1,
    ) -> Result<CellConstructionOutcomeV1, CellExecutionError>;
}

/// Bind the ordered, duplicate-free set of parameter names the caller permits.
pub fn canonical_cell_construction_mask_digest_v1(
    parameters: &[StableId],
) -> Result<Digest32, CellExecutionError> {
    if parameters.is_empty() || parameters.len() > MAX_EDITABLE_PARAMETERS {
        return Err(CellExecutionError::InvalidInput);
    }
    let mut unique = BTreeSet::new();
    let mut bytes = b"hepta.cell.construction-mask.v1".to_vec();
    for parameter in parameters {
        if !unique.insert(parameter) {
            return Err(CellExecutionError::InvalidInput);
        }
        let length = u32::try_from(parameter.as_str().len())
            .map_err(|_| CellExecutionError::InvalidInput)?;
        bytes.extend_from_slice(&length.to_be_bytes());
        bytes.extend_from_slice(parameter.as_str().as_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
}

/// Validate the bounded request and bind every owner, program and budget field.
pub fn canonical_cell_construction_request_digest_v1(
    request: &CellConstructionRequestV1,
) -> Result<Digest32, CellExecutionError> {
    if [
        request.scope.principal_digest,
        request.definition_digest,
        request.base_bundle_digest,
        request.source_frontier,
        request.specification_digest,
        request.constructor_digest,
        request.target_schema_digest,
        request.qualification_profile_digest,
    ]
    .iter()
    .any(|digest| digest.is_zero())
        || request
            .source_checkpoint_digest
            .is_some_and(codex_hepta_types::Digest32::is_zero)
        || request.specification_bytes == 0
        || request.specification_bytes > request.budget.maximum_specification_bytes
        || request.budget.maximum_materialized_bytes == 0
        || request.budget.maximum_elapsed_micros == 0
        || request.budget.maximum_working_bytes == 0
        || request.from_generation.get().checked_add(1) != Some(request.candidate_generation.get())
        || canonical_cell_construction_mask_digest_v1(&request.editable_parameters)?
            != request.editable_mask_digest
    {
        return Err(CellExecutionError::InvalidInput);
    }
    let mut bytes = b"hepta.cell.construction-request.v1".to_vec();
    bytes.extend_from_slice(&(request.proposal_id.as_str().len() as u32).to_be_bytes());
    bytes.extend_from_slice(request.proposal_id.as_str().as_bytes());
    for digest in [
        request.scope.digest(),
        request.definition_digest,
        request.base_bundle_digest,
        request.source_frontier,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for value in [request.source_writer_epoch, request.source_revision] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    match request.source_checkpoint_digest {
        Some(digest) => {
            bytes.push(1);
            bytes.extend_from_slice(digest.as_array());
        }
        None => bytes.push(0),
    }
    for value in [
        request.from_generation.get(),
        request.candidate_generation.get(),
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes.push(match request.method {
        CellConstructionMethodV1::AnalyticAssignment => 0,
        CellConstructionMethodV1::EqualityConstrainedSolve => 1,
        CellConstructionMethodV1::ProgramCompilation => 2,
    });
    for digest in [
        request.specification_digest,
        request.constructor_digest,
        request.target_schema_digest,
        request.qualification_profile_digest,
        request.editable_mask_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for value in [
        request.specification_bytes,
        request.budget.maximum_specification_bytes,
        request.budget.maximum_materialized_bytes,
        request.budget.maximum_elapsed_micros,
        request.budget.maximum_working_bytes,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
}

/// Validate an immutable construction proposal against an exact owner read-set.
/// The ordinary dataset/training proposal path remains unchanged.
pub fn propose_cell_construction<K: CellKernelV1>(
    definition: &CellDefinitionV1<K>,
    owner: &impl CellStateOwnerV1<K>,
    constructor: &mut impl CellConstructionPortV1,
    request: &CellConstructionRequestV1,
) -> Result<CellConstructionOutcomeV1, CellExecutionError> {
    use crate::CellCheckpointV1;

    let definition_digest = definition.semantic_digest()?;
    let request_digest = canonical_cell_construction_request_digest_v1(request)?;
    let before = owner.snapshot(&request.scope)?;
    if before.scope != request.scope || request.scope.cell_id != definition.cell_id {
        return Err(CellExecutionError::ScopeMismatch);
    }
    if before.definition_digest != definition_digest
        || request.definition_digest != definition_digest
        || request.base_bundle_digest != definition.bundle_digest
        || request.from_generation != definition.runtime.generation
    {
        return Err(CellExecutionError::IncompatibleBundle);
    }
    if before.source_frontier != request.source_frontier
        || before.writer_epoch != request.source_writer_epoch
        || before.revision != request.source_revision
        || before.checkpoint.as_ref().map(CellCheckpointV1::digest)
            != request.source_checkpoint_digest
    {
        return Err(CellExecutionError::StaleSource);
    }
    if owner.pending_inference(&request.scope)?.is_some() {
        return Err(CellExecutionError::InferencePending);
    }
    if definition.native.role_seal().is_some_and(|seal| {
        seal.role.capability_profile.update_mode == CellUpdateModeV1::InferenceOnly
    }) {
        return Err(CellExecutionError::InvalidInput);
    }
    let allowed: BTreeSet<_> = request.editable_parameters.iter().collect();
    let outcome = constructor.propose(request);
    // Detect a concurrent state change even if the constructor reports an error.
    if owner.snapshot(&request.scope)? != before
        || owner.pending_inference(&request.scope)?.is_some()
    {
        return Err(CellExecutionError::CommitConflict);
    }
    let outcome = outcome?;
    if let CellConstructionOutcomeV1::Candidate(candidate) = &outcome {
        let mut changed = BTreeSet::new();
        if candidate.request_digest != request_digest
            || candidate.candidate_generation != request.candidate_generation
            || candidate.candidate_artifact_digest.is_zero()
            || candidate.construction_record_digest.is_zero()
            || candidate.qualification_receipt_digest.is_zero()
            || candidate.changed_parameters.is_empty()
            || candidate.changed_parameters.len() > request.editable_parameters.len()
            || candidate
                .changed_parameters
                .iter()
                .any(|parameter| !allowed.contains(parameter) || !changed.insert(parameter))
            || candidate.materialized_bytes == 0
            || candidate.materialized_bytes > request.budget.maximum_materialized_bytes
            || candidate.elapsed_micros > request.budget.maximum_elapsed_micros
            || candidate.peak_working_bytes > request.budget.maximum_working_bytes
            || candidate.optimizer_steps != 0
            || candidate.backward_calls != 0
            || candidate.authority.grants_any()
        {
            return Err(CellExecutionError::InvalidInput);
        }
    }
    Ok(outcome)
}

#[cfg(test)]
#[path = "cell_construct_tests.rs"]
mod tests;
