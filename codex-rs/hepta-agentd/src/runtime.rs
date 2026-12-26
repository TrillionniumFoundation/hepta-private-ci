use std::future::Future;
use std::sync::Arc;
use std::time::Duration;

use codex_app_server_client::RemoteAppServerClient;
use codex_app_server_client::RemoteAppServerConnectArgs;
use codex_app_server_client::RemoteAppServerEndpoint;
use codex_arg0::Arg0DispatchPaths;
use codex_hepta_automation::AutomationError;
use codex_hepta_automation::AutomationStore;
use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
use codex_hepta_memory::CognitiveRuntime;
use codex_hepta_memory::MemoryFederationHostProfile;
use codex_utils_absolute_path::AbsolutePathBuf;
use tokio::time::Instant;
use tokio::time::sleep;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

use crate::AgentdConfig;
use crate::AgentdControlServer;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdState;
use crate::CognitiveRetrievalMode;
use crate::RuntimeTasks;
use crate::app_runtime::run_app_server;
use crate::automation::spawn_automation_service;

#[cfg(unix)]
#[path = "runtime_cognitive_maintenance.rs"]
mod cognitive_maintenance;

#[path = "production_operation_reconciler.rs"]
mod production_operation_reconciler;

#[path = "memory_runtime_bootstrap.rs"]
mod memory_bootstrap;

#[cfg(target_os = "linux")]
#[path = "runtime_source_capture.rs"]
pub(crate) mod source_capture;

const EVENT_CAPACITY: usize = 128;
const GENERATION_POLL_INTERVAL: Duration = Duration::from_millis(50);
const APP_SERVER_PROBE_TIMEOUT: Duration = Duration::from_secs(2);
const RUN_DRAIN_POLL_INTERVAL: Duration = Duration::from_millis(50);
const RUN_DRAIN_GRACE: Duration = Duration::from_secs(5);
const RUN_RECONCILE_GRACE: Duration = Duration::from_secs(2);

const TASK_SHUTDOWN_GRACE: Duration = Duration::from_secs(3);

pub async fn run(config: AgentdConfig, arg0_paths: Arg0DispatchPaths) -> Result<(), AgentdError> {
    run_with_shutdown(config, arg0_paths, shutdown_signal()).await
}

/// Run the ordinary composition with an explicit embedded-host stop request.
/// Startup, readiness, generation fences and the existing drain sequence remain
/// unchanged. Completing the future requests shutdown; it grants no authority.
pub async fn run_with_shutdown(
    config: AgentdConfig,
    arg0_paths: Arg0DispatchPaths,
    shutdown: impl Future<Output = Result<(), AgentdError>> + Send,
) -> Result<(), AgentdError> {
    run_composed_with_shutdown(config, arg0_paths, shutdown, /*memory_bootstrap*/ None).await
}

async fn run_composed(
    config: AgentdConfig,
    arg0_paths: Arg0DispatchPaths,
    memory_bootstrap: Option<memory_bootstrap::MemoryRuntimeBootstrapV1>,
) -> Result<(), AgentdError> {
    run_composed_with_shutdown(config, arg0_paths, shutdown_signal(), memory_bootstrap).await
}

/// Run the explicit V4 checkpoint profile with the original provider-inclusive
/// snapshot admission and close barrier. The default run entry is unchanged.
pub async fn run_with_evidence_recovery_v4(config: AgentdConfig, arg0_paths: Arg0DispatchPaths) -> Result<(), AgentdError> {
    // Governance opens this same evidence lineage even without API/AuthBus flags.
    // Admit the independently approved image before any bootstrap owner opens.
    let recovered_evidence_store =
        crate::evidence_frontier_v4::load_evidence_recovery_for_config(&config)?
            .open(config.identity())
            .await?;
    let result =
        run_composed_with_admitted_store(
            config,
            arg0_paths,
            shutdown_signal(),
            /*memory_bootstrap*/ None,
            Some(recovered_evidence_store.clone()),
        )
            .await;
    // Preserve the original runtime error while closing the exact admitted
    // pool on every Result path, including fallible composition before tasks.
    // The inner runtime retains its original shutdown and clean-join barriers.
    recovered_evidence_store.close().await;
    result
}

async fn run_composed_with_shutdown(
    config: AgentdConfig,
    arg0_paths: Arg0DispatchPaths,
    shutdown: impl Future<Output = Result<(), AgentdError>> + Send,
    memory_bootstrap: Option<memory_bootstrap::MemoryRuntimeBootstrapV1>,
) -> Result<(), AgentdError> {
    run_composed_with_admitted_store(
        config,
        arg0_paths,
        shutdown,
        memory_bootstrap,
        /*recovered_evidence_store*/ None,
    )
    .await
}

