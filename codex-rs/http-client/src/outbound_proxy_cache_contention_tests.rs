//! Contended-cache and poison coverage for the real proxy resolver fast path.

use super::*;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

const RESOLVER_WATCHDOG: Duration = Duration::from_secs(10);

struct ReleaseResolver(std::sync::mpsc::Sender<()>);

impl Drop for ReleaseResolver {
    fn drop(&mut self) {
        let _ = self.0.send(());
    }
}

#[tokio::test(flavor = "current_thread")]
async fn cache_fast_path_leaves_single_worker_available_while_resolver_holds_lock() {
    let cache = Arc::new(Mutex::new(HashMap::new()));
    let request_url = "https://contended-fast-path.test/request";
    let origin = RequestOrigin::parse(request_url).expect("valid request URL");
    let (started_tx, started_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = std::sync::mpsc::channel();
    let release = ReleaseResolver(release_tx);
    let worker_cache = Arc::clone(&cache);
    let worker = tokio::task::spawn_blocking(move || {
        let mut released = false;
        let decision = resolve_system_proxy_with(&worker_cache, request_url, &origin, |_, _| {
            let _ = started_tx.send(());
            // Let the original blocking fast path fail rather than hang the test runtime.
            released = release_rx.recv_timeout(RESOLVER_WATCHDOG).is_ok();
            SystemProxyDecision::Direct
        });
        (decision, released)
    });

    tokio::time::timeout(RESOLVER_WATCHDOG, started_rx)
        .await
        .expect("resolver should acquire the cache")
        .expect("resolver should report its locked phase");
    let cached = cached_system_proxy_decision_with(&cache, request_url);
    tokio::time::sleep(Duration::from_millis(1)).await;
    let still_locked = matches!(cache.try_lock(), Err(std::sync::TryLockError::WouldBlock));

    // Release and join before asserting, including when the old fast path reached the watchdog.
    drop(release);
    let completion = worker.await.expect("blocking resolver should finish");
    assert_eq!((cached, still_locked), (None, true));
    assert_eq!(completion, (SystemProxyDecision::Direct, true));
    assert_eq!(
        cached_system_proxy_decision_with(&cache, request_url),
        Some(SystemProxyDecision::Direct)
    );
}

#[cfg(any(target_os = "windows", target_os = "macos"))]
#[tokio::test(flavor = "current_thread")]
async fn cancelling_contended_async_waiter_keeps_running_resolver_permit() {
    let request_url = "https://cancelled-contended-fast-path.test/request";
    let origin = RequestOrigin::parse(request_url).expect("valid request URL");
    let cache = SYSTEM_PROXY_CACHE.get_or_init(|| Mutex::new(HashMap::new()));
    cache
        .lock()
        .expect("test cache should not be poisoned")
        .remove(&system_proxy_cache_key(request_url));
    let permit = ASYNC_SYSTEM_PROXY_RESOLUTION_PERMIT
        .acquire()
        .await
        .expect("global proxy permit should stay open");
    let (started_tx, started_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = std::sync::mpsc::channel();
    let release = ReleaseResolver(release_tx);
    let worker = tokio::task::spawn_blocking(move || {
        let _permit = permit;
        let mut released = false;
        let decision = resolve_system_proxy_with(cache, request_url, &origin, |_, _| {
            let _ = started_tx.send(());
            released = release_rx.recv_timeout(RESOLVER_WATCHDOG).is_ok();
            SystemProxyDecision::Direct
        });
        (decision, released)
    });

    tokio::time::timeout(RESOLVER_WATCHDOG, started_rx)
        .await
        .expect("resolver should acquire the cache")
        .expect("resolver should report its locked phase");
    let factory = HttpClientFactory::new(OutboundProxyPolicy::RespectSystemProxy);
    let mut waiter = Box::pin(factory.resolve_proxy_route_async(request_url.to_string()));
    let first_poll = std::future::poll_fn(|cx| {
        std::task::Poll::Ready(std::future::Future::poll(waiter.as_mut(), cx))
    })
    .await;
    let was_pending = first_poll.is_pending();
    drop(waiter);
    let retained_permit = ASYNC_SYSTEM_PROXY_RESOLUTION_PERMIT.try_acquire().is_err();
    tokio::time::sleep(Duration::from_millis(1)).await;
    let still_locked = matches!(cache.try_lock(), Err(std::sync::TryLockError::WouldBlock));

    drop(release);
    let completion = worker.await.expect("blocking resolver should finish");
    assert_eq!(
        (was_pending, retained_permit, still_locked),
        (true, true, true)
    );
    assert_eq!(completion, (SystemProxyDecision::Direct, true));
    assert!(ASYNC_SYSTEM_PROXY_RESOLUTION_PERMIT.try_acquire().is_ok());
    assert_eq!(
        factory
            .resolve_proxy_route_async(request_url.to_string())
            .await
            .expect("completed resolver should leave a cached route"),
        OutboundProxyRoute::Direct
    );
}

#[tokio::test(flavor = "current_thread")]
async fn poisoned_cache_is_rejected_by_slow_resolver_after_fast_path_miss() {
    let cache = Arc::new(Mutex::new(HashMap::new()));
    let request_url = "https://poisoned-fast-path.test/request";
    let origin = RequestOrigin::parse(request_url).expect("valid request URL");
    let poisoned: Result<(), _> = std::panic::catch_unwind(|| {
        let _guard = cache.lock().expect("cache starts healthy");
        panic!("intentional isolated proxy cache poison");
    });
    assert!(poisoned.is_err());
    assert!(matches!(
        cache.try_lock(),
        Err(std::sync::TryLockError::Poisoned(_))
    ));
    assert_eq!(cached_system_proxy_decision_with(&cache, request_url), None);

    let platform_called = Arc::new(AtomicBool::new(false));
    let worker_cache = Arc::clone(&cache);
    let worker_called = Arc::clone(&platform_called);
    let error = tokio::task::spawn_blocking(move || {
        resolve_system_proxy_with(&worker_cache, request_url, &origin, |_, _| {
            worker_called.store(true, Ordering::SeqCst);
            SystemProxyDecision::Direct
        })
    })
    .await
    .expect_err("the unchanged slow resolver must reject a poisoned cache");
    assert!(error.is_panic());
    assert!(!platform_called.load(Ordering::SeqCst));
    assert!(cache.is_poisoned());
}
