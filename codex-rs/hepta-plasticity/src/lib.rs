//! Governed plasticity proposal records.
//!
//! Parameter V2 remains the stable proposal envelope. Parameter V3 adds a
//! deterministic generator-complete search profile, and topology V2 adds typed
//! structural proposal construction. Historical V1 records remain read-only.
//! Every surface is proposal-only: this crate has no API for runtime mutation,
//! authority mutation, self-promotion, selection, activation or release.

#![forbid(unsafe_code)]

mod cell_split;
mod cell_split_candidate;
mod cell_split_topology;
pub mod coverage_v1;
mod differentiation_demand;
mod differentiation_observations;
mod differentiation_plan;
mod differentiation_study;
mod differentiation_topology;
mod differentiation_types;
mod durable_registry;
/// Original Source16d generator and exact-policy coverage protocol.
/// Its nominal types are separate from the default Current generator.
pub mod generator_source16d_v3;
mod generator_v3;
mod legacy;
mod live_registry_integrity;
mod memory_budget;
mod parameter_mutation_policy_v1;
mod parameter_v2;
mod registry;
mod topology_canary;
mod topology_fault;
mod topology_governance;
mod topology_registry;
mod topology_v2;
mod types;

pub use cell_split::CellSplitBudgetV1;
pub use cell_split::CellSplitCanaryV1;
pub use cell_split::CellSplitCandidateKindV1;
pub use cell_split::CellSplitCandidateV1;
pub use cell_split::CellSplitGuardrailsV1;
pub use cell_split::CellSplitHoldoutV1;
pub use cell_split::CellSplitOperationV1;
pub use cell_split::CellSplitPlanStatusV1;
pub use cell_split::CellSplitPlannerErrorV1;
pub use cell_split::CellSplitPlannerRequestV1;
pub use cell_split::CellSplitProposalSignalV1;
pub use cell_split::CellSplitQuarantineV1;
pub use cell_split::CellSplitRiskV1;
pub use cell_split::CellSplitRollbackV1;
pub use cell_split::CellSplitV1;
pub use cell_split::build_cell_split_plan_v1;
pub use cell_split::cell_split_generator_signing_payload_v1;
pub use cell_split::plan_cell_split_v1;
pub use cell_split::verify_cell_split_v1;
pub use cell_split_candidate::CellSplitCandidateErrorV1;
pub use cell_split_candidate::CellSplitCandidateRequestV1;
pub use cell_split_candidate::CellSplitCandidateV1 as OfflineCellSplitCandidateV1;
pub use cell_split_candidate::CellSplitEvidenceV1;
pub use cell_split_candidate::CellSplitStateMappingV1;
pub use cell_split_candidate::propose_cell_split_candidate_v1;
pub use cell_split_candidate::verify_cell_split_candidate_v1;
pub use cell_split_topology::CellSplitTopologyCandidateErrorV1;
pub use cell_split_topology::CellSplitTopologyCandidateV1;
pub use differentiation_demand::DifferentiationDemandAssessmentV1;
pub use differentiation_demand::DifferentiationDemandCaseV1;
pub use differentiation_demand::DifferentiationDemandWindowV1;
pub use differentiation_demand::assess_differentiation_demand_v1;
pub use differentiation_observations::DifferentiationArmObservationV1;
pub use differentiation_observations::DifferentiationCandidateV1;
pub use differentiation_observations::DifferentiationCostReadingV1;
pub use differentiation_observations::DifferentiationCostsV1;
pub use differentiation_observations::DifferentiationMigrationObservationV1;
pub use differentiation_observations::DifferentiationStudyObservationV1;
pub use differentiation_observations::DifferentiationTaskObservationV1;
pub use differentiation_observations::DifferentiationTaskStatusV1;
pub use differentiation_plan::freeze_differentiation_plan_v1;
pub use differentiation_study::DifferentiationStudyReceiptV1;
pub use differentiation_study::evaluate_differentiation_study_v1;
pub use differentiation_topology::propose_differentiation_topology_v1;
pub use differentiation_topology::validate_differentiation_topology_binding_v1;
pub use differentiation_types::DifferentiationActorV1;
pub use differentiation_types::DifferentiationActorsV1;
pub use differentiation_types::DifferentiationArmV1;
pub use differentiation_types::DifferentiationConclusionV1;
pub use differentiation_types::DifferentiationDemandPolicyV1;
pub use differentiation_types::DifferentiationDiagnosisV1;
pub use differentiation_types::DifferentiationErrorV1;
pub use differentiation_types::DifferentiationHoldReasonV1;
pub use differentiation_types::DifferentiationParentV1;
pub use differentiation_types::DifferentiationPlanRequestV1;
pub use differentiation_types::DifferentiationPlanV1;
pub use differentiation_types::DifferentiationRetentionPanelV1;
pub use differentiation_types::DifferentiationStudyPolicyV1;
pub use differentiation_types::DifferentiationTriggerV1;
pub use durable_registry::DurableProposalAppendReceiptV1;
pub use durable_registry::DurableProposalRegistry;
pub use durable_registry::DurableProposalRegistryError;
pub use durable_registry::DurableRegistryAnchorV1;
pub use generator_v3::GeneratedParameterCandidateSetV3;
pub use generator_v3::GeneratorCoverageGapReasonV1;
pub use generator_v3::GeneratorCoverageGapV1;
pub use generator_v3::GeneratorCoverageReceiptV1;
pub use generator_v3::GeneratorCoverageTerminalV1;
pub use generator_v3::ParameterGeneratorErrorV3;
pub use generator_v3::ParameterGeneratorProfileV3;
pub use generator_v3::ParameterPlasticitySignalV3;
pub use generator_v3::build_generator_coverage_receipt_v1;
pub use generator_v3::generate_parameter_candidates_v3;
pub use generator_v3::generator_coverage_signing_payload_v1;
pub use generator_v3::parameter_generator_signing_payload_v3;
pub use generator_v3::verify_generated_parameter_candidates_v3;
pub use generator_v3::verify_generator_coverage_receipt_v1;
pub use memory_budget::MemoryStructureBudgetErrorV1;
pub use memory_budget::MemoryStructureBudgetV1;
pub use memory_budget::MemoryStructureCostV1;
pub use memory_budget::MemoryStructureDecisionV1;
pub use memory_budget::MemoryStructureKeepReasonV1;
pub use memory_budget::MemoryStructureMeasurementV1;
pub use memory_budget::MemoryStructureRoleV1;
pub use memory_budget::evaluate_memory_structure_v1;
pub use memory_budget::propose_memory_structure_v1;
pub use parameter_mutation_policy_v1::ParameterMutationPolicyErrorV1;
pub use parameter_mutation_policy_v1::ParameterMutationPolicyV1;
pub use parameter_mutation_policy_v1::ParameterMutationRuleV1;
pub use parameter_mutation_policy_v1::ParameterMutationSurfaceV1;
pub use parameter_mutation_policy_v1::authorize_parameter_mutation_v1;
pub use parameter_mutation_policy_v1::build_parameter_mutation_policy_v1;
pub use parameter_mutation_policy_v1::verify_parameter_mutation_policy_v1;
pub use parameter_v2::propose_v2;
pub use parameter_v2::verify_parameter_proposal_v2;
pub use registry::ProposalRegistry;
pub use registry::ProposalRegistrySlotV2;
pub use topology_canary::StructuralCanaryControllerV1;
pub use topology_canary::StructuralCanaryErrorV1;
pub use topology_canary::StructuralCanaryObservationV1;
pub use topology_canary::StructuralCanaryPlanV1;
pub use topology_canary::StructuralCanaryReceiptV1;
pub use topology_canary::StructuralCanaryStateV1;
pub use topology_canary::build_structural_canary_plan_v1;
pub use topology_fault::TopologyFaultDispositionV1;
pub use topology_fault::TopologyFaultPointV1;
pub use topology_fault::TopologyFaultScenarioV1;
pub use topology_fault::topology_fault_points_v1;
pub use topology_fault::topology_fault_scenarios_v1;
pub use topology_governance::GovernedTopologyProposalV1;
pub use topology_governance::TopologyGovernanceErrorV1;
pub use topology_governance::WriterHandoffPlanV1;
pub use topology_governance::admit_governed_topology_v1;
pub use topology_governance::build_writer_handoff_plan_v1;
pub use topology_governance::validate_writer_handoff_plan_v1;
pub use topology_registry::DurableTopologyAppendReceiptV1;
pub use topology_registry::DurableTopologyProposalRegistryV1;
pub use topology_registry::DurableTopologyRegistryAnchorV1;
pub use topology_registry::DurableTopologyRegistryErrorV1;
pub use topology_v2::TopologyCandidateKindV2;
pub use topology_v2::TopologyCandidateV2;
pub use topology_v2::TopologyChangeV2;
pub use topology_v2::TopologyOperationV2;
pub use topology_v2::TopologyProposalErrorV2;
pub use topology_v2::TopologyProposalRequestV2;
pub use topology_v2::TopologyProposalV2;
pub use topology_v2::propose_topology_v2;
pub use topology_v2::verify_topology_proposal_v2;
pub use types::AppendDisposition;
pub use types::CandidateNormMetricsV2;
pub use types::Error;
pub use types::LayerNormDenominatorV2;
pub use types::LayerRelativeNormV2;
pub use types::ParameterCandidateKindV2;
pub use types::ParameterCandidateRequestV2;
pub use types::ParameterCandidateV2;
pub use types::ParameterDelta;
pub use types::ParameterDeltaV2;
pub use types::ParameterNormProfileV2;
pub use types::ParameterProposalRequestV2;
pub use types::ParameterProposalV2;
pub use types::PlasticityProposal;
pub use types::ProposalDigestVerification;
pub use types::ProposalReadResult;
pub use types::ProposalRecord;
pub use types::ProposalRequest;
pub use types::ProposalStatus;
pub use types::ProposalVersion;
pub use types::ProposalWindowV2;
pub use types::ProposalWriteRequest;
pub use types::TopologyDelta;
pub use types::TopologyOperation;

