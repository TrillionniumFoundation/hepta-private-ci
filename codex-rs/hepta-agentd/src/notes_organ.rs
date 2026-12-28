//! A finite Notes process profile over the original Agentd owners.
//!
//! The trusted embedding supplies the already composed original protected
//! writer, Root session and Notes target. This entry starts no model, generic
//! App Server, automation plane or federation reader. It does not install
//! authority, initialize an owner, or retry an unknown application effect.

use std::os::fd::OwnedFd;
use std::sync::Arc;
use std::time::Duration;

use tokio_util::sync::CancellationToken;

use crate::AgentdConfig;
use crate::AgentdControlServer;
use crate::AgentdError;
use crate::AgentdRootAuthoritySession;
use crate::AgentdState;
use crate::RuntimeTasks;

const INTERVAL: Duration = Duration::from_millis(50);

/// Run the registered finite Notes Organ using its same protected original
/// writer and sole run coordinator. Unsupported control methods are refused.
/// App Server readiness remains false; Health describes this explicit profile.
/// This API alone is not native-kernel, ELF-size or full-daemon qualification.
pub async fn run_notes_organ(
    config: AgentdConfig,
    root: Arc<AgentdRootAuthoritySession>,
) -> Result<(), AgentdError> {
    run_notes_organ_with_evidence_owner(config, root, None, None).await
}

/// Trusted startup may explicitly attach one old retained operation to the
/// same original owner. Failure to start its hash-bound private helper stops
/// startup before control binding/readiness. No historical directory is scanned.
pub async fn run_notes_organ_with_previous_recovery(
    config: AgentdConfig,
    root: Arc<AgentdRootAuthoritySession>,
    previous: crate::AgentdNotesPreviousRecoveryLaunch,
) -> Result<(), AgentdError> {
    run_notes_organ_with_evidence_owner(config, root, Some(previous), None).await
}

/// Consume the original finite profile's sole inherited control capability.
/// Its Root owner retains pathname cleanup; no App Server right is fabricated.
pub(crate) async fn run_notes_organ_from_root_control(
    config: AgentdConfig,
    root: Arc<AgentdRootAuthoritySession>,
    control: OwnedFd,
) -> Result<(), AgentdError> {
    run_notes_organ_with_evidence_owner(config, root, None, Some(control)).await
}

async fn run_notes_organ_with_evidence_owner(
    config: AgentdConfig,
    root: Arc<AgentdRootAuthoritySession>,
    previous: Option<crate::AgentdNotesPreviousRecoveryLaunch>,
    root_control: Option<OwnedFd>,
) -> Result<(), AgentdError> {
    let evidence_owner = crate::evidence_runtime_owner::EvidenceRuntimeOwner::open(&config).await?;
    let result =
        run_notes_organ_inner(config, root, previous, evidence_owner.store(), root_control).await;
    let closed = evidence_owner.close().await;
    match (result, closed) {
        (Err(error), _) => Err(error),
        (Ok(()), closed) => closed,
    }
}

