use super::*;
use codex_login::AuthHeaders;
use pretty_assertions::assert_eq;
use time::Duration as TimeDelta;

#[test]
fn catalog_cache_freshness_honors_ttl() {
    let now = codex_utils_time::Timestamp::now();

    assert!(!is_fresh(/*fetched_at*/ None, now));
    assert!(is_fresh(Some(now), now));
    assert!(is_fresh(Some(now - TimeDelta::hours(3)), now,));
    assert!(!is_fresh(
        Some(now - TimeDelta::hours(3) - TimeDelta::milliseconds(1)),
        now,
    ));
    assert!(!is_fresh(Some(now + TimeDelta::milliseconds(1)), now));
}

#[test]
fn catalog_cache_paths_are_isolated_by_scope() {
    let codex_home = Path::new("/tmp/codex-home");
    let cache_key_for_scope = |scope| RemotePluginCatalogCacheKey {
        chatgpt_base_url: "https://chatgpt.com/backend-api".to_string(),
        account_id: Some("account-id".to_string()),
        chatgpt_user_id: Some("user-id".to_string()),
        is_workspace_account: true,
        scope: (scope != RemotePluginScope::Global).then_some(scope),
    };

    let paths = [
        RemotePluginScope::Global,
        RemotePluginScope::User,
        RemotePluginScope::Workspace,
    ]
    .map(|scope| cache_path(codex_home, &cache_key_for_scope(scope)));

    assert_ne!(paths[0], paths[1]);
    assert_ne!(paths[0], paths[2]);
    assert_ne!(paths[1], paths[2]);
}

#[test]
fn global_catalog_cache_reuses_legacy_cache_file() {
    let codex_home = tempfile::tempdir().expect("create codex home");
    let config = RemotePluginServiceConfig::new(
        "https://chatgpt.com/backend-api".to_string(),
        crate::test_support::test_http_client_factory(),
    );
    let auth = CodexAuth::Headers(AuthHeaders::new(http::HeaderMap::new()));
    let legacy_cache_path = codex_home
        .path()
        .join(REMOTE_PLUGIN_CATALOG_DISK_CACHE_DIR)
        .join("f22564d6f8ca89f6.json");
    let legacy_cache = serde_json::json!({
        "schema_version": REMOTE_PLUGIN_CATALOG_DISK_CACHE_SCHEMA_VERSION,
        "plugins": [],
    });
    let contents = serde_json::to_string_pretty(&legacy_cache).expect("serialize legacy cache");
    codex_utils_path::write_atomically(&legacy_cache_path, &contents).expect("write legacy cache");

    let cached =
        load_cached_directory_plugins(codex_home.path(), &config, &auth, RemotePluginScope::Global)
            .expect("load legacy global cache");
    assert!(cached.plugins.is_empty());
    assert_eq!(cached.freshness, RemotePluginCatalogCacheFreshness::Stale);

    write_cached_directory_plugins(
        codex_home.path(),
        &config,
        &auth,
        RemotePluginScope::Global,
        &[],
    )
    .expect("publish refreshed catalog");
    let refreshed_cache: RemotePluginCatalogDiskCache = serde_json::from_slice(
        &std::fs::read(&legacy_cache_path).expect("read refreshed legacy cache"),
    )
    .expect("parse refreshed legacy cache");
    assert!(refreshed_cache.fetched_at.is_some());
}

#[test]
fn catalog_publication_reports_replace_failure_and_preserves_destination() {
    let codex_home = tempfile::tempdir().expect("create codex home");
    let config = RemotePluginServiceConfig::new(
        "https://chatgpt.com/backend-api".to_string(),
        crate::test_support::test_http_client_factory(),
    );
    let auth = CodexAuth::Headers(AuthHeaders::new(http::HeaderMap::new()));
    let key = RemotePluginCatalogCacheKey::new(&config, &auth, RemotePluginScope::Global)
        .expect("global cache identity");
    let destination = cache_path(codex_home.path(), &key);
    std::fs::create_dir_all(&destination).expect("occupy publication destination with directory");
    let marker = destination.join("retain.txt");
    std::fs::write(&marker, "retained bytes").expect("write existing destination marker");

    write_cached_directory_plugins(
        codex_home.path(),
        &config,
        &auth,
        RemotePluginScope::Global,
        &[],
    )
    .expect_err("publishing a file over a nonempty directory must fail");

    assert!(destination.is_dir());
    assert_eq!(std::fs::read_to_string(marker).unwrap(), "retained bytes");
    assert_eq!(
        std::fs::read_dir(destination.parent().unwrap())
            .unwrap()
            .count(),
        1,
        "failed publication must clean its temporary file"
    );
}

