//! Real TLS and original AuthBus owner regressions for post-dispatch evidence failures.
use super::*;

use codex_hepta_authbus::ReservationState;
use pretty_assertions::assert_eq;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum EvidenceFailure {
    TerminalTime,
    TerminalSettlement,
}

struct FailingEvidence {
    inner: AuthBusEvidence,
    failure: EvidenceFailure,
    time_calls: usize,
    settlement_calls: usize,
}

impl BaoAuthBusEvidenceProvider for FailingEvidence {
    fn trusted_time(&mut self) -> Result<SignedTrustedTimeAttestation, BaoAuthBusError> {
        self.time_calls += 1;
        if self.failure == EvidenceFailure::TerminalTime && self.time_calls == 3 {
            return Err(BaoAuthBusError::Evidence("injected terminal time failure"));
        }
        self.inner.trusted_time()
    }

    fn settlement_evidence(
        &mut self,
        reservation: &QuotaReservation,
        status: SettlementStatus,
        observed_cost: u64,
        terminal_evidence_digest: Digest32,
        observed_at_ms: u64,
    ) -> Result<SignedSettlementEvidence, BaoAuthBusError> {
        self.settlement_calls += 1;
        if self.failure == EvidenceFailure::TerminalSettlement {
            return Err(BaoAuthBusError::Evidence("injected terminal signing failure"));
        }
        self.inner.settlement_evidence(
            reservation,
            status,
            observed_cost,
            terminal_evidence_digest,
            observed_at_ms,
        )
    }
}

async fn successful_delivery_keeps_receipt_and_recovers_settlement(failure: EvidenceFailure) {
    let response = body();
    let (endpoint, ca, task) = server(/*status*/ 200, response.clone(), || async {})
        .await
        .unwrap();
    let client = BaoClient::new(
        &endpoint,
        ca.as_bytes(),
        BaoToken::new("fixture-authbus-pending-token".into()).unwrap(),
        Duration::from_secs(/*secs*/ 2),
    )
    .unwrap();
    let request = read_request();
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_millis() as u64;
    let (database, checkpoint, authbus, inner, admission) =
        authbus_host(&client, &request, now).await.unwrap();
    let initial_quota = authbus.quota_snapshot(&admission.quota_key).await.unwrap();
    let (authority, grant, _authority_dir) = grant(&client, &request).unwrap();
    let expected = BaoSecretReceipt {
        request_sha256: client.binding(&request).unwrap().request_sha256,
        response_sha256: Digest32::of_bytes(response.as_bytes()).into_array(),
        secret_sha256: request.expected_secret_sha256,
        version: request.version,
        secret_bytes: SECRET.len(),
    };
    let mut evidence = FailingEvidence {
        inner,
        failure,
        time_calls: 0,
        settlement_calls: 0,
    };
    let mut deliveries = 0;
    let error = client
        .consume_kv_v2_with_authbus(
            &authbus,
            &admission,
            &authority,
            &grant,
            &request,
            &mut evidence,
            |bytes| {
                assert_eq!(bytes, SECRET.as_bytes());
                deliveries += 1;
                Ok(())
            },
        )
        .await
        .unwrap_err();
    let BaoAuthBusError::SettlementPending {
        reservation_id,
        receipt,
        control_error,
    } = error
    else {
        panic!("completed delivery must retain its original receipt and reservation");
    };
    assert_eq!(receipt, Some(expected.clone()));
    assert_eq!(deliveries, 1);
    assert_eq!(evidence.time_calls, 3);
    let (message, signing_calls) = match failure {
        EvidenceFailure::TerminalTime => ("injected terminal time failure", 0),
        EvidenceFailure::TerminalSettlement => ("injected terminal signing failure", 1),
    };
    assert_eq!(evidence.settlement_calls, signing_calls);
    assert_eq!(control_error, BaoAuthBusError::Evidence(message).to_string());
    assert!(!serde_json::to_string(&receipt).unwrap().contains(SECRET));
    let request_headers = task.await.unwrap().unwrap();
    assert!(request_headers.starts_with("GET /v1/secret/data/provider/token?version=2 "));

    let pending = authbus.reservation(&reservation_id).await.unwrap();
    assert_eq!(pending.operation_id, admission.operation_id);
    assert_eq!(pending.state, ReservationState::DispatchAttempted);
    assert_eq!(
        (pending.terminal_evidence, pending.observed_cost, pending.settlement_digest),
        (None, None, None)
    );
    let mut held_quota = initial_quota;
    held_quota.available -= admission.amount;
    held_quota.reserved += admission.amount;
    held_quota.revision += 1;
    assert_eq!(
        authbus.quota_snapshot(&admission.quota_key).await.unwrap(),
        held_quota
    );

    // Close the original authority owner before opening the same database and
    // independent witness. The known receipt stays with this in-process caller;
    // this test does not claim a serialized cross-process recovery protocol.
    drop(authbus);
    let recovered = AuthBusAuthorityHost::open(
        &database.path().join("authbus-authority.sqlite"),
        checkpoint.path().join("authbus-authority-checkpoint.json"),
        "bao-product-owner",
    )
    .await
    .unwrap();
    let original = recovered.reservation(&reservation_id).await.unwrap();
    let mut expected_pending = pending;
    expected_pending.state = ReservationState::Indeterminate;
    expected_pending.revision += 1;
    assert_eq!(original, expected_pending);
    assert_eq!(
        recovered.quota_snapshot(&admission.quota_key).await.unwrap(),
        held_quota
    );

    // Only settle the already-observed delivery. There is no provider call,
    // final-use claim, new operation ID, or consumer callback in this recovery.
    let observed = evidence.inner.trusted_time().unwrap();
    let time = recovered
        .observe_trusted_time_attestation(&observed)
        .await
        .unwrap();
    let retained = receipt.unwrap();
    let terminal = Digest32::of_bytes(&serde_json::to_vec(&retained).unwrap());
    let signed = evidence
        .inner
        .settlement_evidence(
            &original,
            SettlementStatus::Completed,
            admission.amount,
            terminal,
            time.wall_time_ms(),
        )
        .unwrap();
    let issuer = recovered
        .settlement_issuer(&signed.claims.issuer_id, signed.claims.key_epoch)
        .await
        .unwrap();
    let first = recovered.settle(&issuer, &signed, time.clone()).await.unwrap();
    let repeated = recovered.settle(&issuer, &signed, time).await.unwrap();
    assert_eq!(repeated, first);
    assert_eq!(first.reservation_id, reservation_id);
    assert_eq!(first.terminal_evidence_digest, terminal);
    assert_eq!(first.observed_cost, admission.amount);
    let mut settled_quota = held_quota;
    settled_quota.reserved -= admission.amount;
    settled_quota.consumed += admission.amount;
    settled_quota.revision += 1;
    assert_eq!(
        recovered.quota_snapshot(&admission.quota_key).await.unwrap(),
        settled_quota
    );
    assert_eq!(deliveries, 1);
    assert_eq!(retained, expected);
}

