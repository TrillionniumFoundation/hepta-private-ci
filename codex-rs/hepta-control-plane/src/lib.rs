//! Revision- and authority-epoch-fenced runtime control state plus a bounded,
//! snapshot-coherent global planning kernel.
//!
//! Actions update desired control state only. Planning and grant-request
//! construction remain advisory and deny-all: they do not execute effects,
//! operate hardware, issue capabilities, deploy, merge, promote or release.

#![forbid(unsafe_code)]

mod cell_split_route;
mod cell_split_route_digest;
mod cell_split_route_fence;
pub use cell_split_route::CellSplitChildRouteV1;
pub use cell_split_route::CellSplitDispatchReceiptV1;
pub use cell_split_route::CellSplitRouteControllerV1;
pub use cell_split_route::CellSplitRouteErrorV1;
pub use cell_split_route::CellSplitRouteOwnerV1;
pub use cell_split_route::CellSplitRoutePhaseV1;
pub use cell_split_route::CellSplitRouteSelectionV1;
pub use cell_split_route_digest::cns_child_port_compatibility_digest_v1;
pub use cell_split_route_digest::cns_circuit_route_digest_v1;
pub use cell_split_route_digest::cns_organ_abi_digest_v1;
pub use cell_split_route_digest::cns_organ_abi_set_digest_v1;
pub use cell_split_route_digest::cns_organ_input_port_digest_v1;
pub use cell_split_route_digest::cns_organ_termination_port_digest_v1;
pub use cell_split_route_digest::cns_route_port_binding_digest_v1;
pub use cell_split_route_fence::CellSplitRouteFenceReceiptV1;
pub use cell_split_route_fence::CellSplitRouteRestartReplayReceiptV1;

mod authenticated_context;
mod authority_bridge;
#[path = "embodiment/cart.rs"]
mod cart;
mod control_runtime_owner;
mod control_runtime_publication;
mod execution_attempt;
mod global_plane;
#[path = "embodiment/io.rs"]
mod io;
mod module_runtime;
mod ndu_publication;
mod organ_graph;
mod organ_hierarchy;
mod organ_registry;
mod organ_runtime;
mod organ_wire;
mod planner;
mod planner_checkpoint;
mod planner_context;
mod planner_envelope;
mod planner_execution;
mod planner_ingress;
mod planner_journal;
mod planner_journal_store;
mod planner_legacy_state;
mod planner_ndu;
mod planner_store;
mod planner_weight;
mod scope_lane_wal;
#[path = "embodiment/timing.rs"]
mod timing;
mod trusted_clock;
mod wsp_context;
mod wsp_evidence;
mod wsp_fixed;
mod wsp_measure;
mod wsp_pricing;
mod wsp_recursive_measure;
#[cfg(test)]
mod wsp_test_support;

