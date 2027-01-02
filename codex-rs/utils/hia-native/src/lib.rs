//! Safe slice boundary for admitted HIA native modules.
//!
//! The bridge owns the FFI calls. Domain crates retain their typed protocols
//! and can continue to forbid unsafe code. Every enabled symbol is linked by
//! the shared HIA build helper, which checks source and compiler identities.

use std::error::Error;
use std::fmt;

/// The memory limit of the locked borrowed-buffer execution profile.
const MAX_BUFFER_BYTES: usize = 1_048_576;

/// Identifies the borrowed buffer rejected before native execution.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeBuffer {
    Source,
    Output,
    Workspace,
}

/// An ABI failure, distinct from domain errors encoded in a valid reply.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeAbiError {
    BufferTooLarge { buffer: NativeBuffer, actual: usize },
    InvalidRequest,
    InsufficientBuffer,
    InvalidResult(u64),
}

impl fmt::Display for NativeAbiError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::BufferTooLarge { buffer, actual } => {
                write!(
                    formatter,
                    "{buffer:?} buffer has {actual} bytes; native limit is {MAX_BUFFER_BYTES}"
                )
            }
            Self::InvalidRequest => formatter.write_str("native module rejected the request frame"),
            Self::InsufficientBuffer => {
                formatter.write_str("native module requires a larger buffer")
            }
            Self::InvalidResult(value) => write!(
                formatter,
                "native module returned an invalid length or status: {value}"
            ),
        }
    }
}

impl Error for NativeAbiError {}

#[cfg(any(
    feature = "arg0-dispatch",
    feature = "memory-projection-digest",
    feature = "joint-action-table-owner",
    feature = "fleet-lease",
    feature = "control-finalize",
    feature = "federation-terminal-plan",
    feature = "intuition-calibrated",
    feature = "intuition-encoding",
    feature = "intuition-profile-encoding",
    feature = "objective-timestamp",
    feature = "objective-compile-plan",
    feature = "artifact-lifecycle",
    feature = "ledger-validation",
    feature = "ndu-preference",
    feature = "ndu-aggregation",
    feature = "ndu-candidate-admission",
    feature = "ndu-coefficient-profile",
    feature = "cognitive-revalidation",
    feature = "memory-recall-decision",
    feature = "tabular-cell-bounds",
    feature = "tabular-statistics",
    feature = "cognitive-learned-order",
    feature = "tabular-grid-lookup",
    feature = "memory-candidate-admission",
    feature = "memory-engram-resource-budget",
    feature = "memory-engram-expansion",
    feature = "memory-engram-confidence",
    feature = "memory-engram-sparse-select",
    feature = "memory-engram-active-confidence",
    feature = "memory-engram-path-compare",
    feature = "intuition-request-admission",
    feature = "intuition-distribution",
    feature = "intuition-selection",
    feature = "intuition-assignment",
    feature = "prompt-portfolio-selection",
    feature = "prompt-request-admission",
    feature = "prompt-local-shadow",
    feature = "prompt-local-shadow-encoding",
    feature = "knowledge-query-rules",
    feature = "neuron-output-plan",
    feature = "inference-admission",
    feature = "inference-journal-budget",
    feature = "compact-capacity",
    feature = "compact-retention",
    feature = "compact-loss-accounting",
    feature = "native-reserve-admission",
    feature = "native-dispatch-admission",
    feature = "native-event-admission",
    feature = "native-observation-admission",
    feature = "artifact-registry-decision",
    feature = "control-prepare-plan",
    feature = "control-collect-snapshot",
    feature = "control-grant-requests",
    feature = "control-state-apply",
    feature = "control-owner-set-digest",
    feature = "control-grant-request-digest",
    feature = "control-prepared-plan-digest",
    feature = "control-ndu-evaluation-digest",
    feature = "control-snapshot-digest",
    feature = "control-plan-receipt-digest",
    feature = "control-planner-journal",
    feature = "control-journal-anchor",
    feature = "control-cart",
    feature = "control-ndu-binding",
    feature = "prompt-lifecycle-revision",
    feature = "prompt-portfolio-step",
    feature = "event-buffer-batch",
    feature = "agentd-intuition-parity",
    feature = "world-model-probabilities",
    feature = "agent-run-deadline",
    feature = "agent-run-transition",
    feature = "agent-run-context",
    feature = "agent-run-start-cancel",
    feature = "wire-negotiation",
    feature = "wire-frame",
    feature = "types-fixed",
    feature = "types-identity",
    feature = "wire-digest",
    feature = "operations-lease-snapshot",
    feature = "operations-claim-transition",
    feature = "memory-outcome-transition",
    feature = "production-queued-receipt-binding",
    feature = "production-final-use-dispatch-binding",
    feature = "production-reconciliation-batch",
    feature = "memory-compact-replay",
    feature = "production-lease-head",
    feature = "production-authority-validation",
    feature = "production-cognitive-receipt-validation",
    feature = "sqlite-reconcile-transaction",
    feature = "memory-claim-transition",
    feature = "operations-terminal-transition",
    feature = "operations-owner-handoff",
    feature = "objective-feasibility",
    feature = "cognitive-revision",
    feature = "cognitive-retrieval-rank",
    feature = "context-selection",
    feature = "context-text-framing",
    feature = "context-v1-selection",
    feature = "cognitive-context-delivery",
    feature = "cognitive-context-lease",
    feature = "ndu-pareto",
    feature = "ndu-scalarization",
    feature = "ndu-recursive",
    feature = "numeric-rescale",
    feature = "neuron-sparse",
    feature = "neuron-plasticity",
    feature = "neuron-temporal-credit",
    feature = "neuron-temporal-trace",
    feature = "model-cache-freshness",
    feature = "timestamp-deadline",
    feature = "timestamp-validation",
    feature = "timestamp-arithmetic",
    feature = "timestamp-epoch",
    feature = "timestamp-format",
    feature = "timestamp-calendar",
    feature = "neuron-interval-plan",
    feature = "neuron-calibration",
    feature = "neuron-runtime-config",
    feature = "neuron-calibration-profile",
    feature = "neuron-tick-input",
    feature = "neuron-f32-q24",
    feature = "neuron-f32le-q24",
    feature = "neuron-multimodal-affine",
    feature = "binary64-affine",
    feature = "neuron-phase-belief",
    feature = "gaussian-pairwise-frame",
    feature = "gaussian-pairwise-forecast",
    feature = "memory-cell-q12",
    feature = "supervisor-restart",
    feature = "supervisor-lifecycle",
    feature = "app-thread-status",
    feature = "exec-noise-framing",
    feature = "automation-interval-math",
    feature = "learning-ledger-event",
    feature = "learning-ledger-envelope",
    feature = "learning-ledger-append",
    feature = "learning-ledger-retrieval"
))]
mod borrowed;

