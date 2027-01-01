use super::FileModelsCache;
use super::ModelsCache;
use super::ModelsCacheEntry;
use super::cache_error;
use super::save_file;
use super::with_locked_file;
use pretty_assertions::assert_eq;
use std::fs;
use std::fs::OpenOptions;
use std::future::Future;
use std::future::poll_fn;
use std::task::Poll;
use std::time::Duration;
use tempfile::tempdir;

fn entry(display: &str) -> ModelsCacheEntry {
    let mut model = crate::bundled_models_response()
        .expect("bundled models")
        .models
        .into_iter()
        .next()
        .expect("one bundled model");
    model.display_name = display.to_string();
    ModelsCacheEntry {
        fetched_at: codex_utils_time::Timestamp::now()
            - codex_utils_time::duration_from_std(Duration::from_secs(/*secs*/ 200))
                .expect("bounded age"),
        etag: Some("same-etag".to_string()),
        client_version: Some(crate::client_version_to_whole()),
        models: vec![model],
    }
}

#[tokio::test]
async fn conditional_refresh_does_not_renew_another_owners_catalog() {
    let dir = tempdir().expect("cache directory");
    let path = dir.path().join("models_cache.json");
    let first = FileModelsCache::new(path.clone(), Duration::from_secs(/*secs*/ 300));
    let second = FileModelsCache::new(path.clone(), Duration::from_secs(/*secs*/ 300));
    let stale = entry("first owner");
    first.store(&stale).await.expect("first store");
    let current = entry("second owner");
    second.store(&current).await.expect("replacement");
    let before = fs::read(&path).expect("original bytes");

    assert!(
        !first
            .refresh_ttl_if_matches(&stale)
            .await
            .expect("conditional refresh")
    );
    assert_eq!(fs::read(&path).expect("unchanged bytes"), before);
    assert!(
        second
            .refresh_ttl_if_matches(&current)
            .await
            .expect("matching refresh")
    );
    let refreshed: ModelsCacheEntry =
        serde_json::from_slice(&fs::read(path).expect("refreshed bytes")).expect("cache entry");
    assert!(refreshed.fetched_at > current.fetched_at);
    assert_eq!(
        refreshed,
        ModelsCacheEntry {
            fetched_at: refreshed.fetched_at,
            ..current
        }
    );
}

#[tokio::test]
async fn conditional_refresh_rejects_replaced_etag_and_client_version() {
    let dir = tempdir().expect("cache directory");
    let path = dir.path().join("models_cache.json");
    let cache = FileModelsCache::new(path.clone(), Duration::from_secs(/*secs*/ 300));
    let expected = entry("same models");
    let mut other_etag = expected.clone();
    other_etag.etag = Some("another-etag".to_string());
    let mut other_version = expected.clone();
    other_version.client_version = Some("another-version".to_string());
    for replacement in [other_etag, other_version] {
        cache.store(&replacement).await.expect("replacement");
        let before = fs::read(&path).expect("replacement bytes");
        assert!(
            !cache
                .refresh_ttl_if_matches(&expected)
                .await
                .expect("conditional conflict")
        );
        assert_eq!(fs::read(&path).expect("unchanged replacement"), before);
    }
}

#[tokio::test]
async fn a_prior_timestamp_does_not_change_conditional_catalog_identity() {
    let dir = tempdir().expect("cache directory");
    let path = dir.path().join("models_cache.json");
    let cache = FileModelsCache::new(path.clone(), Duration::from_secs(/*secs*/ 300));
    let expected = entry("same catalog");
    let mut current = expected.clone();
    current.fetched_at = codex_utils_time::Timestamp::now();
    cache.store(&current).await.expect("newer renewal");
    let before = fs::read(&path).expect("renewed bytes");

    assert!(
        cache
            .refresh_ttl_if_matches(&expected)
            .await
            .expect("same catalog")
    );
    assert_eq!(fs::read(path).expect("unchanged fresh bytes"), before);
}

#[tokio::test]
async fn legacy_refresh_does_not_renew_a_different_client_version() {
    let dir = tempdir().expect("cache directory");
    let path = dir.path().join("models_cache.json");
    let cache = FileModelsCache::new(path.clone(), Duration::from_secs(/*secs*/ 300));
    cache.store(&entry("stored catalog")).await.expect("store");
    let before = fs::read(&path).expect("original bytes");

    cache.refresh_ttl("another-version").await.expect("miss");
    assert_eq!(fs::read(path).expect("unchanged bytes"), before);
}

#[tokio::test]
async fn dropping_the_awaiter_keeps_the_file_lock_until_the_write_finishes() {
    let dir = tempdir().expect("cache directory");
    let path = dir.path().join("models_cache.json");
    let cache = FileModelsCache::new(path.clone(), Duration::from_secs(/*secs*/ 300));
    let original = entry("original");
    cache.store(&original).await.expect("initial store");
    let replacement = entry("operation in flight");
    let expected = serde_json::to_vec_pretty(&replacement).expect("expected bytes");
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = std::sync::mpsc::channel();
    let mut operation = Box::pin(with_locked_file(path.clone(), move |path| {
        entered_tx.send(()).expect("observer");
        release_rx
            .recv_timeout(Duration::from_secs(/*secs*/ 5))
            .map_err(cache_error)?;
        save_file(path, &replacement)
    }));
    poll_fn(|cx| {
        assert!(operation.as_mut().poll(cx).is_pending());
        Poll::Ready(())
    })
    .await;
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), entered_rx)
        .await
        .expect("lock acquired")
        .expect("operation entered");
    drop(operation);

    // This is a distinct owner and handle, not a clone of the locked file.
    assert!(cache.store(&entry("contender")).await.is_err());
    assert_eq!(
        fs::read(&path).expect("still original"),
        serde_json::to_vec_pretty(&original).expect("original bytes")
    );
    release_tx.send(()).expect("release operation");

    // Acquiring the same OS lock observes completion, without assuming a yield polls the worker.
    let bytes = tokio::task::spawn_blocking(move || {
        let lock = OpenOptions::new()
            .read(true)
            .write(true)
            .open(path.with_file_name("models_cache.json.lock"))?;
        lock.lock()?;
        fs::read(path)
    });
    assert_eq!(
        tokio::time::timeout(Duration::from_secs(/*secs*/ 5), bytes)
            .await
            .expect("operation releases lock")
            .expect("observer joins")
            .expect("read completed bytes"),
        expected
    );
}
