//! Actual Calculator adapter under the original FinalUse and managed SQLite
//! barriers. Signing material and both protocol peers are explicit fixtures.

use super::*;
use crate::CalculatorPrivateChannel;
use crate::CalculatorRecoveryChannel;
use crate::LocalOutcomeState;
use crate::ProductionCalculatorTarget;
use crate::ProductionFinalUseOutboxDispatcher;
use crate::ProductionQueuedReceipt;
use crate::calculator_operation_intent;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicUsize;

struct Clock;
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(1_000_000)
    }
}
struct Recovery {
    response: String,
    acknowledgements: AtomicUsize,
}
impl CalculatorRecoveryChannel for Recovery {
    fn exchange(&self, bytes: &[u8]) -> Result<Vec<u8>, String> {
        let request: serde_json::Value = serde_json::from_slice(bytes).unwrap();
        let original: serde_json::Value = serde_json::from_str(&self.response).unwrap();
        assert_eq!(request["action"], "acknowledge");
        assert_eq!(request["target"], original["target"]);
        assert_eq!(request["operation_id"], original["operation_id"]);
        assert_eq!(request["payload_sha256"], original["payload_sha256"]);
        assert_eq!(
            request["receipt_sha256"],
            Sha256Digest::for_bytes(self.response.as_bytes()).as_str()
        );
        self.acknowledgements.fetch_add(1, Ordering::SeqCst);
        Ok(serde_json::to_vec(&serde_json::json!({
            "schema_version":1,"action":"acknowledged","target":request["target"],
            "operation_id":request["operation_id"],"payload_sha256":request["payload_sha256"],
            "receipt_sha256":request["receipt_sha256"],"status":"retired"
        }))
        .unwrap())
    }
}
struct Channel {
    payload: String,
    recovery: Arc<Recovery>,
    calls: AtomicUsize,
    peer: Arc<ProtocolPeer>,
    entered_head: Mutex<Option<CognitiveCheckpointReceipt>>,
}
impl CalculatorPrivateChannel for Channel {
    fn exchange(&self, request: &[u8]) -> Result<Vec<u8>, String> {
        assert_eq!(request, self.payload.as_bytes());
        self.calls.fetch_add(1, Ordering::SeqCst);
        let head = self.peer.receipt.lock().unwrap().clone();
        assert_eq!(head.head.phase, CognitiveCheckpointPhase::Current);
        *self.entered_head.lock().unwrap() = Some(head);
        Ok(self.recovery.response.as_bytes().to_vec())
    }
    fn invalidate(&self) {}
    fn recovery_handle(&self) -> Arc<dyn CalculatorRecoveryChannel> {
        self.recovery.clone()
    }
}
struct Prepared {
    queued: ProductionQueuedReceipt,
    binding: FinalUseBinding,
    signed: SignedFinalUseGrant,
    dispatcher: ProductionFinalUseOutboxDispatcher,
    channel: Arc<Channel>,
}
async fn prepared_entry(fixture: &ManagedFixture) -> Prepared {
    let (identity, payload, response) = super::calculator_retirement_tests::fixture_data();
    let intent = calculator_operation_intent(
        &identity,
        &payload,
        StableId::new(fixture.writer.owner_agent_id().as_str()).unwrap(),
        Generation::new(1).unwrap(),
    )
    .unwrap();
    let queued = fixture
        .writer
        .prepare_operation(intent, crate::CALCULATOR_EVALUATE_TOPIC_V1, payload.clone())
        .await
        .unwrap();
    let binding = fixture
        .writer
        .final_use_binding(&queued, &identity.destination_id())
        .await
        .unwrap();
    let channel = Arc::new(Channel {
        payload,
        recovery: Arc::new(Recovery {
            response,
            acknowledgements: AtomicUsize::new(0),
        }),
        calls: AtomicUsize::new(0),
        peer: fixture.peer.clone(),
        entered_head: Mutex::new(None),
    });
    let target = Arc::new(ProductionCalculatorTarget::new(identity, channel.clone()).unwrap());
    let directory = fixture._temp.path().join("calculator-final-use");
    std::fs::create_dir(&directory).unwrap();
    std::fs::set_permissions(&directory, std::fs::Permissions::from_mode(0o700)).unwrap();
    let issuer = SigningKey::from_bytes(&[95; 32]);
    let final_use = FinalUseAuthority::open_state_dir_with_clock(
        &directory,
        "calculator-managed-fixture".to_string(),
        issuer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 71,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
        Arc::new(Clock),
    )
    .unwrap();
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "calculator-managed-fixture".to_string(),
        authority_epoch: 71,
        grant_id: "calculator-managed-fixture-grant".to_string(),
        nonce: [96; 32],
        binding: binding.clone(),
        not_before_unix_ms: 999_000,
        expires_at_unix_ms: 1_060_000,
    };
    let signature = issuer
        .sign(&grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    Prepared {
        queued,
        binding,
        signed: SignedFinalUseGrant { grant, signature },
        dispatcher: ProductionFinalUseOutboxDispatcher::attach(final_use, target),
        channel,
    }
}