#[cfg(feature = "arg0-dispatch")]
mod arg0_dispatch;
#[cfg(feature = "arg0-dispatch")]
pub use arg0_dispatch::arg0_dispatch;
#[cfg(feature = "wire-negotiation")]
mod wire;

#[cfg(feature = "wire-negotiation")]
pub use wire::wire_negotiation;

#[cfg(feature = "wire-frame")]
mod frame;
#[cfg(feature = "wire-frame")]
pub use frame::wire_frame;

#[cfg(feature = "types-fixed")]
mod fixed;
#[cfg(feature = "types-fixed")]
pub use fixed::types_fixed;

#[cfg(feature = "types-identity")]
mod identity;
#[cfg(feature = "types-identity")]
pub use identity::types_identity;

#[cfg(feature = "wire-digest")]
mod digest;
#[cfg(feature = "wire-digest")]
pub use digest::wire_digest;

#[cfg(feature = "operations-lease-snapshot")]
mod lease_snapshot;
#[cfg(feature = "operations-lease-snapshot")]
pub use lease_snapshot::operations_lease_snapshot;

#[cfg(feature = "operations-claim-transition")]
mod claim_transition;
#[cfg(feature = "operations-claim-transition")]
pub use claim_transition::operations_claim_transition;

#[cfg(feature = "memory-outcome-transition")]
mod memory_outcome_transition;
#[cfg(feature = "memory-outcome-transition")]
pub use memory_outcome_transition::memory_outcome_transition;

#[cfg(feature = "memory-claim-transition")]
mod memory_claim_transition;
#[cfg(feature = "memory-claim-transition")]
pub use memory_claim_transition::memory_claim_transition;

#[cfg(feature = "operations-terminal-transition")]
mod terminal_transition;
#[cfg(feature = "operations-terminal-transition")]
pub use terminal_transition::operations_terminal_transition;

#[cfg(feature = "operations-owner-handoff")]
mod operations_owner_handoff;
#[cfg(feature = "operations-owner-handoff")]
pub use operations_owner_handoff::operations_owner_handoff;

#[cfg(feature = "objective-feasibility")]
mod objective;
#[cfg(feature = "objective-feasibility")]
pub use objective::objective_feasibility;

#[cfg(feature = "cognitive-revision")]
mod cognitive;
#[cfg(feature = "cognitive-revision")]
pub use cognitive::cognitive_revision;

#[cfg(feature = "cognitive-retrieval-rank")]
mod retrieval_rank;
#[cfg(feature = "cognitive-retrieval-rank")]
pub use retrieval_rank::cognitive_retrieval_rank;

