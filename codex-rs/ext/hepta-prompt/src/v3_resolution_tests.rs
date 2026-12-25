use super::*;
use std::sync::atomic::AtomicUsize;
use std::task::Poll;

fn ready_context() -> PromptRuntimeContextV3 {
    let bundle = "bounded source resolution";
    PromptRuntimeContextV3::new(
        StableId::new("source-v3:resolution").expect("id"),
        Digest32::of_bytes(b"attachment"),
        Digest32::of_bytes(bundle.as_bytes()),
        Digest32::of_bytes(b"source"),
        Digest32::of_bytes(b"execution"),
        Digest32::of_bytes(b"tokenization"),
        bundle.len() as u64,
        "fixture-model",
        10_000,
        bundle,
    )
    .expect("valid metadata")
}

fn extension<P>(prepare: P) -> PromptRuntimeExtensionV3
where
    P: Fn(PromptRuntimePrepareRequestV3) -> PromptRuntimePrepareFutureV3 + Send + Sync + 'static,
{
    PromptRuntimeExtensionV3 {
        host: PromptRuntimeHostV3::new(
            prepare,
            |_| Box::pin(async { panic!("resolution cannot request final-use authority") }),
            |_| Box::pin(async { panic!("resolution cannot dispatch") }),
            |_| Box::pin(async { panic!("resolution cannot record a terminal") }),
        )
        .expect("host"),
    }
}

async fn poll_once<F: Future>(mut future: Pin<&mut F>) -> Poll<F::Output> {
    std::future::poll_fn(|cx| Poll::Ready(future.as_mut().poll(cx))).await
}

#[tokio::test]
async fn concurrent_resolution_prepares_once_and_caches_the_same_validated_context() {
    let calls = Arc::new(AtomicUsize::new(0));
    let requests = Arc::new(std::sync::Mutex::new(Vec::new()));
    let release = Arc::new(tokio::sync::Notify::new());
    let host_calls = calls.clone();
    let host_requests = requests.clone();
    let host_release = release.clone();
    let extension = extension(move |request| {
        assert_eq!(host_calls.fetch_add(1, Ordering::SeqCst), 0);
        host_requests.lock().expect("requests").push(request);
        let release = host_release.clone();
        Box::pin(async move {
            release.notified().await;
            Ok(Some(ready_context()))
        })
    });
    let turn = ExtensionData::new("resolution-turn");
    let mut first = Box::pin(extension.resolve(
        "resolution-thread".to_owned(),
        "resolution-turn".to_owned(),
        Some(4096),
        &turn,
    ));
    assert!(poll_once(first.as_mut()).await.is_pending());
    let mut second = Box::pin(extension.resolve(
        "resolution-thread".to_owned(),
        "resolution-turn".to_owned(),
        None,
        &turn,
    ));
    assert!(poll_once(second.as_mut()).await.is_pending());
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    release.notify_one();
    let ResolvedContextV3::Ready(first) = first.await else {
        panic!("first resolution must preserve the valid context");
    };
    let ResolvedContextV3::Ready(second) = second.await else {
        panic!("waiting resolution must use the cached context");
    };
    assert_eq!(*first, ready_context());
    assert_eq!(*second, *first);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        *requests.lock().expect("requests"),
        vec![PromptRuntimePrepareRequestV3 {
            thread_id: "resolution-thread".to_owned(),
            turn_id: "resolution-turn".to_owned(),
            model_context_window: Some(4096),
        }]
    );
}

struct PrepareDrop(Arc<AtomicUsize>);

impl Drop for PrepareDrop {
    fn drop(&mut self) {
        self.0.fetch_add(1, Ordering::SeqCst);
    }
}

#[tokio::test]
async fn cancelled_preparation_and_waiter_leave_one_retry_and_cache_absence() {
    let calls = Arc::new(AtomicUsize::new(0));
    let drops = Arc::new(AtomicUsize::new(0));
    let host_calls = calls.clone();
    let host_drops = drops.clone();
    let extension = extension(move |_request| {
        let attempt = host_calls.fetch_add(1, Ordering::SeqCst);
        let drops = host_drops.clone();
        Box::pin(async move {
            if attempt == 0 {
                let _guard = PrepareDrop(drops);
                std::future::pending::<()>().await;
            }
            Ok(None)
        })
    });
    let turn = ExtensionData::new("cancel-turn");
    let mut first =
        Box::pin(extension.resolve("thread".to_owned(), "turn".to_owned(), None, &turn));
    assert!(poll_once(first.as_mut()).await.is_pending());
    let mut cancelled_waiter =
        Box::pin(extension.resolve("thread".to_owned(), "turn".to_owned(), None, &turn));
    assert!(poll_once(cancelled_waiter.as_mut()).await.is_pending());
    drop(cancelled_waiter);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(drops.load(Ordering::SeqCst), 0);
    let mut surviving_waiter =
        Box::pin(extension.resolve("thread".to_owned(), "turn".to_owned(), None, &turn));
    assert!(poll_once(surviving_waiter.as_mut()).await.is_pending());
    drop(first);
    assert_eq!(drops.load(Ordering::SeqCst), 1);
    assert!(matches!(surviving_waiter.await, ResolvedContextV3::None));
    assert!(matches!(
        extension
            .resolve("thread".to_owned(), "turn".to_owned(), None, &turn)
            .await,
        ResolvedContextV3::None
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    assert_eq!(drops.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn host_and_validation_failures_are_cached_without_repeating_preparation() {
    for invalid_context in [false, true] {
        let calls = Arc::new(AtomicUsize::new(0));
        let host_calls = calls.clone();
        let extension = extension(move |_request| {
            host_calls.fetch_add(1, Ordering::SeqCst);
            Box::pin(async move {
                if invalid_context {
                    let mut value = ready_context();
                    value.model.clear();
                    Ok(Some(value))
                } else {
                    Err(PromptRuntimeHostErrorV3::new(
                        "host_rejected",
                        "original detail",
                    ))
                }
            })
        });
        let turn = ExtensionData::new("failure-turn");
        let expected = if invalid_context {
            PromptRuntimeHostErrorV3::new(
                PromptRuntimeV3Error::InvalidContext.code(),
                "host returned an invalid canonical context bundle",
            )
        } else {
            PromptRuntimeHostErrorV3::new("host_rejected", "original detail")
        };
        for _ in 0..2 {
            let ResolvedContextV3::Failed(error) = extension
                .resolve("thread".to_owned(), "turn".to_owned(), None, &turn)
                .await
            else {
                panic!("the complete original failure must remain cached");
            };
            assert_eq!(error, expected);
        }
        assert_eq!(calls.load(Ordering::SeqCst), 1);
    }
}
