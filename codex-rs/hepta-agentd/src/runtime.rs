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
use crate::app_runtime::AppServerSocket;
use crate::app_runtime::AppServerStartupProfile;
use crate::app_runtime::run_app_server;
use crate::app_runtime::run_app_server_with_provider;
use crate::automation::spawn_automation_service;
use crate::config::AgentdSocketInputs;

#[cfg(target_os = "linux")]
#[path = "runtime_source_capture.rs"]
pub(crate) mod source_capture;

#[path = "memory_runtime_bootstrap.rs"]
mod memory_bootstrap;

#[path = "runtime_dev_memory.rs"]
mod dev_memory;

#[cfg(unix)]
#[path = "runtime_checkpointed_objective.rs"]
pub(crate) mod checkpointed_objective;

#[path = "runtime_borrowed_provider.rs"]
mod borrowed_provider;
pub use borrowed_provider::run_with_borrowed_provider_auth_store;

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

async fn run_composed_with_shutdown(
    config: AgentdConfig,
    arg0_paths: Arg0DispatchPaths,
    shutdown: impl Future<Output = Result<(), AgentdError>> + Send,
    memory_bootstrap: Option<memory_bootstrap::MemoryRuntimeBootstrapV1>,
) -> Result<(), AgentdError> {
    borrowed_provider::run_composed_with_provider(
        config,
        arg0_paths,
        shutdown,
        memory_bootstrap,
        /*borrowed_provider_auth_store*/ None,
    )
    .await
}

