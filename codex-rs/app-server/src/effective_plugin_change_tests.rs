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

struct PluginCallbackFixture {
    owner: EffectivePluginsChangedOwner,
    callback: Arc<dyn Fn(EffectivePluginsChange) + Send + Sync>,
    thread_manager: std::sync::Weak<ThreadManager>,
    _codex_home: tempfile::TempDir,
}

impl PluginCallbackFixture {
    async fn new() -> anyhow::Result<Self> {
        let codex_home = tempfile::TempDir::new()?;
        let config = codex_core::config::ConfigBuilder::default()
            .codex_home(codex_home.path().to_path_buf())
            .build()
            .await?;
        let auth_manager =
            AuthManager::shared_from_config(&config, /*enable_codex_api_key_env*/ false).await?;
        let thread_manager = Arc::new(ThreadManager::new(
            &config,
            Arc::clone(&auth_manager),
            codex_core::build_models_manager(&config, Arc::clone(&auth_manager)),
            codex_core::CodexAppsToolsCache::default(),
            codex_protocol::protocol::SessionSource::VSCode,
            Arc::new(codex_exec_server::EnvironmentManager::default_for_tests()),
            codex_extension_api::empty_extension_registry(),
            Arc::new(codex_home::CodexHomeUserInstructionsProvider::new(
                config.codex_home.clone(),
            )),
            /*analytics_events_client*/ None,
            codex_core::thread_store_from_config(&config, /*state_db*/ None),
            /*agent_graph_store*/ None,
            "plugin-callback-lifecycle".to_string(),
            /*attestation_provider*/ None,
            /*external_time_provider*/ None,
        ));
        let weak_thread_manager = Arc::downgrade(&thread_manager);
        let config_manager = ConfigManager::new(
            config.codex_home.to_path_buf(),
            Vec::new(),
            codex_config::LoaderOverrides::default(),
            /*strict_config*/ false,
            codex_config::CloudConfigBundleLoader::default(),
            codex_arg0::Arg0DispatchPaths::default(),
            Arc::new(codex_config::NoopThreadConfigLoader),
        );
        let (outgoing_tx, _outgoing_rx) = tokio::sync::mpsc::channel(/*buffer*/ 4);
        let analytics = codex_analytics::AnalyticsEventsClient::disabled();
        let config_processor = ConfigRequestProcessor::new(
            Arc::new(crate::outgoing_message::OutgoingMessageSender::new(
                outgoing_tx,
                analytics.clone(),
            )),
            config_manager.clone(),
            Arc::clone(&thread_manager),
            analytics,
        );
        let (owner, callback) = effective_plugins_changed_callback(
            auth_manager,
            thread_manager,
            config_manager,
            config_processor,
            RequestSerializationQueues::default(),
        );
        Ok(Self {
            _codex_home: codex_home,
            owner,
            callback,
            thread_manager: weak_thread_manager,
        })
    }

    fn context(&self) -> Arc<EffectivePluginsChangedContext> {
        self.owner
            .context
            .lock()
            .expect("callback context lock")
            .as_ref()
            .expect("callback owner is open")
            .clone()
    }
}

#[tokio::test]
async fn retained_plugin_callback_does_not_keep_thread_manager_alive() -> anyhow::Result<()> {
    let fixture = PluginCallbackFixture::new().await?;
    let thread_manager = fixture.thread_manager.clone();
    let callback = Arc::clone(&fixture.callback);
    assert!(thread_manager.upgrade().is_some());

    drop(fixture);

    assert!(thread_manager.upgrade().is_none());
    callback(EffectivePluginsChange::default());
    assert!(thread_manager.upgrade().is_none());
    Ok(())
}

