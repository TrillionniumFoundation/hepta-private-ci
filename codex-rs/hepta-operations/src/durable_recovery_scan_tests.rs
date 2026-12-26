use super::*;

#[tokio::test]
async fn recovery_pages_are_scope_local_and_stable_during_handoff()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let store = StandaloneSqliteOperationStore::open(&directory.path().join("operation.sqlite3")).await?;
    let a = intent(b"deferred");
    for (i, suffix) in ["d", "a", "c", "b", "other-scope", "other-destination"]
        .into_iter()
        .enumerate()
    {
        let mut op = a.clone();
        op.operation_id = stable_id(suffix);
        if suffix == "other-scope" {
            op.scope_id = stable_id("scope:other");
        } else if suffix == "other-destination" {
            op.destination = stable_id("different.owner");
        }
        store.prepare_intent(&op).await?;
        let claim = store
            .claim_operation(
                &op.scope_id,
                &op.operation_id,
                &stable_id("owner:one"),
                generation(1),
                Duration::from_secs(30),
            )
            .await?
            .expect("operation claim");
        let (authority, signed, _guard) = authority_fixture(&op, u8::try_from(i + 1)?);
        let admission = store
            .authorize_dispatch(&authority, &signed, &claim)
            .await?;
        store
            .execute_authorized(admission, |_| DispatchEffect::Indeterminate {
                value: (),
                reason_digest: Digest32::of_bytes(b"awaiting destination"),
            })
            .await?;
    }
    // The first page remains unresolved. A time-ordered rescan can revisit those rows.
    let page = store
        .unsettled_operation_ids_after(&a.destination, &a.scope_id, None, 2)
        .await?;
    assert_eq!(page, vec![stable_id("a"), stable_id("b")]);
    for id in &page {
        store
            .adopt_unsettled_generation(&a.scope_id, id, generation(2))
            .await?;
    }
    let next = store
        .unsettled_operation_ids_after(&a.destination, &a.scope_id, page.last(), 2)
        .await?;
    assert_eq!(next, vec![stable_id("c"), stable_id("d")]);
    assert!(
        store
            .unsettled_operation_ids_after(&a.destination, &a.scope_id, next.last(), 2)
            .await?
            .is_empty()
    );
    for limit in [0, MAX_DURABLE_CLAIM_BATCH + 1] {
        assert!(
            store
                .unsettled_operation_ids_after(&a.destination, &a.scope_id, None, limit)
                .await
                .is_err()
        );
    }
    Ok(())
}