#[tokio::test]
async fn managed_calculator_concrete_entry_preserves_original_final_use_and_terminal_bytes() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared_entry(&fixture).await;
    let operation = entry.queued.occurrence_key.clone();
    let receipt = entry
        .dispatcher
        .dispatch(&fixture.writer, &entry.signed, &entry.binding, entry.queued)
        .await
        .unwrap();
    assert_eq!(receipt.state, LocalOutcomeState::Committed);
    assert_eq!(entry.channel.calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        entry
            .channel
            .recovery
            .acknowledgements
            .load(Ordering::SeqCst),
        1
    );
    let entered = entry.channel.entered_head.lock().unwrap().clone().unwrap();
    assert_eq!(entered.head.phase, CognitiveCheckpointPhase::Current);
    assert_eq!(
        entered.head.owner_agent_id,
        *fixture.writer.owner_agent_id()
    );
    assert_eq!(
        entered.head.writer_binding.lease_id,
        fixture.writer.lease_id()
    );
    assert_eq!(
        fixture
            .writer
            .retained_calculator_terminal_receipt(&operation)
            .await
            .unwrap(),
        Some(entry.channel.recovery.response.clone())
    );
    assert!(
        fixture
            .writer
            .retained_calculator_retirement_ack(&operation)
            .await
            .unwrap()
    );
    assert!(!fixture.store.commit_gate.is_fenced());
    let claim_states: Vec<String> = sqlx::query_scalar(
        "SELECT claim_state FROM cognitive_operation_dispatch_claims ORDER BY claim_sequence",
    )
    .fetch_all(fixture.store.observation_pool())
    .await
    .unwrap();
    assert!(claim_states.iter().any(|state| state == "entered"));
    assert_eq!(claim_states.last().map(String::as_str), Some("settled"));
}

#[tokio::test]
async fn managed_calculator_entry_cannot_call_either_channel_without_current_ack() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared_entry(&fixture).await;
    fixture
        .peer
        .hold_current_reply
        .store(true, Ordering::SeqCst);
    let operation = entry.queued.occurrence_key.clone();
    assert!(
        entry
            .dispatcher
            .dispatch(&fixture.writer, &entry.signed, &entry.binding, entry.queued,)
            .await
            .is_err()
    );
    assert_eq!(entry.channel.calls.load(Ordering::SeqCst), 0);
    assert_eq!(
        entry
            .channel
            .recovery
            .acknowledgements
            .load(Ordering::SeqCst),
        0
    );
    assert!(entry.channel.entered_head.lock().unwrap().is_none());
    assert_eq!(
        fixture.writer.status(&operation).await.unwrap(),
        LocalOutcomeState::Indeterminate
    );
    assert!(fixture.store.commit_gate.is_fenced());
}