#[cfg(feature = "context-selection")]
mod context_selection;
#[cfg(feature = "context-selection")]
pub use context_selection::context_selection;

#[cfg(feature = "context-text-framing")]
mod context_text;
#[cfg(feature = "context-text-framing")]
pub use context_text::context_text_framing;
#[cfg(feature = "context-text-framing")]
pub use context_text::context_text_utf8;

#[cfg(feature = "context-v1-selection")]
mod context_v1_selection;
#[cfg(feature = "context-v1-selection")]
pub use context_v1_selection::context_v1_selection;

#[cfg(feature = "cognitive-context-delivery")]
mod context_delivery;
#[cfg(feature = "cognitive-context-delivery")]
pub use context_delivery::cognitive_context_delivery;

#[cfg(feature = "cognitive-context-lease")]
mod context_lease;
#[cfg(feature = "cognitive-context-lease")]
pub use context_lease::cognitive_context_lease;

#[cfg(feature = "ndu-pareto")]
mod ndu_pareto;
#[cfg(feature = "ndu-pareto")]
pub use ndu_pareto::ndu_pareto;

#[cfg(feature = "ndu-scalarization")]
mod ndu_scalarization;
#[cfg(feature = "ndu-scalarization")]
pub use ndu_scalarization::ndu_scalarization;

#[cfg(feature = "numeric-rescale")]
mod numeric_rescale;
#[cfg(feature = "numeric-rescale")]
pub use numeric_rescale::numeric_rescale;

#[cfg(feature = "supervisor-restart")]
mod supervisor_restart;
#[cfg(feature = "supervisor-restart")]
pub use supervisor_restart::supervisor_restart;

#[cfg(feature = "app-thread-status")]
mod app_thread_status;
#[cfg(feature = "app-thread-status")]
pub use app_thread_status::app_thread_status;

#[cfg(feature = "exec-noise-framing")]
mod exec_noise_framing;
#[cfg(feature = "exec-noise-framing")]
pub use exec_noise_framing::exec_noise_framing;

#[cfg(feature = "fd-transfer")]
pub mod fd_transfer;

#[cfg(feature = "fd-sync")]
pub mod fd_sync;

#[cfg(feature = "neuron-sparse")]
mod neuron_sparse;
#[cfg(feature = "neuron-sparse")]
pub use neuron_sparse::neuron_sparse;

#[cfg(feature = "memory-cell-q12")]
mod memory_cell_q12;
#[cfg(feature = "memory-cell-q12")]
pub use memory_cell_q12::memory_cell_q12_clip;
#[cfg(feature = "memory-cell-q12")]
pub use memory_cell_q12::memory_cell_q12_dot;
#[cfg(feature = "memory-cell-q12")]
pub use memory_cell_q12::memory_cell_q12_logits;

#[cfg(feature = "automation-interval-math")]
mod automation_interval_math;
#[cfg(feature = "automation-interval-math")]
pub use automation_interval_math::automation_interval_math;

#[cfg(feature = "learning-ledger-event")]
mod learning_ledger_event;
#[cfg(feature = "learning-ledger-event")]
pub use learning_ledger_event::learning_ledger_event;

#[cfg(feature = "learning-ledger-envelope")]
mod learning_ledger_envelope;
#[cfg(feature = "learning-ledger-envelope")]
pub use learning_ledger_envelope::learning_ledger_envelope;

#[cfg(feature = "learning-ledger-append")]
mod learning_ledger_append;
#[cfg(feature = "learning-ledger-append")]
pub use learning_ledger_append::learning_ledger_append;

#[cfg(feature = "event-buffer-batch")]
mod event_buffer_batch;
#[cfg(feature = "event-buffer-batch")]
pub use event_buffer_batch::event_buffer_batch;

#[cfg(feature = "agentd-intuition-parity")]
mod agentd_intuition_parity;
#[cfg(feature = "agentd-intuition-parity")]
pub use agentd_intuition_parity::ParityAuthenticatedInput;
#[cfg(feature = "agentd-intuition-parity")]
pub use agentd_intuition_parity::ParityBoundaryError;
#[cfg(feature = "agentd-intuition-parity")]
pub use agentd_intuition_parity::ParityCanonicalInput;
#[cfg(feature = "agentd-intuition-parity")]
pub use agentd_intuition_parity::ParityOutcome;
#[cfg(feature = "agentd-intuition-parity")]
pub use agentd_intuition_parity::ParityRowInput;
#[cfg(feature = "agentd-intuition-parity")]
pub use agentd_intuition_parity::agentd_intuition_parity;

#[cfg(feature = "world-model-probabilities")]
mod world_probabilities;
#[cfg(feature = "world-model-probabilities")]
pub use world_probabilities::world_model_probabilities;

