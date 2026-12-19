//! Bind a local-constraint boundary solver to the existing candidate publisher.
//!
//! This contract does not call the solver backpropagation and does not grant
//! selection or activation authority. It checks identities, declared coverage,
//! and immutable evidence, not the mathematical truth of a worker's claims.
//! Before preparing publication, the admitted host must independently verify
//! the linear primal/metric-dual checks and the deployed nonlinear forward.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::ArtifactKind;
use crate::ArtifactPublicationReceiptV1;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceError;
use crate::LearningArtifactPublishRequestV1;
use crate::ProvenanceModeV1;

const HANDOFF_MAGIC: &[u8] = b"hepta.pft.boundary-handoff.v1\0";
const DIGEST_COUNT: usize = 17;
const COUNT_COUNT: usize = 8;

/// Admitted job facts, retained independently before dispatching the workers.
/// Metric digests bind coordinate order, SPD blocks, and the batch measure;
/// changing units or duplicating observations cannot silently change the job.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PftBoundaryBindingV1 {
    pub operation_id: StableId,
    pub request_digest: Digest32,
    pub training_code_digest: Digest32,
    pub runtime_tuple_digest: Digest32,
    pub graph_digest: Digest32,
    pub variable_metric_digest: Digest32,
    pub residual_metric_digest: Digest32,
    pub variable_layout_digest: Digest32,
    pub batch_measure_digest: Digest32,
    pub base_checkpoint_digest: Digest32,
    pub dataset_digest: Digest32,
    pub boundary_digest: Digest32,
    pub target_generation: Generation,
    pub outer_step_budget: u64,
    pub logical_owners: u32,
    pub trainable_parameters: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PftBoundaryTerminalV1 {
    Converged,
    LinearSolveRejected,
    OuterBudgetExhausted,
}

/// Evidence describes local constraint derivatives and coupled solver work.
/// It makes no claim that a task-loss gradient was computed or that every
/// parameter coordinate changed. Digests must reference retained raw evidence.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PftBoundaryOutcomeV1 {
    pub binding: PftBoundaryBindingV1,
    pub terminal: PftBoundaryTerminalV1,
    pub candidate_digest: Digest32,
    pub solver_trace_digest: Digest32,
    pub linear_check_digest: Digest32,
    pub forward_check_digest: Digest32,
    pub receipt_digest: Digest32,
    pub accepted_outer_steps: u64,
    pub attempted_linear_solves: u64,
    pub participating_owners: u32,
    pub accounted_parameters: u64,
}

/// Retained records checked against the worker handoff, each bounded to 1 MiB.
/// A larger trace may use a manifest of immutable chunks; the admitted host
/// must verify those chunks and the scientific checks before calling prepare.
pub struct PftBoundaryEvidenceV1<'a> {
    pub solver_record: &'a [u8],
    pub linear_check: &'a [u8],
    pub forward_check: &'a [u8],
    pub worker_receipt: &'a [u8],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PftBoundaryCandidateErrorV1 {
    InvalidHandoff,
    InvalidBinding,
    RequestMismatch,
    IncompleteSolve,
    EvidenceMismatch,
    PayloadMismatch,
    ManifestMismatch,
    MissingLineage,
}

impl std::fmt::Display for PftBoundaryCandidateErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "PFT boundary candidate rejected: {self:?}")
    }
}

impl std::error::Error for PftBoundaryCandidateErrorV1 {}

/// Content-checked proposal; the existing owner still checks its signed lease,
/// current registry head, withdrawal frontier, and payload before publication.
#[derive(Clone, Debug)]
pub struct PreparedPftBoundaryPublicationV1 {
    request: LearningArtifactPublishRequestV1,
}