async fn run_notes_organ_inner(
    mut config: AgentdConfig,
    root: Arc<AgentdRootAuthoritySession>,
    previous: Option<crate::AgentdNotesPreviousRecoveryLaunch>,
    recovered_evidence_store: codex_hepta_evidence::HeptaEvidenceStore,
    root_control: Option<OwnedFd>,
) -> Result<(), AgentdError> {
    let runtime_handle = tokio::runtime::Handle::current();
    if runtime_handle.runtime_flavor() != tokio::runtime::RuntimeFlavor::MultiThread
        || runtime_handle.metrics().num_workers() < 2
    {
        return Err(AgentdError::Invalid(
            "Notes Organ requires at least two original runtime workers".into(),
        ));
    }
    config.require_notes_organ_profile()?;
    let host = config.production_writer_host().ok_or_else(|| {
        AgentdError::Invalid("Notes Organ requires its recovered original writer".into())
    })?;
    let notes = config.notes_objective().ok_or_else(|| {
        AgentdError::Invalid("Notes Organ requires a fixed Notes Objective profile".into())
    })?;
    notes.validate_host(&host)?;
    let trust = config
        .authbus_trust_file()
        .ok_or_else(|| AgentdError::Invalid("Notes Organ requires original AuthBus trust".into()))?
        .to_owned();
    let checkpoint = config
        .authbus_checkpoint_file()
        .ok_or_else(|| {
            AgentdError::Invalid("Notes Organ requires the external replay checkpoint".into())
        })?
        .to_owned();
    let profile = config
        .objective_profile_file()
        .ok_or_else(|| {
            AgentdError::Invalid("Notes Organ requires its original admission profile".into())
        })?
        .to_owned();
    // This profile never accepts a second owner/adapter composition input.
    // The same host was independently recovered before this entry was called.
    let sockets = config.take_socket_inputs();
    let operations = config.take_production_operations();
    let original_run_start_retention = config.take_original_run_start_retention();
    let objective_input_owner = config.objective_input_owner();
    let (identity, registry, writer_lock) = config.into_parts();
    // Keep the same registered File through Root observation and every task.
    root.retain_registered_writer(&identity.agent_id, identity.spawn_generation, &writer_lock)
        .map_err(|_| {
            AgentdError::GenerationFenced("Notes Organ registered writer differs".into())
        })?;
    let writer = host.writer();
    root.verifier()
        .verify_sender_process_binding(
            writer.authority(),
            &identity.agent_id,
            writer.lease_id(),
            writer.generation(),
            identity.spawn_generation,
        )
        .map_err(AgentdError::GenerationFenced)?;
    let (host, reconcile_interval) = match operations {
        Some(operations) => operations.attach(host).await?,
        None => (host, INTERVAL),
    };
    let host = match previous {
        Some(launch) => Arc::new(
            host.as_ref()
                .clone()
                .attach_previous_notes_recovery_process(&notes.target, launch)
                .await?,
        ),
        None => host,
    };
    notes.validate_host(&host)?;
    let state = Arc::new(AgentdState::new(
        identity.clone(),
        registry,
        /*event_capacity*/ 128,
    )?);
    state.notes_organ_root.set(root).map_err(|_| {
        AgentdError::Invalid("Notes Organ Root session was already attached".into())
    })?;
    state
        .notes_objective
        .set(notes.clone())
        .map_err(|_| AgentdError::Invalid("Notes Objective was already attached".into()))?;
    state.attach_production_operations(Arc::clone(&host))?;
    if let Some(owner) = objective_input_owner {
        owner.require_identity(&identity)?;
        state.objective_input_owner.set(owner).map_err(|_| {
            AgentdError::Invalid("Notes Objective input owner was already attached".into())
        })?;
    }
    state.check_notes_organ_authority()?;
    state.refresh_generation()?;
    let authbus = crate::authbus_ingress::TextIngress::open_with_admitted_store(
        &identity,
        trust,
        checkpoint,
        recovered_evidence_store,
    )
    .await?;
    state.refresh_generation()?;
    state.check_notes_organ_authority()?;
    state.authbus.set(Arc::new(authbus)).map_err(|_| {
        AgentdError::Protocol("original AuthBus ingress was already attached".into())
    })?;
    let objective = crate::objective_runtime::ObjectiveRuntimeHost::open(&identity, &profile)?;
    let objective = match original_run_start_retention {
        Some(retained) => objective.with_original_run_start_retention(retained)?,
        None => objective,
    };
    state
        .objective_runtime
        .set(Arc::new(objective))
        .map_err(|_| {
            AgentdError::Protocol("original Objective owner was already attached".into())
        })?;
    let runtime = host.cognitive_runtime();
    let store = runtime.available_store().ok_or_else(|| {
        AgentdError::Invalid("Notes Organ cannot start with unavailable original storage".into())
    })?;
    state.attach_cognitive_store(Arc::clone(store))?;
    state.mark_runtime_prerequisites_ready()?;
    let cancellation = CancellationToken::new();
    let control = match (root_control, sockets) {
        (Some(control), crate::config::AgentdSocketInputs::Bind) => {
            AgentdControlServer::from_root_bound(
                control,
                &identity.control_socket,
                Arc::clone(&state),
                cancellation.clone(),
            )?
        }
        (None, crate::config::AgentdSocketInputs::Bind) => {
            AgentdControlServer::bind(
                identity.control_socket.clone(),
                Arc::clone(&state),
                cancellation.clone(),
            )
            .await?
        }
        (
            None,
            crate::config::AgentdSocketInputs::RootBound {
                control,
                app_server,
            },
        ) => {
            // Root retains pathname cleanup; the unused App Server descriptor
            // is never made listening by this finite profile.
            drop(app_server);
            AgentdControlServer::from_root_bound(
                control,
                &identity.control_socket,
                Arc::clone(&state),
                cancellation.clone(),
            )?
        }
        (Some(_), crate::config::AgentdSocketInputs::RootBound { .. }) => {
            return Err(AgentdError::Invalid(
                "finite Notes received duplicate original control capabilities".into(),
            ));
        }
    };
    // Binding and every fallible owner open precede readiness/task startup.
    state.mark_notes_organ_ready()?;
    let mut tasks = RuntimeTasks::new(cancellation.clone(), Duration::from_secs(3))?;
    let startup = (|| {
        let control_file = Arc::clone(&writer_lock);
        tasks.spawn_required("notes-control", async move {
            let _writer_lifetime = control_file;
            control.run_notes().await
        })?;
        let operation_file = Arc::clone(&writer_lock);
        let operation_state = Arc::clone(&state);
        let operation_cancel = cancellation.clone();
        tasks.spawn_required("notes-operation-reconciler", async move {
            let _writer_lifetime = operation_file;
            reconcile_operations(
                operation_state,
                host,
                notes,
                reconcile_interval,
                operation_cancel,
            )
            .await
        })?;
        let monitor_file = Arc::clone(&writer_lock);
        let monitor_state = Arc::clone(&state);
        tasks.spawn_required("notes-generation-monitor", async move {
            let _writer_lifetime = monitor_file;
            monitor(monitor_state, cancellation).await
        })?;
        Ok::<_, AgentdError>(())
    })();
    if let Err(error) = startup {
        state.mark_fenced();
        tasks.shutdown().await;
        return Err(error);
    }
    let drain_state = Arc::clone(&state);
    let outcome = tasks
        .run_until(async move {
            crate::runtime::shutdown_signal().await?;
            crate::runtime::drain_runtime(drain_state).await
        })
        .await;
    state.mark_fenced();
    outcome
}