#[tokio::test]
async fn plugin_callback_shutdown_rejects_late_work_with_live_context() -> anyhow::Result<()> {
    use std::sync::atomic::AtomicBool;
    use std::sync::atomic::Ordering;

    let fixture = PluginCallbackFixture::new().await?;
    let context = fixture.context();
    let ran = Arc::new(AtomicBool::new(/*v*/ false));
    let ran_in_work = Arc::clone(&ran);
    fixture.owner.shutdown().await;

    (fixture.callback)(EffectivePluginsChange::default());
    run_with_plugin_context(
        Arc::downgrade(&context),
        Arc::clone(&fixture.owner.gate),
        move |_context| async move {
            ran_in_work.store(/*val*/ true, Ordering::Release);
        },
    )
    .await;

    assert!(!ran.load(Ordering::Acquire));
    assert!(fixture.thread_manager.upgrade().is_some());
    drop(context);
    assert!(fixture.thread_manager.upgrade().is_none());
    Ok(())
}

#[tokio::test]
async fn plugin_callback_shutdown_waits_for_started_work() -> anyhow::Result<()> {
    let fixture = PluginCallbackFixture::new().await?;
    let context = Arc::downgrade(&fixture.context());
    let gate = Arc::clone(&fixture.owner.gate);
    let (started_tx, started_rx) = tokio::sync::oneshot::channel();
    let (finish_tx, finish_rx) = tokio::sync::oneshot::channel();
    let running = tokio::spawn(run_with_plugin_context(
        context,
        gate,
        move |context| async move {
            started_tx.send(()).expect("started receiver");
            finish_rx.await.expect("finish sender");
            drop(context);
        },
    ));
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 5), started_rx).await??;

    let shutdown = fixture.owner.shutdown();
    tokio::pin!(shutdown);
    assert!(futures::poll!(shutdown.as_mut()).is_pending());
    assert!(fixture.thread_manager.upgrade().is_some());

    finish_tx.send(()).expect("running work is waiting");
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 5), running).await??;
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 5), shutdown).await?;
    assert!(fixture.thread_manager.upgrade().is_none());
    Ok(())
}

#[tokio::test]
async fn queued_plugin_trust_work_does_not_extend_owner_custody() -> anyhow::Result<()> {
    use std::sync::atomic::AtomicBool;
    use std::sync::atomic::Ordering;

    let fixture = PluginCallbackFixture::new().await?;
    let context = fixture.context();
    let queues = context.request_serialization_queues.clone();
    let weak_context = Arc::downgrade(&context);
    drop(context);
    let (started_tx, started_rx) = tokio::sync::oneshot::channel();
    let (finish_tx, finish_rx) = tokio::sync::oneshot::channel();
    queues
        .enqueue_background(
            RequestSerializationQueueKey::Global("config"),
            RequestSerializationAccess::Exclusive,
            async move {
                started_tx.send(()).expect("started receiver");
                finish_rx.await.expect("finish sender");
            },
        )
        .await;
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 5), started_rx).await??;
    let ran = Arc::new(AtomicBool::new(/*v*/ false));
    let ran_in_work = Arc::clone(&ran);
    queues
        .enqueue_background(
            RequestSerializationQueueKey::Global("config"),
            RequestSerializationAccess::Exclusive,
            run_with_plugin_context(
                weak_context,
                Arc::clone(&fixture.owner.gate),
                move |_context| async move {
                    ran_in_work.store(/*val*/ true, Ordering::Release);
                },
            ),
        )
        .await;

    fixture.owner.shutdown().await;
    assert!(fixture.thread_manager.upgrade().is_none());
    finish_tx.send(()).expect("config blocker is waiting");
    let (drained_tx, drained_rx) = tokio::sync::oneshot::channel();
    queues
        .enqueue_background(
            RequestSerializationQueueKey::Global("config"),
            RequestSerializationAccess::Exclusive,
            async move {
                drained_tx.send(()).expect("drained receiver");
            },
        )
        .await;
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 5), drained_rx).await??;
    assert!(!ran.load(Ordering::Acquire));
    assert!(fixture.thread_manager.upgrade().is_none());
    Ok(())
}