async fn run_composed_with_admitted_store(
    mut config: AgentdConfig,
    arg0_paths: Arg0DispatchPaths,
    shutdown: impl Future<Output = Result<(), AgentdError>> + Send,
    mut memory_bootstrap: Option<memory_bootstrap::MemoryRuntimeBootstrapV1>,
    recovered_evidence_store: Option<codex_hepta_evidence::HeptaEvidenceStore>,
) -> Result<(), AgentdError> {
    config.require_intelligence_composition()?;
    #[cfg(target_os = "linux")]
    config.require_root_learning_assembled()?;
    let compaction_recovery = config.take_compaction_recovery_runtime();
    if let Some(recovery) = &compaction_recovery {
        recovery.require_configuration(&config)?;
    }
    let circuit_task_runtime = config.take_circuit_task_bootstrap()?;
    #[cfg(target_os = "linux")]
    let original_source_capture = config.take_original_source_capture()?;
    #[cfg(target_os = "linux")]
    let original_run_start_retention = config.take_original_run_start_retention();
    #[cfg(target_os = "linux")]
    let original_q24_outcome = config.take_original_q24_outcome_control();
    #[cfg(target_os = "linux")]
    let original_q24_completed_history = config.take_original_q24_completed_history();
    let sockets = config.take_socket_inputs();
    let production_operations = config.take_production_operations();
    #[cfg(target_os = "linux")]
    let notes_ui = config.take_original_notes_ui();
    #[cfg(target_os = "linux")]
    let notes_thread_tools = config.take_original_notes_thread_tools();
    #[cfg(target_os = "linux")]
    let paired_training_consumer = config.paired_training_consumer.take();
    #[cfg(target_os = "linux")]
    let desktop_thread_tools = config.take_original_desktop_thread_tools();
    #[cfg(target_os = "linux")]
    let app_server_model_tools = if desktop_thread_tools.is_some() {
        crate::app_runtime::AppServerModelToolProfile::OriginalDesktop
    } else if notes_thread_tools.is_some() {
        crate::app_runtime::AppServerModelToolProfile::OriginalNotes
    } else {
        crate::app_runtime::AppServerModelToolProfile::Standard
    };
    #[cfg(not(target_os = "linux"))]
    let app_server_model_tools = crate::app_runtime::AppServerModelToolProfile::Standard;
    let plasticity_bootstrap = config.take_plasticity_runtime_bootstrap();
    let source16d_plasticity_bootstrap = config.take_source16d_plasticity_runtime_bootstrap();
    let shared_terminal_runtime = config.take_shared_terminal_runtime();
    let cell_evidence_runtime = config.take_cell_evidence_runtime();
    let native_capture_process = config.take_native_capture_process();
    if native_capture_process.is_some() && circuit_task_runtime.is_some() {
        return Err(AgentdError::Invalid(
            "capture-only owner cannot share the Circuit task execution profile".into(),
        ));
    }
    #[cfg(not(unix))]
    if native_capture_process.is_some() {
        return Err(AgentdError::Invalid(
            "native capture process requires Unix peer credentials".into(),
        ));
    }
    let mut learning_iteration = config.take_learning_iteration_bootstrap();
    let circuit_learning_delivery = learning_iteration
        .as_mut()
        .and_then(crate::LearningIterationRuntimeBootstrapV1::take_circuit_delivery);
    #[cfg(target_os = "linux")]
    let resident_learning = config.take_root_resident_learning_delivery();
    #[cfg(target_os = "linux")]
    if resident_learning.is_some()
        && (learning_iteration.is_some() || circuit_task_runtime.is_none())
    {
        return Err(AgentdError::Invalid(
            "resident learning requires exclusive ordinary delivery".into(),
        ));
    }
    let terminal_learning = config.take_terminal_learning_bootstrap();
    let neuron_generation = config.take_neuron_generation_bootstrap();
    if let Some(learning) = &learning_iteration {
        let learning: &crate::LearningIterationRuntimeBootstrapV1 = learning;
        learning
            .require_proposal_owner(source16d_plasticity_bootstrap.is_some())
            .await?;
    }
    if circuit_learning_delivery.is_some() && circuit_task_runtime.is_none() {
        return Err(AgentdError::Invalid(
            "Circuit learning delivery requires the ordinary Circuit task profile".into(),
        ));
    }
    let trust_file = config
        .authbus_trust_file()
        .map(std::path::Path::to_path_buf);
    let evidence_trust_file = config
        .evidence_trust_file()
        .map(std::path::Path::to_path_buf);
    let evidence_recovery_frontier = config
        .evidence_recovery_frontier_files()
        .map(|(frontier, trust)| (frontier.to_path_buf(), trust.to_path_buf()));
    let automation_effect_host_file = config
        .automation_effect_host_file()
        .map(std::path::Path::to_path_buf);
    let objective_profile_file = config
        .objective_profile_file()
        .map(std::path::Path::to_path_buf);
    if objective_profile_file.is_some() && trust_file.is_none() {
        return Err(AgentdError::Invalid(
            "objective profile requires explicit AuthBus trust configuration".to_string(),
        ));
    }
    let checkpoint_file = config
        .authbus_checkpoint_file()
        .map(std::path::Path::to_path_buf);
    let dev_memory_owner_file = config
        .dev_memory_owner_file()
        .map(std::path::Path::to_path_buf);
    let ranker = config.cognitive_ranker();
    let mut production_writer_host = config.production_writer_host();
    let notes_objective = config.notes_objective();
    let desktop_objective = config.desktop_objective();
    let episodic_snapshot_import = config.take_episodic_snapshot_import();
    let app_server_model_tools = if config.original_notes_seed_only() {
        crate::app_runtime::AppServerModelToolProfile::NotesSeedOnly
    } else if episodic_snapshot_import.is_some() {
        crate::app_runtime::AppServerModelToolProfile::ExplicitContextOnly
    } else {
        app_server_model_tools
    };
    let native_memory_cell = config.native_memory_cell();
    let native_memory_registration = config.native_memory_registration();
    #[cfg(target_os = "linux")]
    let native_memory_process_host = config.native_memory_process_host();
    if native_memory_registration.is_some()
        && (production_writer_host.is_none() || objective_profile_file.is_none())
    {
        return Err(AgentdError::Invalid(
            "native memory registration requires Objective and recovered writer owners".to_string(),
        ));
    }
    let _native_memory_lifetime = native_memory_cell
        .as_ref()
        .map(|cell| cell.cancellation.clone().drop_guard());
    if production_operations.is_some() && production_writer_host.is_none() {
        return Err(AgentdError::Invalid(
            "production operations require an independently recovered production writer host"
                .to_string(),
        ));
    }
    if dev_memory_owner_file.is_some()
        && (cfg!(feature = "qualification-cognitive-write")
            || production_writer_host.is_some()
            || production_operations.is_some())
    {
        return Err(AgentdError::Invalid(
            "dev native Memory owner excludes other Memory mutation owners and qualification writes".to_string(),
        ));
    }
    #[cfg(not(unix))]
    if dev_memory_owner_file.is_some() {
        return Err(AgentdError::Invalid(
            "dev Memory owner requires Unix peer credentials".to_string(),
        ));
    }
    let retrieval_mode = config.cognitive_retrieval_mode();
    let retrieval_context = config.cognitive_retrieval_context();
    let retrieval_learning = config.cognitive_retrieval_learning();
    require_cognitive_retrieval_context_for_mode(retrieval_mode, retrieval_context.is_some())?;
    let intuition_policy_host = config.intuition_policy_host();
    let intelligence_product = config.intelligence_product_runner();
    let intelligence_invocation = config.intelligence_invocation_provider();
    let objective_input_owner = config.objective_input_owner();
    if notes_objective.is_some() && desktop_objective.is_some() {
        return Err(AgentdError::Invalid(
            "multiple finite Objective profiles selected".into(),
        ));
    }
    if (notes_objective.is_some() || desktop_objective.is_some())
        && (production_writer_host.is_none()
            || objective_profile_file.is_none()
            || intuition_policy_host.is_some()
            || intelligence_product.is_some()
            || intelligence_invocation.is_some()
            || neuron_generation.is_some())
    {
        return Err(AgentdError::Invalid(
            "finite Objective requires its original writer/profile without another canonical executor".into(),
        ));
    }
    if episodic_snapshot_import.is_some()
        && (notes_objective.is_some() || desktop_objective.is_some() || neuron_generation.is_some())
    {
        return Err(AgentdError::Invalid(
            "episodic import requires the ordinary Agentd execution profile".into(),
        ));
    }
    let memory_federation_host_profile = config.memory_federation_host_profile();
    let (identity, registry, writer_lock) = config.into_parts();
    let writer_lock = Arc::new(writer_lock);
    let federation_owner_layouts = registry
        .load()?
        .agents
        .into_values()
        .filter(|record| record.manifest.agent_id != identity.agent_id)
        .map(|record| record.layout)
        .collect::<Vec<_>>();
    let state = Arc::new(AgentdState::new(
        identity.clone(),
        registry,
        EVENT_CAPACITY,
    )?);
    state
        .cognitive_retrieval_mode
        .set(retrieval_mode)
        .map_err(|_| {
            AgentdError::Invalid("cognitive retrieval mode already attached".to_string())
        })?;
    if let Some(delivery) = &circuit_learning_delivery {
        let delivery: &crate::learning_iteration::CircuitLearningDeliveryRuntimeV1 = delivery;
        delivery.attach_sources(&state)?;
    }
    if let Some((owner, provider)) = circuit_task_runtime.as_ref() {
        state
            .circuit_task
            .set(owner.handle())
            .map_err(|_| AgentdError::Invalid("Circuit task handle already attached".into()))?;
        state
            .circuit_task_invocation
            .set(Arc::clone(provider))
            .map_err(|_| AgentdError::Invalid("Circuit task invocation already attached".into()))?;
    }
    #[cfg(target_os = "linux")]
    if let Some(producer) = original_q24_outcome {
        AgentdState::attach_original_q24_outcome_control(&state, producer)?;
    }
    #[cfg(target_os = "linux")]
    if let Some(completed) = original_q24_completed_history {
        AgentdState::attach_original_q24_completed_history(&state, completed)?;
    }
    if let Some(bootstrap) = &neuron_generation {
        bootstrap.attach(&state)?;
    }
    if let Some(notes) = notes_objective {
        state
            .notes_objective
            .set(notes)
            .map_err(|_| AgentdError::Invalid("Notes Objective already attached".into()))?;
    }
    if let Some(desktop) = desktop_objective {
        state
            .desktop_objective
            .set(desktop)
            .map_err(|_| AgentdError::Invalid("Desktop Objective already attached".into()))?;
    }
    if let Some(cell) = native_memory_cell.as_ref() {
        state
            .native_memory_cell
            .set(Arc::clone(cell))
            .map_err(|_| {
                AgentdError::Invalid("native memory owner already attached".to_string())
            })?;
    }
    let plasticity_runtime =
        crate::plasticity_runtime::compose_plasticity_runtime_v1(&state, plasticity_bootstrap)?;
    let source16d_plasticity_runtime =
        crate::plasticity_source16d_v1::runtime::compose_plasticity_runtime_v1(
            &state,
            source16d_plasticity_bootstrap,
        )?;
    if let Some(host) = intuition_policy_host {
        state.intuition_policy.set(host).map_err(|_| {
            AgentdError::Invalid("intuition policy host already attached".to_string())
        })?;
    }
    if let Some(ranker) = ranker {
        state
            .cognitive_ranker
            .set(ranker)
            .map_err(|_| AgentdError::Invalid("cognitive ranker already attached".to_string()))?;
    }
    if let Some(runner) = intelligence_product {
        state.intelligence_product.set(runner).map_err(|_| {
            AgentdError::Invalid("intelligence product runner already attached".to_string())
        })?;
    }
    if let Some(provider) = intelligence_invocation {
        state.intelligence_invocation.set(provider).map_err(|_| {
            AgentdError::Invalid("intelligence invocation provider already attached".to_string())
        })?;
    }
    if let Some(runner) = state.intelligence_product.get() {
        runner
            .telemetry()
            .set_provider_configured(state.intelligence_invocation.get().is_some());
    }
    if let Some(owner) = objective_input_owner {
        owner.require_identity(&identity)?;
        state.objective_input_owner.set(owner).map_err(|_| {
            AgentdError::Invalid("objective input owner already attached".to_string())
        })?;
    }
    if let Some(ingress) = episodic_snapshot_import {
        state
            .episodic_snapshot_import
            .set(ingress)
            .map_err(|_| AgentdError::Invalid("episodic import owner already attached".into()))?;
    }
    if let Some(current) = retrieval_context {
        state
            .cognitive_retrieval_context
            .set(current)
            .map_err(|_| {
                AgentdError::Invalid("cognitive retrieval context already attached".to_string())
            })?;
    }
    if let Some(sink) = retrieval_learning {
        state.cognitive_retrieval_learning.set(sink).map_err(|_| {
            AgentdError::Invalid("cognitive retrieval learning sink already attached".to_string())
        })?;
    }
    match (trust_file, checkpoint_file) {
        (Some(trust), Some(checkpoint)) => {
            state.refresh_generation()?;
            let host = match recovered_evidence_store.as_ref() {
                Some(store) => {
                    crate::authbus_ingress::TextIngress::open_with_admitted_store(
                        &identity,
                        trust,
                        checkpoint,
                        store.clone(),
                    )
                    .await?
                }
                None => {
                    crate::authbus_ingress::TextIngress::open(&identity, trust, checkpoint).await?
                }
            };
            state.refresh_generation()?;
            state
                .authbus
                .set(Arc::new(host))
                .map_err(|_| AgentdError::Protocol("AuthBus host already attached".to_string()))?;
        }
        (None, None) => {}
        _ => {
            return Err(AgentdError::Invalid(
                "AuthBus trust and external replay checkpoint must be configured together"
                    .to_string(),
            ));
        }
    }
    if let Some(path) = evidence_trust_file {
        state.refresh_generation()?;
        let host = match recovered_evidence_store.as_ref() {
            Some(store) => {
                crate::evidence_host::EvidenceHost::from_admitted_store(
                    &identity,
                    path,
                    store.clone(),
                )?
            }
            None => {
                crate::evidence_host::EvidenceHost::open(
                    &identity,
                    path,
                    evidence_recovery_frontier,
                )
                .await?
            }
        };
        state.refresh_generation()?;
        state.evidence.set(Arc::new(host)).map_err(|_| {
            AgentdError::Protocol("kernel evidence host already attached".to_string())
        })?;
    } else if evidence_recovery_frontier.is_some() && recovered_evidence_store.is_none() {
        return Err(AgentdError::Invalid(
            "kernel evidence recovery frontier requires --evidence-trust-file".to_string(),
        ));
    }
    if let Some(path) = objective_profile_file {
        state.refresh_generation()?;
        let host = crate::objective_runtime::ObjectiveRuntimeHost::open(&identity, &path)?;
        #[cfg(target_os = "linux")]
        let host = match original_run_start_retention {
            Some(retained) => host.with_original_run_start_retention(retained)?,
            None => host,
        };
        let host = Arc::new(host);
        let current_generation = state.current_generation()?;
        host.reconcile(
            &state,
            current_generation,
            crate::authbus_ingress::now_ms()?,
        )?;
        state
            .objective_runtime
            .set(host)
            .map_err(|_| AgentdError::Protocol("objective runtime already attached".to_string()))?;
        state.refresh_generation()?;
    }
    #[cfg(unix)]
    let dev_runtime = if let Some(path) = dev_memory_owner_file {
        let host = Arc::new(crate::dev_native_record_host::DevNativeRecordHostV1::open(&state, &path)
            .await.map_err(|_| AgentdError::Protocol(
                "dev Memory owner bootstrap did not confirm; operator reconciliation is required".to_string()))?);
        let runtime = host.cognitive_runtime();
        state.dev_native_record_host.set(host).map_err(|_| {
            AgentdError::Protocol("dev native record host already attached".to_string())
        })?;
        Some(runtime)
    } else {
        None
    };
    #[cfg(not(unix))]
    let dev_runtime: Option<CognitiveRuntime> = None;
    let cognitive_runtime = match (dev_runtime, production_writer_host.as_ref()) {
        (Some(runtime), None) => runtime,
        (Some(_), Some(_)) => {
            return Err(AgentdError::Invalid(
                "conflicting dev Memory mutation owners".to_string(),
            ));
        }
        (None, Some(host)) => {
            state.refresh_generation()?;
            let runtime = host.cognitive_runtime();
            state.refresh_generation()?;
            runtime
        }
        (None, None) => {
            let cognitive_layout = identity.layout.clone();
            open_cognitive_runtime_after_generation_fence(&state, || async move {
                CognitiveStore::open(&cognitive_layout).await
            })
            .await?
        }
    };
    // Both profiles require the critical cognitive owner for readiness.
    // Reject before binding sockets instead of waiting for a readiness state
    // the daemon cannot reach without that owner.
    let cognitive_runtime = require_cognitive_runtime_for_profile(cognitive_runtime)?;
    if let Some(store) = cognitive_runtime.available_store() {
        state.attach_cognitive_store(Arc::clone(store))?;
    }
    let production_operations = match production_operations {
        Some(operations) => {
            let recovered_host = production_writer_host.as_ref().ok_or_else(|| {
                AgentdError::Protocol(
                    "production operations require the recovered writer owner".to_string(),
                )
            })?;
            let (host, interval) = operations.attach(Arc::clone(recovered_host)).await?;
            if let Some(notes) = state.notes_objective.get() {
                notes.validate_host(&host)?;
            }
            if let Some(desktop) = state.desktop_objective.get() {
                desktop.validate_host(&host)?;
            }
            state.attach_production_operations(Arc::clone(&host))?;
            production_writer_host = Some(Arc::clone(&host));
            Some((host, interval))
        }
        None if state.notes_objective.get().is_some()
            || state.desktop_objective.get().is_some() =>
        {
            let host = production_writer_host.as_ref().ok_or_else(|| {
                AgentdError::Protocol(
                    "finite Objective requires its precomposed original owner".into(),
                )
            })?;
            if let Some(notes) = state.notes_objective.get() {
                notes.validate_host(host)?;
            }
            if let Some(desktop) = state.desktop_objective.get() {
                desktop.validate_host(host)?;
            }
            state.attach_production_operations(Arc::clone(host))?;
            Some((Arc::clone(host), GENERATION_POLL_INTERVAL))
        }
        None => None,
    };
    let compaction_recovery = match compaction_recovery {
        Some(recovery) => {
            let writer = production_writer_host.as_ref().ok_or_else(|| {
                AgentdError::Protocol(
                    "compaction recovery lost its recovered writer owner".to_string(),
                )
            })?;
            Some(recovery.attach(&identity, Arc::clone(writer))?)
        }
        None => None,
    };
    let cognitive_runtime = attach_federation_after_generation_fence(
        &state,
        cognitive_runtime,
        federation_owner_layouts,
        memory_federation_host_profile,
    )
    .await?;
    #[cfg(unix)]
    cognitive_maintenance::maintain_once(&state, &cognitive_runtime).await?;
    let automation_layout = identity.layout.clone();
    let automation_store = open_automation_store_after_generation_fence(&state, || async move {
        AutomationStore::open(&automation_layout).await
    })
    .await?;
    if let Some(store) = automation_store.as_ref() {
        state.attach_automation_store(store.clone())?;
        if let Some(host) = state.objective_runtime.get() {
            for source in state.circuit_learning_sources() {
                host.reconcile_learning_outbox(store, Some(source), &state)
                    .await?;
            }
        }
    }
    if let Some(path) = automation_effect_host_file {
        state.refresh_generation()?;
        let host =
            crate::automation_effect_host::AgentdAutomationEffectHost::open(&identity, &path)?;
        state.refresh_generation()?;
        state.attach_automation_effect_host(Arc::new(host))?;
    }
    if let Some(owner) = &compaction_recovery {
        owner.reconcile_once(state.as_ref()).await?;
    }
    if let Some(bootstrap) = memory_bootstrap.as_mut() {
        // Restore cannot reuse a selected cache without current source, trust,
        // citation, fleet and registry checks. No control or app task exists yet.
        bootstrap.preflight(&state).await?;
    }
    state.mark_runtime_prerequisites_ready()?;
    let cancellation = CancellationToken::new();
    let memory_ready = memory_bootstrap::startup_readiness_gate_v1();
    let _native_memory_registration_lifetime = native_memory_registration
        .as_ref()
        .map(|registration| {
            let writer = production_writer_host.as_ref().ok_or_else(|| {
                AgentdError::Invalid("native memory recovered writer is unavailable".to_string())
            })?;
            registration
                .attach(&state, Arc::clone(writer), &cancellation)
                .map_err(|error| AgentdError::Protocol(error.to_string()))
        })
        .transpose()?;
    let native_memory_factory = native_memory_registration
        .as_ref()
        .map(|registration| {
            registration
                .lifecycle()
                .map_err(|error| AgentdError::Protocol(error.to_string()))
        })
        .transpose()?;
    if let Some(factory) = native_memory_factory.as_ref() {
        state
            .native_memory_factory
            .set(Arc::clone(factory))
            .map_err(|_| {
                AgentdError::Protocol("native Memory factory already attached".to_string())
            })?;
    }
    #[cfg(target_os = "linux")]
    let native_memory_control = native_memory_process_host
        .map(|host| {
            crate::native_memory_host_control::NativeMemoryProcessControl::bind(
                host,
                cancellation.clone(),
            )
        })
        .transpose()?;
    let (control, app_server_socket) = match sockets {
        crate::config::AgentdSocketInputs::Bind => (
            AgentdControlServer::bind(
                identity.control_socket.clone(),
                Arc::clone(&state),
                cancellation.clone(),
            )
            .await?,
            crate::app_runtime::AppServerSocket::Bind,
        ),
        #[cfg(target_os = "linux")]
        crate::config::AgentdSocketInputs::RootBound {
            control,
            app_server,
        } => (
            AgentdControlServer::from_root_bound(
                control,
                identity.control_socket.clone(),
                Arc::clone(&state),
                cancellation.clone(),
            )?,
            crate::app_runtime::AppServerSocket::RootBound(app_server),
        ),
    };
    // The single task host owns cancellation and joining on every exit path.
    // All fallible owner opens and control binding above precede task startup.
    #[cfg(target_os = "linux")]
    let mut control = control;
    #[cfg(target_os = "linux")]
    let original_control_join = original_source_capture
        .as_ref()
        .map(|_| control.original_source_capture_join())
        .transpose()?;
    let mut tasks = RuntimeTasks::new(cancellation.clone(), TASK_SHUTDOWN_GRACE)?;
    let app_completion = state.app_server_drain_handle();
    let startup: Result<(), AgentdError> = async {
        if let Some(mut bootstrap) = memory_bootstrap {
            // The memory factory remains gated while any startup registration
            // can still fail. Its already-queued requests cannot run early.
            bootstrap.preflight(&state).await?;
            bootstrap.attach(&mut tasks, memory_ready.clone())?;
        }
        #[cfg(target_os = "linux")]
        if let Some(control) = native_memory_control {
            tasks.spawn_required("native-memory-current-control", control.run())?;
        }
        if let Some((owner, _)) = circuit_task_runtime {
            tasks.spawn_required_with_drain(
                "circuit-task-owner",
                owner.run(Arc::clone(&state), cancellation.clone()),
            )?;
        }
        if let Some(factory) = native_memory_factory.as_ref() {
            tasks.spawn_required(
                "native-memory-factory",
                factory.prepare_worker(cancellation.clone())?,
            )?;
        }
        if let Some(cell) = native_memory_cell.as_ref() {
            tasks.spawn_required(
                "native-memory-owner",
                cell.lifecycle.prepare_worker(cancellation.clone())?,
            )?;
        }
        if let Some((host, interval)) = production_operations {
            tasks.spawn_required(
                "production-operation-reconciler",
                run_production_operation_reconciler(host, interval, cancellation.clone()),
            )?;
        }
        if let Some(owner) = compaction_recovery {
            tasks.spawn_required(
                "compaction-metadata-recovery",
                owner.run(
                    Arc::clone(&state),
                    cancellation.clone(),
                    Arc::clone(&writer_lock),
                ),
            )?;
        }
        tasks.spawn_required("control-server", control.run())?;
        #[cfg(target_os = "linux")]
        if let Some(consumer) = paired_training_consumer {
            tasks.spawn_required(
                "paired-original-material-consumer",
                consumer.run(cancellation.clone()),
            )?;
        }
        #[cfg(target_os = "linux")]
        if let Some(ui) = notes_ui {
            tasks.spawn_required("notes-literal-ui", ui.run(cancellation.clone()))?;
        }
        #[cfg(target_os = "linux")]
        if let Some(tools) = notes_thread_tools {
            tasks.spawn_required(
                "notes-original-thread-tools",
                tools.run(Arc::clone(&state), cancellation.clone()),
            )?;
        }
        #[cfg(target_os = "linux")]
        if let Some(tools) = desktop_thread_tools {
            tasks.spawn_required(
                "desktop-original-thread-tools",
                tools.run(Arc::clone(&state), cancellation.clone()),
            )?;
        }
        #[cfg(unix)]
        if cognitive_runtime.has_federation() {
            tasks.spawn_required(
                "cognitive-federation-maintenance",
                cognitive_maintenance::run(
                    Arc::clone(&state),
                    cognitive_runtime.clone(),
                    cancellation.clone(),
                ),
            )?;
        }
        let app_identity = identity.clone();
        let app_state = Arc::clone(&state);
        let app_drain = state.app_server_drain_handle();
        let app_lifetime = cancellation.clone();
        tasks.spawn_required("codex-app-server", async move {
            let app = run_app_server(
                app_identity,
                arg0_paths,
                cognitive_runtime,
                app_state,
                production_writer_host,
                app_server_socket,
                app_server_model_tools,
            );
            tokio::pin!(app);
            tokio::select! {
                outcome = &mut app => outcome,
                () = app_lifetime.cancelled() => {
                    app_drain.request_drain();
                    app.await
                }
            }
            .map_err(AgentdError::from)?;
            if app_drain.drained() && app_drain.running_turns() == 0 {
                // A completed drain is not an unexpected required-service exit.
                // Keep control and durable reconcilers alive so Supervisor can
                // observe the acknowledgement before its explicit stop signal.
                app_lifetime.cancelled().await;
            }
            Ok(())
        })?;
        tasks.spawn_required(
            "generation-monitor",
            monitor_runtime(Arc::clone(&state), cancellation.clone()),
        )?;
        tasks.spawn_required(
            "authbus-relay",
            crate::authbus_dispatch::run(Arc::clone(&state), cancellation.clone()),
        )?;
        if let Some(owner) = plasticity_runtime {
            tasks.spawn_required(
                "plasticity-owner",
                owner.run(
                    Arc::clone(&state),
                    cancellation.clone(),
                    Arc::clone(&writer_lock),
                ),
            )?;
        }
        if let Some(owner) = source16d_plasticity_runtime {
            let source16d_state = Arc::clone(&state);
            let source16d_cancellation = cancellation.clone();
            let source16d_writer_lock = Arc::clone(&writer_lock);
            tasks.spawn_required_with_drain("source16d-plasticity-owner", async move {
                let _writer_lock = source16d_writer_lock;
                owner.run(source16d_state, source16d_cancellation).await
            })?;
        }
        if let Some(owner) = learning_iteration {
            tasks.spawn_required(
                "learning-iteration-owner",
                owner.run(Arc::clone(&state), cancellation.clone()),
            )?;
        }
        if let Some(delivery) = circuit_learning_delivery {
            let store = automation_store.clone().ok_or_else(|| {
                AgentdError::Invalid(
                    "Circuit learning requires its original AutomationStore".into(),
                )
            })?;
            tasks.spawn_required(
                "circuit-learning-delivery",
                delivery.run(store, Arc::clone(&state), cancellation.clone()),
            )?;
        }
        #[cfg(target_os = "linux")]
        if let Some(delivery) = resident_learning {
            if state.objective_runtime.get().is_none() {
                return Err(AgentdError::Invalid(
                    "resident learning requires its original Objective owner".into(),
                ));
            }
            let store = automation_store.clone().ok_or_else(|| {
                AgentdError::Invalid(
                    "resident learning requires its original AutomationStore".into(),
                )
            })?;
            tasks.spawn_required(
                "root-resident-learning-delivery",
                crate::AgentdRootResidentDeliveryV3::run_original_resident_delivery(
                    delivery,
                    store,
                    Arc::clone(&state),
                    cancellation.clone(),
                ),
            )?;
        }
        if let Some(owner) = terminal_learning {
            tasks.spawn_required_with_drain(
                "terminal-learning-owner",
                owner.run(Arc::clone(&state), cancellation.clone()),
            )?;
        }
        if let Some(bootstrap) = neuron_generation {
            crate::neuron_generation_service::spawn_neuron_generation_service(
                &mut tasks,
                bootstrap,
                Arc::clone(&state),
                cancellation.clone(),
            )?;
        }
        if let Some(owner) = shared_terminal_runtime {
            tasks.spawn_required(
                "shared-terminal-owner",
                owner.run(Arc::clone(&state), cancellation.clone()),
            )?;
        }
        if let Some(owner) = cell_evidence_runtime {
            tasks.spawn_required(
                "cell-evidence-owner",
                owner.run(Arc::clone(&state), cancellation.clone()),
            )?;
        }
        #[cfg(unix)]
        if let Some(owner) = native_capture_process {
            let server = crate::native_capture_process_server::NativeCaptureProcessServerV1::bind(
                owner,
                Arc::clone(&state),
                cancellation.clone(),
            )
            .await?;
            tasks.spawn_required("native-capture-owner", server.run())?;
        }
        spawn_automation_service(
            &mut tasks,
            automation_store,
            Arc::clone(&state),
            identity,
            cancellation.clone(),
        )
        .await?;
        // Startup registrations must all succeed before the selected Memory
        // service becomes ready. A failed final fence uses the same joined
        // startup cleanup as any earlier task-registration failure.
        state.refresh_generation()?;
        Ok(())
    }
    .await;
    if let Err(error) = startup {
        if let Some(factory) = native_memory_factory.as_ref() {
            factory.begin_shutdown();
        }
        if let Some(cell) = native_memory_cell.as_ref() {
            cell.lifecycle.begin_shutdown();
        }
        tasks.shutdown().await;
        if let Some(cell) = native_memory_cell.as_ref() {
            // Preserve the startup error while retaining any unresolved jobs.
            let _ = cell.confirm_shutdown();
        }
        if let Some(factory) = native_memory_factory.as_ref() {
            // Keep the original startup error, never manufacture an owner ack.
            let _ = factory.require_shutdown_acknowledged();
        }
        if !app_completion.completed() {
            return Err(AgentdError::Protocol(format!(
                "embedded App Server cleanup did not complete after startup failure; clean handoff unavailable; original startup error: {error}"
            )));
        }
        return Err(error);
    }
    // This readiness token is independent of shutdown and releases only
    // after every startup registration and the final generation fence.
    memory_ready.cancel();
    #[cfg(target_os = "linux")]
    let mut source_handoff = None;
    let outcome = async {
        #[cfg(target_os = "linux")]
        if let Some((capture, close)) = original_source_capture {
            let joined = original_control_join.ok_or_else(|| {
                AgentdError::Protocol("original Source capture lost its control join".into())
            })?;
            let drained = source_capture::run_until_original_source_drain(
                &mut tasks, state, shutdown, joined,
            )
            .await?;
            // Keep the actual drain receipt until the common native owner and
            // App Server acknowledgements below have also succeeded.
            source_handoff = Some((capture, close, drained));
            return Ok(());
        }
        tasks
            .run_until(async move {
                shutdown.await?;
                // Keep control and owner reconciliation alive throughout drain.
                drain_runtime(state).await
            })
            .await
    }
    .await;
    // Also join on a pre-drain handoff error. shutdown is idempotent after
    // run_until and does not manufacture an owner acknowledgement.
    tasks.shutdown().await;
    // RuntimeTasks may abort a non-retiring task after its grace period. Such
    // an abort is not this owner's acknowledgement, even if the host says Ok.
    let native_shutdown = native_memory_cell
        .as_ref()
        .map_or(Ok(()), |cell| cell.confirm_shutdown());
    let factory_shutdown = native_memory_factory
        .as_ref()
        .map_or(Ok(()), |factory| factory.require_shutdown_acknowledged());
    let result = outcome.and(native_shutdown).and(factory_shutdown);
    if !app_completion.completed() {
        return Err(AgentdError::Protocol(format!(
            "embedded App Server shutdown did not join all owned tasks; clean handoff unavailable; original runtime result: {result:?}"
        )));
    }
    result?;
    #[cfg(target_os = "linux")]
    if let Some((capture, close, drained)) = source_handoff {
        let closed = close.close_after_drain(drained)?;
        return capture.capture_after_close(closed).await;
    }
    Ok(())
}

