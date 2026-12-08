//! Exercise the exact post-proof/pre-entry cut without a production failpoint.
use std::collections::BTreeSet;
use std::error::Error;
use std::fs;
use std::io::Read;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_matrix_protocol::MatrixRoomId;
use codex_hepta_matrix_protocol::MatrixSyncBatchV2;
use codex_hepta_matrix_protocol::MatrixSyncDecisionV2;
use codex_hepta_matrix_protocol::MatrixSyncMutationBodyV2;
use codex_hepta_matrix_protocol::MatrixSyncMutationV2;
use codex_hepta_matrix_protocol::MatrixSyncResultV2;
use codex_hepta_matrix_protocol::MatrixUserId;
use codex_hepta_matrix_protocol::outbox_id;
use codex_hepta_matrix_protocol::room_project_idempotency_key;
use codex_hepta_matrix_protocol::transaction_id;
use codex_hepta_matrix_store::InboxDraft;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::OutboxDraft;
use codex_hepta_matrix_store::OutboxKind;
use codex_hepta_matrix_store::RoomBindingDraft;
use codex_hepta_matrix_store::RoomThreadBindingDraft;
use codex_hepta_paths::HeptaFleetRoot;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::*;
use crate::MatrixFinalUseRequest;
use crate::MatrixGrantFuture;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;

fn random_material() -> TestResult<[u8; 32]> {
    let mut material = [0_u8; 32];
    fs::File::open("/dev/urandom")?.read_exact(&mut material)?;
    Ok(material)
}

struct Authorizer {
    authority: FinalUseAuthority,
    key: SigningKey,
}

impl MatrixOutboundAuthorizer for Authorizer {
    fn authority(&self) -> &FinalUseAuthority {
        &self.authority
    }

    fn signed_grant<'a>(&'a self, request: &'a MatrixFinalUseRequest) -> MatrixGrantFuture<'a> {
        Box::pin(async move {
            let now = system_time_ms().map_err(|_| MatrixAuthorityError::Unavailable)?;
            let nonce = random_material().map_err(|_| MatrixAuthorityError::Unavailable)?;
            let grant = FinalUseGrant {
                schema_version: 1,
                signer_id: "entry-cut".to_string(),
                authority_epoch: 17,
                grant_id: "entry-cut-grant".to_string(),
                nonce,
                binding: request.binding.clone(),
                not_before_unix_ms: now.saturating_sub(1_000),
                expires_at_unix_ms: now.saturating_add(60_000),
            };
            let bytes = grant
                .signing_bytes()
                .map_err(|_| MatrixAuthorityError::InvalidBinding)?;
            let signature = self.key.sign(&bytes).to_bytes().to_vec();
            Ok(SignedFinalUseGrant { grant, signature })
        })
    }
}

struct Transport {
    constructors: AtomicU64,
    polls: AtomicU64,
}

impl MatrixOutboundTransport for Transport {
    fn identity(&self) -> Result<MatrixOutboundIdentity, MatrixTransportError> {
        Ok(MatrixOutboundIdentity {
            homeserver_id: "https://example.test".to_string(),
            matrix_user_id: "@agent:example.test".to_string(),
            device_id: "DEVICE".to_string(),
            session_generation: 1,
        })
    }

    fn send<'a>(
        &'a self,
        _record: &'a OutboxRecord,
        _seal: MatrixRawSendSeal,
    ) -> MatrixSendFuture<'a> {
        self.constructors.fetch_add(1, Ordering::SeqCst);
        Box::pin(async move {
            self.polls.fetch_add(1, Ordering::SeqCst);
            MatrixEventId::parse("$entered").map_err(|_| MatrixTransportError::ResponseLost)
        })
    }
}

