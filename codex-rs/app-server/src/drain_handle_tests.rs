use super::AppServerDrainHandle;

#[test]
fn repeated_drain_requests_preserve_the_real_completion_acknowledgement() {
    let handle = AppServerDrainHandle::new();
    assert!(!handle.drained());
    handle.request_drain();
    assert!(!handle.drained());
    handle.mark_drained();
    assert!(handle.drained());
    handle.request_drain();
    handle.request_drain();
    assert!(handle.drained());
    assert_eq!(handle.running_turns(), 0);
}

#[test]
fn requesting_drain_does_not_acknowledge_outstanding_turns() {
    let handle = AppServerDrainHandle::new();
    handle.observe_running_turns(2);
    handle.request_drain();
    handle.request_drain();
    assert!(!handle.drained());
    assert_eq!(handle.running_turns(), 2);
}

#[cfg(unix)]
mod embedded_owner {
    use anyhow::Context;
    use anyhow::Result;
    use anyhow::ensure;
    use codex_arg0::Arg0DispatchPaths;
    use codex_config::LoaderOverrides;
    use codex_hepta_prompt_extension::PromptRuntimeDispatchFuture;
    use codex_hepta_prompt_extension::PromptRuntimeHost;
    use codex_hepta_prompt_extension::PromptRuntimePrepareFuture;
    use codex_hepta_prompt_extension::PromptRuntimeRecordFuture;
    use codex_protocol::protocol::SessionSource;
    use codex_utils_cli::CliConfigOverrides;
    use futures::SinkExt;
    use futures::StreamExt;
    use serde_json::Value;
    use serde_json::json;
    use std::fs;
    use std::fs::File;
    use std::fs::OpenOptions;
    use std::path::Path;
    use std::path::PathBuf;
    use std::process::Command;
    use std::sync::Arc;
    use std::sync::Mutex;
    use std::sync::atomic::AtomicBool;
    use std::sync::atomic::Ordering;
    use std::sync::mpsc;
    use std::time::Duration;
    use std::time::Instant;
    use tokio::net::UnixStream;
    use tokio::sync::Notify;
    use tokio::time::timeout;
    use tokio_tungstenite::WebSocketStream;
    use tokio_tungstenite::client_async;
    use tokio_tungstenite::tungstenite::Message;

    use crate::AppServerDrainHandle;
    use crate::AppServerRuntimeOptions;
    use crate::AppServerTransport;
    use crate::AppServerWebsocketAuthSettings;
    use crate::PluginStartupTasks;
    use crate::RemoteControlStartupMode;
    use crate::run_main_with_transport_options;

    const CHILD: &str =
        "drain_handle_tests::embedded_owner::drain_ack_waits_for_prompt_owner_child";
    const MARKER: &str = "hepta.drain-ack-owner-fixture.v1\n";
    const RPC_TIMEOUT: Duration = Duration::from_secs(10);

    // Run the real transport in a child with an isolated Codex home. An idle
    // thread adds the actual Core session and App Server listener ownership
    // chain; the empty case isolates the runtime acknowledgement ordering.
    #[test]
    fn drain_ack_waits_for_prompt_owner_release() -> Result<()> {
        for mode in ["empty", "idle-thread"] {
            let fixture = tempfile::Builder::new().prefix("hd-").tempdir_in("/tmp")?;
            let home = fixture.path().join("home");
            fs::create_dir(&home)?;
            fs::write(home.join("drain-ack-fixture.marker"), MARKER)?;
            fs::write(
                home.join("config.toml"),
                "model = \"gpt-4.1\"\nmodel_provider = \"drain-fixture\"\n\
                 approval_policy = \"never\"\nsandbox_mode = \"read-only\"\n\
                 [model_providers.drain-fixture]\nname = \"Drain fixture\"\n\
                 base_url = \"http://127.0.0.1:9/v1\"\nwire_api = \"responses\"\n\
                 [analytics]\nenabled = false\n",
            )?;
            let stdout_path = fixture.path().join("child.stdout");
            let stderr_path = fixture.path().join("child.stderr");
            let mut child = Command::new(std::env::current_exe()?)
                .args([
                    "--exact",
                    CHILD,
                    "--ignored",
                    "--nocapture",
                    "--test-threads=1",
                ])
                .env("CODEX_HOME", fs::canonicalize(&home)?)
                .env("HEPTA_DRAIN_ACK_FIXTURE_MODE", mode)
                .current_dir(&home)
                .stdout(File::create(&stdout_path)?)
                .stderr(File::create(&stderr_path)?)
                .spawn()?;
            let started = Instant::now();
            let status = loop {
                if let Some(status) = child.try_wait()? {
                    break status;
                }
                if started.elapsed() > Duration::from_secs(25)
                    || fs::metadata(&stdout_path)?.len() + fs::metadata(&stderr_path)?.len()
                        > 1024 * 1024
                {
                    child.kill()?;
                    child.wait()?;
                    anyhow::bail!("drain fixture child exceeded its time or output bound");
                }
                std::thread::sleep(Duration::from_millis(20));
            };
            let stdout = fs::read_to_string(&stdout_path)?;
            let stderr = fs::read_to_string(&stderr_path)?;
            ensure!(status.success(), "{mode} child failed:\n{stdout}\n{stderr}");
        }
        Ok(())
    }

