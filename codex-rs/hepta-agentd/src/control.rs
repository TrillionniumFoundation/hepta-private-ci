use std::io::ErrorKind;
#[cfg(not(windows))]
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

#[cfg(windows)]
use codex_uds::OwnerLocalListener;
#[cfg(windows)]
use codex_uds::OwnerLocalStream as ControlStream;
#[cfg(not(windows))]
use codex_uds::UnixListener;
#[cfg(not(windows))]
use codex_uds::UnixStream;
#[cfg(not(windows))]
use codex_uds::UnixStream as ControlStream;
#[cfg(not(windows))]
use tokio::io::AsyncWriteExt;
use tokio::sync::Semaphore;
#[cfg(not(windows))]
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

#[cfg(not(windows))]
use crate::AGENTD_CONTROL_OVERLOAD_FRAME;
use crate::AGENTD_CONTROL_SCHEMA_VERSION;
use crate::AgentdError;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::AgentdResponse;
use crate::AgentdState;
use crate::MAX_CONTROL_FRAME_BYTES;
use crate::error::io_context;

#[path = "control_frames.rs"]
mod frames;

#[path = "control_diagnostics.rs"]
mod diagnostics;
pub(crate) use diagnostics::ControlPhase;
pub(crate) use diagnostics::record_phase;

#[cfg(target_os = "linux")]
#[path = "control_source_capture.rs"]
pub(crate) mod source_capture;

const CONNECTION_CAPACITY: usize = 32;
const IO_TIMEOUT: Duration = Duration::from_secs(2);
#[cfg(not(windows))]
const OVERLOAD_WRITE_TIMEOUT: Duration = Duration::from_millis(50);

/// Static host composition keeps finite Organ dispatch out of the full router.
/// Neither the request schema nor the peer chooses this profile.
trait ControlProfile {
    fn response(
        state: &Arc<AgentdState>,
        request: crate::AgentdRequest,
        execution: &crate::NeuralCognitiveExecutionV1,
    ) -> impl std::future::Future<Output = Result<AgentdResponse, AgentdError>> + Send;
}

struct FullControlProfile;
#[cfg(target_os = "linux")]
struct NotesControlProfile;

impl ControlProfile for FullControlProfile {
    async fn response(
        state: &Arc<AgentdState>,
        request: crate::AgentdRequest,
        execution: &crate::NeuralCognitiveExecutionV1,
    ) -> Result<AgentdResponse, AgentdError> {
        state
            .response_with_memory_request(
                request.request_id,
                request.spawn_generation,
                request.method,
                execution,
            )
            .await
    }
}

#[cfg(target_os = "linux")]
impl ControlProfile for NotesControlProfile {
    async fn response(
        state: &Arc<AgentdState>,
        request: crate::AgentdRequest,
        _execution: &crate::NeuralCognitiveExecutionV1,
    ) -> Result<AgentdResponse, AgentdError> {
        state
            .notes_response(request.request_id, request.spawn_generation, request.method)
            .await
    }
}

pub(crate) struct AgentdControlServer {
    #[cfg(not(windows))]
    listener: UnixListener,
    #[cfg(windows)]
    listener: OwnerLocalListener,
    #[cfg(not(windows))]
    socket_path: PathBuf,
    #[cfg(unix)]
    socket_identity: (u64, u64),
    #[cfg(target_os = "linux")]
    root_path_custody: bool,
    state: Arc<AgentdState>,
    cancellation: CancellationToken,
    connections: Arc<Semaphore>,
    #[cfg(target_os = "linux")]
    source_capture_completion: Option<source_capture::OriginalControlCompletionV1>,
}

