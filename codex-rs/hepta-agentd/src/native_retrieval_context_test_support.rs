use super::super::*;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::NativeRetrievalInputV1;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use std::os::unix::fs::PermissionsExt;
use std::sync::Condvar;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::time::Duration;
use tokio::task::JoinHandle;

#[derive(Clone)]
pub(super) enum Mode {
    Normal,
    RejectReplyCustody,
    Pause(Arc<Pause>),
}

pub(super) struct Pause {
    pub entered: tokio::sync::Notify,
    released: Mutex<bool>,
    wake: Condvar,
}
impl Pause {
    pub fn new() -> Arc<Self> {
        Arc::new(Self {
            entered: tokio::sync::Notify::new(),
            released: Mutex::new(false),
            wake: Condvar::new(),
        })
    }
    pub fn release(&self) {
        *self.released.lock().expect("gate") = true;
        self.wake.notify_all();
    }
}

struct Probe {
    context: Arc<Context>,
    journal: PathBuf,
    mode: Mode,
    armed: Arc<AtomicBool>,
    runtime_calls: AtomicUsize,
}
impl CurrentMemoryRetrievalContext for Probe {
    fn current(
        &self,
        owner: &AgentId,
        generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        let value = self.context.current(owner, generation)?;
        // Configuration validates the real provider before a native journal exists.
        // Keep that call in the shared total, but arm runtime fault injection only
        // after configuration has succeeded.
        if !self.armed.load(Ordering::SeqCst) {
            return Ok(value);
        }
        let call = self.runtime_calls.fetch_add(1, Ordering::SeqCst) + 1;
        // Runtime callbacks execute only after the real host sent.
        // Inspect bytes, never open a second control owner.
        let retained = std::fs::read_to_string(&self.journal).map_err(|e| e.to_string())?;
        if !retained.lines().any(|line| {
            line.starts_with("native-retrieval-exchange-v1|") && line.contains("\"kind\":\"begin\"")
        }) {
            return Err("RPC was sent without original durable correlation".into());
        }
        match &self.mode {
            Mode::RejectReplyCustody if call == 4 => {
                std::fs::set_permissions(&self.journal, std::fs::Permissions::from_mode(0o644))
                    .map_err(|e| e.to_string())?
            }
            Mode::Pause(gate) if call == 1 => {
                gate.entered.notify_one();
                let (released, waited) = gate
                    .wake
                    .wait_timeout_while(
                        gate.released.lock().map_err(|e| e.to_string())?,
                        Duration::from_secs(5),
                        |released| !*released,
                    )
                    .map_err(|e| e.to_string())?;
                if waited.timed_out() && !*released {
                    return Err("bounded fixture gate expired".into());
                }
            }
            Mode::Normal | Mode::RejectReplyCustody | Mode::Pause(_) => {}
        }
        Ok(value)
    }
}

pub(super) struct SocketFixture {
    pub root: tempfile::TempDir,
    _socket_root: tempfile::TempDir,
    pub config: AgentdConfig,
    pub context: Arc<Context>,
    pub setup_calls: usize,
    pub driver: AppServerModelDriver,
    pub journal: PathBuf,
    cancellation: CancellationToken,
    task: Option<JoinHandle<Result<(), crate::AgentdError>>>,
    pause: Option<Arc<Pause>>,
}

impl SocketFixture {
    pub async fn new(mode: Mode) -> Self {
        let Inputs {
            _root,
            config,
            registry,
            path,
            pin,
            ..
        } = inputs().await;
        let identity = config.identity().clone();
        let journal = _root
            .path()
            .canonicalize()
            .expect("original root")
            .join("native-retrieval.journal");
        let memory = Arc::new(
            CognitiveStore::open(&identity.layout)
                .await
                .expect("actual Memory"),
        );
        let context = Context::seed(&memory, &identity).await;
        let armed = Arc::new(AtomicBool::new(false));
        let provider: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(Probe {
            context: Arc::clone(&context),
            journal: journal.clone(),
            mode: mode.clone(),
            armed: Arc::clone(&armed),
            runtime_calls: AtomicUsize::new(0),
        });
        let (bootstrap, _activation) =
            load(&path, pin, &identity).expect("same original signed owners");
        let config = config
            .with_cognitive_retrieval_context(provider)
            .expect("provider")
            .with_shared_terminal_process_bootstrap(bootstrap)
            .expect("bootstrap")
            .with_shared_terminal_retrieval_learning()
            .expect("same writer");
        let setup_calls = context.calls.load(Ordering::SeqCst);
        assert!(
            setup_calls > 0,
            "configuration validates the actual provider"
        );
        armed.store(true, Ordering::SeqCst);
        let state = state(&config, registry, memory);
        let socket_root = tempfile::Builder::new()
            .prefix("hepta-n2-")
            .tempdir_in("/tmp")
            .expect("short Unix socket root");
        let socket = socket_root
            .path()
            .canonicalize()
            .expect("canonical socket root")
            .join("r.sock");
        let cancellation = CancellationToken::new();
        let server =
            crate::control::AgentdControlServer::bind(socket.clone(), state, cancellation.clone())
                .await
                .expect("real Agentd control socket");
        let driver = AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: socket,
            agent_id: identity.agent_id,
            generation: identity.spawn_generation,
            model: "retrieval-only-no-model-dispatch".into(),
            timeout: Duration::from_secs(10),
        })
        .expect("real worker host");
        Self {
            root: _root,
            _socket_root: socket_root,
            config,
            context,
            setup_calls,
            driver,
            journal,
            cancellation,
            task: Some(tokio::spawn(server.run())),
            pause: if let Mode::Pause(gate) = mode {
                Some(gate)
            } else {
                None
            },
        }
    }
    pub fn open(&self) -> DurableInferenceControl {
        DurableInferenceControl::open(&self.journal, 16).expect("original native owner")
    }
    pub async fn close(&mut self) {
        if let Some(gate) = &self.pause {
            gate.release();
        }
        self.cancellation.cancel();
        if let Some(task) = self.task.take() {
            task.await.expect("join actual socket").expect("clean stop");
        }
    }
}
impl Drop for SocketFixture {
    fn drop(&mut self) {
        if let Some(gate) = &self.pause {
            gate.release();
        }
        self.cancellation.cancel();
    }
}

pub(super) fn input() -> NativeRetrievalInputV1 {
    // The same name as the real signed Decision in inputs(), but the revision
    // and run-envelope fields remain caller claims: N2a does not authenticate RunStart.
    NativeRetrievalInputV1 {
        query: "lemon".into(),
        limit: 4,
        ledger_binding_digest: Sha256Digest::for_bytes(b"native-ledger-binding")
            .as_str()
            .to_owned(),
        run_id: decision("process-bootstrap-original")
            .episode_id
            .to_string(),
        run_revision: 1,
        run_context_digest: digest("fixture-retained-run-context").to_string(),
        run_envelope_digest: digest("fixture-retained-run-envelope").to_string(),
    }
}