async fn reconcile_operations(
    state: Arc<AgentdState>,
    host: Arc<crate::AgentdProductionWriterHost>,
    notes: crate::AgentdNotesObjectiveConfig,
    interval: Duration,
    cancellation: CancellationToken,
) -> Result<(), AgentdError> {
    let destination = notes.target.destination_id();
    loop {
        if cancellation.is_cancelled() {
            return Ok(());
        }
        state.check_notes_organ_authority()?;
        // Readiness is checked before the batch, not atomically across its
        // awaits. The current writer returns no reauthorization entries for
        // Notes destinations; unknown effects use only the observer below.
        let admission_ready = state.objective_admission_ready()?;
        reconcile_operations_batch(&host, &destination, admission_ready, || {
            state.check_notes_organ_authority()
        })
        .await?;
        tokio::select! {
            () = cancellation.cancelled() => return Ok(()),
            () = tokio::time::sleep(interval) => {}
        }
    }
}

/// Run the same destination-scoped batch used by the live Notes owner.
/// The production caller supplies its current Root/writer checks; the explicit
/// fixture tests only the owner scope and does not establish Root admission.
pub(crate) async fn reconcile_operations_batch(
    host: &crate::AgentdProductionWriterHost,
    destination: &str,
    admission_ready: bool,
    check_current: impl Fn() -> Result<(), AgentdError>,
) -> Result<(), AgentdError> {
    if admission_ready {
        host.reauthorize_pending_for_destination(destination, /*limit*/ 256)
            .await?;
    }
    check_current()?;
    host.reconcile_for_destination(destination, /*limit*/ 256)
        .await?;
    check_current()
}

async fn monitor(
    state: Arc<AgentdState>,
    cancellation: CancellationToken,
) -> Result<(), AgentdError> {
    loop {
        if cancellation.is_cancelled() {
            return Ok(());
        }
        let observed = async {
            state.check_notes_organ_authority()?;
            state.refresh_generation()?;
            if state.is_fenced()? {
                return Err(AgentdError::GenerationFenced(
                    "Notes Organ is fenced".into(),
                ));
            }
            state.expire_run_deadlines()?;
            let objective = state.objective_runtime.get().ok_or_else(|| {
                AgentdError::Protocol("original Objective owner disappeared".into())
            })?;
            objective.reconcile_notes_organ(
                &state,
                state.current_generation()?,
                crate::authbus_ingress::now_ms()?,
            )?;
            state.check_notes_organ_authority()?;
            objective.reconcile_notes(&state).await?;
            state.check_notes_organ_authority()
        }
        .await;
        if let Err(error) = observed {
            state.mark_fenced();
            return Err(error);
        }
        tokio::select! {
            () = cancellation.cancelled() => return Ok(()),
            () = tokio::time::sleep(INTERVAL) => {}
        }
    }
}
