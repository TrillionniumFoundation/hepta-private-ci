//! Original shared-writer close barrier regression.
use super::*;

#[tokio::test]
async fn notes_writer_clone_cannot_close_the_live_original_pool() -> TestResult {
    let temp = tempfile::tempdir()?;
    let fleet_path = temp.path().join("fleet");
    #[cfg(not(windows))]
    std::fs::create_dir(&fleet_path)?;
    #[cfg(windows)]
    crate::cognitive_test_support::prepare_private_fleet_root(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d26")?;
    let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let writer = ProductionDurableWriter::open_with_live_verifier(
        store.clone(),
        source(&owner, /*epoch*/ 1)?,
        Arc::new(Verifier),
        LEASE,
        /*generation*/ 1,
    )
    .await?;
    let duplicate = writer.clone();
    assert!(duplicate.close().await.is_err());
    writer.verify_current_authority().await?;
    writer.close().await?;
    store.close().await;
    Ok(())
}