impl AgentdControlServer {
    pub(crate) async fn bind(
        socket_path: PathBuf,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
    ) -> Result<Self, AgentdError> {
        #[cfg(not(windows))]
        prepare_socket(&socket_path).await?;
        #[cfg(not(windows))]
        let listener = UnixListener::bind(&socket_path)
            .await
            .map_err(|error| io_context("bind agentd control socket", &socket_path, error))?;
        #[cfg(windows)]
        let listener = OwnerLocalListener::bind(&socket_path)
            .await
            .map_err(|error| io_context("bind agentd control socket", &socket_path, error))?;
        #[cfg(unix)]
        let socket_identity = control_socket_identity(&socket_path)
            .map_err(|error| {
                io_context("identify bound agentd control socket", &socket_path, error)
            })?
            .ok_or_else(|| {
                AgentdError::Protocol("bound control path is not a socket".to_string())
            })?;
        let server = Self {
            listener,
            #[cfg(not(windows))]
            socket_path,
            #[cfg(unix)]
            socket_identity,
            #[cfg(target_os = "linux")]
            root_path_custody: false,
            state,
            cancellation,
            connections: Arc::new(Semaphore::new(CONNECTION_CAPACITY)),
            #[cfg(target_os = "linux")]
            source_capture_completion: None,
        };
        #[cfg(not(windows))]
        set_owner_only(&server.socket_path).await?;
        #[cfg(unix)]
        if control_socket_identity(&server.socket_path).map_err(|error| {
            io_context(
                "recheck bound agentd control socket",
                &server.socket_path,
                error,
            )
        })? != Some(socket_identity)
        {
            return Err(AgentdError::Protocol(
                "bound control socket changed during permission setup".to_string(),
            ));
        }
        Ok(server)
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn from_root_bound(
        socket: std::os::fd::OwnedFd,
        socket_path: PathBuf,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
    ) -> Result<Self, AgentdError> {
        let socket_identity = control_socket_identity(&socket_path)?.ok_or_else(|| {
            AgentdError::Protocol("Root control rendezvous is not its original socket".into())
        })?;
        let socket = crate::listen_root_bound_socket(socket, &socket_path)?;
        let listener = UnixListener::from_inherited(socket, &socket_path)?;
        if control_socket_identity(&socket_path)? != Some(socket_identity) {
            return Err(AgentdError::Protocol(
                "Root control rendezvous changed during adoption".into(),
            ));
        }
        Ok(Self {
            listener,
            socket_path,
            socket_identity,
            root_path_custody: true,
            state,
            cancellation,
            connections: Arc::new(Semaphore::new(CONNECTION_CAPACITY)),
            #[cfg(target_os = "linux")]
            source_capture_completion: None,
        })
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn original_source_capture_join(
        &mut self,
    ) -> Result<source_capture::OriginalControlJoinV1, AgentdError> {
        if self.source_capture_completion.is_some() {
            return Err(AgentdError::Invalid(
                "original control join was already selected".into(),
            ));
        }
        let (completion, join) = source_capture::original_control_join_v1();
        self.source_capture_completion = Some(completion);
        Ok(join)
    }

    pub(crate) async fn run(self) -> Result<(), AgentdError> {
        self.run_for::<FullControlProfile>().await
    }

    async fn run_for<P>(mut self) -> Result<(), AgentdError>
    where
        P: ControlProfile + 'static,
    {
        let mut connections = tokio::task::JoinSet::new();
        let mut failure = None;
        loop {
            let accepted = tokio::select! {
                biased;
                _ = self.cancellation.cancelled() => break,
                Some(completion) = connections.join_next(), if !connections.is_empty() => {
                    retain_control_connection_failure(&mut failure, completion);
                    continue;
                }
                accepted = self.listener.accept() => accepted,
            };
            let stream = match accepted {
                Ok(stream) => stream,
                Err(error) => {
                    failure.get_or_insert_with(|| error.into());
                    break;
                }
            };
            // Socket path permissions protect rendezvous, but same-UID peers
            // still need a kernel-authenticated identity check before they can
            // consume a connection slot or submit any control frame.
            // The validated inherited socket remains in Root's custody.
            // Ordinary bindings retain the current-user-only peer boundary.
            #[cfg(target_os = "linux")]
            let authenticated = if self.root_path_custody {
                stream
                    .ensure_current_user_or_root_peer()
                    .map_err(AgentdError::Io)
            } else {
                ensure_control_peer(&stream)
            };
            #[cfg(all(unix, not(target_os = "linux")))]
            let authenticated = ensure_control_peer(&stream);
            #[cfg(unix)]
            if let Err(error) = authenticated {
                eprintln!("rejecting unauthenticated Agentd control peer: {error}");
                continue;
            }
            let Ok(permit) = Arc::clone(&self.connections).try_acquire_owned() else {
                // Pending Windows connections have not authenticated yet.
                #[cfg(not(windows))]
                {
                    let mut stream = stream;
                    let _ = timeout(OVERLOAD_WRITE_TIMEOUT, async {
                        stream.write_all(AGENTD_CONTROL_OVERLOAD_FRAME).await?;
                        stream.shutdown().await
                    })
                    .await;
                }
                continue;
            };
            let state = Arc::clone(&self.state);
            let cancellation = self.cancellation.child_token();
            let execution = crate::NeuralCognitiveExecutionV1::with_deadline(
                std::time::Instant::now() + IO_TIMEOUT,
                cancellation.clone(),
            );
            connections.spawn(async move {
                let _permit = permit;
                let _cancel_on_exit = cancellation.drop_guard();
                let observation = Arc::new(diagnostics::ConnectionObservation::default());
                let result = diagnostics::observe(Arc::clone(&observation), async move {
                    #[cfg(windows)]
                    let stream = tokio::time::timeout_at(
                        tokio::time::Instant::from_std(execution.deadline()),
                        stream.authenticate(),
                    )
                    .await
                    .map_err(|_| {
                        AgentdError::Protocol("agentd control connection timed out".into())
                    })??;
                    serve_connection_for::<P>(stream, state, &execution).await
                })
                .await;
                observed_connection_result(Ok(result), &observation)
            });
        }
        // Stop admission, then join every accepted request. Dropping this
        // required control task aborts its owned children through the JoinSet.
        while let Some(completion) = connections.join_next().await {
            retain_control_connection_failure(&mut failure, completion);
        }
        if let Some(error) = failure {
            return Err(error);
        }
        #[cfg(target_os = "linux")]
        if let Some(completion) = self.source_capture_completion.take() {
            completion.acknowledge_original_control_completion()?;
        }
        Ok(())
    }
    #[cfg(target_os = "linux")]
    pub(crate) async fn run_notes(mut self) -> Result<(), AgentdError> {
        let mut connections = tokio::task::JoinSet::new();
        let mut failure = None;
        loop {
            let accepted = tokio::select! {
                biased;
                _ = self.cancellation.cancelled() => break,
                Some(completion) = connections.join_next(), if !connections.is_empty() => {
                    retain_control_connection_failure(&mut failure, completion);
                    continue;
                }
                accepted = self.listener.accept() => accepted,
            };
            let stream = match accepted {
                Ok(stream) => stream,
                Err(error) => {
                    failure.get_or_insert_with(|| error.into());
                    break;
                }
            };
            // Root keeps the inherited pathname and its supervisor access.
            // Ordinary Notes bindings keep the original owner-only peer gate.
            let authenticated = if self.root_path_custody {
                stream
                    .ensure_current_user_or_root_peer()
                    .map_err(AgentdError::Io)
            } else {
                ensure_control_peer(&stream)
            };
            if let Err(error) = authenticated {
                eprintln!("rejecting unauthenticated Agentd control peer: {error}");
                continue;
            }
            let Ok(permit) = Arc::clone(&self.connections).try_acquire_owned() else {
                let mut stream = stream;
                let _ = timeout(OVERLOAD_WRITE_TIMEOUT, async {
                    stream.write_all(AGENTD_CONTROL_OVERLOAD_FRAME).await?;
                    stream.shutdown().await
                })
                .await;
                continue;
            };
            let state = Arc::clone(&self.state);
            let cancellation = self.cancellation.child_token();
            let execution = crate::NeuralCognitiveExecutionV1::with_deadline(
                std::time::Instant::now() + IO_TIMEOUT,
                cancellation.clone(),
            );
            connections.spawn(async move {
                let _permit = permit;
                let _cancel_on_exit = cancellation.drop_guard();
                let observation = Arc::new(diagnostics::ConnectionObservation::default());
                let result = diagnostics::observe(
                    Arc::clone(&observation),
                    serve_connection_for::<NotesControlProfile>(stream, state, &execution),
                )
                .await;
                observed_connection_result(Ok(result), &observation)
            });
        }
        // Stop admission, then join all accepted requests. Dropping this task
        // drops the owned JoinSet; no accepted continuation is detached here.
        while let Some(completion) = connections.join_next().await {
            retain_control_connection_failure(&mut failure, completion);
        }
        if let Some(error) = failure {
            return Err(error);
        }
        #[cfg(target_os = "linux")]
        if let Some(completion) = self.source_capture_completion.take() {
            completion.acknowledge_original_control_completion()?;
        }
        Ok(())
    }
}

fn observed_connection_result(
    result: Result<Result<(), AgentdError>, tokio::time::error::Elapsed>,
    observation: &diagnostics::ConnectionObservation,
) -> Result<(), AgentdError> {
    match result {
        Ok(Ok(())) => Ok(()),
        Ok(Err(error)) => {
            let class = if matches!(
                &error,
                AgentdError::Protocol(message) if message == "agentd control connection timed out"
            ) {
                "timeout"
            } else {
                diagnostics::handler_error_class(&error)
            };
            eprintln!("{}", observation.failure(class));
            Err(error)
        }
        Err(_) => {
            eprintln!("{}", observation.failure("timeout"));
            Err(AgentdError::Protocol(
                "agentd control connection timed out".into(),
            ))
        }
    }
}

fn retain_control_connection_failure(
    failure: &mut Option<AgentdError>,
    completion: Result<Result<(), AgentdError>, tokio::task::JoinError>,
) {
    let error = match completion {
        Ok(Ok(())) => return,
        Ok(Err(error)) => error,
        Err(error) => {
            AgentdError::Protocol(format!("agentd control connection task failed: {error}"))
        }
    };
    if failure.is_none() {
        *failure = Some(error);
    }
}

#[cfg(not(windows))]
impl Drop for AgentdControlServer {
    fn drop(&mut self) {
        #[cfg(target_os = "linux")]
        if self.root_path_custody {
            return;
        }
        // On Windows the path is not unlinked by an old owner: a newer
        // generation can own the same rendezvous after a restart.
        #[cfg(unix)]
        {
            // A displaced predecessor must not unlink a successor's rendezvous or
            // another replacement object. The private namespace still belongs to
            // the trusted operator; this is not an atomic unlink against a hostile
            // same-UID process changing the path between observation and removal.
            match control_socket_identity(&self.socket_path) {
                Ok(Some(identity)) if identity == self.socket_identity => {}
                Ok(_) => return,
                Err(error) if error.kind() == ErrorKind::NotFound => return,
                Err(error) => {
                    eprintln!(
                        "failed to inspect owned agentd control socket {}: {error}",
                        self.socket_path.display()
                    );
                    return;
                }
            }
            if let Err(error) = std::fs::remove_file(&self.socket_path)
                && error.kind() != ErrorKind::NotFound
            {
                eprintln!(
                    "failed to remove agentd control socket {}: {error}",
                    self.socket_path.display()
                );
            }
        }
    }
}

#[cfg(unix)]
fn control_socket_identity(path: &Path) -> std::io::Result<Option<(u64, u64)>> {
    use std::os::unix::fs::FileTypeExt;
    use std::os::unix::fs::MetadataExt;

    let metadata = std::fs::symlink_metadata(path)?;
    Ok(metadata
        .file_type()
        .is_socket()
        .then_some((metadata.dev(), metadata.ino())))
}

// A20 diagnostic only. Bounds come from the unchanged single original A:
// 300_000ms lifetime, 50ms InFlight sleeps, one terminal Completed branch.
// Each fixed kind has a separate finite quota. Existing logger caps are intact.
// Only fixed phases, clocks and the existing request header ID are recorded.
pub(crate) struct OriginalAProgressTraceV20 {
    id: usize,
    kind: &'static str,
    scope_limit: usize,
    event_limit: usize,
    request_id: Option<u64>,
    started: std::time::Instant,
    deadline: Option<std::time::Instant>,
    events: std::sync::atomic::AtomicUsize,
}

impl OriginalAProgressTraceV20 {
    pub(crate) fn begin(
        kind: &'static str,
        request_id: Option<u64>,
        deadline: Option<std::time::Instant>,
    ) -> Self {
        static OBJECTIVE_CONTROL: std::sync::atomic::AtomicUsize =
            std::sync::atomic::AtomicUsize::new(0);
        static PROGRESS_CONTROL: std::sync::atomic::AtomicUsize =
            std::sync::atomic::AtomicUsize::new(0);
        static PROGRESS_HANDLER: std::sync::atomic::AtomicUsize =
            std::sync::atomic::AtomicUsize::new(0);
        static INITIAL_SOURCE: std::sync::atomic::AtomicUsize =
            std::sync::atomic::AtomicUsize::new(0);
        static TASK_OBSERVATION: std::sync::atomic::AtomicUsize =
            std::sync::atomic::AtomicUsize::new(0);
        static PRODUCER_CURRENT: std::sync::atomic::AtomicUsize =
            std::sync::atomic::AtomicUsize::new(0);
        let (counter, scope_limit, event_limit) = match kind {
            "objective_control" => (Some(&OBJECTIVE_CONTROL), 1, 64),
            "progress_control" => (Some(&PROGRESS_CONTROL), 6_001, 64),
            "progress_handler" => (Some(&PROGRESS_HANDLER), 6_001, 64),
            "initial_source_observation" => (Some(&INITIAL_SOURCE), 2, 64),
            "task_observation" => (Some(&TASK_OBSERVATION), 5, 64),
            "producer_current" => (Some(&PRODUCER_CURRENT), 12_006, 512),
            _ => (None, 0, 0),
        };
        let trace = Self {
            id: counter.map_or(usize::MAX, |counter| {
                counter.fetch_add(1, std::sync::atomic::Ordering::Relaxed)
            }),
            kind,
            scope_limit,
            event_limit,
            request_id,
            started: std::time::Instant::now(),
            deadline,
            events: std::sync::atomic::AtomicUsize::new(0),
        };
        trace.phase("enter");
        trace
    }

    pub(crate) fn phase(&self, phase: &'static str) {
        if self.id >= self.scope_limit {
            return;
        }
        let event = self
            .events
            .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        if event >= self.event_limit {
            return;
        }
        static EPOCH: std::sync::OnceLock<std::time::Instant> = std::sync::OnceLock::new();
        let now = std::time::Instant::now();
        let epoch = EPOCH.get_or_init(|| now);
        let _ = std::io::Write::write_fmt(
            &mut std::io::stderr().lock(),
            format_args!(
                "HEPTA_A_PROGRESS_STAGE v=20 kind={} trace={} request_id={:?} phase={} elapsed_us={} process_us={} remaining_us={:?} event={} pid={} thread={:?}\n",
                self.kind,
                self.id,
                self.request_id,
                phase,
                now.saturating_duration_since(self.started).as_micros(),
                now.saturating_duration_since(*epoch).as_micros(),
                self.deadline
                    .map(|end| end.saturating_duration_since(now).as_micros()),
                event,
                std::process::id(),
                std::thread::current().id(),
            ),
        );
    }

    fn mark(trace: &Option<Self>, phase: &'static str) {
        if let Some(trace) = trace {
            trace.phase(phase);
        }
    }
}

impl Drop for OriginalAProgressTraceV20 {
    fn drop(&mut self) {
        self.phase("drop");
    }
}

// This private scope is installed only by the synchronous original producer
// precheck. Rc makes it non-Send; it never spans an await or owns a business
// guard. Nested scopes restore the previous diagnostic context on return/unwind.
thread_local! {
    static ORIGINAL_A_PRODUCER_TRACE_V20: std::cell::RefCell<Option<std::rc::Rc<OriginalAProgressTraceV20>>> =
        const { std::cell::RefCell::new(None) };
}

pub(crate) struct OriginalAProducerScopeV20 {
    trace: std::rc::Rc<OriginalAProgressTraceV20>,
    previous: Option<Option<std::rc::Rc<OriginalAProgressTraceV20>>>,
}

impl OriginalAProducerScopeV20 {
    pub(crate) fn begin() -> Self {
        let trace = std::rc::Rc::new(OriginalAProgressTraceV20::begin(
            "producer_current",
            None,
            None,
        ));
        let previous = ORIGINAL_A_PRODUCER_TRACE_V20
            .try_with(|slot| {
                let Ok(mut slot) = slot.try_borrow_mut() else {
                    return None;
                };
                Some(slot.replace(std::rc::Rc::clone(&trace)))
            })
            .ok()
            .flatten();
        if previous.is_none() {
            trace.phase("producer_scope_unavailable");
        }
        Self { trace, previous }
    }
}

impl Drop for OriginalAProducerScopeV20 {
    fn drop(&mut self) {
        self.trace.phase("producer_scope_exit");
        if let Some(previous) = self.previous.take() {
            let _ = ORIGINAL_A_PRODUCER_TRACE_V20.try_with(|slot| {
                if let Ok(mut slot) = slot.try_borrow_mut() {
                    *slot = previous;
                }
            });
        }
    }
}

pub(crate) fn original_a_producer_phase_v20(phase: &'static str) {
    let trace = ORIGINAL_A_PRODUCER_TRACE_V20
        .try_with(|slot| {
            slot.try_borrow()
                .ok()
                .and_then(|slot| slot.as_ref().cloned())
        })
        .ok()
        .flatten();
    if let Some(trace) = trace {
        trace.phase(phase);
    }
}

// The existing lookup logger accepts &str. Only these original fixed labels
// are copied into the producer-local diagnostic; its old TLS/counters stay as-is.
pub(crate) fn original_a_producer_lookup_phase_v20(phase: &str) {
    let phase = match phase {
        "task.current_first.before" => "task.current_first.before",
        "task.current_first.return" => "task.current_first.return",
        "task.original_journal.before" => "task.original_journal.before",
        "task.original_journal.return" => "task.original_journal.return",
        "task.current_final.before" => "task.current_final.before",
        "task.current_final.return" => "task.current_final.return",
        "live.control_first.before" => "live.control_first.before",
        "live.control_first.return" => "live.control_first.return",
        "live.authorities.before" => "live.authorities.before",
        "live.authorities.return" => "live.authorities.return",
        "live.control_final.before" => "live.control_final.before",
        "live.control_final.return" => "live.control_final.return",
        "live.artifact_lock.before" => "live.artifact_lock.before",
        "live.artifact_lock.return" => "live.artifact_lock.return",
        "live.selection_lock.before" => "live.selection_lock.before",
        "live.selection_lock.return" => "live.selection_lock.return",
        "live.artifact_revalidation.before" => "live.artifact_revalidation.before",
        "live.artifact_revalidation.return" => "live.artifact_revalidation.return",
        "live.retained_use.before" => "live.retained_use.before",
        "live.retained_use.return" => "live.retained_use.return",
        _ => return,
    };
    original_a_producer_phase_v20(phase);
}

async fn serve_connection_for<P: ControlProfile>(
    stream: ControlStream,
    state: Arc<AgentdState>,
    execution: &crate::NeuralCognitiveExecutionV1,
) -> Result<(), AgentdError> {
    // Preserve one total transport deadline for ordinary control requests.
    // Circuit execution keeps its independently bounded original owner alive.
    let ordinary_deadline = tokio::time::Instant::from_std(execution.deadline());
    let (reader, mut writer) = tokio::io::split(stream);
    let frame = tokio::time::timeout_at(ordinary_deadline, frames::read_frame(reader))
        .await
        .map_err(|_| AgentdError::Protocol("agentd control connection timed out".into()))??;
    record_phase(ControlPhase::DecodeFrame);
    let request: AgentdRequest = serde_json::from_slice(&frame)?;
    let original_a_trace = match &request.method {
        crate::AgentdMethod::ObjectiveStart { .. } => Some(OriginalAProgressTraceV20::begin(
            "objective_control",
            Some(request.request_id),
            Some(execution.deadline()),
        )),
        crate::AgentdMethod::Q24OriginalInitialTaskProgress { .. } => {
            Some(OriginalAProgressTraceV20::begin(
                "progress_control",
                Some(request.request_id),
                Some(execution.deadline()),
            ))
        }
        _ => None,
    };
    let circuit_admission = request.schema_version == AGENTD_CONTROL_SCHEMA_VERSION
        && state.circuit_task_enabled()
        && matches!(&request.method, crate::AgentdMethod::ObjectiveStart { .. });
    let response = if request.schema_version != AGENTD_CONTROL_SCHEMA_VERSION {
        error_response(
            &state,
            request.request_id,
            request.spawn_generation,
            "unsupported_schema",
            "unsupported agentd control schema",
        )
    } else {
        let request_id = request.request_id;
        let spawn_generation = request.spawn_generation;
        // Keep the accepted permit until the original Circuit owner and all
        // publication postchecks finish. Its RunStart, AuthBus and lifecycle
        // budgets remain authoritative across a lost transport acknowledgement.
        OriginalAProgressTraceV20::mark(&original_a_trace, "handler_before");
        let outcome = if circuit_admission {
            P::response(&state, request, execution).await
        } else {
            tokio::time::timeout_at(ordinary_deadline, P::response(&state, request, execution))
                .await
                .inspect_err(|_| {
                    OriginalAProgressTraceV20::mark(&original_a_trace, "handler_timeout")
                })
                .map_err(|_| AgentdError::Protocol("agentd control connection timed out".into()))?
        };
        OriginalAProgressTraceV20::mark(
            &original_a_trace,
            if outcome.is_ok() {
                "handler_return_ok"
            } else {
                "handler_return_error"
            },
        );
        match outcome {
            Ok(response) => response,
            Err(error) => error_response(
                &state,
                request_id,
                spawn_generation,
                "request_rejected",
                &error.to_string(),
            ),
        }
    };
    record_phase(ControlPhase::EncodeResponse);
    OriginalAProgressTraceV20::mark(&original_a_trace, "response_encode_before");
    let mut bytes = serde_json::to_vec(&response)?;
    bytes.push(b'\n');
    if bytes.len() as u64 > MAX_CONTROL_FRAME_BYTES {
        return Err(AgentdError::Protocol(
            "agentd control response exceeded frame bound".to_string(),
        ));
    }
    record_phase(ControlPhase::WriteResponse);
    let completed_circuit = circuit_admission
        && matches!(&response.payload, AgentdPayload::ObjectiveRun(receipt)
            if receipt.disposition.eq("circuit_succeeded"));
    OriginalAProgressTraceV20::mark(&original_a_trace, "response_write_before");
    let written = if circuit_admission {
        frames::write_frame(&mut writer, &bytes).await
    } else {
        tokio::time::timeout_at(ordinary_deadline, frames::write_frame(&mut writer, &bytes))
            .await
            .inspect_err(|_| {
                OriginalAProgressTraceV20::mark(&original_a_trace, "response_write_timeout")
            })
            .map_err(|_| AgentdError::Protocol("agentd control connection timed out".into()))?
    };
    OriginalAProgressTraceV20::mark(
        &original_a_trace,
        if written.is_ok() {
            "response_write_return_ok"
        } else {
            "response_write_return_error"
        },
    );
    match written {
        // Only the actual successful owner result tolerates its terminal ACK
        // being lost; a failed or pending response still reports that write error.
        Err(AgentdError::Io(error))
            if completed_circuit
                && matches!(
                    error.kind(),
                    ErrorKind::BrokenPipe | ErrorKind::ConnectionReset
                ) =>
        {
            Ok(())
        }
        result => result,
    }
}

fn error_response(
    state: &AgentdState,
    request_id: u64,
    spawn_generation: u64,
    code: &str,
    message: &str,
) -> AgentdResponse {
    AgentdResponse {
        schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
        request_id,
        agent_id: state.identity().agent_id.clone(),
        spawn_generation: state.identity().spawn_generation,
        current_generation: spawn_generation,
        payload: AgentdPayload::Error {
            code: code.to_string(),
            message: bounded_message(message),
        },
    }
}

fn bounded_message(message: &str) -> String {
    message.chars().take(512).collect()
}

#[cfg(not(windows))]
async fn prepare_socket(socket_path: &Path) -> Result<(), AgentdError> {
    let parent = socket_path.parent().ok_or_else(|| {
        AgentdError::Invalid("agentd control socket has no parent directory".to_string())
    })?;
    codex_uds::prepare_private_socket_directory(parent)
        .await
        .map_err(|error| io_context("prepare agentd control socket directory", parent, error))?;
    // Winsock may report ConnectionRefused for a socket pathname that has
    // never existed. Confirm absence without following a link or treating
    // an inspection error as absence.
    match tokio::fs::symlink_metadata(socket_path).await {
        Ok(_metadata) => {
            #[cfg(unix)]
            {
                use std::os::unix::fs::FileTypeExt;

                if !_metadata.file_type().is_socket() {
                    return Err(AgentdError::Io(std::io::Error::new(
                        ErrorKind::AlreadyExists,
                        format!(
                            "agentd control socket path is not a stale socket: {}",
                            socket_path.display()
                        ),
                    )));
                }
            }
        }
        Err(error) if error.kind() == ErrorKind::NotFound => return Ok(()),
        Err(error) => {
            return Err(io_context(
                "inspect agentd control socket",
                socket_path,
                error,
            ));
        }
    }
    match UnixStream::connect(socket_path).await {
        Ok(_) => {
            return Err(AgentdError::Io(std::io::Error::new(
                ErrorKind::AddrInUse,
                format!(
                    "agentd control socket is already live at {}",
                    socket_path.display()
                ),
            )));
        }
        Err(error)
            if matches!(
                error.kind(),
                ErrorKind::NotFound | ErrorKind::ConnectionRefused
            ) => {}
        Err(error) => {
            return Err(io_context(
                /* operation */ "probe existing agentd control socket",
                /* path */ socket_path,
                /* source */ error,
            ));
        }
    }
    // A failed connection probe does not prove that the pathname is absent.
    // Recheck without following links before classifying an existing entry.
    match tokio::fs::symlink_metadata(socket_path).await {
        Ok(_) => {}
        Err(error) if error.kind() == ErrorKind::NotFound => return Ok(()),
        Err(error) => {
            return Err(io_context(
                "inspect agentd control socket after probe",
                socket_path,
                error,
            ));
        }
    }
    if codex_uds::is_stale_socket_path(socket_path)
        .await
        .map_err(|error| io_context("inspect stale agentd control socket", socket_path, error))?
    {
        tokio::fs::remove_file(socket_path).await.map_err(|error| {
            io_context("remove stale agentd control socket", socket_path, error)
        })?;
        Ok(())
    } else {
        Err(AgentdError::Io(std::io::Error::new(
            ErrorKind::AlreadyExists,
            format!(
                "agentd control socket path is not a stale socket: {}",
                socket_path.display()
            ),
        )))
    }
}

#[cfg(unix)]
async fn set_owner_only(path: &Path) -> Result<(), AgentdError> {
    use std::os::unix::fs::PermissionsExt;

    tokio::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))
        .await
        .map_err(|error| {
            io_context(
                "set owner-only agentd control socket permissions",
                path,
                error,
            )
        })?;
    Ok(())
}

