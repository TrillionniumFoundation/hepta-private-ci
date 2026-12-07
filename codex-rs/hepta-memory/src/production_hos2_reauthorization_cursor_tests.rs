//! Fair discovery of genuine private pre-boundary proofs through the public writer API.

use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn refused_first_proof_does_not_starve_the_next_eligible_operation() -> TestResult {
    let directory = tempfile::tempdir()?;
    let fixture = Fixture::open(directory.path()).await?;
    let first = fixture.prepare("hos2:cursor:first", /*sequence*/ 1).await?;
    let first_claim = fixture.reject_claim(&first).await?;

    // Independent native namespaces may each have sequence one. Both proofs
    // are minted only by the real dispatcher's rejected FinalUse claim.
    let mut second_request = fixture.request(/*sequence*/ 1)?;
    second_request.delivery = Hos2DeliveryId::new([3; 16], [4; 16], /*sequence*/ 1)?;
    let second = fixture
        .writer
        .prepare_operation(
            fixture.operation("hos2:cursor:second", &second_request)?,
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
    assert_eq!(
        fixture
            .writer
            .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 1)
            .await?,
        vec![expected_first.clone()],
    );
    // No new grant or successful dispatch occurs between these bounded passes.
    assert_eq!(
        fixture
            .writer
            .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 1)
            .await?,
        vec![expected_second],
    );
    assert_eq!(
        fixture
            .writer
            .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 1)
            .await?,
        vec![expected_first],
    );
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 0);
    assert_eq!(fixture.device.queries.load(Ordering::SeqCst), 0);
    Ok(())
}
