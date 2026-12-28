use super::*;
use crate::outgoing_message::OutgoingMessageSender;
use anyhow::Result;
use codex_arg0::Arg0DispatchPaths;
use codex_config::CloudConfigBundleLoader;
use codex_config::LoaderOverrides;
use codex_core::config::ConfigBuilder;
use codex_core::config::edit::ConfigEditsBuilder;
use codex_exec_server::EnvironmentManager;
use codex_exec_server::ExecServerRuntimePaths;
use codex_home::CodexHomeUserInstructionsProvider;
use codex_plugin::PluginId;
use codex_protocol::protocol::SessionSource;
use pretty_assertions::assert_eq;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio::time::Duration;
use tokio::time::timeout;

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

struct RuntimeFixture {
    root: Arc<tempfile::TempDir>,
    auth_manager: Arc<AuthManager>,
    thread_manager: Arc<ThreadManager>,
    config_manager: ConfigManager,
    outgoing: Arc<OutgoingMessageSender>,
    analytics_events_client: codex_analytics::AnalyticsEventsClient,
    queues: RequestSerializationQueues,
    tasks: PluginChangeTasks,
    _outgoing_rx: mpsc::Receiver<crate::outgoing_message::OutgoingEnvelope>,
}

impl RuntimeFixture {
    async fn new() -> Result<Self> {
        let root = Arc::new(tempfile::tempdir()?);
        std::fs::write(root.path().join("config.toml"), "")?;
        let config = ConfigBuilder::default()
            .codex_home(root.path().to_path_buf())
            .fallback_cwd(Some(root.path().to_path_buf()))
            .build()
            .await?;
        let auth_manager =
            AuthManager::shared_from_config(&config, /*enable_codex_api_key_env*/ false).await?;
        let analytics_events_client = codex_analytics::AnalyticsEventsClient::disabled();
        let (outgoing_tx, outgoing_rx) = mpsc::channel(16);
        let outgoing = Arc::new(OutgoingMessageSender::new(
            outgoing_tx,
            analytics_events_client.clone(),
        ));
        #[cfg(target_os = "linux")]
        let codex_linux_sandbox_exe = Some(core_test_support::find_codex_linux_sandbox_exe()?);
        #[cfg(not(target_os = "linux"))]
        let codex_linux_sandbox_exe = None;
        // core_test_support installs real arg0 dispatch for this test executable.
        let arg0_paths = Arg0DispatchPaths {
            codex_self_exe: Some(std::env::current_exe()?),
            codex_linux_sandbox_exe,
            ..Arg0DispatchPaths::default()
        };
        let runtime_paths = ExecServerRuntimePaths::from_optional_paths(
            arg0_paths.codex_self_exe.clone(),
            arg0_paths.codex_linux_sandbox_exe.clone(),
        )?;
        let environment_manager = Arc::new(
            EnvironmentManager::create_for_tests(
                /*exec_server_url*/ None,
                Some(runtime_paths),
            )
            .await,
        );
        let thread_manager = Arc::new(ThreadManager::new(
            &config,
            Arc::clone(&auth_manager),
            codex_core::build_models_manager(&config, Arc::clone(&auth_manager)),
            codex_core::CodexAppsToolsCache::default(),
            SessionSource::VSCode,
            environment_manager,
            codex_extension_api::empty_extension_registry(),
            Arc::new(CodexHomeUserInstructionsProvider::new(
                config.codex_home.clone(),
            )),
            Some(analytics_events_client.clone()),
            codex_core::thread_store_from_config(&config, /*state_db*/ None),
            /*agent_graph_store*/ None,
            "plugin-owner-retirement-test".into(),
            /*attestation_provider*/ None,
            /*external_time_provider*/ None,
        ));
        let config_manager = ConfigManager::new(
            root.path().to_path_buf(),
            Vec::new(),
            LoaderOverrides::default(),
            /*strict_config*/ false,
            CloudConfigBundleLoader::default(),
            arg0_paths,
            Arc::new(codex_config::NoopThreadConfigLoader),
        );
        Ok(Self {
            root,
            auth_manager,
            thread_manager,
            config_manager,
            outgoing,
            analytics_events_client,
            queues: RequestSerializationQueues::default(),
            tasks: PluginChangeTasks::default(),
            _outgoing_rx: outgoing_rx,
        })
    }

    fn callback(&self) -> Arc<dyn Fn(EffectivePluginsChange) + Send + Sync> {
        effective_plugins_changed_callback(
            Arc::clone(&self.auth_manager),
            Arc::clone(&self.thread_manager),
            self.config_manager.clone(),
            Arc::clone(&self.outgoing),
            self.analytics_events_client.clone(),
            self.queues.clone(),
            self.tasks.clone(),
        )
    }
}