use types::LEGACY_V1;
use types::PARAMETER_V2;

#[cfg(test)]
use codex_hepta_types::Digest32;
#[cfg(test)]
use codex_hepta_types::FixedQ32;
#[cfg(test)]
use codex_hepta_types::Generation;
#[cfg(test)]
use codex_hepta_types::StableId;

/// The legacy V1 writer is deliberately disabled. Historical records remain
/// available through read_versioned_proposal.
pub fn propose(_request: ProposalRequest) -> Result<PlasticityProposal, Error> {
    Err(Error::LegacyWriteDisabled)
}

pub fn dispatch_proposal_version(version: u16) -> Result<ProposalVersion, Error> {
    match version {
        LEGACY_V1 => Ok(ProposalVersion::LegacyV1),
        PARAMETER_V2 => Ok(ProposalVersion::ParameterV2),
        value => Err(Error::UnsupportedVersion(value)),
    }
}

pub fn propose_versioned(request: ProposalWriteRequest) -> Result<ProposalRecord, Error> {
    match request {
        ProposalWriteRequest::LegacyV1(_) => Err(Error::LegacyWriteDisabled),
        ProposalWriteRequest::ParameterV2(request) => propose_v2(*request)
            .map(Box::new)
            .map(ProposalRecord::ParameterV2),
    }
}

