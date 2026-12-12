//! The advisory metrics task must not outlive the daemon's fleet owner.

use anyhow::Context as _;

use super::*;

#[tokio::test(flavor = "current_thread")]
async fn cancelling_metrics_daemon_releases_the_fleet_owner() -> anyhow::Result<()> {
    let temporary = tempfile::tempdir().context("temporary fleet")?;
    let root = HeptaFleetRoot::parse(temporary.path().join("fleet")).context("fleet root")?;
    let registry = FleetRegistry::initialize(root.clone()).context("registry")?;
    let lock_path = registry.layout().supervisor_lock().to_path_buf();
    let output = temporary.path().join("lock-metrics.json");
    let cancellation = CancellationToken::new();
    let mut daemon = JoinSet::new();
    daemon.spawn(run_supervisord_qualification(
        root,
        cancellation,
        /*production_grant_verifier*/ None,
        output.clone(),
    ));
    timeout(Duration::from_secs(2), async {
        loop {
            match tokio::fs::read(&output).await {
                Ok(bytes) => {
                    serde_json::from_slice::<crate::lock_metrics::SupervisorLockMetricsSnapshot>(
                        &bytes,
                    )
                    .context("published metrics snapshot")?;
                    return Ok::<(), anyhow::Error>(());
                }
                Err(error) if error.kind() == ErrorKind::NotFound => {
                    tokio::task::yield_now().await;
                }
                Err(error) => return Err(error.into()),
            }
        }
    })
    .await
    .context("first metrics snapshot deadline")??;

    daemon.abort_all();
    let cancelled = daemon
        .join_next()
        .await
        .context("daemon task")?
        .err()
        .context("daemon task completed instead of cancellation")?;
    assert!(cancelled.is_cancelled());
    let next_owner = timeout(Duration::from_secs(2), async {
        loop {
            match SingleInstanceLock::acquire(&lock_path) {
                Ok(owner) => return Ok::<_, SupervisorError>(owner),
                Err(SupervisorError::Io(error)) if error.kind() == ErrorKind::AddrInUse => {
                    tokio::task::yield_now().await;
                }
                Err(error) => return Err(error),
            }
        }
    })
    .await
    .context("cancelled daemon fleet-lock release deadline")??;
    drop(next_owner);
    Ok(())
}