pub use authenticated_context::AuthenticatedContextRecordV1;
pub use authenticated_context::AuthenticatedObservedContextV1;
pub use authenticated_context::plan_authenticated_observed_context;
pub use authority_bridge::AuthorityBridgeError;
pub use authority_bridge::GrantRequestDispatchContextV1;
pub use authority_bridge::claim_final_use_for_grant_request_v1;
pub use authority_bridge::final_use_binding_for_grant_request_v1;
pub use authority_bridge::grant_request_digest_v1;
pub use authority_bridge::with_authorized_grant_request_v1;
pub use cart::CART_Q24_SCALE;
pub use cart::CartCommandV1;
pub use cart::CartControlMode;
pub use cart::CartControllerV1;
pub use cart::CartError;
pub use cart::CartSensorProfileV1;
pub use cart::CartSimulatorV1;
pub use cart::CartStateV1;
pub use cart::SyntheticCartObservationV1;
pub use cart::SyntheticCartPlant;
pub use control_runtime_owner::AuthenticatedGlobalStateSnapshotV1;
pub use control_runtime_owner::AuthenticatedOwnerSummaryV1;
pub use control_runtime_owner::ControlRuntimeOwnerErrorV1;
pub use control_runtime_owner::ControlRuntimeOwnerV1;
pub use control_runtime_owner::Ed25519OwnerPortAuthenticatorV1;
pub use control_runtime_owner::OwnerPortAdmissionReceiptV1;
pub use control_runtime_owner::OwnerPortAuthenticationErrorV1;
pub use control_runtime_owner::SelectedExecutionPlanV1;
pub use control_runtime_owner::TrustedOwnerProducerV1;
pub use control_runtime_owner::owner_summary_digest_v1;
pub use control_runtime_owner::owner_summary_signing_bytes_v1;
pub use control_runtime_publication::ControlRuntimeDecisionPublisherV1;
pub use control_runtime_publication::ControlRuntimePublicationErrorV1;
pub use control_runtime_publication::ControlRuntimePublicationHeadV1;
pub use control_runtime_publication::ControlRuntimePublicationKindV1;
pub use control_runtime_publication::ControlRuntimePublicationPayloadV1;
pub use control_runtime_publication::ControlRuntimePublicationReceiptV1;
pub use control_runtime_publication::ControlRuntimePublicationV1;
pub use control_runtime_publication::FileControlRuntimeDecisionPublisherV1;
pub use control_runtime_publication::InMemoryControlRuntimeDecisionPublisherV1;
pub use execution_attempt::ExecutionAttemptErrorV1;
pub use execution_attempt::ExecutionAttemptPhaseV1;
pub use execution_attempt::ExecutionAttemptV1;
pub use execution_attempt::ExecutionRetryDispositionV1;
pub use execution_attempt::ExecutionTerminalOutcomeV1;
pub use global_plane::AdmittedOwnerSummaryV1;
pub use global_plane::FLEET_ACCELERATOR_MILLIS_AXIS;
pub use global_plane::FLEET_CPU_MILLIS_AXIS;
pub use global_plane::FLEET_MEMORY_MIB_AXIS;
pub use global_plane::FleetEssentialFloorsV1;
pub use global_plane::FleetOwnerAdmissionV1;
pub use global_plane::GlobalControlPlanV1;
pub use global_plane::GlobalPlaneError;
pub use global_plane::admit_durable_owner_summary_v1;
pub use global_plane::admit_fleet_allocation_owner_v1;
pub use global_plane::authenticate_owner_summary_v1;
pub use global_plane::compose_global_plan_with_fleet_v1;
pub use global_plane::owner_summary_payload_digest_v1;
pub use global_plane::owner_summary_scope_digest_v1;
pub use io::EmbodimentIoError;
pub use io::SyntheticActuatorReceiptV1;
pub use io::SyntheticCartIoV1;
pub use io::TypedActuatorDispatchV1;
pub use io::TypedSensorReadingV1;
pub use module_runtime::ActiveRuntimeModuleV1;
pub use module_runtime::MAX_MODULE_DEPENDENCIES;
pub use module_runtime::MAX_MODULE_DOMAINS;
pub use module_runtime::MAX_MODULE_EFFECTS;
pub use module_runtime::MAX_MODULE_PORTS;
pub use module_runtime::MAX_RUNTIME_MODULES;
pub use module_runtime::RuntimeModuleAbiV1;
pub use module_runtime::RuntimeModuleLifecycleV1;
pub use module_runtime::RuntimeModulePromotionWitnessV1;
pub use module_runtime::RuntimeModuleRecordV1;
pub use module_runtime::RuntimeModuleRegistryError;
pub use module_runtime::RuntimeModuleRegistryV1;
pub use module_runtime::RuntimeModuleStateClassV1;
pub use module_runtime::RuntimeTopologySnapshotV1;
pub use ndu_publication::NduPublicationErrorV1;
pub use ndu_publication::NduPublicationLocalFrontierV1;
pub use ndu_publication::NduPublicationOwnerV1;
pub use organ_graph::DataflowTiming;
pub use organ_graph::FailureDomainV1;
pub use organ_graph::FallbackTerminal;
pub use organ_graph::FeedbackProfileV1;
pub use organ_graph::InputPort;
pub use organ_graph::OrganEdge;
pub use organ_graph::OrganGraphError;
pub use organ_graph::OrganGraphsV1;
pub use organ_graph::OrganNodeV1;
pub use organ_graph::OrganRole;
pub use organ_graph::OutputPort;
pub use organ_graph::RuntimeLinkV1;
pub use organ_graph::ValidatedOrganGraphsV1;
pub use organ_hierarchy::CnsDeliveryV1;
pub use organ_hierarchy::CnsHierarchyError;
pub use organ_hierarchy::CnsHierarchyV1;
pub use organ_hierarchy::CnsOrganHostV1;
pub use organ_hierarchy::CnsRouteV1;
pub use organ_hierarchy::CompiledOrganDriverV1;
pub use organ_hierarchy::OrganDriverBindingV1;
pub use organ_hierarchy::OrganPathV1;
pub use organ_hierarchy::OrganSystemV1;
pub use organ_hierarchy::cns_route_digest_v1;
pub use organ_registry::OrganHandlerFactoryV1;
pub use organ_registry::OrganHandlerRegistryError;
pub use organ_registry::OrganHandlerRegistryV1;
pub use organ_runtime::HostedOrganStateV1;
pub use organ_runtime::HostedOrganStatusV1;
pub use organ_runtime::MAX_ORGAN_MESSAGE_BYTES;
pub use organ_runtime::OrganAbiV1;
pub use organ_runtime::OrganDeliveryV1;
pub use organ_runtime::OrganFallbackStatusV1;
pub use organ_runtime::OrganFaultRecordV1;
pub use organ_runtime::OrganHandlerFaultV1;
pub use organ_runtime::OrganHostV1;
pub use organ_runtime::OrganMigrationError;
pub use organ_runtime::OrganRuntimeError;
pub use organ_runtime::OrganStateMigrationV1;
pub use organ_runtime::TrustedReadOnlyOrganV1;
pub use organ_wire::BODY_GRAPH_SNAPSHOT_PROTOCOL_V1;
pub use organ_wire::BodyGraphBindingV1;
pub use organ_wire::COMPILED_BODY_GRAPH_PROFILE_V2;
pub use organ_wire::CompiledOrganAdmissionV2;
pub use organ_wire::CompiledOrganHandlerV2;
pub use organ_wire::MAX_COMPILED_BODY_GRAPH_BYTES;
pub use organ_wire::NativeHandoffProtocolAdmissionV1;
pub use organ_wire::NativeHandoffProtocolRegistryV1;
pub use organ_wire::NativeHandoffReceiptV1;
pub use organ_wire::OrganManifestBindingV1;
pub use organ_wire::OrganWireError;
pub use organ_wire::VerifiedCompiledBodyGraphV2;
pub use organ_wire::admit_compiled_body_graph_v2;
pub use organ_wire::compiled_body_graph_digest_v2;
pub use organ_wire::decode_compiled_body_graph_v2;
pub use organ_wire::encode_compiled_body_graph_v2;
pub use planner::FeasiblePlanReceiptV1;
pub use planner::GlobalStateSnapshotV1;
pub use planner::GrantRequestSetV1;
pub use planner::GrantRequestV1;
pub use planner::NduPlanEvaluationInputV1;
pub use planner::NduPlanEvaluationV1;
pub use planner::OwnerReadinessV1;
pub use planner::OwnerSummaryV1;
pub use planner::PlanCandidateV1;
pub use planner::PlannerAxisValueV1;
pub use planner::PlannerError;
pub use planner::PlanningEvaluationDispositionV1;
pub use planner::PlanningRequestV1;
pub use planner::PreparedPlanInputV1;
pub use planner::ResourceReservationV1;
pub use planner::SearchDisclosureV1;
pub use planner::SnapshotRequestV1;
pub use planner::canonical_resource_reservation_digest;
pub use planner_checkpoint::PlannerCheckpointAnchorV1;
pub use planner_checkpoint::PlannerCheckpointV1;
pub use planner_checkpoint::SignedPlannerCheckpointV1;
pub use planner_context::ObservedContextPlanV1;
pub use planner_context::ObservedContextV1;
pub use planner_context::plan_observed_context;
pub use planner_envelope::MAX_PLANNER_ENVELOPE_BYTES;
pub use planner_envelope::PlannerDecisionEnvelopeV1;
pub use planner_execution::AuthorityDispositionV1;
pub use planner_execution::IndependentAuthorityDecisionV1;
pub use planner_execution::IndependentPlannerAuthorityV1;
pub use planner_execution::IndeterminateStageV1;
pub use planner_execution::PlannerEffectExecutorV1;
pub use planner_execution::PlannerExecutionBatchV1;
pub use planner_execution::PlannerExecutionCoordinatorV1;
pub use planner_execution::PlannerExecutionError;
pub use planner_execution::PlannerIndeterminateV1;
pub use planner_execution::PlannerRequestOutcomeV1;
pub use planner_execution::PlannerTerminalReconcilerV1;
pub use planner_execution::ReconciliationDispositionV1;
pub use planner_execution::SignedAuthorityObservationV1;
pub use planner_execution::SignedReconciliationReceiptV1;
pub use planner_execution::SignedTerminalObservationV1;
pub use planner_execution::TerminalDispositionV1;
pub use planner_execution::VerifiedExecutionGrantV1;
pub use planner_execution::authority_grant_digest;
pub use planner_execution::authority_observation_digest;
pub use planner_execution::grant_request_digest;
pub use planner_execution::reconciliation_digest;
pub use planner_execution::terminal_observation_digest;
pub use planner_ingress::bind_ndu_plan_evaluation_v1;
pub use planner_ingress::collect_snapshot;
pub use planner_ingress::finalize_plan;
pub use planner_ingress::prepare_plan;
pub use planner_ingress::request_execution_grants;
pub use planner_journal::PlannerJournalEntryV1;
pub use planner_journal::PlannerJournalError;
pub use planner_journal::PlannerJournalHeadV1;
pub use planner_journal::PlannerJournalKindV1;
pub use planner_journal::PlannerJournalV1;
pub use planner_journal_store::DurablePlannerJournalError;
pub use planner_journal_store::DurablePlannerJournalV1;
pub use planner_journal_store::FilePlannerJournalAnchorV1;
pub use planner_journal_store::FilePlannerJournalStoreV1;
pub use planner_journal_store::InMemoryPlannerJournalAnchorV1;
pub use planner_journal_store::InMemoryPlannerJournalStoreV1;
pub use planner_journal_store::PlannerJournalAnchorV1;
pub use planner_journal_store::PlannerJournalStoreError;
pub use planner_journal_store::PlannerJournalStoreV1;
pub use planner_ndu::EvaluatedPlanV1;
pub use planner_ndu::NduPlanningError;
pub use planner_ndu::NduPlanningInputV1;
pub use planner_ndu::canonical_ndu_planning_policy_digest;
pub use planner_ndu::evaluate_prepared_plan_with_ndu;

