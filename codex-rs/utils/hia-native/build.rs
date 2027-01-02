include!("../../../hia/cargo_build.rs");
include!("../../../hia/cargo_fd_build.rs");
include!("../../../hia/cargo_sqlite_durable_session_v6.rs");
include!("../../../hia/cargo_sqlite_owned_resource_v7.rs");

// Keep the helper in every compiled build-script source closure. Cargo controls
// whether its checked archive is linked through the feature environment below.
mod gaussian_owned {
    include!("../../../hia/cargo_owned_build.rs");
}

mod gaussian_forecast_owned {
    include!("../../../hia/cargo_owned_build.rs");
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    if std::env::var_os("CARGO_FEATURE_NEURON_PHASE_BELIEF").is_some() {
        link_native("neuron_phase_belief");
        // link_native has admitted and captured these exact archive bytes.
        let out =
            std::path::PathBuf::from(std::env::var_os("OUT_DIR").ok_or_else(|| {
                std::io::Error::other("Cargo output directory OUT_DIR is not set")
            })?);
        let archive_path = out.join("libcodex_hia_neuron_phase_belief.a");
        let archive = std::fs::read(&archive_path).map_err(|error| {
            std::io::Error::new(
                error.kind(),
                format!(
                    "read admitted Phase archive {}: {error}",
                    archive_path.display()
                ),
            )
        })?;
        println!(
            "cargo:rustc-env=CODEX_HIA_PHASE_BELIEF_ARCHIVE_SHA256={}",
            hia_sha256(&archive)
        );
    }
    if std::env::var_os("CARGO_FEATURE_GAUSSIAN_PAIRWISE_FRAME").is_some() {
        gaussian_owned::link_owned_native("gaussian_pairwise_frame");
    }
    if std::env::var_os("CARGO_FEATURE_GAUSSIAN_PAIRWISE_FORECAST").is_some() {
        gaussian_forecast_owned::link_owned_native("gaussian_pairwise_forecast");
    }
    if std::env::var_os("CARGO_FEATURE_NATIVE_TURN_CAPTURE_STATE").is_some() {
        link_native("native_turn_capture_state");
    }
    if std::env::var_os("CARGO_FEATURE_JOINT_ACTION_TABLE_OWNER").is_some() {
        link_native("joint_action_table_owner");
    }
    if std::env::var_os("CARGO_FEATURE_TIMESTAMP_ARITHMETIC").is_some() {
        link_native("timestamp_arithmetic");
    }
    if std::env::var_os("CARGO_FEATURE_MODEL_METADATA_LOOKUP").is_some() {
        link_native("model_metadata_lookup");
    }
    if std::env::var_os("CARGO_FEATURE_TIMESTAMP_DEADLINE").is_some() {
        link_native("timestamp_deadline");
    }
    if std::env::var_os("CARGO_FEATURE_TIMESTAMP_VALIDATION").is_some() {
        link_native("timestamp_validation");
    }
    if std::env::var_os("CARGO_FEATURE_TIMESTAMP_EPOCH").is_some() {
        link_native("timestamp_epoch");
    }
    if std::env::var_os("CARGO_FEATURE_TIMESTAMP_FORMAT").is_some() {
        link_native("timestamp_format");
    }
    if std::env::var_os("CARGO_FEATURE_TIMESTAMP_CALENDAR").is_some() {
        link_native("timestamp_calendar");
    }
    if std::env::var_os("CARGO_FEATURE_MODEL_CACHE_FRESHNESS").is_some() {
        link_native("model_cache_freshness");
    }
    if std::env::var_os("CARGO_FEATURE_FLEET_LEASE").is_some() {
        link_native("fleet_lease");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_FINALIZE").is_some() {
        link_native("control_finalize");
    }
    if std::env::var_os("CARGO_FEATURE_FEDERATION_TERMINAL_PLAN").is_some() {
        link_native("federation_terminal_plan");
    }
    if std::env::var_os("CARGO_FEATURE_SQLITE_ERROR_CAPTURE").is_some() {
        admit_sqlite_durable_session_v6();
    }
    if std::env::var_os("CARGO_FEATURE_SQLITE_OWNED_RESOURCE_V7").is_some() {
        link_sqlite_owned_resource_v7();
    }
    if std::env::var_os("CARGO_FEATURE_INTUITION_CALIBRATED").is_some() {
        link_native("intuition_calibrated");
        link_native("intuition_admission");
    }
    if std::env::var_os("CARGO_FEATURE_INTUITION_ENCODING").is_some() {
        link_native("intuition_encoding");
    }
    if std::env::var_os("CARGO_FEATURE_INTUITION_PROFILE_ENCODING").is_some() {
        link_native("intuition_profile_encoding");
    }
    if std::env::var_os("CARGO_FEATURE_OBJECTIVE_TIMESTAMP").is_some() {
        link_native("objective_timestamp");
    }
    if std::env::var_os("CARGO_FEATURE_OBJECTIVE_COMPILE_PLAN").is_some() {
        link_native("objective_compile_plan");
    }
    if std::env::var_os("CARGO_FEATURE_ARTIFACT_LIFECYCLE").is_some() {
        link_native("artifact_lifecycle");
    }
    if std::env::var_os("CARGO_FEATURE_LEDGER_VALIDATION").is_some() {
        link_native("ledger_validation");
    }
    if std::env::var_os("CARGO_FEATURE_NDU_PREFERENCE").is_some() {
        link_native("ndu_preference");
    }
    if std::env::var_os("CARGO_FEATURE_NDU_AGGREGATION").is_some() {
        link_native("ndu_aggregation");
    }
    if std::env::var_os("CARGO_FEATURE_NDU_CANDIDATE_ADMISSION").is_some() {
        link_native("ndu_candidate_admission");
    }
    if std::env::var_os("CARGO_FEATURE_NDU_COEFFICIENT_PROFILE").is_some() {
        link_native("ndu_coefficient_profile");
    }
    if std::env::var_os("CARGO_FEATURE_COGNITIVE_REVALIDATION").is_some() {
        link_native("cognitive_revalidation");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_RECALL_DECISION").is_some() {
        link_native("memory_recall_decision");
    }
    if std::env::var_os("CARGO_FEATURE_PRODUCTION_AUTHORITY_VALIDATION").is_some() {
        link_native("production_authority_validation");
    }
    if std::env::var_os("CARGO_FEATURE_PRODUCTION_COGNITIVE_RECEIPT_VALIDATION").is_some() {
        link_native("production_cognitive_receipt_validation");
    }
    if std::env::var_os("CARGO_FEATURE_PRODUCTION_FINAL_USE_DISPATCH_BINDING").is_some() {
        link_native("production_final_use_dispatch_binding");
    }
    if std::env::var_os("CARGO_FEATURE_PRODUCTION_RECONCILIATION_BATCH").is_some() {
        link_native("production_reconciliation_batch");
    }
    if std::env::var_os("CARGO_FEATURE_PRODUCTION_LEASE_HEAD").is_some() {
        link_native("production_lease_head");
    }
    if std::env::var_os("CARGO_FEATURE_PRODUCTION_QUEUED_RECEIPT_BINDING").is_some() {
        link_native("production_queued_receipt_binding");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_COMPACT_REPLAY").is_some() {
        link_native("memory_compact_replay");
    }
    if std::env::var_os("CARGO_FEATURE_SQLITE_RECONCILE_TRANSACTION").is_some() {
        link_native("sqlite_reconcile_transaction");
    }
    if std::env::var_os("CARGO_FEATURE_TABULAR_GRID_LOOKUP").is_some() {
        link_native("tabular_grid_lookup");
    }
    if std::env::var_os("CARGO_FEATURE_COGNITIVE_LEARNED_ORDER").is_some() {
        link_native("cognitive_learned_order");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_ENGRAM_ACTIVE_CONFIDENCE").is_some() {
        link_native("memory_engram_active_confidence");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_ENGRAM_PATH_COMPARE").is_some() {
        link_native("memory_engram_path_compare");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_ENGRAM_RESOURCE_BUDGET").is_some() {
        link_native("memory_engram_resource_budget");
    }
    if std::env::var_os("CARGO_FEATURE_TABULAR_CELL_BOUNDS").is_some() {
        link_native("tabular_cell_bounds");
    }
    if std::env::var_os("CARGO_FEATURE_TABULAR_STATISTICS").is_some() {
        link_native("tabular_statistics");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_CANDIDATE_ADMISSION").is_some() {
        link_native("memory_candidate_admission");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_ENGRAM_EXPANSION").is_some() {
        link_native("memory_engram_expansion");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_ENGRAM_CONFIDENCE").is_some() {
        link_native("memory_engram_confidence");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_ENGRAM_SPARSE_SELECT").is_some() {
        link_native("memory_engram_sparse_select");
    }
    if std::env::var_os("CARGO_FEATURE_INTUITION_REQUEST_ADMISSION").is_some() {
        link_native("intuition_request_admission");
    }
    if std::env::var_os("CARGO_FEATURE_INTUITION_DISTRIBUTION").is_some() {
        link_native("intuition_distribution");
    }
    if std::env::var_os("CARGO_FEATURE_INTUITION_ASSIGNMENT").is_some() {
        link_native("intuition_assignment");
    }
    if std::env::var_os("CARGO_FEATURE_INTUITION_SELECTION").is_some() {
        link_native("intuition_selection");
    }
    if std::env::var_os("CARGO_FEATURE_PROMPT_PORTFOLIO_SELECTION").is_some() {
        link_native("prompt_portfolio_selection");
    }
    if std::env::var_os("CARGO_FEATURE_PROMPT_REQUEST_ADMISSION").is_some() {
        link_native("prompt_request_admission");
    }
    if std::env::var_os("CARGO_FEATURE_PROMPT_LOCAL_SHADOW").is_some() {
        link_native("prompt_local_shadow");
    }
    if std::env::var_os("CARGO_FEATURE_PROMPT_LOCAL_SHADOW_ENCODING").is_some() {
        link_native("prompt_local_shadow_encoding");
    }
    if std::env::var_os("CARGO_FEATURE_KNOWLEDGE_QUERY_RULES").is_some() {
        link_native("knowledge_query_rules");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_OUTPUT_PLAN").is_some() {
        link_native("neuron_output_plan");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_CALIBRATION_PROFILE").is_some() {
        link_native("neuron_calibration_profile");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_TICK_INPUT").is_some() {
        link_native("neuron_tick_input");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_F32_Q24").is_some() {
        link_native("neuron_f32_q24");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_F32LE_Q24").is_some() {
        link_native("neuron_f32le_q24");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_MULTIMODAL_AFFINE").is_some() {
        link_native("neuron_multimodal_affine");
    }
    if std::env::var_os("CARGO_FEATURE_BINARY64_AFFINE").is_some() {
        link_native("binary64_affine");
    }
    if std::env::var_os("CARGO_FEATURE_INFERENCE_ADMISSION").is_some() {
        link_native("inference_admission");
    }
    if std::env::var_os("CARGO_FEATURE_COMPACT_CAPACITY").is_some() {
        link_native("compact_capacity");
    }
    if std::env::var_os("CARGO_FEATURE_COMPACT_RETENTION").is_some() {
        link_native("compact_retention");
    }
    if std::env::var_os("CARGO_FEATURE_COMPACT_LOSS_ACCOUNTING").is_some() {
        link_native("compact_loss_accounting");
    }
    if std::env::var_os("CARGO_FEATURE_INFERENCE_JOURNAL_BUDGET").is_some() {
        link_native("inference_journal_budget");
    }
    if std::env::var_os("CARGO_FEATURE_NATIVE_RESERVE_ADMISSION").is_some() {
        link_native("native_reserve_admission");
    }
    if std::env::var_os("CARGO_FEATURE_NATIVE_DISPATCH_ADMISSION").is_some() {
        link_native("native_dispatch_admission");
    }
    if std::env::var_os("CARGO_FEATURE_NATIVE_EVENT_ADMISSION").is_some() {
        link_native("native_event_admission");
    }
    if std::env::var_os("CARGO_FEATURE_NATIVE_OBSERVATION_ADMISSION").is_some() {
        link_native("native_observation_admission");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_RUNTIME_CONFIG").is_some() {
        link_native("neuron_runtime_config");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_CALIBRATION").is_some() {
        link_native("neuron_calibration");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_INTERVAL_PLAN").is_some() {
        link_native("neuron_interval_plan");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_TEMPORAL_TRACE").is_some() {
        link_native("neuron_temporal_trace");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_TEMPORAL_CREDIT").is_some() {
        link_native("neuron_temporal_credit");
    }
    if std::env::var_os("CARGO_FEATURE_ARTIFACT_REGISTRY_DECISION").is_some() {
        link_native("artifact_registry_decision");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_PLASTICITY").is_some() {
        link_native("neuron_plasticity");
    }
    if std::env::var_os("CARGO_FEATURE_AGENT_RUN_TRANSITION").is_some() {
        link_native("agent_run_transition");
    }
    if std::env::var_os("CARGO_FEATURE_AGENT_RUN_START_CANCEL").is_some() {
        link_native("agent_run_start_cancel");
    }
    if std::env::var_os("CARGO_FEATURE_AGENT_RUN_CONTEXT").is_some() {
        link_native("agent_run_context");
    }
    if std::env::var_os("CARGO_FEATURE_EVENT_BUFFER_BATCH").is_some() {
        link_native("event_buffer_batch");
    }
    if std::env::var_os("CARGO_FEATURE_AGENTD_INTUITION_PARITY").is_some() {
        link_native("agentd_intuition_parity");
    }
    if std::env::var_os("CARGO_FEATURE_WORLD_MODEL_PROBABILITIES").is_some() {
        link_native("world_model_probabilities");
    }
    if std::env::var_os("CARGO_FEATURE_AGENT_RUN_DEADLINE").is_some() {
        link_native("agent_run_deadline");
    }
    if std::env::var_os("CARGO_FEATURE_WIRE_NEGOTIATION").is_some() {
        link_native("wire_negotiation");
    }
    if std::env::var_os("CARGO_FEATURE_WIRE_FRAME").is_some() {
        link_native("wire_frame");
    }
    if std::env::var_os("CARGO_FEATURE_TYPES_FIXED").is_some() {
        link_native("types_fixed");
    }
    if std::env::var_os("CARGO_FEATURE_TYPES_IDENTITY").is_some() {
        link_native("types_identity");
    }
    if std::env::var_os("CARGO_FEATURE_WIRE_DIGEST").is_some() {
        link_native("wire_digest");
    }
    if std::env::var_os("CARGO_FEATURE_OPERATIONS_LEASE_SNAPSHOT").is_some() {
        link_native("operations_lease_snapshot");
    }
    if std::env::var_os("CARGO_FEATURE_OPERATIONS_CLAIM_TRANSITION").is_some() {
        link_native("operations_claim_transition");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_OUTCOME_TRANSITION").is_some() {
        link_native("memory_outcome_transition");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_CLAIM_TRANSITION").is_some() {
        link_native("memory_claim_transition");
    }
    if std::env::var_os("CARGO_FEATURE_OPERATIONS_TERMINAL_TRANSITION").is_some() {
        link_native("operations_terminal_transition");
    }
    if std::env::var_os("CARGO_FEATURE_OPERATIONS_OWNER_HANDOFF").is_some() {
        link_native("operations_owner_handoff");
    }
    if std::env::var_os("CARGO_FEATURE_OBJECTIVE_FEASIBILITY").is_some() {
        link_native("objective_feasibility");
    }
    if std::env::var_os("CARGO_FEATURE_COGNITIVE_REVISION").is_some() {
        link_native("cognitive_revision");
    }
    if std::env::var_os("CARGO_FEATURE_COGNITIVE_RETRIEVAL_RANK").is_some() {
        link_native("cognitive_retrieval_rank");
    }
    if std::env::var_os("CARGO_FEATURE_CONTEXT_SELECTION").is_some() {
        link_native("context_selection");
    }
    if std::env::var_os("CARGO_FEATURE_CONTEXT_TEXT_FRAMING").is_some() {
        link_native("context_text_framing");
        link_native("utf8_stream");
    }
    if std::env::var_os("CARGO_FEATURE_CONTEXT_V1_SELECTION").is_some() {
        link_native("context_v1_selection");
    }
    if std::env::var_os("CARGO_FEATURE_COGNITIVE_CONTEXT_DELIVERY").is_some() {
        link_native("cognitive_context_delivery");
    }
    if std::env::var_os("CARGO_FEATURE_COGNITIVE_CONTEXT_LEASE").is_some() {
        link_native("cognitive_context_lease");
    }
    if std::env::var_os("CARGO_FEATURE_NDU_PARETO").is_some() {
        link_native("ndu_pareto");
    }
    if std::env::var_os("CARGO_FEATURE_NDU_SCALARIZATION").is_some() {
        link_native("ndu_scalarization");
    }
    if std::env::var_os("CARGO_FEATURE_NDU_RECURSIVE").is_some() {
        link_native("ndu_recursive");
    }
    if std::env::var_os("CARGO_FEATURE_NUMERIC_RESCALE").is_some() {
        link_native("numeric_rescale");
    }
    if std::env::var_os("CARGO_FEATURE_NEURON_SPARSE").is_some() {
        link_native("neuron_sparse");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_CELL_Q12").is_some() {
        link_native("memory_cell_q12_dot");
        link_native("memory_cell_q12_clip");
        link_native("memory_cell_q12_logits");
    }
    if std::env::var_os("CARGO_FEATURE_SUPERVISOR_RESTART").is_some() {
        link_native("supervisor_restart");
    }
    if std::env::var_os("CARGO_FEATURE_SUPERVISOR_LIFECYCLE").is_some() {
        link_native("supervisor_lifecycle");
    }
    if std::env::var_os("CARGO_FEATURE_APP_THREAD_STATUS").is_some() {
        link_native("app_thread_status");
    }
    if std::env::var_os("CARGO_FEATURE_EXEC_NOISE_FRAMING").is_some() {
        link_native("exec_noise_framing");
    }
    if std::env::var_os("CARGO_FEATURE_AUTOMATION_INTERVAL_MATH").is_some() {
        link_native("automation_interval_math");
    }
    if std::env::var_os("CARGO_FEATURE_FD_TRANSFER").is_some() {
        link_native_fd("fd_transfer");
    }
    if std::env::var_os("CARGO_FEATURE_FD_SYNC").is_some() {
        link_native_fd("fd_sync");
    }
    if std::env::var_os("CARGO_FEATURE_LEARNING_LEDGER_EVENT").is_some() {
        link_native("learning_ledger_event");
    }
    if std::env::var_os("CARGO_FEATURE_LEARNING_LEDGER_ENVELOPE").is_some() {
        link_native("learning_ledger_envelope");
    }
    if std::env::var_os("CARGO_FEATURE_LEARNING_LEDGER_APPEND").is_some() {
        link_native("learning_ledger_append");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_NDU_BINDING").is_some() {
        link_native("control_ndu_binding");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_PREPARE_PLAN").is_some() {
        link_native("control_prepare_plan");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_COLLECT_SNAPSHOT").is_some() {
        link_native("control_collect_snapshot");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_GRANT_REQUESTS").is_some() {
        link_native("control_grant_requests");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_STATE_APPLY").is_some() {
        link_native("control_state_apply");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_OWNER_SET_DIGEST").is_some() {
        link_native("control_owner_set_digest");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_GRANT_REQUEST_DIGEST").is_some() {
        link_native("control_grant_request_digest");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_PREPARED_PLAN_DIGEST").is_some() {
        link_native("control_prepared_plan_digest");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_NDU_EVALUATION_DIGEST").is_some() {
        link_native("control_ndu_evaluation_digest");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_SNAPSHOT_DIGEST").is_some() {
        link_native("control_snapshot_digest");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_PLAN_RECEIPT_DIGEST").is_some() {
        link_native("control_plan_receipt_digest");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_CANDIDATE_DIGEST").is_some() {
        link_native("control_candidate_digest");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_PLANNER_JOURNAL").is_some() {
        link_native("control_planner_journal");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_JOURNAL_ANCHOR").is_some() {
        link_native("control_journal_anchor");
    }
    if std::env::var_os("CARGO_FEATURE_CONTROL_CART").is_some() {
        link_native("control_cart");
    }
    if std::env::var_os("CARGO_FEATURE_PROMPT_LIFECYCLE_REVISION").is_some() {
        link_native("prompt_lifecycle_revision");
    }
    if std::env::var_os("CARGO_FEATURE_PROMPT_PORTFOLIO_STEP").is_some() {
        link_native("prompt_portfolio_step");
    }
    if std::env::var_os("CARGO_FEATURE_LEARNING_LEDGER_RETRIEVAL").is_some() {
        link_native("learning_ledger_retrieval");
    }
    if std::env::var_os("CARGO_FEATURE_ARG0_DISPATCH").is_some() {
        link_native("arg0_dispatch");
    }
    if std::env::var_os("CARGO_FEATURE_KNOWLEDGE_SUPPORT_NORMALIZE").is_some() {
        link_native("knowledge_support_normalize");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_PROJECTION_DIGEST").is_some() {
        link_native("memory_projection_digest");
    }
    if std::env::var_os("CARGO_FEATURE_MEMORY_PROJECTION_CANONICALIZE").is_some() {
        link_native("memory_projection_canonicalize");
    }
    Ok(())
}