#[cfg(feature = "agent-run-deadline")]
mod agent_run_deadline;
#[cfg(feature = "agent-run-deadline")]
pub use agent_run_deadline::agent_run_deadline;

#[cfg(feature = "control-ndu-binding")]
mod control_ndu_binding;
#[cfg(feature = "control-ndu-binding")]
pub use control_ndu_binding::control_ndu_binding;

#[cfg(feature = "control-prepare-plan")]
mod control_prepare_plan;
#[cfg(feature = "control-prepare-plan")]
pub use control_prepare_plan::control_prepare_plan;

#[cfg(feature = "control-collect-snapshot")]
mod control_collect_snapshot;
#[cfg(feature = "control-collect-snapshot")]
pub use control_collect_snapshot::control_collect_snapshot;

#[cfg(feature = "control-grant-requests")]
mod control_grant_requests;
#[cfg(feature = "control-grant-requests")]
pub use control_grant_requests::control_grant_requests;

#[cfg(feature = "control-state-apply")]
mod control_state_apply;
#[cfg(feature = "control-state-apply")]
pub use control_state_apply::control_state_apply;

#[cfg(feature = "control-owner-set-digest")]
mod control_owner_set_digest;
#[cfg(feature = "control-owner-set-digest")]
pub use control_owner_set_digest::control_owner_set_digest;

#[cfg(feature = "control-grant-request-digest")]
mod control_grant_request_digest;
#[cfg(feature = "control-grant-request-digest")]
pub use control_grant_request_digest::control_grant_request_digest;

#[cfg(feature = "control-prepared-plan-digest")]
mod control_prepared_plan_digest;
#[cfg(feature = "control-prepared-plan-digest")]
pub use control_prepared_plan_digest::control_prepared_plan_digest;

#[cfg(feature = "control-ndu-evaluation-digest")]
mod control_ndu_evaluation_digest;
#[cfg(feature = "control-ndu-evaluation-digest")]
pub use control_ndu_evaluation_digest::control_ndu_evaluation_digest;

#[cfg(feature = "prompt-lifecycle-revision")]
mod prompt_lifecycle_revision;
#[cfg(feature = "prompt-lifecycle-revision")]
pub use prompt_lifecycle_revision::prompt_lifecycle_revision;

#[cfg(feature = "prompt-portfolio-step")]
mod prompt_portfolio_step;
#[cfg(feature = "prompt-portfolio-step")]
pub use prompt_portfolio_step::prompt_portfolio_step;

#[cfg(feature = "agent-run-transition")]
mod agent_run_transition;
#[cfg(feature = "agent-run-transition")]
pub use agent_run_transition::agent_run_transition;

#[cfg(feature = "agent-run-context")]
mod agent_run_context;
#[cfg(feature = "agent-run-context")]
pub use agent_run_context::agent_run_context;

#[cfg(feature = "learning-ledger-retrieval")]
mod learning_ledger_retrieval;
#[cfg(feature = "learning-ledger-retrieval")]
pub use learning_ledger_retrieval::learning_ledger_retrieval;

#[cfg(feature = "neuron-plasticity")]
mod neuron_plasticity;
#[cfg(feature = "neuron-plasticity")]
pub use neuron_plasticity::neuron_plasticity;

#[cfg(feature = "artifact-registry-decision")]
mod artifact_registry_decision;
#[cfg(feature = "artifact-registry-decision")]
pub use artifact_registry_decision::artifact_registry_decision;

#[cfg(feature = "neuron-temporal-trace")]
mod neuron_temporal_trace;
#[cfg(feature = "neuron-temporal-trace")]
pub use neuron_temporal_trace::neuron_temporal_trace;

#[cfg(feature = "neuron-temporal-credit")]
mod neuron_temporal_credit;
#[cfg(feature = "neuron-temporal-credit")]
pub use neuron_temporal_credit::neuron_temporal_credit;

#[cfg(feature = "neuron-interval-plan")]
mod neuron_interval_plan;
#[cfg(feature = "neuron-interval-plan")]
pub use neuron_interval_plan::neuron_interval_plan;

#[cfg(feature = "neuron-calibration")]
mod neuron_calibration;
#[cfg(feature = "neuron-calibration")]
pub use neuron_calibration::neuron_calibration;

#[cfg(feature = "neuron-runtime-config")]
mod neuron_runtime_config;
#[cfg(feature = "neuron-runtime-config")]
pub use neuron_runtime_config::neuron_runtime_config;

#[cfg(feature = "neuron-output-plan")]
mod neuron_output_plan;
#[cfg(feature = "neuron-output-plan")]
pub use neuron_output_plan::neuron_output_plan;

