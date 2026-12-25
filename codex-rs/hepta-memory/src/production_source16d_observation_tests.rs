//! Explicit historical read policies never replace Current admission or scheduling.
use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn source_sql_discovery_does_not_advance_current_reauthorization_cursor() -> TestResult {
    let directory = tempfile::tempdir()?;
    let fixture = Fixture::open(directory.path()).await?;
    let first = fixture
        .prepare("hos2:profile:first", /*sequence*/ 1)
        .await?;
    let first_claim = fixture.reject_claim(&first).await?;
    let mut second_request = fixture.request(/*sequence*/ 1)?;
    second_request.delivery = Hos2DeliveryId::new([3; 16], [4; 16], /*sequence*/ 1)?;
    let second = fixture
        .writer
        .prepare_operation(
            fixture.operation("hos2:profile:second", &second_request)?,
            HOS2_INSTALL_TOPIC_V1,
            second_request.to_json()?,
        )
        .await?;
    let second_claim = fixture.reject_claim(&second).await?;
    fixture.wait_eligible(&first_claim).await?;
    fixture.wait_eligible(&second_claim).await?;
    let proof_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_operation_pre_boundary_rejections")
            .fetch_one(&fixture.writer.store.pool)
            .await?;
    assert_eq!(proof_count, 2);
    let mut expected_first = first;
    expected_first.replayed = true;
    let mut expected_second = second;
    expected_second.replayed = true;
    for _ in 0..2 {
        assert_eq!(
            fixture
                .writer
                .awaiting_authorization_source16d_v1(HOS2_DESTINATION_V1, /*limit*/ 1)
                .await?,
            vec![expected_first.clone()]
        );
    }
    assert_eq!(
        fixture
            .writer
            .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 1)
            .await?,
        vec![expected_first.clone()]
    );
    assert_eq!(
        fixture
            .writer
            .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 1)
            .await?,
        vec![expected_second]
    );
    assert_eq!(
        fixture
            .writer
            .awaiting_authorization_source16d_v1(HOS2_DESTINATION_V1, /*limit*/ 1)
            .await?,
        vec![expected_first]
    );
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 0);
    assert_eq!(fixture.device.queries.load(Ordering::SeqCst), 0);
    assert_eq!(fixture.device.retire_calls.load(Ordering::SeqCst), 0);
    Ok(())
}

#[tokio::test]
async fn source_observations_preserve_original_rows_without_retirement() -> TestResult {
    let directory = tempfile::tempdir()?;
    let fixture = Fixture::open(directory.path()).await?;
    let queued = fixture.prepare(OPERATION, /*sequence*/ 1).await?;
    let (binding, signed) = fixture.signed(&queued, /*nonce*/ 44).await?;
    fixture
        .dispatcher
        .dispatch(&fixture.writer, &signed, &binding, queued)
        .await?;
    let anchor = fixture.writer.store.recovery_anchor().await?;
    let calls = fixture.device.calls.load(Ordering::SeqCst);
    let queries = fixture.device.queries.load(Ordering::SeqCst);
    let source = fixture
        .writer
        .retained_hos2_terminal_source16d_v1(OPERATION)
        .await?;
    let current = fixture.writer.retained_hos2_terminal(OPERATION).await?;
    assert_eq!(
        serde_json::to_value(&source)?,
        serde_json::to_value(&current)?
    );
    assert_eq!(
        fixture
            .writer
            .next_hos2_delivery_sequence_source16d_v1([1; 16], [2; 16])
            .await?,
        fixture
            .writer
            .next_hos2_delivery_sequence([1; 16], [2; 16])
            .await?
    );
    assert_eq!(fixture.writer.store.recovery_anchor().await?, anchor);
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), calls);
    assert_eq!(fixture.device.queries.load(Ordering::SeqCst), queries);
    assert_eq!(fixture.device.retire_calls.load(Ordering::SeqCst), 0);
    Ok(())
}