    struct ReleaseOnDrop(Option<mpsc::Sender<()>>);

    impl ReleaseOnDrop {
        fn release(&mut self) -> Result<()> {
            self.0
                .take()
                .context("owner release was already sent")?
                .send(())
                .context("owner destructor stopped before release")
        }
    }

    impl Drop for ReleaseOnDrop {
        fn drop(&mut self) {
            if let Some(sender) = self.0.take() {
                let _ = sender.send(());
            }
        }
    }

    struct PromptOwnerProbe {
        lock: File,
        entered: Arc<Notify>,
        entered_flag: Arc<AtomicBool>,
        failed: Arc<AtomicBool>,
        release: Mutex<mpsc::Receiver<()>>,
    }

    impl Drop for PromptOwnerProbe {
        fn drop(&mut self) {
            self.entered_flag.store(true, Ordering::Release);
            self.entered.notify_one();
            let released = self
                .release
                .get_mut()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .recv_timeout(RPC_TIMEOUT)
                .is_ok();
            if !released || self.lock.unlock().is_err() {
                self.failed.store(true, Ordering::Release);
            }
        }
    }

    async fn connect(socket: &Path) -> Result<WebSocketStream<UnixStream>> {
        timeout(RPC_TIMEOUT, async {
            loop {
                match UnixStream::connect(socket).await {
                    Ok(stream) => return Ok(client_async("ws://localhost/", stream).await?.0),
                    Err(error)
                        if matches!(
                            error.kind(),
                            std::io::ErrorKind::NotFound | std::io::ErrorKind::ConnectionRefused
                        ) =>
                    {
                        tokio::time::sleep(Duration::from_millis(10)).await;
                    }
                    Err(error) => return Err(error.into()),
                }
            }
        })
        .await?
    }