pub use planner_store::PlannerAppendReceiptV1;
pub use planner_store::PlannerLegacyImportReceiptV1;
pub use planner_store::PlannerStoreError;
pub use planner_store::PlannerStoreOptionsV1;
pub use planner_store::PlannerStoreV1;
pub use planner_store::PlannerStoredRecordKindV1;
pub use planner_store::PlannerStoredRecordV1;
pub use scope_lane_wal::ScopeLaneEntryV1;
pub use scope_lane_wal::ScopeLaneFileWalV1;
pub use scope_lane_wal::ScopeLaneReceiptV1;
pub use scope_lane_wal::ScopeLaneWalError;
pub use scope_lane_wal::ScopeLaneWalV1;
pub use scope_lane_wal::ScopeOwnerEnvelopeV1;
pub use timing::FixedPriorityTaskV1;
pub use timing::TimingError;
pub use timing::fixed_priority_response_times;
pub use trusted_clock::ManualTrustedClockV1;
pub use trusted_clock::SystemTrustedClockV1;
pub use trusted_clock::TrustedClockError;
pub use trusted_clock::TrustedClockV1;

pub use planner_weight::WeightContributionInterval;
pub use planner_weight::WeightNduComparison;
pub use planner_weight::WeightNduError;
pub use planner_weight::WeightNduStatus;
pub use planner_weight::WeightUnpricedReason;
pub use planner_weight::plan_weight_comparison;
pub use planner_weight::weight_owner_observation_digest;
pub use planner_weight::weight_resource_profile_digest;
pub use wsp_context::MAX_WEIGHT_AXES;
pub use wsp_context::MAX_WEIGHT_OWNERS;
pub use wsp_context::ResolvedWeightUtilityContext;
pub use wsp_context::WeightAxisClass;
pub use wsp_context::WeightAxisRegistration;
pub use wsp_context::WeightContextError;
pub use wsp_context::WeightNormalization;
pub use wsp_context::WeightNormalizationRecord;
pub use wsp_context::WeightUtilityContextRecord;
pub use wsp_context::WeightUtilityContextSource;
pub use wsp_context::resolve_weight_utility_context;
pub use wsp_context::weight_axis_registry_digest;
pub use wsp_context::weight_normalization_digest;
pub use wsp_evidence::ImmutableResearchEvidenceSource;
pub use wsp_evidence::MAX_WEIGHT_EVIDENCE_BYTES;
pub use wsp_evidence::VerifiedWspEvidence;
pub use wsp_evidence::WEIGHT_EVIDENCE_PIN_COUNT;
pub use wsp_evidence::WeightCandidateKind;
pub use wsp_evidence::WeightEvidenceBinding;
pub use wsp_evidence::WeightEvidenceError;
pub use wsp_evidence::WeightEvidencePin;
pub use wsp_evidence::WeightEvidenceRecord;
pub use wsp_evidence::WeightObservationScope;
pub use wsp_evidence::encode_weight_evidence;
pub use wsp_evidence::verify_weight_evidence;
pub use wsp_fixed::WEIGHT_Q32_CONVERSION_PROFILE;
pub use wsp_fixed::WeightF64Interval;
pub use wsp_fixed::WeightNumericError;
pub use wsp_fixed::WeightQ32Interval;
pub use wsp_measure::MAX_WEIGHT_MEASURE_BYTES;
pub use wsp_measure::WeightEvaluatedLaw;
pub use wsp_measure::WeightMeasureAggregation;
pub use wsp_measure::WeightMeasureBinding;
pub use wsp_measure::WeightMeasureError;
pub use wsp_measure::WeightMetricKind;
pub use wsp_measure::WeightNormalizationOrder;
pub use wsp_measure::WeightQualityCostPlacement;
pub use wsp_measure::decode_weight_measure;
pub use wsp_measure::encode_weight_measure;
pub use wsp_pricing::VerifiedWeightCostObservations;
pub use wsp_pricing::WeightAxisObservation;
pub use wsp_pricing::WeightCostBasis;
pub use wsp_pricing::WeightCostObservationSource;
pub use wsp_pricing::WeightOwnerCostObservation;
pub use wsp_pricing::WeightPhysicalCostObservation;
pub use wsp_pricing::WeightPriceAuthority;
pub use wsp_pricing::WeightPriceRegistration;
pub use wsp_pricing::verify_weight_cost_observations;
pub use wsp_pricing::weight_accounting_id_digest;