#[cfg(feature = "neuron-calibration-profile")]
mod neuron_calibration_profile;
#[cfg(feature = "neuron-calibration-profile")]
pub use neuron_calibration_profile::neuron_calibration_profile;

#[cfg(feature = "neuron-tick-input")]
mod neuron_tick_input;
#[cfg(feature = "neuron-tick-input")]
pub use neuron_tick_input::neuron_tick_input;

#[cfg(feature = "neuron-f32-q24")]
mod neuron_f32_q24;
#[cfg(feature = "neuron-f32-q24")]
pub use neuron_f32_q24::neuron_f32_q24;

#[cfg(feature = "neuron-f32le-q24")]
mod neuron_f32le_q24;
#[cfg(feature = "neuron-f32le-q24")]
pub use neuron_f32le_q24::neuron_f32le_q24;

#[cfg(feature = "neuron-multimodal-affine")]
mod neuron_multimodal_affine;
#[cfg(feature = "neuron-multimodal-affine")]
pub use neuron_multimodal_affine::neuron_multimodal_affine;

#[cfg(feature = "neuron-phase-belief")]
mod neuron_phase_belief;
#[cfg(feature = "neuron-phase-belief")]
pub use neuron_phase_belief::NEURON_PHASE_BELIEF_ARCHIVE_SHA256;
#[cfg(feature = "neuron-phase-belief")]
pub use neuron_phase_belief::neuron_phase_belief;

#[cfg(feature = "binary64-affine")]
mod binary64_affine;
#[cfg(feature = "binary64-affine")]
pub use binary64_affine::binary64_affine;
#[cfg(feature = "gaussian-pairwise-frame")]
mod gaussian_pairwise_frame;
#[cfg(feature = "gaussian-pairwise-frame")]
pub use gaussian_pairwise_frame::gaussian_pairwise_frame;

#[cfg(feature = "gaussian-pairwise-forecast")]
mod gaussian_pairwise_forecast;
#[cfg(feature = "gaussian-pairwise-forecast")]
pub use gaussian_pairwise_forecast::GAUSSIAN_PAIRWISE_FORECAST_ARCHIVE_SHA256;
#[cfg(feature = "gaussian-pairwise-forecast")]
pub use gaussian_pairwise_forecast::gaussian_pairwise_forecast;

#[cfg(feature = "inference-admission")]
mod inference_admission;
#[cfg(feature = "inference-admission")]
pub use inference_admission::inference_admission;

#[cfg(feature = "inference-journal-budget")]
mod inference_journal_budget;
#[cfg(feature = "inference-journal-budget")]
pub use inference_journal_budget::inference_journal_budget;

#[cfg(feature = "native-reserve-admission")]
mod native_reserve_admission;
#[cfg(feature = "native-reserve-admission")]
pub use native_reserve_admission::native_reserve_admission;

#[cfg(feature = "native-dispatch-admission")]
mod native_dispatch_admission;
#[cfg(feature = "native-dispatch-admission")]
pub use native_dispatch_admission::native_dispatch_admission;

#[cfg(feature = "native-event-admission")]
mod native_event_admission;
#[cfg(feature = "native-event-admission")]
pub use native_event_admission::native_event_admission;

#[cfg(feature = "native-observation-admission")]
mod native_observation_admission;
#[cfg(feature = "native-observation-admission")]
pub use native_observation_admission::native_observation_admission;

#[cfg(feature = "knowledge-query-rules")]
mod knowledge_query_rules;
#[cfg(feature = "knowledge-query-rules")]
pub use knowledge_query_rules::knowledge_query_rules;

#[cfg(feature = "ndu-recursive")]
mod ndu_recursive;
#[cfg(feature = "ndu-recursive")]
pub use ndu_recursive::ndu_recursive;

#[cfg(feature = "memory-candidate-admission")]
mod memory_candidate_admission;
#[cfg(feature = "memory-candidate-admission")]
pub use memory_candidate_admission::memory_candidate_admission;

#[cfg(feature = "memory-engram-resource-budget")]
mod engram_resource_budget;
#[cfg(feature = "memory-engram-resource-budget")]
pub use engram_resource_budget::memory_engram_resource_budget;

#[cfg(feature = "memory-engram-expansion")]
mod engram_expansion;
#[cfg(feature = "memory-engram-expansion")]
pub use engram_expansion::memory_engram_expansion;

#[cfg(feature = "memory-engram-confidence")]
mod engram_confidence;
#[cfg(feature = "memory-engram-confidence")]
pub use engram_confidence::memory_engram_confidence;

#[cfg(feature = "memory-engram-sparse-select")]
mod engram_sparse_selection;
#[cfg(feature = "memory-engram-sparse-select")]
pub use engram_sparse_selection::memory_engram_sparse_select;

