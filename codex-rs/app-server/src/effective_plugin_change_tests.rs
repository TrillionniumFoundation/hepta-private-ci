use super::*;
use codex_plugin::PluginId;
use pretty_assertions::assert_eq;

#[test]
fn only_workspace_listed_materializations_are_eligible() {
    let materialization =
        |name: &str,
         scope: RemotePluginScope,
         discoverability: Option<RemotePluginShareDiscoverability>| {
            RemotePluginMaterialization {
                plugin_id: PluginId::new(name.to_string(), "test".to_string())
                    .expect("valid plugin id"),
                scope,
                discoverability,
                authenticated_account_id: Some("account-123".to_string()),
            }
        };

    let mut materializations = vec![
        materialization(
            "eligible",
            RemotePluginScope::Workspace,
            Some(RemotePluginShareDiscoverability::Listed),
        ),
        materialization(
            "unlisted",
            RemotePluginScope::Workspace,
            Some(RemotePluginShareDiscoverability::Unlisted),
        ),
        materialization(
            "private",
            RemotePluginScope::Workspace,
            Some(RemotePluginShareDiscoverability::Private),
        ),
        materialization("workspace-missing", RemotePluginScope::Workspace, None),
        materialization("global", RemotePluginScope::Global, None),
        materialization("user", RemotePluginScope::User, None),
    ];
    let mut wrong_account = materialization(
        "wrong-account",
        RemotePluginScope::Workspace,
        Some(RemotePluginShareDiscoverability::Listed),
    );
    wrong_account.authenticated_account_id = Some("account-456".to_string());
    materializations.push(wrong_account);

    let plugin_ids = workspace_listed_plugin_ids(materializations, "account-123");

    assert_eq!(plugin_ids, BTreeSet::from(["eligible@test".to_string()]));
}

#[test]
fn hook_trusted_hash_edit_targets_only_escaped_leaf() {
    assert_eq!(
        hook_trusted_hash_edit(r#"plugin."quoted"\path"#, "sha256:current"),
        ConfigEdit {
            key_path: r#"hooks.state."plugin.\"quoted\"\\path".trusted_hash"#.to_string(),
            value: serde_json::json!("sha256:current"),
            merge_strategy: MergeStrategy::Replace,
        }
    );
}

#[tokio::test]
async fn plugin_worker_shutdown_joins_pending_owner_before_returning() {
    let directory = tempfile::tempdir().expect("temporary owner directory");
    let path = directory.path().join("owner.lock");
    let owner = std::fs::OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&path)
        .expect("create owner lock");
    owner.try_lock().expect("acquire owner lock");
    let (started, start) = oneshot::channel::<()>();
    let worker = EffectivePluginChangeWorker {
        state: Arc::new(Mutex::new(EffectivePluginChangeState {
            context: None,
            tasks: JoinSet::new(),
            abort_handles: Vec::new(),
        })),
    };
    let completion = worker
        .state
        .lock()
        .expect("worker state")
        .spawn(async move {
            let _ = started.send(());
            std::future::pending::<()>().await;
            drop(owner);
        });
    start.await.expect("owner task started");
    worker.stop();
    tokio::time::timeout(std::time::Duration::from_secs(1), completion)
        .await
        .expect("completion should follow actual cancellation")
        .expect("the reaper must confirm completion");
    let reopened = std::fs::OpenOptions::new()
        .read(true)
        .write(true)
        .open(&path)
        .expect("reopen original owner lock");
    reopened
        .try_lock()
        .expect("completion must follow release of the previous owner");
    tokio::time::timeout(std::time::Duration::from_secs(1), worker.shutdown())
        .await
        .expect("shutdown must join all reapers outside the state lock");
}
