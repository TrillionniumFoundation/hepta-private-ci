//! Ordinary ownership regressions using controlled in-process Tokio tasks.
//! No Agentd/App Server/provider process or production authority is started.

use std::error::Error as _;
use std::future::Future;
use std::future::pending;
use std::future::poll_fn;
use std::sync::Arc;
use std::sync::Weak;
use std::task::Poll;

use anyhow::Context;
use codex_hepta_contracts::AgentId;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_paths::HeptaFleetRoot;
use tempfile::TempDir;
use tokio::sync::oneshot;
use tokio::task::JoinHandle;
use tokio_util::sync::CancellationToken;

use super::CognitiveTestHost;
use super::READY_TIMEOUT;
use super::StartupFailure;
use super::StartupTaskOutcome;
use super::TestResult;
use super::observe_startup_task;
use crate::AgentdError;

async fn unstarted_host(temp: &TempDir) -> TestResult<CognitiveTestHost> {
    let root = temp
        .path()
        .canonicalize()
        .context("canonical temporary root")?;
    let fleet_path = root.join("fleet");
    #[cfg(not(windows))]
    std::fs::create_dir_all(&fleet_path).context("create fleet root")?;
    #[cfg(windows)]
    drop(
        codex_utils_path::create_private_state_directory(&fleet_path)
            .context("create private fixture fleet root")?,
    );
    let owner = AgentId::parse("00000000-0000-4000-8000-0000000000f1").context("fixture owner")?;
    let layout = HeptaFleetRoot::parse(fleet_path)
        .context("fleet path")?
        .layout()
        .agent(&owner);
    let store = Arc::new(
        CognitiveStore::open(&layout)
            .await
            .context("open fixture store")?,
    );
    Ok(CognitiveTestHost {
        _root: root,
        agent_id: owner,
        layout,
        store,
        cancellation: CancellationToken::new(),
        control_task: None,
        app_server_task: None,
        #[cfg(unix)]
        restart: None,
    })
}

struct ResourceDropProbe {
    store: Weak<CognitiveStore>,
    observed: Option<oneshot::Sender<bool>>,
}

impl Drop for ResourceDropProbe {
    fn drop(&mut self) {
        if let Some(observed) = self.observed.take() {
            let _ = observed.send(self.store.upgrade().is_some());
        }
    }
}

fn resource_probe(host: &CognitiveTestHost) -> (ResourceDropProbe, oneshot::Receiver<bool>) {
    let (observed, receiver) = oneshot::channel();
    (
        ResourceDropProbe {
            store: Arc::downgrade(&host.store),
            observed: Some(observed),
        },
        receiver,
    )
}

fn pending_control(probe: ResourceDropProbe) -> JoinHandle<Result<(), AgentdError>> {
    tokio::spawn(async move {
        let _probe = probe;
        pending::<Result<(), AgentdError>>().await
    })
}

fn pending_app_server(probe: ResourceDropProbe) -> JoinHandle<std::io::Result<()>> {
    tokio::spawn(async move {
        let _probe = probe;
        pending::<std::io::Result<()>>().await
    })
}

async fn observed_drop(receiver: oneshot::Receiver<bool>) -> TestResult<bool> {
    let observed = tokio::time::timeout(READY_TIMEOUT, receiver)
        .await
        .context("bounded task-drop observation")?;
    Ok(observed.context("task sent its drop observation")?)
}

async fn wait_until_finished<T>(task: &JoinHandle<T>) -> TestResult<()> {
    tokio::time::timeout(READY_TIMEOUT, async {
        while !task.is_finished() {
            tokio::task::yield_now().await;
        }
    })
    .await
    .context("fixture task reaches its ordinary outcome")?;
    Ok(())
}

fn failed_control_result() -> Result<(), AgentdError> {
    panic!("controlled startup task outcome");
}

fn readiness_error() -> Box<dyn std::error::Error + Send + Sync> {
    std::io::Error::new(std::io::ErrorKind::TimedOut, "readiness fixture cause").into()
}

fn retained_startup_cause<'a>(
    error: &'a (dyn std::error::Error + Send + Sync + 'static),
) -> TestResult<&'a StartupFailure> {
    let failure = error
        .downcast_ref::<StartupFailure>()
        .context("startup failure retains cleanup diagnostics")?;
    let cause = failure
        .source()
        .and_then(|source| source.downcast_ref::<std::io::Error>())
        .context("original typed startup error remains the source")?;
    assert!(matches!(cause.kind(), std::io::ErrorKind::TimedOut));
    assert!(cause.to_string().contains("readiness fixture cause"));
    Ok(failure)
}

#[tokio::test]
async fn readiness_error_retains_cause_and_observes_both_tasks() -> TestResult<()> {
    let temp = TempDir::new().expect("temporary root");
    let mut host = unstarted_host(&temp).await?;
    let weak_store = Arc::downgrade(&host.store);
    let (control_probe, control_dropped) = resource_probe(&host);
    let (app_probe, app_dropped) = resource_probe(&host);
    host.control_task = Some(pending_control(control_probe));
    host.app_server_task = Some(tokio::spawn(async move {
        let _probe = app_probe;
        Err(std::io::Error::other("app fixture unavailable"))
    }));
    wait_until_finished(host.app_server_task.as_ref().expect("registered app task")).await?;

    let error = host
        .finish_startup(Err(readiness_error()))
        .await
        .expect_err("ordinary readiness error remains an error");
    let failure = retained_startup_cause(error.as_ref())?;
    assert!(matches!(&failure.control, StartupTaskOutcome::Cancelled));
    assert!(matches!(
        &failure.app_server,
        StartupTaskOutcome::WorkerError(message) if message == "app fixture unavailable"
    ));
    assert!(host.cancellation.is_cancelled());
    assert!(host.control_task.is_none());
    assert!(host.app_server_task.is_none());
    // The host still owns its resources while the explicit joins complete.
    assert!(observed_drop(control_dropped).await?);
    assert!(observed_drop(app_dropped).await?);
    assert!(weak_store.upgrade().is_some());
    drop(host);
    assert!(weak_store.upgrade().is_none());
    Ok(())
}