fn require_cognitive_retrieval_context_for_mode(
    mode: CognitiveRetrievalMode,
    configured: bool,
) -> Result<(), AgentdError> {
    match (mode, configured) {
        (CognitiveRetrievalMode::Compatibility, false)
        | (
            CognitiveRetrievalMode::Shadow
            | CognitiveRetrievalMode::Canary
            | CognitiveRetrievalMode::HnmfRequired,
            true,
        ) => Ok(()),
        (CognitiveRetrievalMode::Compatibility, true) => Err(AgentdError::Invalid(
            "compatibility retrieval profile forbids an HNMF current context; select HnmfRequired explicitly"
                .to_string(),
        )),
        (CognitiveRetrievalMode::Shadow, false) => Err(AgentdError::Invalid(
            "shadow retrieval profile requires a current authenticated retrieval context".to_string(),
        )),
        (CognitiveRetrievalMode::Canary, false) => Err(AgentdError::Invalid(
            "canary retrieval profile requires a current authenticated retrieval context".to_string(),
        )),
        (CognitiveRetrievalMode::HnmfRequired, false) => Err(AgentdError::Invalid(
            "HNMF-required retrieval profile requires a current authenticated retrieval context"
                .to_string(),
        )),
    }
}

#[cfg(feature = "production-cognitive-write")]
fn require_cognitive_runtime_for_profile(
    runtime: CognitiveRuntime,
) -> Result<CognitiveRuntime, AgentdError> {
    if runtime.available_store().is_some() {
        Ok(runtime)
    } else {
        Err(AgentdError::CognitiveWriteRuntimeUnavailable)
    }
}