#[test]
fn header_auth_does_not_cache_private_catalogs_without_a_stable_identity() {
    let codex_home = tempfile::tempdir().expect("create codex home");
    let config = RemotePluginServiceConfig::new(
        "https://chatgpt.com/backend-api".to_string(),
        crate::test_support::test_http_client_factory(),
    );
    let auth = CodexAuth::Headers(AuthHeaders::new(http::HeaderMap::new()));

    write_cached_directory_plugins(
        codex_home.path(),
        &config,
        &auth,
        RemotePluginScope::Global,
        &[],
    )
    .expect("publish global catalog");
    assert!(
        load_cached_directory_plugins(codex_home.path(), &config, &auth, RemotePluginScope::Global)
            .is_some()
    );

    for scope in [RemotePluginScope::User, RemotePluginScope::Workspace] {
        let insecure_cache_key = RemotePluginCatalogCacheKey {
            chatgpt_base_url: config.chatgpt_base_url.clone(),
            account_id: None,
            chatgpt_user_id: None,
            is_workspace_account: false,
            scope: Some(scope),
        };
        let insecure_cache_path = cache_path(codex_home.path(), &insecure_cache_key);

        write_cached_directory_plugins(codex_home.path(), &config, &auth, scope, &[])
            .expect("skip private catalog without a stable identity");
        assert!(!insecure_cache_path.exists());

        let insecure_cache = RemotePluginCatalogDiskCache {
            schema_version: REMOTE_PLUGIN_CATALOG_DISK_CACHE_SCHEMA_VERSION,
            fetched_at: Some(codex_utils_time::Timestamp::now()),
            plugins: Vec::new(),
        };
        let contents = serde_json::to_string_pretty(&insecure_cache).expect("serialize cache");
        codex_utils_path::write_atomically(&insecure_cache_path, &contents)
            .expect("write insecure cache");

        assert!(load_cached_directory_plugins(codex_home.path(), &config, &auth, scope).is_none());
    }
}

#[cfg(windows)]
#[test]
fn windows_catalog_publication_retries_transient_destination_lock() {
    use std::os::windows::fs::OpenOptionsExt;

    let codex_home = tempfile::tempdir().expect("create codex home");
    let config = RemotePluginServiceConfig::new(
        "https://chatgpt.com/backend-api".to_string(),
        crate::test_support::test_http_client_factory(),
    );
    let auth = CodexAuth::Headers(AuthHeaders::new(http::HeaderMap::new()));
    let key = RemotePluginCatalogCacheKey::new(&config, &auth, RemotePluginScope::Global)
        .expect("global cache identity");
    let destination = cache_path(codex_home.path(), &key);
    write_cached_directory_plugins(
        codex_home.path(),
        &config,
        &auth,
        RemotePluginScope::Global,
        &[],
    )
    .expect("publish initial cache");
    let original_bytes = std::fs::read(&destination).expect("read initial cache");

    let replacement_plugins: Vec<RemotePluginDirectoryItem> =
        serde_json::from_value(serde_json::json!([{
            "id": "replacement-catalog-id",
            "name": "replacement-catalog",
            "scope": "GLOBAL",
            "installation_policy": "AVAILABLE",
            "authentication_policy": "ON_USE",
            "release": {
                "display_name": "Replacement catalog",
                "description": "Distinct replacement payload",
                "interface": {},
            },
        }]))
        .expect("decode replacement catalog");

    // A reader without FILE_SHARE_DELETE temporarily prevents Windows from
    // replacing the cache path. The writer must remain atomic and eventually
    // publish once the reader has released its handle.
    let reader = std::fs::OpenOptions::new()
        .read(true)
        .share_mode(0)
        .open(&destination)
        .expect("lock destination against replacement");
    let release = std::thread::spawn(move || {
        std::thread::sleep(Duration::from_millis(50));
        drop(reader);
    });
    let publication = write_cached_directory_plugins(
        codex_home.path(),
        &config,
        &auth,
        RemotePluginScope::Global,
        &replacement_plugins,
    );
    release.join().expect("release reader");
    publication.expect("publish atomically after a transient sharing denial");

    let published_bytes = std::fs::read(destination).expect("read refreshed cache");
    assert_ne!(published_bytes, original_bytes);
    let published: RemotePluginCatalogDiskCache =
        serde_json::from_slice(&published_bytes).expect("decode published cache");
    assert_eq!(published.plugins, replacement_plugins);
}

#[cfg(windows)]
#[test]
fn catalog_update_survives_a_transient_reader_sharing_denial() {
    use std::os::windows::fs::OpenOptionsExt;

    let codex_home = tempfile::tempdir().expect("create codex home");
    let config = RemotePluginServiceConfig::new(
        "https://chatgpt.com/backend-api".to_string(),
        crate::test_support::test_http_client_factory(),
    );
    let auth = CodexAuth::Headers(AuthHeaders::new(http::HeaderMap::new()));
    let scope = RemotePluginScope::Global;
    let key = RemotePluginCatalogCacheKey::new(&config, &auth, scope).expect("global catalog key");
    let destination = cache_path(codex_home.path(), &key);
    codex_utils_path::write_atomically(&destination, "previous catalog").expect("seed cache");
    let reader = std::fs::OpenOptions::new()
        .read(true)
        .share_mode(0)
        .open(&destination)
        .expect("hold destination reader");
    let release = std::thread::spawn(move || {
        std::thread::sleep(Duration::from_millis(50));
        drop(reader);
    });

    write_cached_directory_plugins(codex_home.path(), &config, &auth, scope, &[])
        .expect("publish refreshed catalog");
    release.join().expect("release reader");
    let refreshed =
        load_cached_directory_plugins(codex_home.path(), &config, &auth, scope).expect("new cache");
    assert_eq!(
        refreshed.freshness,
        RemotePluginCatalogCacheFreshness::Fresh
    );
}