#[tokio::test]
async fn cancelled_startup_future_stops_each_registered_task() -> TestResult<()> {
    for register_app in [false, true] {
        let temp = TempDir::new().expect("temporary root");
        let mut host = unstarted_host(&temp).await?;
        let cancellation = host.cancellation.clone();
        let weak_store = Arc::downgrade(&host.store);
        let (control_probe, control_dropped) = resource_probe(&host);
        let (app_probe, app_dropped) = if register_app {
            let (probe, receiver) = resource_probe(&host);
            (Some(probe), Some(receiver))
        } else {
            (None, None)
        };
        {
            let startup = async move {
                host.control_task = Some(pending_control(control_probe));
                if let Some(probe) = app_probe {
                    host.app_server_task = Some(pending_app_server(probe));
                }
                let readiness = pending::<TestResult<()>>().await;
                host.finish_startup(readiness).await?;
                Ok::<_, Box<dyn std::error::Error + Send + Sync>>(host)
            };
            tokio::pin!(startup);
            // Reach the controlled readiness await, then cancel the caller's
            // future by dropping it. No task is deliberately detached.
            poll_fn(|context| {
                assert!(startup.as_mut().poll(context).is_pending());
                Poll::Ready(())
            })
            .await;
        }
        // Drop requested cancellation immediately. The subsequent receiver
        // waits are separate observations of the registered tasks' destruction.
        assert!(cancellation.is_cancelled());
        let _ = observed_drop(control_dropped).await?;
        if let Some(receiver) = app_dropped {
            let _ = observed_drop(receiver).await?;
        }
        assert!(weak_store.upgrade().is_none());
    }
    Ok(())
}

#[tokio::test]
async fn successful_startup_transfers_live_owner_until_shutdown() -> TestResult<()> {
    let temp = TempDir::new().expect("temporary root");
    let mut host = unstarted_host(&temp).await?;
    let cancellation = host.cancellation.clone();
    let weak_store = Arc::downgrade(&host.store);
    let (control_probe, control_dropped) = resource_probe(&host);
    let (app_probe, app_dropped) = resource_probe(&host);
    host.control_task = Some(pending_control(control_probe));
    host.app_server_task = Some(pending_app_server(app_probe));

    host.finish_startup(Ok(()))
        .await
        .expect("readiness success transfers the same owner");
    assert!(!cancellation.is_cancelled());
    assert!(
        host.control_task
            .as_ref()
            .is_some_and(|task| !task.is_finished())
    );
    assert!(
        host.app_server_task
            .as_ref()
            .is_some_and(|task| !task.is_finished())
    );
    let accepted = host;
    accepted.shutdown().await;
    assert!(cancellation.is_cancelled());
    assert!(observed_drop(control_dropped).await?);
    assert!(observed_drop(app_dropped).await?);
    assert!(weak_store.upgrade().is_none());
    Ok(())
}

#[tokio::test]
async fn elapsed_observation_keeps_the_unobserved_handle_owned() -> TestResult<()> {
    let temp = TempDir::new().expect("temporary root");
    let mut host = unstarted_host(&temp).await?;
    let (control_probe, control_dropped) = resource_probe(&host);
    host.control_task = Some(pending_control(control_probe));

    // Exercise the observer on a cooperative pending fixture with an already
    // elapsed deadline. This creates no blocking task or wall-clock delay.
    let outcome = observe_startup_task(&mut host.control_task, tokio::time::Instant::now()).await;
    assert!(matches!(outcome, StartupTaskOutcome::TimedOut));
    assert!(host.control_task.is_some());
    assert!(!host.cancellation.is_cancelled());

    let error = host
        .finish_startup(Err(readiness_error()))
        .await
        .expect_err("startup cause survives subsequent explicit cleanup");
    let failure = retained_startup_cause(error.as_ref())?;
    assert!(matches!(&failure.control, StartupTaskOutcome::Cancelled));
    assert!(matches!(&failure.app_server, StartupTaskOutcome::NoHandle));
    assert!(host.control_task.is_none());
    assert!(observed_drop(control_dropped).await?);
    Ok(())
}

#[tokio::test]
async fn failed_join_keeps_startup_cause_and_cleanup_outcome() -> TestResult<()> {
    let temp = TempDir::new().expect("temporary root");
    let mut host = unstarted_host(&temp).await?;
    let (control_probe, control_dropped) = resource_probe(&host);
    host.control_task = Some(tokio::spawn(async move {
        let _probe = control_probe;
        failed_control_result()
    }));
    wait_until_finished(host.control_task.as_ref().expect("registered control task")).await?;

    let error = host
        .finish_startup(Err(readiness_error()))
        .await
        .expect_err("join failure cannot turn failed startup into success");
    let failure = retained_startup_cause(error.as_ref())?;
    assert!(matches!(
        &failure.control,
        StartupTaskOutcome::JoinFailed(message) if message.contains("controlled startup task outcome")
    ));
    assert!(matches!(&failure.app_server, StartupTaskOutcome::NoHandle));
    assert!(host.control_task.is_none());
    assert!(observed_drop(control_dropped).await?);
    Ok(())
}