async fn source_scope(temp: &TempDir) -> TestResult<MatrixDurableStore> {
    let root = temp.path().join("fleet");
    fs::create_dir(&root)?;
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let layout = HeptaFleetRoot::parse(root.canonicalize()?)?
        .layout()
        .agent(&agent);
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let room = MatrixRoomId::parse("!allowed:example.test")?;
    store
        .bind_room(&RoomBindingDraft {
            room_id: room.clone(),
            agent_user_id: MatrixUserId::parse("@agent:example.test")?,
            expected_revision: None,
            generation: 1,
            changed_at_ms: 1,
        })
        .await?;
    store
        .bind_room_thread(&RoomThreadBindingDraft {
            room_id: room.clone(),
            binding_revision: 1,
            generation: 1,
            project_id: room_project_idempotency_key(&agent, &room),
            thread_id: Some("thread".to_string()),
            changed_at_ms: 2,
        })
        .await?;
    let source = MatrixEventId::parse("$source")?;
    store
        .ingest_inbox(&InboxDraft {
            event_id: source.clone(),
            room_id: room.clone(),
            sender: MatrixUserId::parse("@owner:example.test")?,
            event_type: "m.room.message".to_string(),
            payload: b"input".to_vec(),
            binding_revision: 1,
            generation: 1,
            origin_server_ts_ms: 3,
            received_at_ms: 3,
        })
        .await?;
    store
        .begin_inbox_dispatch(&source, /*begun_at_ms*/ 4)
        .await?;
    let logical = outbox_id(&agent, &room, "thread", "turn", "item", "final");
    store
        .enqueue_outbox(&OutboxDraft {
            txn_id: transaction_id(&logical, /*revision*/ 1)?,
            logical_outbox_id: logical,
            revision: 1,
            room_id: room,
            kind: OutboxKind::Final,
            payload: b"output".to_vec(),
            binding_revision: 1,
            generation: 1,
            created_at_ms: 5,
        })
        .await?;
    Ok(store)
}

async fn quarantine(store: &MatrixDurableStore) -> TestResult {
    let at_ms = system_time_ms()?;
    let decision = MatrixSyncDecisionV2::Commit {
        batch: MatrixSyncBatchV2 {
            schema_version: 2,
            operation_id: "quarantine-after-proof".to_string(),
            checkpoint_revision: 1,
            checkpoint_generation: 1,
            expected_next_batch: None,
            next_batch: "quarantined".to_string(),
            observed_at_ms: at_ms,
            mutations: vec![MatrixSyncMutationV2 {
                source_event_id: MatrixEventId::parse("$redaction")?,
                room_id: MatrixRoomId::parse("!allowed:example.test")?,
                sender: MatrixUserId::parse("@agent:example.test")?,
                transaction_id: None,
                binding_revision: 1,
                generation: 1,
                origin_server_ts_ms: at_ms,
                received_at_ms: at_ms,
                body: MatrixSyncMutationBodyV2::Redaction {
                    target_event_id: MatrixEventId::parse("$source")?,
                },
            }],
        },
    };
    assert!(matches!(
        store.apply_sync_decision_v2(&decision).await?,
        MatrixSyncResultV2::Committed { .. }
    ));
    assert_eq!(store.redaction_quarantines(/*limit*/ 1).await?.len(), 1);
    Ok(())
}