impl PreparedPftBoundaryPublicationV1 {
    pub fn publish_with_shards<'a>(
        self,
        owner: &mut LearningArtifactOwnerService,
        verified: &'a crate::VerifiedPftParameterShardsV1,
        payloads: &'a [crate::PftParameterShardPayloadV1<'a>],
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        owner.publish_pft_shards(self.request, verified, payloads)
    }

    pub fn publish(
        self,
        owner: &mut LearningArtifactOwnerService,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        owner.publish(self.request)
    }
}

pub fn prepare_pft_boundary_publication_v1(
    expected: &PftBoundaryBindingV1,
    handoff_bytes: &[u8],
    evidence: PftBoundaryEvidenceV1<'_>,
    request: LearningArtifactPublishRequestV1,
) -> Result<PreparedPftBoundaryPublicationV1, PftBoundaryCandidateErrorV1> {
    let outcome = decode_pft_boundary_handoff_v1(&expected.operation_id, handoff_bytes)?;
    if expected.outer_step_budget == 0
        || !(2..=16).contains(&expected.logical_owners)
        || expected.trainable_parameters == 0
        || [
            expected.request_digest,
            expected.training_code_digest,
            expected.runtime_tuple_digest,
            expected.graph_digest,
            expected.variable_metric_digest,
            expected.residual_metric_digest,
            expected.variable_layout_digest,
            expected.batch_measure_digest,
            expected.base_checkpoint_digest,
            expected.dataset_digest,
            expected.boundary_digest,
        ]
        .iter()
        .any(|digest| digest.is_zero())
    {
        return Err(PftBoundaryCandidateErrorV1::InvalidBinding);
    }
    if outcome.binding != *expected || request.operation_id != expected.operation_id {
        return Err(PftBoundaryCandidateErrorV1::RequestMismatch);
    }
    if outcome.terminal != PftBoundaryTerminalV1::Converged
        || outcome.accepted_outer_steps > outcome.attempted_linear_solves
        || outcome.attempted_linear_solves > expected.outer_step_budget
        || outcome.participating_owners != expected.logical_owners
        || outcome.accounted_parameters != expected.trainable_parameters
    {
        return Err(PftBoundaryCandidateErrorV1::IncompleteSolve);
    }
    if [
        (evidence.solver_record, outcome.solver_trace_digest),
        (evidence.linear_check, outcome.linear_check_digest),
        (evidence.forward_check, outcome.forward_check_digest),
        (evidence.worker_receipt, outcome.receipt_digest),
    ]
    .iter()
    .any(|(bytes, digest)| {
        bytes.is_empty() || bytes.len() > 1024 * 1024 || Digest32::of_bytes(bytes) != *digest
    }) {
        return Err(PftBoundaryCandidateErrorV1::EvidenceMismatch);
    }
    let manifest = &request.admission.validated_manifest.manifest;
    if request.payload.is_empty()
        || request.payload.len() > 64 * 1024 * 1024
        || Digest32::of_bytes(&request.payload) != outcome.candidate_digest
        || manifest.bytes_digest != outcome.candidate_digest
        || manifest.encoded_size_bytes != request.payload.len() as u64
    {
        return Err(PftBoundaryCandidateErrorV1::PayloadMismatch);
    }
    if !matches!(
        manifest.kind,
        ArtifactKind::Model | ArtifactKind::Parameters
    ) || manifest.provenance_mode != ProvenanceModeV1::DatasetDerived
        || manifest.generation != expected.target_generation
        || manifest.training_code_digest != expected.training_code_digest
        || manifest.runtime_tuple_digest != expected.runtime_tuple_digest
        || manifest.source_dataset_digests != vec![expected.dataset_digest]
    {
        return Err(PftBoundaryCandidateErrorV1::ManifestMismatch);
    }
    if [
        expected.request_digest,
        expected.graph_digest,
        expected.variable_metric_digest,
        expected.residual_metric_digest,
        expected.variable_layout_digest,
        expected.batch_measure_digest,
        expected.base_checkpoint_digest,
        expected.boundary_digest,
        outcome.solver_trace_digest,
        outcome.linear_check_digest,
        outcome.forward_check_digest,
        outcome.receipt_digest,
        Digest32::of_bytes(handoff_bytes),
    ]
    .iter()
    .any(|digest| !manifest.lineage_digests.contains(digest))
    {
        return Err(PftBoundaryCandidateErrorV1::MissingLineage);
    }
    Ok(PreparedPftBoundaryPublicationV1 { request })
}

