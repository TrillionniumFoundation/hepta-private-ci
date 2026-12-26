//! The actual Circuit spawn_blocking lane retains its original process File.
//! These fixtures exercise runtime custody, not inference or task authorization.

use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::io;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc as sync_mpsc;
use std::time::Duration;

use codex_hepta_automation::AutomationStore;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use tokio::sync::oneshot;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

use super::CircuitTaskHandleV1;
use super::CircuitTaskRuntimeBootstrapV1;
use super::DirectTaskHandle;
use super::OwnerLoop;
use super::TaskHandleRoute;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdState;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
const WATCHDOG: Duration = Duration::from_secs(/*secs*/ 5);

struct Fixture {
    directory: tempfile::TempDir,
    identity: AgentdIdentity,
    state: Arc<AgentdState>,
    store: AutomationStore,
}

impl Fixture {
    async fn new() -> TestResult<Self> {
        let directory = tempfile::tempdir()?;
        let root = directory.path().canonicalize()?;
        let fleet_path = root.join("fleet");
        let fleet_root = HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = FleetRegistry::initialize(fleet_root.clone())?;
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace)?;
        let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?;
        let binding = WorkspaceBinding::new(&workspace, &fleet_root)?;
        let manifest =
            AgentManifest::new(agent_id.clone(), binding, ResourceBudget::local_default())?;
        let record = registry.register(manifest)?;
        registry.compare_and_transition(
            &agent_id,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )?;
        let identity = AgentdIdentity {
            agent_id,
            layout: record.layout.clone(),
            spawn_generation: 1,
            fleet_root: fleet_path,
            workspace,
            resources: record.manifest.resources,
            home_root: record.layout.home_root().to_path_buf(),
            run_root: record.layout.run_root().to_path_buf(),
            control_socket: record.layout.agentd_control_socket().to_path_buf(),
            app_server_socket: record.layout.app_server_socket().to_path_buf(),
        };
        let state = Arc::new(AgentdState::new(
            identity.clone(),
            registry,
            /*event_capacity*/ 128,
        )?);
        let store = AutomationStore::open(&identity.layout).await?;
        state.attach_automation_store(store.clone())?;
        Ok(Self {
            directory,
            identity,
            state,
            store,
        })
    }

    fn bootstrap(&self, owner: OwnerLoop) -> CircuitTaskRuntimeBootstrapV1 {
        let (sender, receiver) = tokio::sync::mpsc::channel(/*buffer*/ 1);
        let handle = CircuitTaskHandleV1 {
            route: TaskHandleRoute::Direct {
                original: Arc::new(DirectTaskHandle {
                    sender,
                    generation: self.identity.spawn_generation + 1,
                    pending: Arc::new(std::sync::atomic::AtomicUsize::new(/*value*/ 0)),
                }),
            },
        };
        CircuitTaskRuntimeBootstrapV1 {
            identity: self.identity.clone(),
            handle,
            owner: Box::new(move |store, state, cancellation| {
                drop(receiver);
                owner(store, state, cancellation)
            }),
            process_writer_lifetime: None,
        }
    }
}

fn locked_writer(path: &Path) -> io::Result<Arc<File>> {
    let file = OpenOptions::new()
        .read(/*read*/ true)
        .write(/*write*/ true)
        .create_new(/*create_new*/ true)
        .open(path)?;
    file.try_lock()
        .map_err(|error| io::Error::other(error.to_string()))?;
    Ok(Arc::new(file))
}

fn original_writer_is_locked(path: &Path) -> io::Result<bool> {
    let probe = OpenOptions::new()
        .read(/*read*/ true)
        .write(/*write*/ true)
        .open(path)?;
    match probe.try_lock() {
        Err(TryLockError::WouldBlock) => Ok(true),
        Err(TryLockError::Error(error)) => Err(error),
        Ok(()) => {
            probe.unlock()?;
            Ok(false)
        }
    }
}

struct ObservedOwner {
    original: Weak<File>,
    path: PathBuf,
    dropped_while_held: Arc<AtomicBool>,
    retired: Option<oneshot::Sender<()>>,
}

impl Drop for ObservedOwner {
    fn drop(&mut self) {
        self.dropped_while_held.store(
            self.original.upgrade().is_some()
                && matches!(original_writer_is_locked(&self.path), Ok(true)),
            Ordering::SeqCst,
        );
        if let Some(retired) = self.retired.take() {
            let _ = retired.send(());
        }
    }
}

