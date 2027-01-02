//! FinalUse pre-entry failures are source facts, not application receipts.
//! These fixtures use the real owner, event journal, dispatcher and reopen.

use super::final_use_dispatch_tests::FinalUseVerifier;
use super::final_use_dispatch_tests::production_authority;
use super::final_use_dispatch_tests::signed_final_use;
use super::final_use_dispatch_tests::store;
use super::final_use_dispatch_tests::test_nonce;
use super::*;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;
use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use tempfile::TempDir;

type FixtureResult<T> = Result<T, Box<dyn std::error::Error>>;
use crate::NotesPrivateChannel;
use crate::NotesTargetIdentity;
use crate::ProductionNotesTarget;
use pretty_assertions::assert_eq;

struct NeverEnteredChannel {
    calls: AtomicUsize,
}

impl NotesPrivateChannel for NeverEnteredChannel {
    fn exchange(&self, _request: &[u8]) -> Result<Vec<u8>, String> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        Err("FinalUse rejection must precede channel entry".to_string())
    }

    fn invalidate(&self) {}
}

fn notes_fixture() -> FixtureResult<(String, NotesTargetIdentity)> {
    let golden: serde_json::Value =
        serde_json::from_str(include_str!("../tests/fixtures/notes-target-v1.json"))?;
    let payload = golden["request_utf8"]
        .as_str()
        .ok_or("missing Notes request")?
        .to_string();
    let request: serde_json::Value = serde_json::from_str(&payload)?;
    let identity = serde_json::from_value(request["target"].clone())?;
    Ok((payload, identity))
}

async fn prepare_notes(
    writer: &ProductionDurableWriter,
    identity: &NotesTargetIdentity,
    payload: &str,
) -> FixtureResult<ProductionQueuedReceipt> {
    let intent = crate::notes_operation_intent(
        identity,
        payload,
        StableId::new(writer.owner_agent_id().as_str())?,
        codex_hepta_types::Generation::new(1)?,
    )?;
    Ok(writer
        .prepare_operation(intent, crate::NOTES_REPLACE_TOPIC_V1, payload)
        .await?)
}

async fn rejection_survives_reopen(inherited: bool) -> FixtureResult<()> {
    let temp = TempDir::new()?;
    let initial_store = store(&temp).await?;
    let owner = initial_store.owner_agent_id().clone();
    let authority = production_authority(owner.clone())?;
    let lease = "notes-pre-entry-reopen";
    let original = ProductionDurableWriter::open_with_live_verifier(
        initial_store.clone(),
        authority.clone(),
        Arc::new(FinalUseVerifier),
        lease,
        1,
    )
    .await?;
    let (payload, identity) = notes_fixture()?;
    let queued = prepare_notes(&original, &identity, &payload).await?;
    let (writer, queued, generation, authority) = if inherited {
        let operation = queued.occurrence_key.clone();
        original
            .lease
            .expire_lease_at_unix_seconds(original.authority().lease_expires_at_unix_seconds)
            .await?;
        drop(original);
        let authority = ProductionAuthorityLease::from_verified_parts(
            owner.clone(),
            Sha256Digest::for_bytes(b"notes-pre-entry-successor"),
            31,
            42,
            now_unix_seconds()? + 7_200,
            ProductionAuthorityToken::from_verified_bytes(b"notes-pre-entry-successor".to_vec())?,
        )?;
        let successor = ProductionDurableWriter::open_with_live_verifier(
            initial_store.clone(),
            authority.clone(),
            Arc::new(FinalUseVerifier),
            lease,
            2,
        )
        .await?;
        let recovered = successor
            .recover_inherited_queued(&operation)
            .await?
            .ok_or("missing inherited Notes operation")?;
        assert_eq!(recovered.inherited_from_generation, Some(1));
        assert_eq!(recovered.event_id, queued.event_id);
        assert_eq!(recovered.outbox_id, queued.outbox_id);
        (successor, recovered, 2, authority)
    } else {
        (original, queued, 1, authority)
    };
    let operation = queued.occurrence_key.clone();
    let authority_dir = temp.path().join("final-use-notes-pre-entry");
    std::fs::create_dir(&authority_dir)?;
    std::fs::set_permissions(&authority_dir, std::fs::Permissions::from_mode(0o700))?;
    let issuer = SigningKey::from_bytes(&[89; 32]);
    let final_use = FinalUseAuthority::open_state_dir(
        &authority_dir,
        "final-use-owner".to_string(),
        issuer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 71,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )?;
    let channel = Arc::new(NeverEnteredChannel {
        calls: AtomicUsize::new(0),
    });
    let target = Arc::new(ProductionNotesTarget::new(identity, channel.clone())?);
    let binding = writer
        .final_use_binding(&queued, target.destination_id())
        .await?;
    let mut signed = signed_final_use(
        &issuer,
        binding.clone(),
        "notes-rejected-signature",
        test_nonce("notes-pre-entry")?,
    )?;
    signed.signature[0] ^= 1;
    let dispatcher = ProductionFinalUseOutboxDispatcher::attach(final_use, target);
    assert!(matches!(
        dispatcher
            .dispatch(&writer, &signed, &binding, queued)
            .await,
        Err(ProductionWriterError::FinalUse(_))
    ));
    assert_eq!(channel.calls.load(Ordering::SeqCst), 0);
    assert_eq!(
        writer.status(&operation).await?,
        LocalOutcomeState::Rejected
    );
    assert_eq!(
        writer.retained_notes_terminal_receipt(&operation).await?,
        None
    );

    let (claim_id, claim_sha, claim_generation, claim_fence): (String, String, i64, String) =
        sqlx::query_as(
            "SELECT event_id, event_sha256, generation, fencing_token
             FROM cognitive_local_events
             WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'indeterminate'",
        )
        .bind(lease)
        .bind(&operation)
        .fetch_one(initial_store.observation_pool())
        .await?;
    let raw: String = sqlx::query_scalar(
        "SELECT payload_json FROM cognitive_local_events
         WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_rejected'",
    )
    .bind(lease)
    .bind(&operation)
    .fetch_one(initial_store.observation_pool())
    .await?;
    let record: serde_json::Value = serde_json::from_str(&raw)?;
    assert_eq!(record["namespace"], "notes_source_pre_entry_rejection");
    assert_eq!(record["schema_version"], 1);
    assert_eq!(record["lease_id"], lease);
    assert_eq!(record["owner_agent_id"], owner.as_str());
    assert_eq!(record["operation_id"], operation);
    assert_eq!(record["topic"], crate::NOTES_REPLACE_TOPIC_V1);
    assert_eq!(
        record["payload_sha256"],
        Sha256Digest::for_bytes(payload.as_bytes()).as_str()
    );
    assert_eq!(record["dispatch_event_id"], claim_id);
    assert_eq!(record["dispatch_event_sha256"], claim_sha);
    assert_eq!(record["dispatch_generation"], claim_generation);
    assert_eq!(claim_generation, generation);
    assert_eq!(record["dispatch_fencing_token"], claim_fence);
    assert!(
        record.get("result").is_none(),
        "source rejection is not an application response"
    );

    drop(writer);
    initial_store.close().await;
    let reopened_store = store(&temp).await?;
    let reopened = ProductionDurableWriter::open_with_live_verifier(
        reopened_store,
        authority,
        Arc::new(FinalUseVerifier),
        lease,
        u64::try_from(generation)?,
    )
    .await?;
    assert_eq!(
        reopened.status(&operation).await?,
        LocalOutcomeState::Rejected
    );
    assert_eq!(
        reopened.retained_notes_terminal_receipt(&operation).await?,
        None
    );
    assert_eq!(channel.calls.load(Ordering::SeqCst), 0);
    let counts = reopened.lease.snapshot_counts().await?;
    assert_eq!(counts.outbox_rows, 1);
    Ok(())
}

