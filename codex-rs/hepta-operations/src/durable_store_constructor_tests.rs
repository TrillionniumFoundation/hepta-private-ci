use super::DurableOperationStore;

#[tokio::test]
async fn durable_operation_constructor_preserves_all_connection_policies()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let store = DurableOperationStore::open(&directory.path().join("operations.sqlite3")).await?;
    crate::sqlite::tests::assert_operation_policy(&store.pool).await?;
    store.close().await;
    Ok(())
}