#[cfg(not(feature = "production-cognitive-write"))]
fn require_cognitive_runtime_for_profile(
    runtime: CognitiveRuntime,
) -> Result<CognitiveRuntime, AgentdError> {
    if runtime.available_store().is_some() {
        Ok(runtime)
    } else {
        Err(AgentdError::Protocol(
            "critical cognitive owner unavailable".to_string(),
        ))
    }
}

async fn open_automation_store_after_generation_fence<Open, OpenFuture>(
    state: &AgentdState,
    open: Open,
) -> Result<Option<AutomationStore>, AgentdError>
where
    Open: FnOnce() -> OpenFuture,
    OpenFuture: Future<Output = Result<AutomationStore, codex_hepta_automation::AutomationError>>,
{
    state.refresh_generation()?;
    let opened = open().await;
    state.refresh_generation()?;
    match opened {
        Ok(store) => Ok(Some(store)),
        Err(AutomationError::Unavailable | AutomationError::Corrupt) => Ok(None),
        Err(error) => Err(error.into()),
    }
}

async fn attach_federation_after_generation_fence(
    state: &AgentdState,
    runtime: CognitiveRuntime,
    owner_layouts: Vec<codex_hepta_paths::HeptaAgentLayout>,
    host_profile: MemoryFederationHostProfile,
) -> Result<CognitiveRuntime, AgentdError> {
    if runtime.available_store().is_none() || owner_layouts.is_empty() {
        return Ok(runtime);
    }
    state.refresh_generation()?;
    let runtime = runtime.with_federation_sources_profile(
        state.identity().agent_id.clone(),
        owner_layouts,
        host_profile,
    );
    // Physical federation reads rediscover current grants. Fence the fleet
    // generation on both sides of composition without freezing a reader set.
    state.refresh_generation()?;
    Ok(runtime)
}

