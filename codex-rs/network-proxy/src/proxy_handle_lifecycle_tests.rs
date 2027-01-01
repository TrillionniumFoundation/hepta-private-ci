use super::EnvironmentProxy;
use super::EnvironmentProxyAddrs;
use super::EnvironmentProxyRuntime;
use super::NetworkProxyHandle;
use anyhow::Result;
use pretty_assertions::assert_eq;
use std::collections::HashMap;
use std::future::Future;
use std::future::poll_fn;
use std::net::SocketAddr;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::Mutex;
use std::task::Poll;
use std::time::Duration;
use tokio::sync::oneshot;
use tokio::task::JoinHandle;

async fn running_listener() -> (JoinHandle<Result<()>>, oneshot::Receiver<()>) {
    let (ready_tx, ready_rx) = oneshot::channel();
    let (dropped_tx, dropped_rx) = oneshot::channel();
    let task = tokio::spawn(async move {
        let _dropped_tx = dropped_tx;
        ready_tx.send(()).expect("listener readiness receiver");
        std::future::pending::<()>().await;
        Ok(())
    });
    ready_rx.await.expect("listener reached pending work");
    (task, dropped_rx)
}

async fn completed_listener() -> JoinHandle<Result<()>> {
    let (ready_tx, ready_rx) = oneshot::channel();
    let task = tokio::spawn(async move {
        ready_tx.send(()).expect("main listener readiness receiver");
        Ok(())
    });
    ready_rx.await.expect("main listener completed");
    assert!(task.is_finished());
    task
}

fn proxy_handle(
    http_task: JoinHandle<Result<()>>,
    socks_task: Option<JoinHandle<Result<()>>>,
    environment_proxies: Arc<Mutex<HashMap<String, EnvironmentProxy>>>,
) -> NetworkProxyHandle {
    NetworkProxyHandle {
        http_task: Some(http_task),
        socks_task,
        environment_proxies,
        completed: false,
        #[cfg(target_os = "windows")]
        windows_active_route: None,
    }
}

async fn poll_pending_once<F: Future>(mut future: Pin<&mut F>) {
    poll_fn(|cx| {
        assert!(future.as_mut().poll(cx).is_pending());
        Poll::Ready(())
    })
    .await;
}

async fn assert_listeners_dropped(receivers: Vec<oneshot::Receiver<()>>) {
    for receiver in receivers {
        let result = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), receiver)
            .await
            .expect("listener task did not terminate after owner cancellation");
        assert!(result.is_err(), "the listener only closes its sender on drop");
    }
}

#[tokio::test(flavor = "current_thread")]
async fn cancelling_wait_keeps_both_listener_tasks_owned_until_cleanup() {
    let (http_task, http_dropped) = running_listener().await;
    let (socks_task, socks_dropped) = running_listener().await;
    let handle = proxy_handle(
        http_task,
        Some(socks_task),
        Arc::new(Mutex::new(HashMap::new())),
    );
    let mut wait = Box::pin(handle.wait());
    poll_pending_once(wait.as_mut()).await;

    drop(wait);

    assert_listeners_dropped(vec![http_dropped, socks_dropped]).await;
}

#[tokio::test(flavor = "current_thread")]
async fn cancelling_shutdown_aborts_both_listeners_before_waiting_for_either() {
    let (http_task, http_dropped) = running_listener().await;
    let (socks_task, socks_dropped) = running_listener().await;
    let handle = proxy_handle(
        http_task,
        Some(socks_task),
        Arc::new(Mutex::new(HashMap::new())),
    );
    let mut shutdown = Box::pin(handle.shutdown());
    // On this single-thread runtime the aborted HTTP task cannot be re-polled
    // before this pending poll returns, so cancellation occurs in its join.
    poll_pending_once(shutdown.as_mut()).await;

    drop(shutdown);

    assert_listeners_dropped(vec![http_dropped, socks_dropped]).await;
}

#[tokio::test(flavor = "current_thread")]
async fn cancelling_shutdown_aborts_every_drained_environment_listener() {
    let http_task = completed_listener().await;

    let environment_proxies = Arc::new(Mutex::new(HashMap::new()));
    let mut dropped = Vec::new();
    for environment_id in ["first", "second"] {
        let (http_task, http_dropped) = running_listener().await;
        let (socks_task, socks_dropped) = running_listener().await;
        dropped.extend([http_dropped, socks_dropped]);
        let addr = SocketAddr::from(([127, 0, 0, 1], 0));
        environment_proxies.lock().unwrap().insert(
            environment_id.to_string(),
            EnvironmentProxy {
                addrs: EnvironmentProxyAddrs {
                    http_addr: addr,
                    socks_addr: addr,
                },
                runtime: EnvironmentProxyRuntime::ListenerTasks {
                    http_task,
                    socks_task: Some(socks_task),
                },
            },
        );
    }
    let handle = proxy_handle(
        http_task,
        /*socks_task*/ None,
        Arc::clone(&environment_proxies),
    );
    let mut shutdown = Box::pin(handle.shutdown());
    poll_pending_once(shutdown.as_mut()).await;
    assert!(environment_proxies.lock().unwrap().is_empty());

    drop(shutdown);

    assert_listeners_dropped(dropped).await;
}

#[tokio::test(flavor = "current_thread")]
async fn cancelling_wait_after_http_completion_still_cleans_environment_listeners() {
    let http_task = completed_listener().await;
    let (socks_task, socks_dropped) = running_listener().await;
    let (environment_task, environment_dropped) = running_listener().await;
    let addr = SocketAddr::from(([127, 0, 0, 1], 0));
    let environment_proxies = Arc::new(Mutex::new(HashMap::from([(
        "environment".to_string(),
        EnvironmentProxy {
            addrs: EnvironmentProxyAddrs {
                http_addr: addr,
                socks_addr: addr,
            },
            runtime: EnvironmentProxyRuntime::ListenerTasks {
                http_task: environment_task,
                socks_task: None,
            },
        },
    )])));
    let handle = proxy_handle(http_task, Some(socks_task), environment_proxies);
    let mut wait = Box::pin(handle.wait());
    poll_pending_once(wait.as_mut()).await;

    drop(wait);

    assert_listeners_dropped(vec![socks_dropped, environment_dropped]).await;
}

#[tokio::test]
async fn wait_preserves_the_original_http_error_after_joining_both_tasks() {
    let http_task = tokio::spawn(async {
        Err(anyhow::Error::from(std::io::Error::from(
            std::io::ErrorKind::PermissionDenied,
        )))
    });
    let socks_task = tokio::spawn(async {
        Err(anyhow::Error::from(std::io::Error::from(
            std::io::ErrorKind::InvalidInput,
        )))
    });
    let handle = proxy_handle(
        http_task,
        Some(socks_task),
        Arc::new(Mutex::new(HashMap::new())),
    );

    let error = handle.wait().await.expect_err("original HTTP error");

    assert_eq!(
        error.downcast_ref::<std::io::Error>().unwrap().kind(),
        std::io::ErrorKind::PermissionDenied
    );
}
