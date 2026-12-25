use super::DestinationDedupeStore;

#[tokio::test]
async fn destination_constructor_preserves_all_connection_policies()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let store =
        DestinationDedupeStore::open_standalone(&directory.path().join("destination.sqlite3"))
            .await?;
    crate::sqlite::tests::assert_operation_policy(&store.pool).await?;
    store.close().await;
    Ok(())
}
