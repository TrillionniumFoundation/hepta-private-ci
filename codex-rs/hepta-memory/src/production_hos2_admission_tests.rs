//! An ordinary callback error is not a proof of non-entry.

use pretty_assertions::assert_eq;

use super::*;
use crate::Hos2InstallAdmission;

struct GeneralAdmission {
    calls: AtomicUsize,
}

impl Hos2InstallAdmission for GeneralAdmission {
    fn check(&self, _request: &Hos2InstallBudgetV1) -> Result<(), String> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        Err("HOS2 policy refused before native install: untrusted callback text".to_string())
    }
}

#[tokio::test]
async fn general_admission_error_never_creates_same_delivery_retry_proof() -> TestResult {
    let temp = tempfile::tempdir()?;
    let fixture = Fixture::open(temp.path()).await?;
    let admission = Arc::new(GeneralAdmission {
        calls: AtomicUsize::new(0),
    });
    let target = Arc::new(ProductionHos2Target::with_admission(
        fixture.device.clone(),
        admission.clone(),
    ));
    let dispatcher = ProductionFinalUseOutboxDispatcher::attach(fixture.authority.clone(), target);
    let queued = fixture.prepare(OPERATION, /*sequence*/ 1).await?;
    let (binding, signed) = fixture.signed(&queued, /*nonce*/ 1).await?;
    let result = dispatcher
        .dispatch(&fixture.writer, &signed, &binding, queued.clone())
        .await?;
    assert_eq!(result.state, LocalOutcomeState::Indeterminate);
    assert_eq!(
        serde_json::to_value(result.target_disposition)?,
        serde_json::json!("indeterminate")
    );
    assert_eq!(admission.calls.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 0);
    let count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_operation_pre_boundary_rejections")
            .fetch_one(&fixture.writer.store.pool)
            .await?;
    assert_eq!(count, 0);
    assert!(
        fixture
            .writer
            .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 8)
            .await?
            .is_empty()
    );
    let (binding, fresh) = fixture.signed(&queued, /*nonce*/ 2).await?;
    assert!(
        dispatcher
            .dispatch(&fixture.writer, &fresh, &binding, queued)
            .await
            .is_err()
    );
    assert_eq!(admission.calls.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 0);
    Ok(())
}