#[tokio::test]
async fn terminal_time_failure_retains_delivered_receipt_for_original_owner_settlement() {
    successful_delivery_keeps_receipt_and_recovers_settlement(EvidenceFailure::TerminalTime).await;
}

#[tokio::test]
async fn terminal_signing_failure_retains_delivered_receipt_for_original_owner_settlement() {
    successful_delivery_keeps_receipt_and_recovers_settlement(EvidenceFailure::TerminalSettlement)
        .await;
}

#[tokio::test]
async fn ambiguous_consumer_and_time_failure_keep_original_reservation_indeterminate() {
    let (endpoint, ca, task) = server(/*status*/ 200, body(), || async {}).await.unwrap();
    let client = BaoClient::new(
        &endpoint,
        ca.as_bytes(),
        BaoToken::new("fixture-authbus-unknown-token".into()).unwrap(),
        Duration::from_secs(/*secs*/ 2),
    )
    .unwrap();
    let request = read_request();
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_millis() as u64;
    let (database, checkpoint, authbus, inner, admission) =
        authbus_host(&client, &request, now).await.unwrap();
    let initial_quota = authbus.quota_snapshot(&admission.quota_key).await.unwrap();
    let (authority, grant, _authority_dir) = grant(&client, &request).unwrap();
    let mut evidence = FailingEvidence {
        inner,
        failure: EvidenceFailure::TerminalTime,
        time_calls: 0,
        settlement_calls: 0,
    };
    let mut deliveries = 0;
    let error = client
        .consume_kv_v2_with_authbus(
            &authbus,
            &admission,
            &authority,
            &grant,
            &request,
            &mut evidence,
            |bytes| {
                assert_eq!(bytes, SECRET.as_bytes());
                deliveries += 1;
                Err(())
            },
        )
        .await
        .unwrap_err();
    let BaoAuthBusError::Indeterminate {
        reservation_id,
        provider_error,
    } = error
    else {
        panic!("post-dispatch time failure must not erase original provider uncertainty");
    };
    assert_eq!(provider_error, BaoClientError::ConsumerIndeterminate);
    assert_eq!((deliveries, evidence.time_calls, evidence.settlement_calls), (1, 3, 0));
    task.await.unwrap().unwrap();

    let pending = authbus.reservation(&reservation_id).await.unwrap();
    assert_eq!(pending.state, ReservationState::DispatchAttempted);
    assert_eq!(pending.operation_id, admission.operation_id);
    let mut held_quota = initial_quota;
    held_quota.available -= admission.amount;
    held_quota.reserved += admission.amount;
    held_quota.revision += 1;
    assert_eq!(
        authbus.quota_snapshot(&admission.quota_key).await.unwrap(),
        held_quota
    );
    drop(authbus);
    let recovered = AuthBusAuthorityHost::open(
        &database.path().join("authbus-authority.sqlite"),
        checkpoint.path().join("authbus-authority-checkpoint.json"),
        "bao-product-owner",
    )
    .await
    .unwrap();
    let mut expected_pending = pending;
    expected_pending.state = ReservationState::Indeterminate;
    expected_pending.revision += 1;
    assert_eq!(
        recovered.reservation(&reservation_id).await.unwrap(),
        expected_pending
    );
    assert_eq!(
        recovered.quota_snapshot(&admission.quota_key).await.unwrap(),
        held_quota
    );
    assert_eq!(deliveries, 1);
}