async fn open_cognitive_runtime_after_generation_fence<Open, OpenFuture>(
    state: &AgentdState,
    open: Open,
) -> Result<CognitiveRuntime, AgentdError>
where
    Open: FnOnce() -> OpenFuture,
    OpenFuture: Future<Output = Result<CognitiveStore, codex_hepta_memory::CognitiveStoreError>>,
{
    state.refresh_generation()?;
    let cognitive_runtime = CognitiveRuntime::from_open_result(open().await);
    // Opening and migrating the store is bounded durable work. Fence again
    // before binding control or starting App Server so a generation change
    // concurrent with that work cannot reach a serving runtime.
    state.refresh_generation()?;
    Ok(cognitive_runtime)
}

enum OperationReconcileProfile {
    Full,
    Notes(crate::AgentdNotesObjectiveConfig),
}

pub(crate) async fn run_production_operation_reconciler(
    host: Arc<crate::AgentdProductionWriterHost>,
    interval: Duration,
    cancellation: CancellationToken,
) -> Result<(), AgentdError> {
    run_operation_reconciler(
        host,
        OperationReconcileProfile::Full,
        interval,
        cancellation,
    )
    .await
}

pub(crate) async fn run_notes_operation_reconciler(
    host: Arc<crate::AgentdProductionWriterHost>,
    notes: crate::AgentdNotesObjectiveConfig,
    interval: Duration,
    cancellation: CancellationToken,
) -> Result<(), AgentdError> {
    notes.validate_host(&host)?;
    run_operation_reconciler(
        host,
        OperationReconcileProfile::Notes(notes),
        interval,
        cancellation,
    )
    .await
}