#[cfg(feature = "tabular-grid-lookup")]
mod tabular_grid_lookup;
#[cfg(feature = "tabular-grid-lookup")]
pub use tabular_grid_lookup::tabular_grid_lookup;

#[cfg(feature = "cognitive-learned-order")]
mod learned_order;
#[cfg(feature = "cognitive-learned-order")]
pub use learned_order::cognitive_learned_order;
#[cfg(feature = "prompt-request-admission")]
mod prompt_request_admission;
#[cfg(feature = "prompt-request-admission")]
pub use prompt_request_admission::prompt_request_admission;

#[cfg(feature = "prompt-local-shadow-encoding")]
mod prompt_local_shadow_encoding;
#[cfg(feature = "prompt-local-shadow-encoding")]
pub use prompt_local_shadow_encoding::prompt_local_shadow_encoding;

#[cfg(feature = "prompt-portfolio-selection")]
mod prompt_portfolio_selection;
#[cfg(feature = "prompt-portfolio-selection")]
pub use prompt_portfolio_selection::prompt_portfolio_selection;

#[cfg(feature = "prompt-local-shadow")]
mod prompt_local_shadow;
#[cfg(feature = "prompt-local-shadow")]
pub use prompt_local_shadow::prompt_local_shadow;

#[cfg(feature = "intuition-selection")]
mod intuition_selection;
#[cfg(feature = "intuition-selection")]
pub use intuition_selection::intuition_selection;

#[cfg(feature = "intuition-assignment")]
mod intuition_assignment;
#[cfg(feature = "intuition-assignment")]
pub use intuition_assignment::intuition_assignment;

#[cfg(feature = "intuition-distribution")]
mod intuition_distribution;
#[cfg(feature = "intuition-distribution")]
pub use intuition_distribution::intuition_distribution;

#[cfg(feature = "intuition-request-admission")]
mod intuition_request_admission;
#[cfg(feature = "intuition-request-admission")]
pub use intuition_request_admission::intuition_request_admission;

#[cfg(feature = "objective-timestamp")]
mod objective_timestamp;
#[cfg(feature = "objective-timestamp")]
pub use objective_timestamp::objective_timestamp;

#[cfg(feature = "objective-compile-plan")]
mod objective_compile_plan;
#[cfg(feature = "objective-compile-plan")]
pub use objective_compile_plan::objective_compile_plan;

#[cfg(feature = "tabular-statistics")]
mod tabular_statistics;
#[cfg(feature = "tabular-statistics")]
pub use tabular_statistics::tabular_statistics;

#[cfg(feature = "tabular-cell-bounds")]
mod tabular_cell_bounds;
#[cfg(feature = "tabular-cell-bounds")]
pub use tabular_cell_bounds::tabular_cell_bounds;

#[cfg(feature = "memory-engram-active-confidence")]
mod engram_active_confidence;
#[cfg(feature = "memory-engram-active-confidence")]
pub use engram_active_confidence::memory_engram_active_confidence;

#[cfg(feature = "memory-engram-path-compare")]
mod engram_path_compare;
#[cfg(feature = "memory-engram-path-compare")]
pub use engram_path_compare::memory_engram_path_compare;

#[cfg(feature = "ndu-preference")]
mod ndu_preference;
#[cfg(feature = "ndu-preference")]
pub use ndu_preference::ndu_preference;

#[cfg(feature = "ndu-aggregation")]
mod ndu_aggregation;
#[cfg(feature = "ndu-aggregation")]
pub use ndu_aggregation::ndu_aggregation;

#[cfg(feature = "ndu-candidate-admission")]
mod ndu_candidate_admission;
#[cfg(feature = "ndu-candidate-admission")]
pub use ndu_candidate_admission::ndu_candidate_admission;

#[cfg(feature = "ndu-coefficient-profile")]
mod ndu_coefficient_profile;
#[cfg(feature = "ndu-coefficient-profile")]
pub use ndu_coefficient_profile::ndu_coefficient_profile;

#[cfg(feature = "ledger-validation")]
mod ledger_validation;
#[cfg(feature = "ledger-validation")]
pub use ledger_validation::ledger_validation;

#[cfg(feature = "memory-recall-decision")]
mod memory_recall_decision;
#[cfg(feature = "memory-recall-decision")]
pub use memory_recall_decision::memory_recall_decision;

#[cfg(feature = "cognitive-revalidation")]
mod revalidation;
#[cfg(feature = "cognitive-revalidation")]
pub use revalidation::cognitive_revalidation;

#[cfg(feature = "artifact-lifecycle")]
mod artifact_lifecycle;
#[cfg(feature = "artifact-lifecycle")]
pub use artifact_lifecycle::artifact_lifecycle;