#[tokio::test]
async fn unstarted_circuit_owner_is_destroyed_before_original_process_writer() -> TestResult {
    let fixture = Fixture::new().await?;
    let path = fixture.directory.path().join("original-process-writer");
    let writer = locked_writer(&path)?;
    let original = Arc::downgrade(&writer);
    let dropped_while_held = Arc::new(AtomicBool::default());
    let observer = ObservedOwner {
        original: original.clone(),
        path: path.clone(),
        dropped_while_held: Arc::clone(&dropped_while_held),
        retired: None,
    };
    let bootstrap = fixture
        .bootstrap(Box::new(move |store, _state, _cancellation| {
            Box::pin(async move {
                store.close().await;
                drop(observer);
                Ok(())
            })
        }))
        .with_process_writer(Arc::clone(&writer))?
        .with_process_writer(Arc::clone(&writer))?;
    let same = bootstrap
        .process_writer_lifetime
        .as_ref()
        .is_some_and(|retained| Arc::ptr_eq(retained, &writer));
    drop(writer);
    let held_before_drop = original_writer_is_locked(&path);
    drop(bootstrap);
    let retired_before_writer = dropped_while_held.load(Ordering::SeqCst);
    let released_after_drop = original.upgrade().is_none();
    let locked_after_drop = original_writer_is_locked(&path);
    fixture.store.close().await;
    assert!(same);
    assert!(held_before_drop?);
    assert!(retired_before_writer);
    assert!(released_after_drop);
    assert!(!locked_after_drop?);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn aborting_outer_circuit_task_keeps_writer_until_blocking_owner_closes() -> TestResult {
    let fixture = Fixture::new().await?;
    let path = fixture.directory.path().join("original-process-writer");
    let writer = locked_writer(&path)?;
    let original = Arc::downgrade(&writer);
    let dropped_while_held = Arc::new(AtomicBool::default());
    let completed = Arc::new(AtomicBool::default());
    let saw_cancellation = Arc::new(AtomicBool::default());
    let (entered_tx, entered_rx) = oneshot::channel();
    let (release_tx, release_rx) = sync_mpsc::sync_channel(/*bound*/ 1);
    let (retired_tx, retired_rx) = oneshot::channel();
    let observer = ObservedOwner {
        original: original.clone(),
        path: path.clone(),
        dropped_while_held: Arc::clone(&dropped_while_held),
        retired: Some(retired_tx),
    };
    let worker_completed = Arc::clone(&completed);
    let worker_cancelled = Arc::clone(&saw_cancellation);
    let bootstrap = fixture
        .bootstrap(Box::new(move |store, _state, cancellation| {
            Box::pin(async move {
                let _ = entered_tx.send(());
                let released = release_rx.recv_timeout(WATCHDOG);
                worker_cancelled.store(cancellation.is_cancelled(), Ordering::SeqCst);
                // Observe actual SQLite close before the original owner retires.
                store.close().await;
                worker_completed.store(/*val*/ true, Ordering::SeqCst);
                drop(observer);
                released.map_err(|error| {
                    AgentdError::Protocol(format!("Circuit custody fixture release: {error}"))
                })?;
                Ok(())
            })
        }))
        .with_process_writer(Arc::clone(&writer))?;
    drop(writer);
    let state = Arc::clone(&fixture.state);
    let mut outer =
        tokio::spawn(async move { bootstrap.run(state, CancellationToken::new()).await });
    let entered = timeout(WATCHDOG, entered_rx).await;
    outer.abort();
    let joined = timeout(WATCHDOG, &mut outer).await;
    let outer_cancelled = matches!(&joined, Ok(Err(error)) if error.is_cancelled());
    if joined.is_err() {
        outer.abort();
        let _ = timeout(WATCHDOG, &mut outer).await;
    }
    let held_after_abort = original.upgrade().is_some();
    let locked_after_abort = original_writer_is_locked(&path);
    let release_sent = release_tx.send(()).is_ok();
    drop(release_tx);
    let retired = timeout(WATCHDOG, retired_rx).await;
    let released = timeout(WATCHDOG, async {
        while original.upgrade().is_some() {
            tokio::task::yield_now().await;
        }
    })
    .await;
    fixture.store.close().await;
    // Drain both observations before reporting any failed assertion.
    assert!(matches!(entered, Ok(Ok(()))));
    assert!(outer_cancelled);
    assert!(held_after_abort);
    assert!(locked_after_abort?);
    assert!(release_sent);
    assert!(matches!(retired, Ok(Ok(()))));
    assert!(completed.load(Ordering::SeqCst));
    assert!(saw_cancellation.load(Ordering::SeqCst));
    assert!(dropped_while_held.load(Ordering::SeqCst));
    assert!(released.is_ok());
    assert!(original.upgrade().is_none());
    assert!(!original_writer_is_locked(&path)?);
    Ok(())
}