async fn run_operation_reconciler(
    host: Arc<crate::AgentdProductionWriterHost>,
    profile: OperationReconcileProfile,
    interval: Duration,
    cancellation: CancellationToken,
) -> Result<(), AgentdError> {
    // Preserve the original fixed-destination/full discovery boundary while
    // keeping current proof renewal and observer-only recovery independent.
    // A blocked external issuer cannot stop observation of an unknown effect.
    match profile {
        OperationReconcileProfile::Full => {
            production_operation_reconciler::run(host, interval, cancellation).await
        }
        OperationReconcileProfile::Notes(notes) => {
            let destination = notes.target.destination_id();
            production_operation_reconciler::run_for_destination(
                host,
                &destination,
                interval,
                cancellation,
            )
            .await
        }
    }
}

pub(crate) async fn monitor_runtime(
    state: Arc<AgentdState>,
    cancellation: CancellationToken,
) -> Result<(), AgentdError> {
    let mut app_server_ready = false;
    loop {
        if state.is_fenced()? {
            return Err(AgentdError::GenerationFenced(
                "agentd runtime was fenced by an owner or generation violation".to_string(),
            ));
        }
        let observation = tokio::select! {
            biased;
            () = cancellation.cancelled() => return Ok(()),
            observation = state.refresh_generation_async() => observation,
        };
        if let Err(error) = observation {
            state.mark_fenced();
            return Err(error);
        }
        state.expire_run_deadlines()?;
        if !app_server_ready {
            let observation = tokio::select! {
                () = cancellation.cancelled() => return Ok(()),
                observation = probe_app_server(state.identity()) => observation,
            };
            match observation {
                Ok(()) => {
                    state.mark_app_server_ready()?;
                    if let Some(host) = state.objective_runtime.get() {
                        host.reconcile(
                            &state,
                            state.current_generation()?,
                            crate::authbus_ingress::now_ms()?,
                        )?;
                    }
                    app_server_ready = true;
                }
                Err(error @ AgentdError::GenerationFenced(_)) => {
                    state.mark_fenced();
                    return Err(error);
                }
                Err(_not_ready) => {}
            }
        }
        if app_server_ready && let Some(host) = state.objective_runtime.get() {
            host.reconcile_notes(&state).await?;
        }
        tokio::select! {
            () = cancellation.cancelled() => return Ok(()),
            () = tokio::time::sleep(GENERATION_POLL_INTERVAL) => {}
        }
    }
}