#[cfg(feature = "intuition-calibrated")]
mod intuition_calibrated;
#[cfg(feature = "intuition-calibrated")]
pub use intuition_calibrated::intuition_calibrated;

#[cfg(feature = "intuition-calibrated")]
mod intuition_admission;
#[cfg(feature = "intuition-calibrated")]
pub use intuition_admission::intuition_admission;
#[cfg(feature = "sqlite-reconcile-transaction")]
mod sqlite_reconcile_transaction;
#[cfg(feature = "sqlite-reconcile-transaction")]
pub use sqlite_reconcile_transaction::sqlite_reconcile_transaction;

#[cfg(all(
    feature = "sqlite-error-capture",
    not(all(
        target_os = "linux",
        target_env = "gnu",
        target_arch = "x86_64",
        target_pointer_width = "64",
        target_endian = "little"
    ))
))]
compile_error!(
    "sqlite-error-capture requires the explicitly admitted GNU x86_64 LP64 little-endian lane"
);
#[cfg(all(
    feature = "sqlite-error-capture",
    target_os = "linux",
    target_env = "gnu",
    target_arch = "x86_64",
    target_pointer_width = "64",
    target_endian = "little"
))]
pub mod sqlite_error_capture;

#[cfg(feature = "sqlite-owned-resource-v7")]
#[path = "sqlite_owned_resource_v7/mod.rs"]
pub mod sqlite_owned_resource_v7;

#[cfg(feature = "memory-compact-replay")]
mod memory_compact_replay;
#[cfg(feature = "memory-compact-replay")]
pub use memory_compact_replay::memory_compact_replay;

#[cfg(feature = "production-lease-head")]
mod production_lease_head;
#[cfg(feature = "production-lease-head")]
pub use production_lease_head::production_lease_head;

#[cfg(feature = "production-queued-receipt-binding")]
mod production_queued_receipt_binding;
#[cfg(feature = "production-queued-receipt-binding")]
pub use production_queued_receipt_binding::production_queued_receipt_binding;

#[cfg(feature = "production-final-use-dispatch-binding")]
mod production_final_use_dispatch_binding;
#[cfg(feature = "production-final-use-dispatch-binding")]
pub use production_final_use_dispatch_binding::production_final_use_dispatch_binding;

#[cfg(feature = "production-authority-validation")]
mod production_authority_validation;
#[cfg(feature = "production-authority-validation")]
pub use production_authority_validation::production_authority_validation;

#[cfg(feature = "production-cognitive-receipt-validation")]
mod production_cognitive_receipt_validation;
#[cfg(feature = "production-cognitive-receipt-validation")]
pub use production_cognitive_receipt_validation::production_cognitive_receipt_validation;

#[cfg(feature = "production-reconciliation-batch")]
mod production_reconciliation_batch;
#[cfg(feature = "production-reconciliation-batch")]
pub use production_reconciliation_batch::production_reconciliation_batch;

#[cfg(feature = "agent-run-start-cancel")]
mod agent_run_start_cancel;
#[cfg(feature = "agent-run-start-cancel")]
pub use agent_run_start_cancel::agent_run_start_cancel;

#[cfg(feature = "compact-capacity")]
mod compact_capacity;
#[cfg(feature = "compact-retention")]
mod compact_retention;
#[cfg(feature = "compact-capacity")]
pub use compact_capacity::compact_capacity;
#[cfg(feature = "compact-retention")]
pub use compact_retention::compact_retention;

#[cfg(feature = "compact-loss-accounting")]
mod compact_loss_accounting;
#[cfg(feature = "compact-loss-accounting")]
pub use compact_loss_accounting::compact_loss_accounting;

#[cfg(feature = "supervisor-lifecycle")]
mod supervisor_lifecycle;
#[cfg(feature = "supervisor-lifecycle")]
pub use supervisor_lifecycle::supervisor_lifecycle;

#[cfg(feature = "federation-terminal-plan")]
mod federation_terminal_plan;
#[cfg(feature = "federation-terminal-plan")]
pub use federation_terminal_plan::federation_terminal_plan;

#[cfg(feature = "intuition-encoding")]
mod intuition_encoding;
#[cfg(feature = "intuition-encoding")]
pub use intuition_encoding::intuition_encoding;

#[cfg(feature = "intuition-profile-encoding")]
mod intuition_profile_encoding;
#[cfg(feature = "intuition-profile-encoding")]
pub use intuition_profile_encoding::intuition_profile_encoding;

#[cfg(feature = "control-finalize")]
mod control_finalize;
#[cfg(feature = "control-finalize")]
pub use control_finalize::control_finalize;