#[tokio::test]
async fn quarantine_after_entered_proof_blocks_final_transport_entry() -> TestResult {
    for quarantine_after_proof in [false, true] {
        let temp = TempDir::new()?;
        let store = source_scope(&temp).await?;
        let authority_dir = temp.path().join("authority");
        fs::create_dir(&authority_dir)?;
        fs::set_permissions(&authority_dir, fs::Permissions::from_mode(0o700))?;
        let key = SigningKey::from_bytes(&random_material()?);
        let authorizer = Authorizer {
            authority: FinalUseAuthority::open_state_dir(
                &authority_dir,
                "entry-cut".to_string(),
                key.verifying_key().to_bytes(),
                FinalUseRevocations {
                    authority_epoch: 17,
                    revision: 1,
                    revoked_grant_ids: BTreeSet::new(),
                },
            )?,
            key,
        };
        let transport = Transport {
            constructors: AtomicU64::new(0),
            polls: AtomicU64::new(0),
        };
        let identity = transport.identity()?;
        let mut claims = store
            .claim_outbox_fenced(system_time_ms()?, /*lease_ms*/ 5_000, /*limit*/ 1)
            .await?;
        let claim = claims.pop().ok_or("claim missing")?;
        let record = claim.record();
        let prepared = store
            .prepare_outbox_dispatch(record, system_time_ms()?)
            .await?;
        store
            .record_outbox_prepared(&claim, system_time_ms()?)
            .await?;
        let request = build_matrix_final_use_request(
            store.owner_agent_id().as_str(),
            &prepared,
            record,
            &identity,
        )?;
        store
            .pin_outbox_content(
                &claim,
                &request.payload_digest,
                &request.scope_digest,
                system_time_ms()?,
            )
            .await?;
        let signed = authorizer.signed_grant(&request).await?;
        let token = authorizer.authority().claim(&signed, &request.binding)?;
        let grant = LiveGrant {
            epoch: token.claimed_authority_epoch(),
            revision: token.claimed_revocation_revision(),
            expires_at_ms: signed.grant.expires_at_unix_ms,
        };
        store
            .record_outbox_authorized(
                &claim,
                &MatrixOutboxAuthorityWitness {
                    authority_epoch: grant.epoch,
                    revocation_revision: grant.revision,
                    grant_id: signed.grant.grant_id.clone(),
                    verified_use_witness_sha256: hex_digest(token.witness_sha256()),
                    revocation_head_sha256: hex_digest(token.claimed_revocation_head_sha256()),
                },
                system_time_ms()?,
            )
            .await?;
        store
            .record_dispatch_authority_claim(
                &record.stable_txn_id,
                &MatrixDispatchAuthorityClaim {
                    operation_id: request.operation_id.clone(),
                    subject_id: request.subject_id.clone(),
                    destination_id: request.destination_id.clone(),
                    homeserver_id: request.homeserver_id.clone(),
                    matrix_user_id: request.matrix_user_id.clone(),
                    device_id: request.device_id.clone(),
                    session_generation: request.session_generation,
                    authority_epoch: grant.epoch,
                    revocation_revision: grant.revision,
                    grant_id: signed.grant.grant_id.clone(),
                    request_digest: request.request_digest.clone(),
                    scope_digest: request.scope_digest.clone(),
                    payload_digest: prepared.payload_digest.clone(),
                    attempt: record.attempts,
                    expires_at_ms: grant.expires_at_ms,
                    claimed_at_ms: system_time_ms()?,
                },
            )
            .await?;
        store
            .record_outbox_dispatching(&claim, system_time_ms()?)
            .await?;
        let proof = authorizer
            .authority()
            .enter_verified_use(token, &request.binding)?;
        store
            .record_outbox_entered_use(&claim, &proof, &request.binding, system_time_ms()?)
            .await?;

        // The earlier live-claim check has already succeeded and the real
        // kernel proof is durable. No race/sleep can move this cut before it.
        if quarantine_after_proof {
            quarantine(&store).await?;
        }
        let entered = EnteredSend {
            result: Err(MatrixTransportError::ResponseLost),
            claim: &claim,
            proof: Arc::new(proof),
        };
        let clock = DispatchClock::new(system_time_ms()?);
        let cancel = CancellationToken::new();
        let gate = FinalSendGate {
            store: &store,
            claim: &claim,
            clock: &clock,
            transport: &transport,
            authorizer: &authorizer,
            expected_identity: &identity,
            record,
            cancel: &cancel,
            deadline: clock.deadline(claim.lease_until_ms())?,
        };
        let mut stats = OutboxDispatchStats::default();
        let outcome = gate
            .send_proven(&entered, &request.binding, grant, &mut stats)
            .await;
        if quarantine_after_proof {
            assert_eq!(outcome, Err(EnteredFaultClass::StoreUnavailable));
            assert_eq!(transport.constructors.load(Ordering::SeqCst), 0);
            assert_eq!(transport.polls.load(Ordering::SeqCst), 0);
        } else {
            assert_eq!(outcome, Ok(Ok(MatrixEventId::parse("$entered")?)));
            assert_eq!(transport.constructors.load(Ordering::SeqCst), 1);
            assert_eq!(transport.polls.load(Ordering::SeqCst), 1);
        }
        store.close().await;
    }
    Ok(())
}