#[tokio::test]
async fn retained_plugin_callback_does_not_keep_runtime_owners_alive() -> Result<()> {
    let fixture = RuntimeFixture::new().await?;
    let manager = Arc::downgrade(&fixture.thread_manager);
    let outgoing = Arc::downgrade(&fixture.outgoing);
    let callback = fixture.callback();
    drop(fixture);

    assert!(
        manager.upgrade().is_none(),
        "retained callback kept the runtime manager alive"
    );
    assert!(
        outgoing.upgrade().is_none(),
        "retained callback kept the outgoing owner alive"
    );
    // A delayed notification after retirement cannot require a Tokio runtime
    // or restart work on either retired owner.
    std::thread::spawn(move || callback(EffectivePluginsChange::default()))
        .join()
        .map_err(|_| anyhow::anyhow!("retired callback attempted to start work"))?;
    Ok(())
}

#[tokio::test]
async fn queued_plugin_callback_does_not_retain_or_revive_retired_owners() -> Result<()> {
    let fixture = RuntimeFixture::new().await?;
    let tasks = fixture.tasks.clone();
    let queues = fixture.queues.clone();
    let manager = Arc::downgrade(&fixture.thread_manager);
    let outgoing = Arc::downgrade(&fixture.outgoing);
    let config_path = fixture.root.path().join("config.toml");
    let before = std::fs::read(&config_path)?;
    let callback = fixture.callback();
    let (entered_tx, entered_rx) = oneshot::channel();
    let (release_tx, release_rx) = oneshot::channel();
    queues
        .enqueue_background(
            RequestSerializationQueueKey::Global("config"),
            RequestSerializationAccess::Exclusive,
            async move {
                let _ = entered_tx.send(());
                let _ = release_rx.await;
            },
        )
        .await;
    timeout(Duration::from_secs(1), entered_rx).await??;
    callback(EffectivePluginsChange {
        materialized_remote_plugins: vec![RemotePluginMaterialization {
            plugin_id: PluginId::new("retired".into(), "test".into())?,
            scope: RemotePluginScope::Workspace,
            discoverability: Some(RemotePluginShareDiscoverability::Listed),
            authenticated_account_id: Some("account-123".into()),
        }],
    });
    // The enqueue task has finished, but the actual callback work remains
    // behind the occupied config queue.
    timeout(Duration::from_secs(1), async {
        while !tasks.tracker.is_empty() {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    // Keep only the files and the serialization queue, not either runtime owner.
    let root = Arc::clone(&fixture.root);
    drop(fixture);
    timeout(Duration::from_secs(1), tasks.shutdown_and_wait()).await?;
    assert!(manager.upgrade().is_none());
    assert!(outgoing.upgrade().is_none());

    release_tx
        .send(())
        .map_err(|_| anyhow::anyhow!("config queue exited"))?;
    let (done_tx, done_rx) = oneshot::channel();
    queues
        .enqueue_background(
            RequestSerializationQueueKey::Global("config"),
            RequestSerializationAccess::Exclusive,
            async move {
                let _ = done_tx.send(());
            },
        )
        .await;
    timeout(Duration::from_secs(1), done_rx).await??;
    assert_eq!(std::fs::read(root.path().join("config.toml"))?, before);
    assert!(manager.upgrade().is_none());
    Ok(())
}

#[tokio::test]
async fn shutdown_joins_entered_plugin_work_before_releasing_runtime_owners() -> Result<()> {
    let fixture = RuntimeFixture::new().await?;
    let tasks = fixture.tasks.clone();
    let manager = Arc::downgrade(&fixture.thread_manager);
    let outgoing = Arc::downgrade(&fixture.outgoing);
    let retained = (
        Arc::clone(&fixture.thread_manager),
        Arc::clone(&fixture.outgoing),
    );
    let (entered_tx, entered_rx) = oneshot::channel();
    tasks.spawn(async move {
        let _owners = retained;
        let _ = entered_tx.send(());
        std::future::pending::<()>().await;
    });
    timeout(Duration::from_secs(1), entered_rx).await??;
    drop(fixture);
    assert!(
        manager.upgrade().is_some(),
        "test work must have entered with its owner"
    );
    assert!(outgoing.upgrade().is_some());

    timeout(Duration::from_secs(1), tasks.shutdown_and_wait()).await?;
    assert!(
        manager.upgrade().is_none(),
        "shutdown returned before releasing work owners"
    );
    assert!(outgoing.upgrade().is_none());
    Ok(())
}

#[tokio::test]
async fn shutdown_waits_for_entered_config_persistence_before_releasing_runtime_owners()
-> Result<()> {
    let fixture = RuntimeFixture::new().await?;
    let root = Arc::clone(&fixture.root);
    let tasks = fixture.tasks.clone();
    let queued_tasks = tasks.clone();
    let manager = Arc::downgrade(&fixture.thread_manager);
    let outgoing = Arc::downgrade(&fixture.outgoing);
    let retained = (
        Arc::clone(&fixture.thread_manager),
        Arc::clone(&fixture.outgoing),
    );
    let config_path = root.path().join("config.toml");
    let (entered_tx, entered_rx) = oneshot::channel();
    let (release_tx, release_rx) = std::sync::mpsc::channel();
    let (written_tx, written_rx) = oneshot::channel();
    fixture
        .queues
        .enqueue_background(
            RequestSerializationQueueKey::Global("config"),
            RequestSerializationAccess::Exclusive,
            async move {
                queued_tasks
                    .run_queued(async move {
                        let _owners = retained;
                        let result = tokio::task::spawn_blocking(move || -> Result<()> {
                            let _ = entered_tx.send(());
                            release_rx.recv_timeout(Duration::from_secs(1))?;
                            ConfigEditsBuilder::for_config_path(&config_path)
                                .with_edits([codex_core::config::edit::ConfigEdit::SetPath {
                                    segments: vec!["test_owner_retirement".into()],
                                    value: toml_edit::value("completed"),
                                }])
                                .apply_blocking()
                        })
                        .await;
                        let _ = written_tx.send(result);
                    })
                    .await;
            },
        )
        .await;
    timeout(Duration::from_secs(1), entered_rx).await??;
    drop(fixture);

    let shutdown = tasks.shutdown_and_wait();
    tokio::pin!(shutdown);
    assert!(futures::poll!(&mut shutdown).is_pending());
    assert!(manager.upgrade().is_some());
    assert!(outgoing.upgrade().is_some());
    release_tx.send(())?;
    timeout(Duration::from_secs(1), shutdown).await?;
    let write_result = timeout(Duration::from_secs(1), written_rx).await??;
    write_result??;
    let persisted: toml::Value =
        toml::from_str(&std::fs::read_to_string(root.path().join("config.toml"))?)?;
    assert_eq!(
        persisted["test_owner_retirement"].as_str(),
        Some("completed")
    );
    assert!(manager.upgrade().is_none());
    assert!(outgoing.upgrade().is_none());
    Ok(())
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
    let worker = PluginChangeTasks::default();
    worker.spawn(async move {
        let _ = started.send(());
        std::future::pending::<()>().await;
        drop(owner);
    });
    start.await.expect("owner task started");
    worker.shutdown();
    tokio::time::timeout(std::time::Duration::from_secs(1), worker.tracker.wait())
        .await
        .expect("completion should follow actual cancellation");
    let reopened = std::fs::OpenOptions::new()
        .read(true)
        .write(true)
        .open(&path)
        .expect("reopen original owner lock");
    reopened
        .try_lock()
        .expect("completion must follow release of the previous owner");
    tokio::time::timeout(
        std::time::Duration::from_secs(1),
        worker.shutdown_and_wait(),
    )
    .await
    .expect("shutdown must join all owned work");
}

#[tokio::test]
async fn panicked_plugin_work_does_not_report_successful_shutdown() {
    let tasks = PluginChangeTasks::default();
    let (started_tx, started_rx) = oneshot::channel();
    tasks.spawn(async move {
        let _ = started_tx.send(());
        panic!("plugin work failed after admission");
    });
    started_rx.await.expect("plugin work was polled");
    assert!(
        !timeout(Duration::from_secs(1), tasks.shutdown_and_wait())
            .await
            .expect("failed plugin work was not released")
    );
}

#[tokio::test]
async fn cancelled_entered_config_work_does_not_report_successful_shutdown() {
    let tasks = PluginChangeTasks::default();
    let queued_tasks = tasks.clone();
    let (started_tx, started_rx) = oneshot::channel();
    let work = tokio::spawn(async move {
        queued_tasks
            .run_queued(async move {
                let _ = started_tx.send(());
                std::future::pending::<()>().await;
            })
            .await;
    });
    started_rx
        .await
        .expect("queued work entered its completion chain");
    work.abort();
    assert!(work.await.expect_err("work was cancelled").is_cancelled());
    assert!(
        !timeout(Duration::from_secs(1), tasks.shutdown_and_wait())
            .await
            .expect("cancelled entered work was not released")
    );
}

#[tokio::test(flavor = "current_thread")]
async fn completed_plugin_work_reports_successful_shutdown() {
    let tasks = PluginChangeTasks::default();
    let (completed_tx, completed_rx) = oneshot::channel();
    tasks.spawn(async move {
        completed_tx.send(()).expect("completion observer remains");
    });
    // This runtime has not polled the spawned task yet. Admission must move
    // the complete failure guard into that task rather than drop it here.
    assert!(!tasks.failed.load(Ordering::Acquire));
    completed_rx.await.expect("plugin work completed");
    assert!(
        timeout(Duration::from_secs(1), tasks.shutdown_and_wait())
            .await
            .expect("completed plugin work must be joined")
    );
}

#[tokio::test(flavor = "current_thread")]
async fn owner_requested_plugin_cancellation_reports_successful_shutdown() {
    let tasks = PluginChangeTasks::default();
    let owner = Arc::new(());
    let released = Arc::downgrade(&owner);
    let (started_tx, started_rx) = oneshot::channel();
    tasks.spawn(async move {
        let _owner = owner;
        started_tx.send(()).expect("startup observer remains");
        std::future::pending::<()>().await;
    });
    assert!(!tasks.failed.load(Ordering::Acquire));
    started_rx.await.expect("owned plugin work entered");
    assert!(released.upgrade().is_some());
    assert!(
        timeout(Duration::from_secs(1), tasks.shutdown_and_wait())
            .await
            .expect("owner-requested cancellation must join the plugin task")
    );
    assert!(released.upgrade().is_none());
}