#[cfg(feature = "fleet-lease")]
mod fleet_lease;
#[cfg(feature = "fleet-lease")]
pub use fleet_lease::fleet_lease;

#[cfg(feature = "control-snapshot-digest")]
mod control_snapshot_digest;
#[cfg(feature = "control-snapshot-digest")]
pub use control_snapshot_digest::control_snapshot_digest;

#[cfg(feature = "control-plan-receipt-digest")]
mod control_plan_receipt_digest;
#[cfg(feature = "control-plan-receipt-digest")]
pub use control_plan_receipt_digest::control_plan_receipt_digest;

#[cfg(feature = "control-candidate-digest")]
mod control_candidate_digest;
#[cfg(feature = "control-candidate-digest")]
pub use control_candidate_digest::CandidateDigestAbiError;
#[cfg(feature = "control-candidate-digest")]
pub use control_candidate_digest::control_candidate_digest;

#[cfg(feature = "control-planner-journal")]
mod control_planner_journal;
#[cfg(feature = "control-planner-journal")]
pub use control_planner_journal::control_planner_journal;

#[cfg(feature = "control-journal-anchor")]
mod control_journal_anchor;
#[cfg(feature = "control-journal-anchor")]
pub use control_journal_anchor::control_journal_anchor;

#[cfg(feature = "control-cart")]
mod control_cart;
#[cfg(feature = "control-cart")]
pub use control_cart::control_cart;

#[cfg(feature = "model-cache-freshness")]
mod model_cache_freshness;
#[cfg(feature = "model-cache-freshness")]
pub use model_cache_freshness::model_cache_freshness;

#[cfg(feature = "timestamp-deadline")]
mod timestamp_deadline;
#[cfg(feature = "timestamp-deadline")]
pub use timestamp_deadline::timestamp_deadline;

#[cfg(feature = "model-metadata-lookup")]
mod model_metadata_lookup;
#[cfg(feature = "model-metadata-lookup")]
pub use model_metadata_lookup::ModelMetadataLookupAbiError;
#[cfg(feature = "model-metadata-lookup")]
pub use model_metadata_lookup::model_metadata_lookup;

#[cfg(feature = "timestamp-validation")]
mod timestamp_validation;
#[cfg(feature = "timestamp-validation")]
pub use timestamp_validation::timestamp_validation;

#[cfg(feature = "timestamp-arithmetic")]
mod timestamp_arithmetic;
#[cfg(feature = "timestamp-arithmetic")]
pub use timestamp_arithmetic::timestamp_arithmetic;

#[cfg(feature = "timestamp-epoch")]
mod timestamp_epoch;
#[cfg(feature = "timestamp-epoch")]
pub use timestamp_epoch::timestamp_epoch;

#[cfg(feature = "timestamp-format")]
mod timestamp_format;
#[cfg(feature = "timestamp-format")]
pub use timestamp_format::timestamp_format;

#[cfg(feature = "timestamp-calendar")]
mod timestamp_calendar;
#[cfg(feature = "timestamp-calendar")]
pub use timestamp_calendar::timestamp_calendar;

#[cfg(feature = "joint-action-table-owner")]
mod joint_action_table_owner;
#[cfg(feature = "joint-action-table-owner")]
pub use joint_action_table_owner::joint_action_table_owner;

#[cfg(feature = "native-turn-capture-state")]
mod native_turn_capture_state;
#[cfg(feature = "native-turn-capture-state")]
pub use native_turn_capture_state::NativeTurnCaptureStateAbiError;
#[cfg(feature = "native-turn-capture-state")]
pub use native_turn_capture_state::native_turn_capture_state;

#[cfg(feature = "knowledge-support-normalize")]
mod knowledge_support_normalize;
#[cfg(feature = "knowledge-support-normalize")]
pub use knowledge_support_normalize::KnowledgeSupportNormalizeAbiError;
#[cfg(feature = "knowledge-support-normalize")]
pub use knowledge_support_normalize::knowledge_support_normalize;

#[cfg(feature = "memory-projection-digest")]
mod memory_projection_digest;
#[cfg(feature = "memory-projection-digest")]
pub use memory_projection_digest::memory_projection_digest;

#[cfg(feature = "memory-projection-canonicalize")]
mod memory_projection_canonicalize;
#[cfg(feature = "memory-projection-canonicalize")]
pub use memory_projection_canonicalize::MemoryProjectionCanonicalizeAbiError;
#[cfg(feature = "memory-projection-canonicalize")]
pub use memory_projection_canonicalize::memory_projection_canonicalize;

#[cfg(all(
    test,
    feature = "gaussian-pairwise-frame",
    target_os = "linux",
    target_arch = "x86_64"
))]
#[path = "owned_allocator_object_tests.rs"]
mod owned_allocator_object_tests;
