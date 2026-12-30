//! Synthetic original device and issuer on the real managed SQLite dispatch
//! path. This does not qualify Android, its helper, or a production issuer.

use super::*;
use crate::LocalOutcomeState;
use crate::OriginalAndroidTextDevice;
use crate::ProductionAndroidTextTarget;
use crate::ProductionFinalUseOutboxDispatcher;
use crate::ProductionQueuedReceipt;
use crate::android_text_operation_intent;
use crate::production_android::tests::fixture as android_fixture;
use crate::production_android::tests::replies as android_replies;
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
use std::collections::VecDeque;
use std::os::unix::fs::PermissionsExt;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

struct Device {
    peer: Arc<ProtocolPeer>,
    replies: Mutex<VecDeque<Vec<u8>>>,
    calls: Mutex<Vec<String>>,
    entry_heads: Mutex<Vec<CognitiveCheckpointReceipt>>,
    invalidated: AtomicBool,
}

impl Device {
    fn exchange(&self, mode: &str, request: &[u8]) -> Result<Vec<u8>, String> {
        let message: serde_json::Value =
            serde_json::from_slice(request).map_err(|error| error.to_string())?;
        assert_eq!(message["op"], mode);
        let head = self
            .peer
            .receipt
            .lock()
            .map_err(|_| "fixture peer receipt mutex is poisoned".to_string())?
            .clone();
        self.calls
            .lock()
            .map_err(|_| "fixture calls mutex is poisoned".to_string())?
            .push(mode.to_string());
        self.entry_heads
            .lock()
            .map_err(|_| "fixture entry-head mutex is poisoned".to_string())?
            .push(head);
        self.replies
            .lock()
            .map_err(|_| "fixture replies mutex is poisoned".to_string())?
            .pop_front()
            .ok_or_else(|| "fixture has no remaining receiver response".to_string())
    }
}

impl OriginalAndroidTextDevice for Device {
    fn apply(&self, request: &[u8]) -> Result<Vec<u8>, String> {
        self.exchange("organ-set-text", request)
    }

    fn readback(&self, request: &[u8]) -> Result<Vec<u8>, String> {
        self.exchange("organ-readback", request)
    }

    fn invalidate(&self) {
        self.invalidated.store(true, Ordering::SeqCst);
    }
}

struct PreparedEntry {
    queued: ProductionQueuedReceipt,
    binding: FinalUseBinding,
    signed: SignedFinalUseGrant,
    authority: FinalUseAuthority,
    dispatcher: ProductionFinalUseOutboxDispatcher,
    device: Arc<Device>,
}

async fn prepared_entry(fixture: &ManagedFixture) -> TestResult<PreparedEntry> {
    let (payload, raw, _) = android_fixture()?;
    let intent = android_text_operation_intent(
        &raw,
        StableId::new(fixture.writer.owner_agent_id().as_str())?,
        Generation::new(1)?,
    )?;
    let queued = fixture
        .writer
        .prepare_operation(intent, crate::ANDROID_SET_TEXT_TOPIC_V1, raw.clone())
        .await?;
    let binding = fixture
        .writer
        .final_use_binding(&queued, &payload.destination_id)
        .await?;
    let (apply, readback) = android_replies(&payload, &Sha256Digest::for_bytes(raw.as_bytes()))?;
    let device = Arc::new(Device {
        peer: fixture.peer.clone(),
        replies: Mutex::new(VecDeque::from([
            serde_json::to_vec(&apply)?,
            serde_json::to_vec(&readback)?,
        ])),
        calls: Mutex::new(Vec::new()),
        entry_heads: Mutex::new(Vec::new()),
        invalidated: AtomicBool::new(false),
    });
    let target = Arc::new(ProductionAndroidTextTarget::new(
        &payload.observation,
        device.clone(),
    )?);
    let authority_dir = fixture._temp.path().join("android-entry-final-use");
    std::fs::create_dir(&authority_dir)?;
    std::fs::set_permissions(&authority_dir, std::fs::Permissions::from_mode(0o700))?;
    let issuer = SigningKey::from_bytes(&[89; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        &authority_dir,
        "android-entry-fixture".to_string(),
        issuer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 71,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )?;
    let now = u64::try_from(
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)?
            .as_millis(),
    )?;
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "android-entry-fixture".to_string(),
        authority_epoch: 71,
        grant_id: "android-entry-test-grant".to_string(),
        nonce: [90; 32],
        binding: binding.clone(),
        not_before_unix_ms: now.saturating_sub(1_000),
        expires_at_unix_ms: now.checked_add(30_000).ok_or("grant expiry overflow")?,
    };
    let signature = issuer.sign(&grant.signing_bytes()?).to_bytes().to_vec();
    Ok(PreparedEntry {
        queued,
        binding,
        signed: SignedFinalUseGrant { grant, signature },
        dispatcher: ProductionFinalUseOutboxDispatcher::attach(authority.clone(), target),
        authority,
        device,
    })
}

