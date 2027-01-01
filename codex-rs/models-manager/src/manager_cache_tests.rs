use super::*;
use pretty_assertions::assert_eq;
use std::future::Future;
use std::task::Context;
use std::task::Waker;

#[tokio::test]
async fn matching_etag_does_not_renew_a_replaced_file_catalog() {
    let dir = tempdir().expect("cache directory");
    let path = dir.path().join(MODEL_CACHE_FILE);
    let first = Arc::new(FileModelsCache::new(path.clone(), DEFAULT_MODEL_CACHE_TTL));
    let second = FileModelsCache::new(path.clone(), DEFAULT_MODEL_CACHE_TTL);
    let original = ModelsCacheEntry {
        fetched_at: codex_utils_time::Timestamp::now()
            - codex_utils_time::duration_from_std(Duration::from_secs(/*secs*/ 200))
                .expect("bounded age"),
        etag: Some("shared-etag".to_string()),
        client_version: Some(crate::client_version_to_whole()),
        models: vec![remote_model("shared-model", "First Owner", /*priority*/ 0)],
    };
    first.store(&original).await.expect("original catalog");
    let endpoint = TestModelsEndpoint::new(Vec::new());
    let manager = OpenAiModelsManager::new_with_cache(
        first,
        endpoint.clone(),
        /*auth_manager*/ None,
    );
    let observed = manager
        .raw_model_catalog(RefreshStrategy::Offline, DEFAULT_HTTP_CLIENT_FACTORY)
        .await;
    let replacement = ModelsCacheEntry {
        models: vec![remote_model("shared-model", "Second Owner", /*priority*/ 0)],
        ..original
    };
    second.store(&replacement).await.expect("new owner catalog");
    let before = std::fs::read(&path).expect("replacement bytes");

    manager
        .refresh_if_new_etag("shared-etag".to_string(), DEFAULT_HTTP_CLIENT_FACTORY)
        .await;

    assert_eq!(std::fs::read(path).expect("catalog after renewal"), before);
    assert_eq!(manager.get_remote_models().await, observed.models);
    assert_eq!(endpoint.fetch_count(), 0);
}

#[tokio::test]
async fn cancelled_catalog_publication_does_not_publish_its_etag() {
    let original = ModelsCacheEntry {
        fetched_at: codex_utils_time::Timestamp::now(),
        etag: Some("original-etag".to_string()),
        client_version: Some(crate::client_version_to_whole()),
        models: vec![remote_model("original-model", "Original", /*priority*/ 0)],
    };
    let cache = TestModelsCache::with_entry(original.clone());
    let endpoint = TestModelsEndpoint::new(Vec::new());
    let manager = OpenAiModelsManager::new_with_cache(
        cache.clone(),
        endpoint.clone(),
        /*auth_manager*/ None,
    );
    let observed = manager
        .raw_model_catalog(RefreshStrategy::Offline, DEFAULT_HTTP_CLIENT_FACTORY)
        .await;
    *cache.entry.lock().expect("cache entry") = Some(ModelsCacheEntry {
        etag: Some("replacement-etag".to_string()),
        models: vec![remote_model("replacement-model", "Replacement", /*priority*/ 0)],
        ..original
    });

    // Poll without a cooperative-budget yield. The endpoint and injected cache futures are
    // ready, so the held read guard stops publication; no guard crosses an await.
    let catalog_guard = manager.remote_models.read().await;
    let mut update = Box::pin(tokio::task::unconstrained(
        manager.raw_model_catalog(RefreshStrategy::Offline, DEFAULT_HTTP_CLIENT_FACTORY),
    ));
    assert!(
        update
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(update);
    drop(catalog_guard);

    assert_eq!(manager.get_remote_models().await, observed.models);
    manager
        .refresh_if_new_etag("original-etag".to_string(), DEFAULT_HTTP_CLIENT_FACTORY)
        .await;
    assert_eq!(endpoint.fetch_count(), 0);
    assert!(cache.stored_entries().is_empty());
}
