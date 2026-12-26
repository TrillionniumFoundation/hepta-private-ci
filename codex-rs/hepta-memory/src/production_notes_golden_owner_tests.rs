//! Exact-byte Notes recovery and retirement through the original owner.
use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

/// The transport is an explicit fixture, while decoding, observation, durable
/// settlement and acknowledgement use the original product owner APIs.
struct GoldenRecovery {
    exchanges: std::sync::Mutex<std::collections::VecDeque<(String, String)>>,
}

impl crate::NotesRecoveryChannel for GoldenRecovery {
    fn exchange(&self, request: &[u8]) -> Result<Vec<u8>, String> {
        let (expected, response) = self
            .exchanges
            .lock()
            .map_err(|_| "golden recovery queue is poisoned".to_string())?
            .pop_front()
            .ok_or("unexpected golden recovery exchange")?;
        let expected_value: serde_json::Value =
            serde_json::from_str(&expected).map_err(|error| error.to_string())?;
        if expected_value["action"] == "read_document_state" {
            assert_eq!(
                serde_json::from_slice::<serde_json::Value>(request)
                    .map_err(|error| error.to_string())?,
                expected_value
            );
        } else {
            assert_eq!(request, expected.as_bytes());
        }
        Ok(response.into_bytes())
    }
}

struct GoldenPrivateChannel(Arc<GoldenRecovery>);
impl crate::NotesPrivateChannel for GoldenPrivateChannel {
    fn exchange(&self, _: &[u8]) -> Result<Vec<u8>, String> {
        panic!("golden recovery must never send an effect")
    }
    fn invalidate(&self) {}
    fn recovery_exchange(&self, request: &[u8]) -> Result<Vec<u8>, String> {
        crate::NotesRecoveryChannel::exchange(self.0.as_ref(), request)
    }
    fn recovery_handle(&self) -> Result<Arc<dyn crate::NotesRecoveryChannel>, String> {
        Ok(self.0.clone())
    }
}

#[tokio::test]
async fn shared_recovery_golden_drives_original_owner_observation_terminal_and_exact_ack()
-> TestResult {
    let golden: serde_json::Value =
        serde_json::from_str(include_str!("../tests/fixtures/notes-recovery-v1.json"))?;
    let raw = |name: &str| golden[name].as_str().expect("golden string").to_string();
    assert_eq!(
        Sha256Digest::for_bytes(raw("request_utf8").as_bytes()).as_str(),
        raw("payload_sha256")
    );
    assert_eq!(
        Sha256Digest::for_bytes(raw("application_response_utf8").as_bytes()).as_str(),
        raw("receipt_sha256")
    );
    assert_eq!(
        Sha256Digest::for_bytes(raw("reformatted_application_response_utf8").as_bytes()).as_str(),
        raw("reformatted_receipt_sha256")
    );
    assert_eq!(
        serde_json::from_str::<serde_json::Value>(&raw("application_response_utf8"))?,
        serde_json::from_str::<serde_json::Value>(&raw("reformatted_application_response_utf8"))?
    );
    assert_ne!(raw("receipt_sha256"), raw("reformatted_receipt_sha256"));
    let mut wrong_ack: serde_json::Value = serde_json::from_str(&raw("released_utf8"))?;
    wrong_ack["receipt_sha256"] = golden["reformatted_receipt_sha256"].clone();
    let recovery = Arc::new(GoldenRecovery {
        exchanges: std::sync::Mutex::new(std::collections::VecDeque::from([
            (raw("read_document_state_utf8"), raw("document_state_utf8")),
            (raw("observe_utf8"), raw("unknown_observation_utf8")),
            (raw("observe_utf8"), raw("application_response_utf8")),
            (raw("acknowledge_utf8"), serde_json::to_string(&wrong_ack)?),
            (raw("acknowledge_utf8"), raw("already_released_utf8")),
        ])),
    });
    let payload = raw("request_utf8");
    let request: serde_json::Value = serde_json::from_str(&payload)?;
    let identity: NotesTargetIdentity = serde_json::from_value(request["target"].clone())?;
    let target = crate::ProductionNotesTarget::new(
        identity.clone(),
        Arc::new(GoldenPrivateChannel(recovery.clone())),
    )?;
    let state = target
        .document_observer()
        .observe_document(&"3".repeat(/*n*/ 32))?;
    assert_eq!(state.revision, 1);
    assert!(!state.receipt_pending);
    assert_eq!(
        state.text_sha256.as_str(),
        "08afb733b7642615a77dbad7b0070e07ba26e5a97400178793618bbaa1e14678"
    );
    let temp = tempfile::tempdir()?;
    let fleet_path = temp.path().join("fleet");
    #[cfg(not(windows))]
    std::fs::create_dir(&fleet_path)?;
    #[cfg(windows)]
    crate::cognitive_test_support::prepare_private_fleet_root(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d61")?;
    let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let writer = ProductionDurableWriter::open_with_live_verifier(
        store.clone(),
        source(&owner, /*epoch*/ 1)?,
        Arc::new(Verifier),
        LEASE,
        /*generation*/ 1,
    )
    .await?;
    let operation = prepare(&writer, payload, &identity).await?;
    assert_eq!(
        writer.reconcile_target_batch(&target, /*limit*/ 1).await?,
        1
    );
    assert_eq!(
        writer.status(&operation).await?,
        LocalOutcomeState::Indeterminate
    );
    assert_eq!(
        writer.reconcile_target_batch(&target, /*limit*/ 1).await?,
        1
    );
    assert_eq!(
        writer.status(&operation).await?,
        LocalOutcomeState::Committed
    );
    let event_payload: String = sqlx::query_scalar("SELECT payload_json FROM cognitive_local_events WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_committed'")
        .bind(LEASE).bind(&operation).fetch_one(&store.pool).await?;
    let request = writer
        .reconciliation_request(&operation, &identity.destination_id())
        .await?;
    let persisted =
        terminal_journal::committed_terminal_observation(&request, &event_payload)?.receipt;
    assert_eq!(persisted, raw("application_response_utf8"));
    // A reply claiming the hash of reformatted JSON cannot retire the exact
    // stored bytes. The original owner retries the same ACK and accepts the
    // application owner's idempotent already_released response.
    assert_eq!(recovery.exchanges.lock().unwrap().len(), 1);
    assert_eq!(
        writer.reconcile_target_batch(&target, /*limit*/ 1).await?,
        0
    );
    assert!(recovery.exchanges.lock().unwrap().is_empty());
    writer.close().await?;
    store.close().await;
    Ok(())
}
