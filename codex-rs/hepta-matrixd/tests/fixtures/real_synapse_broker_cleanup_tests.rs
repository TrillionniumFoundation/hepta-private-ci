use super::QualificationFinalUseBroker;
use anyhow::Context;
use anyhow::Result;

#[tokio::test]
async fn broker_shutdown_explicitly_empties_its_runtime_parent() -> Result<()> {
    let runtime = tempfile::tempdir()?;
    let broker = QualificationFinalUseBroker::start(runtime.path()).await?;
    let broker_root = broker.root.clone();
    let broker_socket = broker.socket.clone();
    assert!(broker_root.is_dir());
    assert!(broker_socket.exists());

    broker.shutdown().await?;

    assert!(!broker_socket.exists());
    assert!(!broker_root.exists());
    assert!(std::fs::read_dir(runtime.path())?.next().is_none());
    runtime.close()?;
    Ok(())
}

#[tokio::test]
async fn broker_shutdown_refuses_to_delete_unexpected_directory_contents() -> Result<()> {
    let runtime = tempfile::tempdir()?;
    let broker = QualificationFinalUseBroker::start(runtime.path()).await?;
    let broker_root = broker.root.clone();
    let broker_socket = broker.socket.clone();
    let unexpected = broker_root.join("unexpected-owner-file");
    let original = b"preserve unexpected contents";
    std::fs::write(&unexpected, original)?;

    let error = broker
        .shutdown()
        .await
        .expect_err("a nonempty broker directory must fail explicit cleanup");

    assert_eq!(
        error
            .downcast_ref::<std::io::Error>()
            .map(std::io::Error::kind),
        Some(std::io::ErrorKind::DirectoryNotEmpty)
    );
    assert!(!broker_socket.exists());
    assert!(broker_root.is_dir());
    assert_eq!(std::fs::read(&unexpected)?, original);
    std::fs::remove_file(&unexpected)?;
    std::fs::remove_dir(&broker_root)?;
    runtime.close()?;
    Ok(())
}

#[tokio::test]
async fn broker_start_rejects_an_existing_unowned_directory() -> Result<()> {
    for has_existing_file in [false, true] {
        let runtime = tempfile::tempdir()?;
        let broker_root = runtime.path().join("matrix-final-use-broker");
        std::fs::create_dir(&broker_root)?;
        let unexpected = broker_root.join("preexisting-owner-file");
        let original: &[u8] = b"retain the existing directory";
        if has_existing_file {
            std::fs::write(&unexpected, original)?;
        }

        let error = QualificationFinalUseBroker::start(runtime.path())
            .await
            .err()
            .context("an existing broker directory must not grant cleanup ownership")?;

        assert_eq!(
            error
                .downcast_ref::<std::io::Error>()
                .map(std::io::Error::kind),
            Some(std::io::ErrorKind::AlreadyExists)
        );
        assert!(broker_root.is_dir());
        assert!(!broker_root.join("broker.sock").exists());
        if has_existing_file {
            assert_eq!(std::fs::read(&unexpected)?, original);
            std::fs::remove_file(&unexpected)?;
        } else {
            assert!(std::fs::read_dir(&broker_root)?.next().is_none());
        }
        std::fs::remove_dir(&broker_root)?;
        runtime.close()?;
    }
    Ok(())
}