/// Decode the fixed-size local-constraint solver handoff. A BP handoff, unknown
/// terminal tag, trailing bytes, or another operation identity is rejected.
pub fn decode_pft_boundary_handoff_v1(
    operation_id: &StableId,
    bytes: &[u8],
) -> Result<PftBoundaryOutcomeV1, PftBoundaryCandidateErrorV1> {
    if bytes.len() != HANDOFF_MAGIC.len() + 1 + DIGEST_COUNT * 32 + COUNT_COUNT * 8
        || !bytes.starts_with(HANDOFF_MAGIC)
    {
        return Err(PftBoundaryCandidateErrorV1::InvalidHandoff);
    }
    let terminal = match bytes[HANDOFF_MAGIC.len()] {
        0 => PftBoundaryTerminalV1::Converged,
        1 => PftBoundaryTerminalV1::LinearSolveRejected,
        2 => PftBoundaryTerminalV1::OuterBudgetExhausted,
        _ => return Err(PftBoundaryCandidateErrorV1::InvalidHandoff),
    };
    let mut digests = [Digest32::ZERO; DIGEST_COUNT];
    let offset = HANDOFF_MAGIC.len() + 1;
    for (index, value) in digests.iter_mut().enumerate() {
        let mut raw = [0; 32];
        raw.copy_from_slice(&bytes[offset + index * 32..offset + (index + 1) * 32]);
        *value = Digest32::from_array(raw);
    }
    if digests[0] != Digest32::of_bytes(operation_id.as_str().as_bytes()) {
        return Err(PftBoundaryCandidateErrorV1::RequestMismatch);
    }
    let mut counts = [0_u64; COUNT_COUNT];
    let offset = offset + DIGEST_COUNT * 32;
    for (index, value) in counts.iter_mut().enumerate() {
        let mut raw = [0; 8];
        raw.copy_from_slice(&bytes[offset + index * 8..offset + (index + 1) * 8]);
        *value = u64::from_be_bytes(raw);
    }
    Ok(PftBoundaryOutcomeV1 {
        binding: PftBoundaryBindingV1 {
            operation_id: operation_id.clone(),
            request_digest: digests[1],
            training_code_digest: digests[2],
            runtime_tuple_digest: digests[3],
            graph_digest: digests[4],
            variable_metric_digest: digests[5],
            residual_metric_digest: digests[6],
            variable_layout_digest: digests[7],
            batch_measure_digest: digests[8],
            base_checkpoint_digest: digests[9],
            dataset_digest: digests[10],
            boundary_digest: digests[11],
            target_generation: Generation::new(counts[0])
                .map_err(|_| PftBoundaryCandidateErrorV1::InvalidHandoff)?,
            outer_step_budget: counts[1],
            logical_owners: counts[2]
                .try_into()
                .map_err(|_| PftBoundaryCandidateErrorV1::InvalidHandoff)?,
            trainable_parameters: counts[3],
        },
        terminal,
        candidate_digest: digests[12],
        solver_trace_digest: digests[13],
        linear_check_digest: digests[14],
        forward_check_digest: digests[15],
        receipt_digest: digests[16],
        accepted_outer_steps: counts[4],
        attempted_linear_solves: counts[5],
        participating_owners: counts[6]
            .try_into()
            .map_err(|_| PftBoundaryCandidateErrorV1::InvalidHandoff)?,
        accounted_parameters: counts[7],
    })
}

#[cfg(test)]
#[path = "pft_boundary_candidate_tests.rs"]
mod tests;