#[tokio::test]
async fn managed_android_enters_the_concrete_target_under_the_same_current_cut() -> TestResult {
    let fixture = ManagedFixture::new().await;
    let entry = prepared_entry(&fixture).await?;
    let operation = entry.queued.occurrence_key.clone();
    let receipt = entry
        .dispatcher
        .dispatch(&fixture.writer, &entry.signed, &entry.binding, entry.queued)
        .await?;
    assert_eq!(receipt.state, LocalOutcomeState::Committed);
    assert_eq!(
        fixture.writer.status(&operation).await?,
        LocalOutcomeState::Committed
    );
    assert_eq!(
        *entry
            .device
            .calls
            .lock()
            .map_err(|_| "fixture calls poisoned")?,
        vec!["organ-set-text".to_string(), "organ-readback".to_string()]
    );
    let heads = entry
        .device
        .entry_heads
        .lock()
        .map_err(|_| "fixture entry heads poisoned")?;
    assert_eq!(heads.len(), 2);
    assert_eq!(heads[0], heads[1]);
    assert_eq!(heads[0].head.phase, CognitiveCheckpointPhase::Current);
    assert_eq!(
        heads[0].head.owner_agent_id,
        *fixture.writer.owner_agent_id()
    );
    assert_eq!(
        heads[0].head.writer_binding.lease_id,
        fixture.writer.lease_id()
    );
    assert_eq!(entry.authority.capacity()?.used_nonces, 1);
    assert!(!entry.device.invalidated.load(Ordering::SeqCst));
    assert!(!fixture.store.commit_gate.is_fenced());
    Ok(())
}

#[tokio::test]
async fn managed_android_lost_current_ack_never_enters_the_device_or_consumes_final_use()
-> TestResult {
    let fixture = ManagedFixture::new().await;
    let entry = prepared_entry(&fixture).await?;
    fixture
        .peer
        .hold_current_reply
        .store(true, Ordering::SeqCst);
    let operation = entry.queued.occurrence_key.clone();
    let result = entry
        .dispatcher
        .dispatch(&fixture.writer, &entry.signed, &entry.binding, entry.queued)
        .await;
    assert!(result.is_err());
    assert!(
        entry
            .device
            .calls
            .lock()
            .map_err(|_| "fixture calls poisoned")?
            .is_empty()
    );
    assert!(
        entry
            .device
            .entry_heads
            .lock()
            .map_err(|_| "fixture entry heads poisoned")?
            .is_empty()
    );
    assert_eq!(entry.authority.capacity()?.used_nonces, 0);
    assert!(!entry.device.invalidated.load(Ordering::SeqCst));
    assert!(fixture.store.commit_gate.is_fenced());
    assert_eq!(
        fixture.writer.status(&operation).await?,
        LocalOutcomeState::Indeterminate
    );
    Ok(())
}