#[cfg(all(not(unix), not(windows)))]
async fn set_owner_only(_path: &Path) -> Result<(), AgentdError> {
    Ok(())
}

#[cfg(unix)]
fn ensure_control_peer(stream: &UnixStream) -> Result<(), AgentdError> {
    stream.ensure_current_user_peer().map_err(AgentdError::Io)
}

#[cfg(all(test, unix))]
#[path = "control_lifecycle_tests.rs"]
mod control_lifecycle_tests;

#[cfg(test)]
#[path = "control_native_tests.rs"]
mod native_tests;
#[cfg(all(test, windows))]
#[path = "control_peer_tests.rs"]
mod peer_auth_tests;

#[cfg(all(test, unix))]
mod tests {
    use super::*;

    fn control_owner_test_state(root: &Path) -> anyhow::Result<Arc<AgentdState>> {
        let fleet_path = root.join("fleet");
        let fleet_root = codex_hepta_paths::HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = codex_hepta_fleet::FleetRegistry::initialize(fleet_root.clone())?;
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace)?;
        let agent_id =
            codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        let record = registry.register(codex_hepta_fleet::AgentManifest::new(
            agent_id.clone(),
            codex_hepta_fleet::WorkspaceBinding::new(&workspace, &fleet_root)?,
            codex_hepta_fleet::ResourceBudget::local_default(),
        )?)?;
        registry.compare_and_transition(
            &agent_id,
            /* expected_generation */ 0,
            codex_hepta_fleet::AgentLifecycle::Starting,
        )?;
        let identity = crate::AgentdIdentity {
            agent_id,
            layout: record.layout.clone(),
            spawn_generation: 1,
            fleet_root: fleet_path,
            workspace,
            resources: record.manifest.resources,
            home_root: record.layout.home_root().to_path_buf(),
            run_root: record.layout.run_root().to_path_buf(),
            control_socket: root.join("control.sock"),
            app_server_socket: root.join("app.sock"),
        };
        Ok(Arc::new(AgentdState::new_with_intuition_profile(
            identity,
            registry,
            /* event_capacity */ 16,
            crate::intuition_policy_serving::ServingProfile::Production,
        )?))
    }

    #[tokio::test]
    async fn control_server_drop_removes_its_own_socket() -> anyhow::Result<()> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().canonicalize()?;
        let state = control_owner_test_state(&root)?;
        let socket = root.join("control.sock");
        let server =
            AgentdControlServer::bind(socket.clone(), state, CancellationToken::new()).await?;
        assert!(control_socket_identity(&socket)?.is_some());
        drop(server);
        assert!(matches!(
            std::fs::symlink_metadata(&socket),
            Err(error) if error.kind() == ErrorKind::NotFound
        ));
        Ok(())
    }

    #[tokio::test]
    async fn control_server_drop_keeps_a_live_successor_socket() -> anyhow::Result<()> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().canonicalize()?;
        let state = control_owner_test_state(&root)?;
        let socket = root.join("control.sock");
        let predecessor =
            AgentdControlServer::bind(socket.clone(), Arc::clone(&state), CancellationToken::new())
                .await?;
        let predecessor_identity = control_socket_identity(&socket)?;
        // This fixture owns the private directory and replaces its own rendezvous.
        std::fs::remove_file(&socket)?;
        let mut successor =
            AgentdControlServer::bind(socket.clone(), state, CancellationToken::new()).await?;
        let successor_identity = control_socket_identity(&socket)?;
        assert_ne!(predecessor_identity, successor_identity);
        drop(predecessor);
        assert_eq!(control_socket_identity(&socket)?, successor_identity);
        let client = UnixStream::connect(&socket).await?;
        let peer = successor.listener.accept().await?;
        ensure_control_peer(&peer)?;
        drop(peer);
        drop(client);
        drop(successor);
        assert!(matches!(
            std::fs::symlink_metadata(&socket),
            Err(error) if error.kind() == ErrorKind::NotFound
        ));
        Ok(())
    }

    #[tokio::test]
    async fn control_socket_identity_matches_the_bound_path_after_permission_setup()
    -> anyhow::Result<()> {
        let temp = tempfile::tempdir()?;
        let socket = temp.path().join("control.sock");
        let unrelated = temp.path().join("state");
        std::fs::write(&unrelated, b"state")?;
        let _listener = UnixListener::bind(&socket).await?;
        let identity = control_socket_identity(&socket)?;
        assert!(identity.is_some());
        set_owner_only(&socket).await?;
        assert_eq!(control_socket_identity(&socket)?, identity);
        assert_eq!(control_socket_identity(&unrelated)?, None);
        Ok(())
    }

    #[tokio::test]
    async fn control_peer_check_runs_before_control_frames() {
        let temp_dir = tempfile::tempdir().expect("temporary directory");
        let socket_path = temp_dir.path().join("agentd-control.sock");
        let mut listener = UnixListener::bind(&socket_path)
            .await
            .expect("control listener should bind");
        let client_path = socket_path.clone();
        let client_task = tokio::spawn(async move { UnixStream::connect(client_path).await });
        let server_stream = listener
            .accept()
            .await
            .expect("control peer should connect");
        ensure_control_peer(&server_stream).expect("same-UID control peer should pass");
        let _client_stream = client_task
            .await
            .expect("client task should join")
            .expect("client should connect");
    }

    #[test]
    fn accept_path_authenticates_before_consuming_a_permit() {
        let source = include_str!("control.rs");
        let peer_check = source
            .find("ensure_control_peer(&stream)")
            .expect("accept path must authenticate the peer");
        let permit = source
            .find("try_acquire_owned")
            .expect("accept path must retain the bounded permit");
        assert!(
            peer_check < permit,
            "peer authentication must precede permit allocation"
        );
    }
}

#[cfg(all(test, not(windows)))]
#[path = "control_socket_tests.rs"]
mod socket_tests;

#[cfg(all(test, target_os = "linux"))]
#[path = "control_circuit_completion_test_support.rs"]
mod circuit_completion_test_support;

#[cfg(all(test, unix))]
#[path = "control_connection_shutdown_tests.rs"]
mod connection_shutdown_tests;
