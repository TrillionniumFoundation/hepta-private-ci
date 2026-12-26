#![cfg(test)]

use std::os::unix::fs::PermissionsExt;

use super::*;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

async fn fixture() -> TestResult<(tempfile::TempDir, AuthBusAuthorityWorker)> {
    let root = tempfile::tempdir_in(std::env::temp_dir().canonicalize()?)?;
    let database = root.path().join("database");
    let witness = root.path().join("witness");
    for path in [&database, &witness] {
        std::fs::create_dir(path)?;
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))?;
    }
    let owner = AuthBusAuthorityOwner::bootstrap_new(
        &database.join("authority.sqlite"),
        witness.join("checkpoint.json"),
        "worker-test",
    )
    .await?;
    let worker = AuthBusAuthorityWorker::new(
        Arc::new(owner),
        AuthBusAuthorityWorkerConfig {
            interval: Duration::from_secs(/*secs*/ 1),
            ..AuthBusAuthorityWorkerConfig::default()
        },
    )?;
    Ok((root, worker))
}

#[tokio::test]
async fn shutdown_interrupts_a_stalled_trusted_time_provider() -> TestResult {
    let (_root, worker) = fixture().await?;
    let (sender, receiver) = watch::channel(/*init*/ false);
    let task = tokio::spawn(async move {
        worker
            .run_until_shutdown(std::future::pending, |_| Ok(()), receiver)
            .await
    });
    tokio::time::sleep(Duration::from_millis(/*millis*/ 20)).await;
    sender.send(/*value*/ true).expect("request shutdown");
    tokio::time::timeout(Duration::from_millis(/*millis*/ 500), task)
        .await
        .expect("shutdown must not wait for provider")
        .expect("worker task")
        .expect("clean shutdown");
    Ok(())
}

#[tokio::test]
async fn dropped_supervisor_stops_a_stalled_provider() -> TestResult {
    let (_root, worker) = fixture().await?;
    let (sender, receiver) = watch::channel(/*init*/ false);
    drop(sender);
    tokio::time::timeout(
        Duration::from_millis(/*millis*/ 500),
        worker.run_until_shutdown(std::future::pending, |_| Ok(()), receiver),
    )
    .await
    .expect("closed supervisor channel must stop worker")
    .expect("clean shutdown");
    Ok(())
}

#[tokio::test]
async fn provider_deadline_is_an_error_not_a_successful_tick() -> TestResult {
    let (_root, worker) = fixture().await?;
    let (_sender, receiver) = watch::channel(/*init*/ false);
    let result = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 3),
        worker.run_until_shutdown(
            std::future::pending,
            |_| panic!("no report exists"),
            receiver,
        ),
    )
    .await
    .expect("bounded provider deadline");
    assert!(matches!(result, Err(AuthBusAuthorityError::Storage(_))));
    Ok(())
}