async fn probe_app_server(identity: &AgentdIdentity) -> Result<(), AgentdError> {
    let socket_path = AbsolutePathBuf::from_absolute_path(&identity.app_server_socket)?;
    let expected_home = AbsolutePathBuf::from_absolute_path_checked(&identity.home_root)?;
    let client = timeout(
        APP_SERVER_PROBE_TIMEOUT,
        RemoteAppServerClient::connect(RemoteAppServerConnectArgs {
            endpoint: RemoteAppServerEndpoint::UnixSocket { socket_path },
            client_name: "hepta-agentd-readiness".to_string(),
            client_version: env!("CARGO_PKG_VERSION").to_string(),
            experimental_api: false,
            mcp_server_openai_form_elicitation: false,
            opt_out_notification_methods: Vec::new(),
            channel_capacity: 8,
        }),
    )
    .await
    .map_err(|_| AgentdError::Protocol("App Server readiness probe timed out".to_string()))??;
    let expected_home = expected_home.to_string_lossy();
    if client.codex_home() != Some(expected_home.as_ref()) {
        let actual = client.codex_home().unwrap_or("<missing>").to_string();
        let _ = client.shutdown().await;
        return Err(AgentdError::GenerationFenced(format!(
            "App Server home {actual} does not match agent home {expected_home}"
        )));
    }
    client.shutdown().await?;
    Ok(())
}