/// Dispatch and validate a typed record without changing its version.
///
/// A successful V1 read reports that historical digest verification is
/// unavailable; it does not authenticate the record's provenance.
pub fn read_versioned_proposal(
    version: u16,
    record: ProposalRecord,
) -> Result<ProposalReadResult, Error> {
    let declared = dispatch_proposal_version(version)?;
    if declared != record.version() {
        return Err(Error::VersionPayloadMismatch);
    }
    let digest_verification = match &record {
        ProposalRecord::LegacyV1(proposal) => {
            legacy::validate_legacy_v1_read(proposal)?;
            ProposalDigestVerification::UnavailableLegacyMissingMaximumAbsoluteDelta
        }
        ProposalRecord::ParameterV2(proposal) => {
            verify_parameter_proposal_v2(proposal)?;
            ProposalDigestVerification::VerifiedV2
        }
    };
    Ok(ProposalReadResult {
        record,
        digest_verification,
    })
}

#[cfg(test)]
#[path = "lib_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "cell_split_topology_tests.rs"]
mod cell_split_topology_tests;

#[cfg(test)]
mod robustness_tests;

mod parameter_admission_v1;
mod parameter_material_wire;
mod parameter_materials;
mod parameter_profile_wire_v3;
pub use parameter_admission_v1::PlasticityAdmissionEvidenceV1;
pub use parameter_admission_v1::no_change_disposition_signing_payload_v1;
pub use parameter_admission_v1::plasticity_admission_signing_payload_v1;
pub use parameter_material_wire::ParameterMaterialCodecErrorV1;
pub use parameter_materials::MAX_PARAMETER_ROLE_MATERIAL_BYTES_V1;
pub use parameter_materials::decode_parameter_generator_profile_body_prefix_v3;
pub use parameter_materials::decode_plasticity_admission_body_prefix_v1;
pub use parameter_materials::decode_untrusted_parameter_generator_profile_v3;
pub use parameter_materials::decode_untrusted_plasticity_admission_v1;
pub use parameter_materials::encode_parameter_generator_profile_body_v3;
pub use parameter_materials::encode_plasticity_admission_body_v1;
pub use parameter_materials::encode_untrusted_parameter_generator_profile_v3;
pub use parameter_materials::encode_untrusted_plasticity_admission_v1;

pub use parameter_admission_v1::ParameterAdmissionBindingErrorV1;
pub use parameter_admission_v1::validate_parameter_admission_binding_v1;

#[cfg(test)]
mod differentiation_test_support;

#[cfg(test)]
mod generator_source_profile_tests;

#[cfg(test)]
#[path = "live_registry_integrity_tests.rs"]
mod live_registry_integrity_tests;