    async fn request(
        socket: &mut WebSocketStream<UnixStream>,
        id: i64,
        method: &str,
        params: Value,
    ) -> Result<Value> {
        socket
            .send(Message::Text(
                json!({"id": id, "method": method, "params": params})
                    .to_string()
                    .into(),
            ))
            .await?;
        timeout(RPC_TIMEOUT, async {
            for _ in 0..64 {
                let message = socket.next().await.context("fixture RPC socket closed")??;
                if let Message::Text(text) = message {
                    let value: Value = serde_json::from_str(&text)?;
                    if value.get("id") == Some(&json!(id)) {
                        ensure!(value.get("error").is_none(), "fixture RPC failed: {value}");
                        return Ok(value["result"].clone());
                    }
                }
            }
            anyhow::bail!("fixture RPC exceeded its notification bound")
        })
        .await?
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    #[ignore = "started only by the real transport owner-release parent"]
    async fn drain_ack_waits_for_prompt_owner_child() -> Result<()> {
        let home = PathBuf::from(std::env::var_os("CODEX_HOME").context("fixture Codex home")?);
        ensure!(fs::read_to_string(home.join("drain-ack-fixture.marker"))? == MARKER);
        let mode = std::env::var("HEPTA_DRAIN_ACK_FIXTURE_MODE")?;
        ensure!(mode == "empty" || mode == "idle-thread");

        let lock_path = home.join("prompt-owner.lock");
        let owner_lock = OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(&lock_path)?;
        owner_lock.try_lock()?;
        let probe = OpenOptions::new().read(true).write(true).open(&lock_path)?;
        ensure!(
            probe.try_lock().is_err(),
            "original prompt owner must hold the lock"
        );

        let entered = Arc::new(Notify::new());
        let entered_flag = Arc::new(AtomicBool::new(false));
        let failed = Arc::new(AtomicBool::new(false));
        let (release_tx, release_rx) = mpsc::channel();
        let mut release = ReleaseOnDrop(Some(release_tx));
        let owner = Arc::new(PromptOwnerProbe {
            lock: owner_lock,
            entered: Arc::clone(&entered),
            entered_flag: Arc::clone(&entered_flag),
            failed: Arc::clone(&failed),
            release: Mutex::new(release_rx),
        });
        let prepare_owner = Arc::clone(&owner);
        let dispatch_owner = Arc::clone(&owner);
        let record_owner = Arc::clone(&owner);
        let host = PromptRuntimeHost::new(
            "qualification.prompt-drain",
            move |_| -> PromptRuntimePrepareFuture {
                let owner = Arc::clone(&prepare_owner);
                Box::pin(async move {
                    drop(owner);
                    Ok(None)
                })
            },
            move |_| -> PromptRuntimeDispatchFuture {
                let owner = Arc::clone(&dispatch_owner);
                Box::pin(async move {
                    drop(owner);
                    Ok(())
                })
            },
            move |_| -> PromptRuntimeRecordFuture {
                let owner = Arc::clone(&record_owner);
                Box::pin(async move {
                    drop(owner);
                    Ok(())
                })
            },
        )?;
        // Only the three real capability callbacks retain this owner now.
        drop(owner);

        let socket_path = home.join("drain.sock");
        let drain = AppServerDrainHandle::new();
        let options = AppServerRuntimeOptions {
            plugin_startup_tasks: PluginStartupTasks::Skip,
            remote_control_startup_mode: RemoteControlStartupMode::DisabledEphemeral,
            install_shutdown_signal_handler: false,
            graceful_drain: Some(drain.clone()),
            hepta_prompt_runtime_host: Some(host),
            ..Default::default()
        };
        let server = run_main_with_transport_options(
            Arg0DispatchPaths {
                codex_self_exe: Some(std::env::current_exe()?),
                ..Default::default()
            },
            CliConfigOverrides::default(),
            LoaderOverrides::with_managed_config_path_for_tests(home.join("managed_config.toml")),
            /*strict_config*/ false,
            /*default_analytics_enabled*/ false,
            AppServerTransport::from_listen_url(&format!("unix://{}", socket_path.display()))?,
            SessionSource::Custom("prompt-drain-fixture".into()),
            AppServerWebsocketAuthSettings::default(),
            options,
        );
        tokio::pin!(server);
        let initialize = async {
            let mut socket = connect(&socket_path).await?;
            request(
                &mut socket,
                /*id*/ 1,
                "initialize",
                json!({
                    "clientInfo": {"name": "prompt-drain-fixture", "version": "0.0.0"},
                    "capabilities": {"experimentalApi": true}
                }),
            )
            .await?;
            socket
                .send(Message::Text(
                    json!({"method": "initialized"}).to_string().into(),
                ))
                .await?;
            if mode == "idle-thread" {
                let result = request(
                    &mut socket,
                    /*id*/ 2,
                    "thread/start",
                    json!({"cwd": home}),
                )
                .await?;
                ensure!(
                    result["thread"]["id"].is_string(),
                    "actual idle thread was not created"
                );
            }
            Ok::<_, anyhow::Error>(socket)
        };
        let socket = tokio::select! {
            result = &mut server => anyhow::bail!("runtime exited before initialization: {result:?}"),
            result = initialize => result?,
        };
        drain.request_drain();
        let wait_for_destructor = timeout(RPC_TIMEOUT, async {
            loop {
                ensure!(
                    !drain.drained(),
                    "drain acknowledged before PromptRuntimeHost owner release"
                );
                if entered_flag.load(Ordering::Acquire) {
                    return Ok::<_, anyhow::Error>(());
                }
                tokio::select! {
                    _ = entered.notified() => {},
                    _ = tokio::time::sleep(Duration::from_millis(10)) => {},
                }
            }
        });
        tokio::select! {
            result = &mut server => anyhow::bail!("runtime completed before owner release: {result:?}"),
            result = wait_for_destructor => result.context("actual prompt owner destructor was never reached")??,
        };
        ensure!(
            !drain.drained(),
            "drain acknowledged while owner destructor was blocked"
        );
        ensure!(
            probe.try_lock().is_err(),
            "blocked destructor lost its original lock"
        );
        release.release()?;
        timeout(RPC_TIMEOUT, &mut server).await??;
        ensure!(
            !failed.load(Ordering::Acquire),
            "owner release did not complete normally"
        );
        ensure!(drain.drained() && drain.running_turns() == 0);
        probe
            .try_lock()
            .context("acknowledged runtime retained the prompt owner lock")?;
        probe.unlock()?;
        drop(socket);
        Ok(())
    }
}
