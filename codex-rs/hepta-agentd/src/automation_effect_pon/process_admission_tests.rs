//! Real blocking-pool occupancy and cancellation. `/bin/true` is only an
//! empty-output transport fixture; it cannot produce a PoN observation.

use super::super::config::DEVELOPMENT_GENESIS;
use super::super::config::DEVELOPMENT_NETWORK;
use super::super::config::DEVELOPMENT_PARAMETERS;
use super::super::config::PonProfileV1;
use super::*;
use codex_hepta_agent_protocol::MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES;
use codex_hepta_agent_protocol::MAX_PON_CLOSED_LOCAL_PACKET_BYTES;
use codex_hepta_contracts::Sha256Digest;
use std::fs;
use std::future::Future;
use std::os::unix::fs::PermissionsExt;
use std::sync::mpsc;
use std::task::Poll;

fn transport_profile(root: &std::path::Path) -> anyhow::Result<Arc<NativeProfile>> {
    let executable = root.join("empty-output-transport-fixture");
    fs::copy(
        std::path::Path::new("/bin/true").canonicalize()?,
        &executable,
    )?;
    fs::set_permissions(&executable, fs::Permissions::from_mode(0o700))?;
    let namespace = root.join("transport-fixture-only");
    let temporary = root.join("private-observation-temp");
    for path in [&namespace, &temporary] {
        fs::create_dir(path)?;
        fs::set_permissions(path, fs::Permissions::from_mode(0o700))?;
    }
    for name in ["native.sqlite", "owner.lock"] {
        let path = namespace.join(name);
        fs::write(&path, b"transport fixture; not a native database")?;
        fs::set_permissions(path, fs::Permissions::from_mode(0o600))?;
    }
    Ok(NativeProfile::open(PonProfileV1 {
        profile: "closed-local-owner".to_string(),
        executable_sha256: Sha256Digest::for_bytes(&fs::read(&executable)?),
        executable,
        namespace,
        observation_temp_root: temporary,
        network: Sha256Digest::parse(DEVELOPMENT_NETWORK).map_err(anyhow::Error::msg)?,
        parameters: Sha256Digest::parse(DEVELOPMENT_PARAMETERS).map_err(anyhow::Error::msg)?,
        genesis: Sha256Digest::parse(DEVELOPMENT_GENESIS).map_err(anyhow::Error::msg)?,
        genesis_time_ms: 1,
        state_backend: "legacy-v2".to_string(),
        packet_max_bytes: MAX_PON_CLOSED_LOCAL_PACKET_BYTES,
        control_frame_max_bytes: MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES,
        timeout_ms: 2_000,
        observation_snapshot_max_bytes: 64 * 1024 * 1024,
    })?)
}

type Blocker = tokio::task::JoinHandle<Result<(), mpsc::RecvTimeoutError>>;

async fn occupy_only_blocking_worker() -> anyhow::Result<(mpsc::Sender<()>, Blocker)> {
    let (started_tx, started_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let blocker = tokio::task::spawn_blocking(move || {
        let _ = started_tx.send(());
        release_rx.recv_timeout(Duration::from_secs(5))
    });
    started_rx.await?;
    Ok((release_tx, blocker))
}

#[test]
fn cancelled_or_expired_queue_entry_keeps_admission_until_worker_cleanup() -> anyhow::Result<()> {
    let runtime = tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .max_blocking_threads(1)
        .enable_all()
        .build()?;
    runtime.block_on(async {
        let directory = tempfile::tempdir()?;
        let profile = transport_profile(&directory.path().canonicalize()?)?;
        let (release, blocker) = occupy_only_blocking_worker().await?;
        let mut first = Box::pin(invoke_before(
            Arc::clone(&profile),
            "packet-status",
            Vec::new(),
            Instant::now() + Duration::from_secs(2),
        ));
        assert!(
            std::future::poll_fn(|cx| Poll::Ready(first.as_mut().poll(cx)))
                .await
                .is_pending()
        );
        assert_eq!(profile.gate.available_permits(), 0);
        drop(first);
        // The cancelled closure remains in the real occupied blocking queue.
        // Every subsequent call must reject in its first poll, without adding
        // another queued closure or ever entering the native process runner.
        for _ in 0..32 {
            let mut next = Box::pin(invoke_before(
                Arc::clone(&profile),
                "packet-status",
                Vec::new(),
                Instant::now() + Duration::from_secs(2),
            ));
            assert!(matches!(
                std::future::poll_fn(|cx| Poll::Ready(next.as_mut().poll(cx))).await,
                Poll::Ready(None)
            ));
        }
        assert_eq!(profile.run_entries.load(Ordering::Relaxed), 0);
        assert_eq!(profile.gate.available_permits(), 0);
        release.send(())?;
        blocker.await??;
        let released = tokio::time::timeout(
            Duration::from_secs(2),
            Arc::clone(&profile.gate).acquire_owned(),
        )
        .await??;
        assert_eq!(profile.run_entries.load(Ordering::Relaxed), 0);
        drop(released);

        // A normal transport call still runs and releases the same slot. Empty
        // output is deliberately not interpreted as native PoN acceptance.
        let capture = invoke(Arc::clone(&profile), "packet-status", Vec::new()).await;
        anyhow::ensure!(capture.is_some(), "transport fixture must complete");
        assert!(
            capture
                .as_ref()
                .is_some_and(|value| value.success && value.stdout.is_empty())
        );
        assert_eq!(profile.run_entries.load(Ordering::Relaxed), 1);
        assert_eq!(profile.gate.available_permits(), 1);

        // A different call expires while queued without cancelling its future.
        // Dequeueing after the original deadline must not start a child either.
        let (release, blocker) = occupy_only_blocking_worker().await?;
        let deadline = Instant::now() + Duration::from_millis(100);
        let mut expired = Box::pin(invoke_before(
            Arc::clone(&profile),
            "packet-status",
            Vec::new(),
            deadline,
        ));
        assert!(
            std::future::poll_fn(|cx| Poll::Ready(expired.as_mut().poll(cx)))
                .await
                .is_pending()
        );
        tokio::time::sleep_until(tokio::time::Instant::from_std(
            deadline + Duration::from_millis(5),
        ))
        .await;
        release.send(())?;
        blocker.await??;
        assert!(expired.await.is_none());
        assert_eq!(profile.run_entries.load(Ordering::Relaxed), 1);
        assert_eq!(profile.gate.available_permits(), 1);
        assert_eq!(
            fs::read_dir(&profile.configuration.observation_temp_root)?.count(),
            0
        );
        Ok::<(), anyhow::Error>(())
    })
}