async fn run_with_admitted_evidence_store(
    mut config: AgentdConfig,
    arg0_paths: Arg0DispatchPaths,
    shutdown: impl Future<Output = Result<(), AgentdError>> + Send,
    mut memory_bootstrap: Option<memory_bootstrap::MemoryRuntimeBootstrapV1>,
    recovered_evidence_store: codex_hepta_evidence::HeptaEvidenceStore,
    borrowed_provider_auth_store: Option<codex_app_server::BorrowedProviderAuthStore>,
) -> Result<(), AgentdError> {
    config.require_intelligence_composition()?;
    config.require_dev_memory_owner_compatibility(memory_bootstrap.is_some())?;
    #[cfg(unix)]
    config.require_checkpointed_objective_compatibility()?;
    #[cfg(unix)]
    let checkpointed_objective = config.checkpointed_objective_owner();
    #[cfg(unix)]
    let checkpointed_canonical_intelligence = config.take_checkpointed_canonical_intelligence();
    let notes_objective = config.notes_objective();
    let desktop_objective = config.desktop_objective();
    if notes_objective.is_some() || desktop_objective.is_some() {
        config.require_finite_application_profile()?;
    }
    #[cfg(target_os = "linux")]
    config.require_root_learning_assembled()?;
    let circuit_task = config.take_circuit_task_bootstrap()?;
    #[cfg(target_os = "linux")]
    let original_source_capture = config.take_original_source_capture()?;
    #[cfg(target_os = "linux")]
    let original_run_start_retention = config.take_original_run_start_retention();
    #[cfg(target_os = "linux")]
    let original_q24_outcome = config.take_original_q24_outcome_control();
    #[cfg(target_os = "linux")]
    let original_q24_completed_history = config.take_original_q24_completed_history();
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
    let sockets = config.take_socket_inputs();
    let compaction_recovery = config.take_compaction_recovery_runtime();
    if let Some(recovery) = &compaction_recovery {
        recovery.require_configuration(&config)?;
    }
    let production_operations = config.take_production_operations();
    let plasticity_bootstrap = config.take_plasticity_runtime_bootstrap();
    let shared_terminal_runtime = config.take_shared_terminal_runtime();
    let cell_evidence_runtime = config.take_cell_evidence_runtime();
    let native_capture_process = config.take_native_capture_process();
    let mut learning_iteration = config.take_learning_iteration_bootstrap();
    let circuit_learning_delivery = learning_iteration
        .as_mut()
        .and_then(crate::LearningIterationRuntimeBootstrapV1::take_circuit_delivery);
    #[cfg(target_os = "linux")]
    let resident_learning = config.take_root_resident_learning_delivery();
    #[cfg(target_os = "linux")]
    if resident_learning.is_some() && (learning_iteration.is_some() || circuit_task.is_none()) {
        return Err(AgentdError::Invalid(
            "resident learning requires exclusive ordinary delivery".into(),
        ));
    }
    let terminal_learning = config.take_terminal_learning_bootstrap()?;
    let neuron_generation = config.take_neuron_generation_bootstrap();
    if let Some(learning) = &learning_iteration {
        let learning: &crate::LearningIterationRuntimeBootstrapV1 = learning;
        learning
            .require_proposal_owner(plasticity_bootstrap.is_some())
            .await?;
    }
    if circuit_learning_delivery.is_some() && circuit_task.is_none() {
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
    #[cfg(unix)]
    if checkpointed_objective.is_some() && trust_file.is_none() {
        return Err(AgentdError::Invalid(
            "checkpointed objective requires explicit AuthBus trust configuration".to_string(),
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
    let retrieval_mode = config.cognitive_retrieval_mode();
    let retrieval_context = config.cognitive_retrieval_context();
    let retrieval_learning = config.cognitive_retrieval_learning();
    let memory_cell_persistence = config.memory_cell_persistence();
    require_cognitive_retrieval_context_for_mode(retrieval_mode, retrieval_context.is_some())?;
    let intuition_policy_host = config.intuition_policy_host();
    let intelligence_product = config.intelligence_product_runner();
    let intelligence_invocation = config.intelligence_invocation_provider();
    let intelligence_physical = config.intelligence_physical_host();
    #[cfg(unix)]
    let registered_software = config.registered_software_execution();
    let objective_input_owner = config.objective_input_owner();
    let predecision_input_owner = config.predecision_input_owner();
    let cell_learning_observation_owner = config.cell_learning_observation_owner();
    let memory_federation_host_profile = config.memory_federation_host_profile();
    #[cfg(unix)]
    if let Some(host) = &registered_software {
        let policy = intuition_policy_host.as_ref().ok_or_else(|| {
            AgentdError::Invalid("registered software requires the actual policy owner".into())
        })?;
        policy
            .require_learning_sink(&host.learning)
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        if intelligence_product.is_none()
            || intelligence_invocation.is_none()
            || cell_learning_observation_owner.is_none()
            || intelligence_physical.is_some()
        {
            return Err(AgentdError::Invalid(
                "registered software requires the original canonical live producer and a single effect owner".into(),
            ));
        }
    }
    if episodic_snapshot_import.is_some()
        && (notes_objective.is_some() || desktop_objective.is_some() || neuron_generation.is_some())
    {
        return Err(AgentdError::Invalid(
            "episodic import requires the ordinary Agentd execution profile".into(),
        ));
    }
    let (identity, registry, writer_lock) = config.into_parts();
    if let Some(bootstrap) = memory_bootstrap.as_mut() {
        bootstrap.retain_process_writer(Arc::clone(&writer_lock))?;
    }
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
    state.attach_invocation_runtime(&writer_lock)?;
    if let Some(delivery) = &circuit_learning_delivery {
        let delivery: &crate::learning_iteration::CircuitLearningDeliveryRuntimeV1 = delivery;
        delivery.attach_sources(&state)?;
    }
    let circuit_task = if let Some((bootstrap, invocation)) = circuit_task {
        state
            .circuit_task
            .set(bootstrap.handle())
            .map_err(|_| AgentdError::Invalid("Circuit task owner already attached".into()))?;
        state
            .circuit_task_invocation
            .set(invocation)
            .map_err(|_| AgentdError::Invalid("Circuit task invocation already attached".into()))?;
        Some(bootstrap)
    } else {
        None
    };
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
    if let Some(bootstrap) = &terminal_learning {
        bootstrap.attach_native_lifetime(&state)?;
    }
    state
        .cognitive_retrieval_mode
        .set(retrieval_mode)
        .map_err(|_| {
            AgentdError::Invalid("cognitive retrieval mode already attached".to_string())
        })?;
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
    if let Some(host) = intelligence_physical {
        state.attach_physical_runtime(&writer_lock, host)?;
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
    if let Some(owner) = predecision_input_owner {
        owner
            .require_identity(&identity)
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        if state.objective_input_owner.get().is_none() {
            return Err(AgentdError::Invalid(
                "predecision requires original objective capture".to_string(),
            ));
        }
        state.predecision_input_owner.set(owner).map_err(|_| {
            AgentdError::Invalid("predecision input owner already attached".to_string())
        })?;
    }
    if let Some(owner) = cell_learning_observation_owner {
        owner.require_identity(&identity)?;
        if state.predecision_input_owner.get().is_none()
            || state
                .intuition_policy
                .get()
                .is_none_or(|host| !host.is_product_ready())
            || state.intelligence_product.get().is_none()
            || state.intelligence_invocation.get().is_none()
        {
            return Err(AgentdError::Invalid(
                "cell learning observation requires original capture and canonical product owners"
                    .into(),
            ));
        }
        state
            .cell_learning_observation_owner
            .set(owner)
            .map_err(|_| {
                AgentdError::Invalid("cell learning observation owner already attached".into())
            })?;
    }
    #[cfg(unix)]
    if let Some(host) = registered_software {
        state.registered_software.set(host).map_err(|_| {
            AgentdError::Invalid("registered software host already attached".into())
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
    if let Some(persistence) = memory_cell_persistence {
        state
            .memory_cell_persistence
            .set(persistence)
            .map_err(|_| {
                AgentdError::Invalid("MemoryCell persistence already attached".to_string())
            })?;
    }
    match (trust_file, checkpoint_file) {
        (Some(trust), Some(checkpoint)) => {
            state.refresh_generation()?;
            let host = crate::authbus_ingress::TextIngress::open_with_admitted_store(
                &identity,
                trust,
                checkpoint,
                recovered_evidence_store.clone(),
            )
            .await?;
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
        let host = crate::evidence_host::EvidenceHost::open(
            &identity,
            path,
            recovered_evidence_store.clone(),
        )?;
        state.refresh_generation()?;
        state.evidence.set(Arc::new(host)).map_err(|_| {
            AgentdError::Protocol("kernel evidence host already attached".to_string())
        })?;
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
    if let Some(owner) = checkpointed_objective {
        checkpointed_objective::start(&state, owner, checkpointed_canonical_intelligence)?;
    }
    let dev_runtime = dev_memory::open(&state, dev_memory_owner_file.as_deref()).await?;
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
            state.attach_production_operations(Arc::clone(&host))?;
            production_writer_host = Some(Arc::clone(&host));
            Some((host, interval))
        }
        None if state.finite_application_enabled() => {
            let host = production_writer_host.as_ref().ok_or_else(|| {
                AgentdError::Protocol("finite application requires its original writer".into())
            })?;
            state.attach_production_operations(Arc::clone(host))?;
            Some((Arc::clone(host), GENERATION_POLL_INTERVAL))
        }
        None => None,
    };
    if state.finite_application_enabled() {
        state.require_finite_application_configuration()?;
    }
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
        bootstrap.preflight(state.as_ref()).await?;
    }
    state.mark_runtime_prerequisites_ready()?;
    let memory_attached = memory_bootstrap.is_some();
    let memory_ready = memory_bootstrap::startup_readiness_gate_v1();
    let cancellation = CancellationToken::new();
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
    let (control, app_socket) = match sockets {
        AgentdSocketInputs::Bind => (
            AgentdControlServer::bind(
                identity.control_socket.clone(),
                Arc::clone(&state),
                cancellation.clone(),
            )
            .await?,
            AppServerSocket::Bind,
        ),
        #[cfg(target_os = "linux")]
        AgentdSocketInputs::RootBound {
            control,
            app_server,
        } => (
            AgentdControlServer::from_root_bound(
                control,
                &identity.control_socket,
                Arc::clone(&state),
                cancellation.clone(),
            )?,
            AppServerSocket::RootBound(app_server),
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
        if let Some(mut bootstrap) = memory_bootstrap {
            bootstrap.preflight(state.as_ref()).await?;
            bootstrap.attach(&mut tasks, memory_ready.clone())?;
        }
        if let Some(owner) = circuit_task {
            tasks.spawn_required(
                "circuit-task-owner",
                owner.run(Arc::clone(&state), cancellation.clone()),
            )?;
        }
        #[cfg(target_os = "linux")]
        if let Some(control) = native_memory_control {
            tasks.spawn_required("native-memory-current-control", control.run())?;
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
            let lifetime = Arc::clone(&writer_lock);
            let cancelled = cancellation.clone();
            tasks.spawn_required("paired-original-material-consumer", async move {
                let _writer_lifetime = lifetime;
                consumer.run(cancelled).await
            })?;
        }
        #[cfg(target_os = "linux")]
        if let Some(ui) = notes_ui {
            let lifetime = Arc::clone(&writer_lock);
            let cancelled = cancellation.clone();
            tasks.spawn_required("notes-literal-ui", async move {
                let _writer_lifetime = lifetime;
                ui.run(cancelled).await
            })?;
        }
        #[cfg(target_os = "linux")]
        if let Some(tools) = notes_thread_tools {
            let lifetime = Arc::clone(&writer_lock);
            let current = Arc::clone(&state);
            let cancelled = cancellation.clone();
            tasks.spawn_required("notes-original-thread-tools", async move {
                let _writer_lifetime = lifetime;
                tools.run(current, cancelled).await
            })?;
        }
        #[cfg(target_os = "linux")]
        if let Some(tools) = desktop_thread_tools {
            let lifetime = Arc::clone(&writer_lock);
            let current = Arc::clone(&state);
            let cancelled = cancellation.clone();
            tasks.spawn_required("desktop-original-thread-tools", async move {
                let _writer_lifetime = lifetime;
                tools.run(current, cancelled).await
            })?;
        }
        let app_identity = identity.clone();
        let app_state = Arc::clone(&state);
        let app_drain = state.app_server_drain_handle();
        let app_lifetime = cancellation.clone();
        tasks.spawn_required("codex-app-server", async move {
            {
                let app_server = async {
                    match borrowed_provider_auth_store {
                        None => {
                            run_app_server(
                                app_identity,
                                arg0_paths,
                                cognitive_runtime,
                                app_state,
                                production_writer_host,
                                app_socket,
                                app_server_model_tools,
                            )
                            .await
                        }
                        Some(provider) => {
                            run_app_server_with_provider(
                                app_identity,
                                arg0_paths,
                                cognitive_runtime,
                                app_state,
                                production_writer_host,
                                app_socket,
                                AppServerStartupProfile {
                                    model_tools: app_server_model_tools,
                                    borrowed_provider_auth_store: Some(provider),
                                },
                            )
                            .await
                        }
                    }
                };
                tokio::pin!(app_server);
                tokio::select! {
                    result = &mut app_server => result,
                    () = app_lifetime.cancelled() => {
                        // Required-owner failure uses the same graceful drain as
                        // an explicit stop. Keep polling the original server so
                        // its processor and outbound tasks join before it exits.
                        app_drain.request_drain();
                        app_server.await
                    }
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
            tasks.spawn_required(
                "terminal-learning-owner",
                owner.run(Arc::clone(&state), cancellation.clone()),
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
        if let Some(owner) = native_capture_process {
            let server = crate::native_capture_process_server::NativeCaptureProcessServerV1::bind(
                owner,
                Arc::clone(&state),
                cancellation.clone(),
            )
            .await?;
            tasks.spawn_required("native-capture-owner", server.run())?;
        }
        if let Some(bootstrap) = neuron_generation {
            crate::neuron_generation_service::spawn_neuron_generation_service(
                &mut tasks,
                bootstrap,
                Arc::clone(&state),
                cancellation.clone(),
            )?;
        }
        spawn_automation_service(
            &mut tasks,
            automation_store,
            Arc::clone(&state),
            identity,
            cancellation.clone(),
        )
        .await?;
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
            // Preserve the startup failure; no generic task abort supplies an ack.
            let _ = cell.confirm_shutdown();
        }
        if let Some(factory) = native_memory_factory.as_ref() {
            let _ = factory.require_shutdown_acknowledged();
        }
        if !app_completion.completed() {
            return Err(AgentdError::Protocol(format!(
                "embedded App Server cleanup did not complete after startup failure; clean handoff unavailable; original startup error: {error}"
            )));
        }
        return Err(error);
    }
    if memory_attached {
        if let Err(error) = state.refresh_generation() {
            tasks.shutdown().await;
            if let Some(cell) = native_memory_cell.as_ref() {
                let _ = cell.confirm_shutdown();
            }
            if let Some(factory) = native_memory_factory.as_ref() {
                let _ = factory.require_shutdown_acknowledged();
            }
            return Err(error);
        }
        // Only the fully registered, still-current host releases this gate.
        memory_ready.cancel();
    }
    #[cfg(target_os = "linux")]
    if let Some((capture, close)) = original_source_capture {
        let joined = original_control_join.ok_or_else(|| {
            AgentdError::Protocol("original Source capture lost its control join".into())
        })?;
        let drained =
            source_capture::run_until_original_source_drain(&mut tasks, state, shutdown, joined)
                .await?;
        if !app_completion.completed() {
            return Err(AgentdError::Protocol(
                "embedded App Server source capture did not join all owned tasks; clean handoff unavailable".into(),
            ));
        }
        if let Some(cell) = native_memory_cell.as_ref() {
            cell.confirm_shutdown()?;
        }
        if let Some(factory) = native_memory_factory.as_ref() {
            factory.require_shutdown_acknowledged()?;
        }
        let closed = close.close_after_drain(drained)?;
        return capture.capture_after_close(closed).await;
    }
    let result = tasks
        .run_until(async move {
            shutdown.await?;
            // Keep control and owner reconciliation alive throughout drain.
            drain_runtime(state).await
        })
        .await;
    // Required task cancellation/abort alone cannot acknowledge owner shutdown.
    let native_shutdown = native_memory_cell
        .as_ref()
        .map_or(Ok(()), |cell| cell.confirm_shutdown());
    let factory_shutdown = native_memory_factory
        .as_ref()
        .map_or(Ok(()), |factory| factory.require_shutdown_acknowledged());
    if !app_completion.completed() {
        return Err(AgentdError::Protocol(format!(
            "embedded App Server shutdown did not join all owned tasks; clean handoff unavailable; original runtime result: {result:?}"
        )));
    }
    result.and(native_shutdown).and(factory_shutdown)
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

async fn run_production_operation_reconciler(
    host: Arc<crate::AgentdProductionWriterHost>,
    interval: Duration,
    cancellation: CancellationToken,
) -> Result<(), AgentdError> {
    loop {
        // Native pre-boundary proofs require a fresh external grant even on
        // restart. The separate observer below never resends unknown effects.
        if cancellation.is_cancelled() {
            return Ok(());
        }
        host.reauthorize_pending(/*limit*/ 256).await?;
        host.reconcile(/*limit*/ 256).await?;
        tokio::select! {
            _ = cancellation.cancelled() => return Ok(()),
            _ = tokio::time::sleep(interval) => {}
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
                    #[cfg(unix)]
                    if let Some(host) = state.checkpointed_objective_runtime.get() {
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
            tokio::select! {
                biased;
                () = cancellation.cancelled() => return Ok(()),
                result = host.reconcile_notes(&state) => result?,
            }
        }
        tokio::select! {
            () = cancellation.cancelled() => return Ok(()),
            () = tokio::time::sleep(GENERATION_POLL_INTERVAL) => {}
        }
    }
}

async fn probe_app_server(identity: &AgentdIdentity) -> Result<(), AgentdError> {
    let socket_path = AbsolutePathBuf::from_absolute_path(&identity.app_server_socket)?;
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
    let expected_home = identity.home_root.to_string_lossy();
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
            && state.terminal_native_drain_blockers() == 0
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
            && state.terminal_native_drain_blockers() == 0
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
    let generation_blockers = state.neuron_generation_drain_blockers()?;
    let circuit_blockers = state.circuit_task_drain_blockers().await?;
    let episodic_pending = state.episodic_import_pending_count();
    let episodic_settled = state.episodic_import_drain_clear();
    let terminal_blockers = state.terminal_native_drain_blockers();
    if unresolved == 0
        && generation_blockers == 0
        && circuit_blockers == 0
        && episodic_settled
        && terminal_blockers == 0
        && native_drained()
    {
        Ok(())
    } else {
        Err(AgentdError::Protocol(format!(
            "agentd shutdown left {unresolved} indeterminate run(s), {generation_blockers} generation service blocker(s), {circuit_blockers} Circuit blocker(s) and {episodic_pending} pending episodic import(s) (episodic settled: {episodic_settled}), and {terminal_blockers} terminal native worker(s), with native Memory drained: {}; owner recovery is required",
            native_drained()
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
pub(crate) async fn shutdown_signal() -> Result<(), AgentdError> {
    tokio::signal::ctrl_c().await.map_err(Into::into)
}

#[cfg(test)]
#[path = "runtime_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "production_hos2_host_tests.rs"]
mod hos2_recovery_tests;