pub use wsp_recursive_measure::ExactRecursiveQ32MeanV1;
pub use wsp_recursive_measure::HIA_RECURSIVE_ENTRY_V1;
pub use wsp_recursive_measure::HIA_RECURSIVE_INPUT_MAGIC_V1;
pub use wsp_recursive_measure::HIA_RECURSIVE_OUTPUT_MAGIC_V1;
pub use wsp_recursive_measure::HIA_RECURSIVE_STEP_ENTRY_V1;
pub use wsp_recursive_measure::HiaRecursiveObservationV1;
pub use wsp_recursive_measure::HiaRecursiveRequestV1;
pub use wsp_recursive_measure::MAX_RECURSIVE_EVENTS_PER_PATH_V1;
pub use wsp_recursive_measure::MAX_RECURSIVE_INTEGER_MASS_V1;
pub use wsp_recursive_measure::MAX_RECURSIVE_PATH_PAIRS_V1;
pub use wsp_recursive_measure::MAX_RECURSIVE_ROOTS_V1;
pub use wsp_recursive_measure::MAX_RECURSIVE_TOTAL_EVENTS_V1;
pub use wsp_recursive_measure::PreparedRecursiveMeasureV1;
pub use wsp_recursive_measure::RECURSIVE_PATH_ROOT_SCHEMA_V1;
pub use wsp_recursive_measure::RecursiveCohortReceiptV1;
pub use wsp_recursive_measure::RecursiveContextBindingV1;
pub use wsp_recursive_measure::RecursiveCostAccountV1;
pub use wsp_recursive_measure::RecursiveCostArmV1;
pub use wsp_recursive_measure::RecursiveCostLedgerBindingV1;
pub use wsp_recursive_measure::RecursiveCostStageV1;
pub use wsp_recursive_measure::RecursiveCostTreatmentV1;
pub use wsp_recursive_measure::RecursiveDirectedRawBandV1;
pub use wsp_recursive_measure::RecursiveExecutionPolicyV1;
pub use wsp_recursive_measure::RecursiveHiaKernelV1;
pub use wsp_recursive_measure::RecursiveHiaOwnerPortV1;
pub use wsp_recursive_measure::RecursiveHiaTargetV1;
pub use wsp_recursive_measure::RecursiveMeasureContextSourceV1;
pub use wsp_recursive_measure::RecursiveMeasureErrorV1;
pub use wsp_recursive_measure::RecursiveMeasureSpecV1;
pub use wsp_recursive_measure::RecursivePairReceiptV1;
pub use wsp_recursive_measure::RecursivePathMeasureKindV1;
pub use wsp_recursive_measure::RecursivePathPairInputV1;
pub use wsp_recursive_measure::RecursivePathPairSpecV1;
pub use wsp_recursive_measure::RecursiveRootReceiptV1;
pub use wsp_recursive_measure::RecursiveRootSpecV1;
pub use wsp_recursive_measure::RecursiveRootWeightingV1;
pub use wsp_recursive_measure::RecursiveScalarReferenceV1;
pub use wsp_recursive_measure::RecursiveShardReceiptV1;
pub use wsp_recursive_measure::RecursiveSubjectProfileV1;
pub use wsp_recursive_measure::RegisteredRecursiveContextV1;
pub use wsp_recursive_measure::ResolvedRecursiveContextV1;
pub use wsp_recursive_measure::bind_hia_recursive_pair_v1;
pub use wsp_recursive_measure::check_hia_recursive_numeric_output_v1;
pub use wsp_recursive_measure::evaluate_recursive_path_pair_reference_v1;
pub use wsp_recursive_measure::make_recursive_shard_v1;
pub use wsp_recursive_measure::merge_recursive_shards_v1;
pub use wsp_recursive_measure::prepare_recursive_measure_v1;
pub use wsp_recursive_measure::recursive_path_input_digest_v1;
pub use wsp_recursive_measure::reference_recursive_scalar_v1;
pub use wsp_recursive_measure::reference_recursive_single_step_v1;
pub use wsp_recursive_measure::resolve_recursive_measure_context_v1;

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ControlMode {
    Ready,
    Quarantined,
    Recovering,
    RollbackRequested,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ControlState {
    pub revision: Revision,
    pub authority_epoch: u64,
    pub mode: ControlMode,
    pub configuration_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ControlAction {
    Quarantine,
    BeginRecovery,
    RequestRollback,
    MarkReady,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ControlIntent {
    pub operation_id: StableId,
    pub expected_revision: Revision,
    pub expected_authority_epoch: u64,
    pub action: ControlAction,
    pub payload_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ControlReceipt {
    pub operation_id: StableId,
    pub previous_revision: Revision,
    pub next_revision: Revision,
    pub mode: ControlMode,
    pub state_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Error {
    EmptyDigest(&'static str),
    ZeroAuthorityEpoch,
    StaleRevision,
    StaleAuthorityEpoch,
    InvalidTransition,
    RevisionOverflow,
}

impl fmt::Display for Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for Error {}

pub fn apply(
    state: &ControlState,
    intent: ControlIntent,
) -> Result<(ControlState, ControlReceipt), Error> {
    if state.configuration_digest.is_zero() {
        return Err(Error::EmptyDigest("configuration"));
    }
    if intent.payload_digest.is_zero() {
        return Err(Error::EmptyDigest("intent payload"));
    }
    if state.authority_epoch == 0 || intent.expected_authority_epoch == 0 {
        return Err(Error::ZeroAuthorityEpoch);
    }
    if intent.expected_revision != state.revision {
        return Err(Error::StaleRevision);
    }
    if intent.expected_authority_epoch != state.authority_epoch {
        return Err(Error::StaleAuthorityEpoch);
    }
    let next_mode = transition(state.mode, intent.action)?;
    let next_revision = state.revision.next().map_err(|_| Error::RevisionOverflow)?;
    let next = ControlState {
        revision: next_revision,
        authority_epoch: state.authority_epoch,
        mode: next_mode,
        configuration_digest: state.configuration_digest,
    };
    let state_digest = digest_state(&next, &intent);
    let receipt = ControlReceipt {
        operation_id: intent.operation_id,
        previous_revision: state.revision,
        next_revision,
        mode: next_mode,
        state_digest,
        authority: AuthorityPosture::DENY_ALL,
    };
    Ok((next, receipt))
}

fn transition(mode: ControlMode, action: ControlAction) -> Result<ControlMode, Error> {
    match (mode, action) {
        (ControlMode::Ready, ControlAction::Quarantine) => Ok(ControlMode::Quarantined),
        (ControlMode::Quarantined, ControlAction::BeginRecovery) => Ok(ControlMode::Recovering),
        (ControlMode::Recovering, ControlAction::MarkReady) => Ok(ControlMode::Ready),
        (ControlMode::Quarantined, ControlAction::RequestRollback)
        | (ControlMode::Recovering, ControlAction::RequestRollback) => {
            Ok(ControlMode::RollbackRequested)
        }
        _ => Err(Error::InvalidTransition),
    }
}

fn digest_state(state: &ControlState, intent: &ControlIntent) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.control.state.v1");
    bytes.extend_from_slice(&state.revision.get().to_be_bytes());
    bytes.extend_from_slice(&state.authority_epoch.to_be_bytes());
    bytes.push(match state.mode {
        ControlMode::Ready => 0,
        ControlMode::Quarantined => 1,
        ControlMode::Recovering => 2,
        ControlMode::RollbackRequested => 3,
    });
    bytes.extend_from_slice(state.configuration_digest.as_array());
    bytes.extend_from_slice(intent.payload_digest.as_array());
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
#[path = "lib_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "organ_registry_lifecycle_tests.rs"]
mod organ_registry_lifecycle_tests;