pub(crate) async fn drain_runtime(state: Arc<AgentdState>) -> Result<(), AgentdError> {
    state.mark_draining()?;
    let native_memory = state.native_memory_cell.get();
    let native_factory = state.native_memory_factory.get();
    if let Some(factory) = native_factory {
        factory.begin_drain();
    }
    if let Some(cell) = native_memory {
        cell.lifecycle.begin_drain();
    }
    let native_drained = || {
        native_memory.is_none_or(|cell| cell.lifecycle.is_drained())
            && native_factory.is_none_or(|factory| factory.is_drained())
    };
    let drain_deadline = Instant::now() + RUN_DRAIN_GRACE;
    loop {
        state.expire_run_deadlines()?;
        if state.active_run_count()? == 0
            && state.neuron_generation_drain_blockers()? == 0
            && state.circuit_task_drain_blockers().await? == 0
            && state.episodic_import_drain_clear()
            && native_drained()
        {
            return Ok(());
        }
        if Instant::now() >= drain_deadline {
            break;
        }
        sleep(RUN_DRAIN_POLL_INTERVAL).await;
    }

    if let Some(cell) = native_memory {
        cell.lifecycle.begin_shutdown();
    }
    if let Some(factory) = native_factory {
        factory.begin_shutdown();
    }
    state.mark_unresolved_runs_indeterminate("shutdown_drain_timeout")?;
    let reconcile_deadline = Instant::now() + RUN_RECONCILE_GRACE;
    loop {
        if state.unresolved_run_count()? == 0
            && state.neuron_generation_drain_blockers()? == 0
            && state.circuit_task_drain_blockers().await? == 0
            && state.episodic_import_drain_clear()
            && native_drained()
        {
            return Ok(());
        }
        if Instant::now() >= reconcile_deadline {
            break;
        }
        sleep(RUN_DRAIN_POLL_INTERVAL).await;
    }

    let unresolved = state.unresolved_run_count()?;
    let circuit_unresolved = state.circuit_task_drain_blockers().await?;
    let generation_blockers = state.neuron_generation_drain_blockers()?;
    let episodic_pending = state.episodic_import_pending_count();
    let episodic_settled = state.episodic_import_drain_clear();
    if unresolved == 0 && circuit_unresolved == 0 && generation_blockers == 0 && episodic_settled {
        if native_drained() {
            Ok(())
        } else {
            Err(AgentdError::Protocol(
                "native Memory drain remains unacknowledged; owner reconciliation is required"
                    .to_string(),
            ))
        }
    } else {
        Err(AgentdError::Protocol(format!(
            "agentd shutdown left {unresolved} indeterminate run(s), {circuit_unresolved} unresolved Circuit task(s), {generation_blockers} generation service blocker(s) and {episodic_pending} pending episodic import(s) (episodic settled: {episodic_settled}); owner recovery is required"
        )))
    }
}

#[cfg(unix)]
pub(crate) async fn shutdown_signal() -> Result<(), AgentdError> {
    let mut terminate = tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate())?;
    let mut interrupt = tokio::signal::unix::signal(tokio::signal::unix::SignalKind::interrupt())?;
    tokio::select! {
        signal = terminate.recv() => signal.ok_or_else(|| {
            AgentdError::Protocol("SIGTERM listener closed before receiving a signal".to_string())
        })?,
        signal = interrupt.recv() => signal.ok_or_else(|| {
            AgentdError::Protocol("SIGINT listener closed before receiving a signal".to_string())
        })?,
    }
    Ok(())
}

#[cfg(not(unix))]
async fn shutdown_signal() -> Result<(), AgentdError> {
    tokio::signal::ctrl_c().await.map_err(Into::into)
}

#[cfg(test)]
#[path = "runtime_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "production_hos2_host_tests.rs"]
mod hos2_recovery_tests;

#[cfg(test)]
#[path = "runtime_config_tests.rs"]
mod config_tests;