#[tokio::test]
async fn notes_final_use_pre_entry_rejection_reopens_without_an_application_receipt()
-> FixtureResult<()> {
    rejection_survives_reopen(false).await
}

#[tokio::test]
async fn inherited_notes_pre_entry_rejection_binds_successor_claim_and_reopens() -> FixtureResult<()>
{
    rejection_survives_reopen(true).await
}

#[tokio::test]
async fn notes_pre_entry_rejection_refuses_substituted_claim_and_payload() -> FixtureResult<()> {
    let temp = TempDir::new()?;
    let initial_store = store(&temp).await?;
    let owner = initial_store.owner_agent_id().clone();
    let writer = ProductionDurableWriter::open_with_live_verifier(
        initial_store.clone(),
        production_authority(owner)?,
        Arc::new(FinalUseVerifier),
        "notes-pre-entry-wrong-proof",
        1,
    )
    .await?;
    let (payload, identity) = notes_fixture()?;
    let queued = prepare_notes(&writer, &identity, &payload).await?;
    let request = writer
        .reconciliation_request(&queued.occurrence_key, &identity.destination_id())
        .await?;
    let claim = writer
        .lease
        .claim_dispatch(
            &queued.occurrence_key,
            &writer.authority.grant_digest,
            &request.operation_digest,
        )
        .await?;
    let mut wrong_payload = request.clone();
    wrong_payload.payload_sha256 = Sha256Digest::for_bytes(b"not the immutable payload");
    let mut wrong_operation = request.clone();
    wrong_operation.operation_digest = Sha256Digest::for_bytes(b"not the dispatch operation");
    for (request, claim_id) in [
        (request, "another-dispatch-event".to_string()),
        (wrong_payload, claim.event_id.clone()),
        (wrong_operation, claim.event_id.clone()),
    ] {
        let proof = NotesPreDispatchRejection::at_rejected_entry(
            &request,
            &claim_id,
            "explicit invalid source-proof fixture".to_string(),
        );
        assert!(matches!(
            writer.lease.reject_notes_before_dispatch(&proof).await,
            Err(LocalLeaseOutboxError::AccessDenied(_))
        ));
        assert_eq!(
            writer.status(&queued.occurrence_key).await?,
            LocalOutcomeState::Indeterminate
        );
    }
    let rejected: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM cognitive_local_events
         WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_rejected'",
    )
    .bind(writer.lease_id())
    .bind(&queued.occurrence_key)
    .fetch_one(initial_store.observation_pool())
    .await?;
    assert_eq!(rejected, 0);
    assert_eq!(
        writer
            .retained_notes_terminal_receipt(&queued.occurrence_key)
            .await?,
        None
    );
    Ok(())
}
