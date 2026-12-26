//! Synthetic record fixtures exercise storage boundaries, not live turn provenance.
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use anyhow::Context;
use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::UserInput;
use codex_hepta_codex_adapter::APP_SERVER_V2_PROTOCOL_ID;
use codex_hepta_codex_adapter::AppServerRequestBinding;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_codex_adapter::TURN_START_METHOD_ID;
use codex_hepta_codex_adapter::request_digest;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_memory::ProductionAuthorityVerifier;
use codex_hepta_memory::ProductionDurableWriter;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use tempfile::TempDir;

use super::PreparedDevNativeRecordV1;

fn owner() -> anyhow::Result<AgentId> {
    Ok(AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cdb")?)
}

fn plain_request() -> TurnStartParams {
    TurnStartParams {
        thread_id: "synthetic-thread".to_string(),
        client_user_message_id: Some("synthetic-message".to_string()),
        input: vec![UserInput::Text {
            text: "Synthetic data, not an observed teacher response.".to_string(),
            text_elements: Vec::new(),
        }],
        environments: Some(Vec::new()),
        ..Default::default()
    }
}

fn synthetic_record(params: TurnStartParams) -> anyhow::Result<Value> {
    let owner = owner()?;
    let request = serde_json::to_vec(&params)?;
    let terminal = serde_json::to_vec(&json!({"fixture": "terminal, not authenticated"}))?;
    let output = serde_json::to_vec(&json!({"fixture": "output, not verified"}))?;
    let payload = Digest32::of_bytes(&request);
    let intent = CodexOperationIntent {
        operation_id: StableId::new("synthetic-operation")?,
        thread_id: StableId::new(params.thread_id)?,
        method_id: StableId::new(TURN_START_METHOD_ID)?,
        payload_digest: payload,
        lease_payload_digest: payload,
        deadline_ms: 123456789,
        app_server_binding: Some(AppServerRequestBinding {
            source_admission_digest: Digest32::of_bytes(b"synthetic admission"),
            agent_generation: Generation::new(/*value*/ 1)?,
            session_id: StableId::new("synthetic-session")?,
            client_user_message_id: StableId::new(
                params.client_user_message_id.context("fixture message")?,
            )?,
            user_input_digest: Digest32::of_bytes(&serde_json::to_vec(&params.input)?),
            protocol_id: StableId::new(APP_SERVER_V2_PROTOCOL_ID)?,
            app_server_version: "synthetic-fixture-v1".to_string(),
            codex_home_digest: Digest32::of_bytes(b"synthetic private home"),
            connection_id: 1,
        }),
    };
    let binding = intent
        .app_server_binding
        .as_ref()
        .context("fixture binding")?;
    let observed = Digest32::of_parts(&[
        b"hepta.native.observed-turn.v1",
        owner.as_str().as_bytes(),
        &1_u64.to_be_bytes(),
        request_digest(&intent).as_array(),
        payload.as_array(),
        Digest32::of_bytes(&terminal).as_array(),
        Digest32::of_bytes(&output).as_array(),
    ]);
    Ok(json!({
        "profile": "hepta.native.observed-turn-memory.v1",
        "owner": owner,
        "generation": 1,
        "observation_digest": observed.into_array(),
        "operation_id": intent.operation_id.as_str(),
        "thread_id": intent.thread_id.as_str(),
        "method_id": intent.method_id.as_str(),
        "payload_digest": payload.into_array(),
        "lease_payload_digest": payload.into_array(),
        "deadline_ms": intent.deadline_ms,
        "source_admission_digest": binding.source_admission_digest.into_array(),
        "agent_generation": 1,
        "session_id": binding.session_id.as_str(),
        "client_user_message_id": binding.client_user_message_id.as_str(),
        "user_input_digest": binding.user_input_digest.into_array(),
        "protocol_id": binding.protocol_id.as_str(),
        "app_server_version": binding.app_server_version.clone(),
        "codex_home_digest": binding.codex_home_digest.into_array(),
        "connection_id": binding.connection_id,
        "request_payload": request,
        "terminal_payload": terminal,
        "output_payload": output
    }))
}

async fn fixture() -> anyhow::Result<(
    TempDir,
    CognitiveStore,
    Arc<ProductionDurableWriter>,
    Arc<AtomicBool>,
)> {
    let directory = TempDir::new()?;
    let root = directory.path().join("fleet");
    std::fs::create_dir(&root)?;
    let fleet = HeptaFleetRoot::parse(root.canonicalize()?)?;
    let owner = owner()?;
    let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let grant = ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(b"test-only owner grant"),
        /*authority_epoch*/ 1,
        /*owner_epoch*/ 1,
        SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs() + 3600,
        ProductionAuthorityToken::from_verified_bytes(b"test-only opaque owner token".to_vec())?,
    )?;
    let active = Arc::new(AtomicBool::new(true));
    let active_check = Arc::clone(&active);
    let expected = grant.clone();
    let verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(
        move |actual: &ProductionAuthorityLease, actual_owner: &AgentId| {
            if active_check.load(Ordering::SeqCst) && actual == &expected && actual_owner == &owner
            {
                Ok(())
            } else {
                Err("synthetic fixture authority revoked or rebound".to_string())
            }
        },
    );
    let writer = Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            grant,
            verifier,
            "synthetic-native-record",
            /*generation*/ 1,
        )
        .await?,
    );
    Ok((directory, store, writer, active))
}

fn prepared() -> anyhow::Result<PreparedDevNativeRecordV1> {
    PreparedDevNativeRecordV1::prepare(
        serde_json::to_string(&synthetic_record(plain_request())?)?,
        &owner()?,
        /*generation*/ 1,
        /*saved_at_unix_seconds*/ 1730000000,
    )
}

#[test]
fn native_record_preparation_rejects_corrupt_or_ambiguous_inputs() -> anyhow::Result<()> {
    let original = synthetic_record(plain_request())?;
    for (field, value) in [
        ("profile", json!("other-profile")),
        ("owner", json!("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cda")),
        ("generation", json!(2)),
        ("agent_generation", json!(2)),
        ("observation_digest", json!(vec![0_u8; 32])),
        ("payload_digest", json!(vec![0_u8; 32])),
        ("lease_payload_digest", json!(vec![0_u8; 32])),
        ("terminal_payload", json!(b"[]".to_vec())),
        ("output_payload", json!(b"{\"changed\":true}".to_vec())),
        ("unexpected_field", json!(true)),
    ] {
        let mut changed = original.clone();
        changed[field] = value;
        assert!(
            PreparedDevNativeRecordV1::prepare(
                serde_json::to_string(&changed)?,
                &owner()?,
                /*generation*/ 1,
                /*saved_at_unix_seconds*/ 1730000000,
            )
            .is_err(),
            "{field}"
        );
    }
    let raw = serde_json::to_string(&original)?;
    let duplicate = raw.replacen("{", "{\"generation\":1,", 1);
    assert!(
        PreparedDevNativeRecordV1::prepare(
            duplicate,
            &owner()?,
            /*generation*/ 1,
            /*saved_at_unix_seconds*/ 1730000000
        )
        .is_err()
    );
    assert!(
        PreparedDevNativeRecordV1::prepare(
            raw.clone(),
            &owner()?,
            /*generation*/ 1,
            /*saved_at_unix_seconds*/ 0
        )
        .is_err()
    );
    assert!(
        PreparedDevNativeRecordV1::prepare(
            raw,
            &owner()?,
            /*generation*/ 0,
            /*saved_at_unix_seconds*/ 1730000000
        )
        .is_err()
    );
    assert!(
        PreparedDevNativeRecordV1::prepare(
            " ".repeat(65537),
            &owner()?,
            /*generation*/ 1,
            /*saved_at_unix_seconds*/ 1730000000,
        )
        .is_err()
    );
    let mut params = plain_request();
    params.environments = None;
    assert!(
        PreparedDevNativeRecordV1::prepare(
            serde_json::to_string(&synthetic_record(params)?)?,
            &owner()?,
            /*generation*/ 1,
            /*saved_at_unix_seconds*/ 1730000000,
        )
        .is_err()
    );
    let mut params = plain_request();
    params.model = Some("inherited-model-override".to_string());
    assert!(
        PreparedDevNativeRecordV1::prepare(
            serde_json::to_string(&synthetic_record(params)?)?,
            &owner()?,
            /*generation*/ 1,
            /*saved_at_unix_seconds*/ 1730000000,
        )
        .is_err()
    );
    Ok(())
}

#[tokio::test]
async fn native_record_actual_store_keeps_provisional_status_after_reopen() -> anyhow::Result<()> {
    let (directory, store, writer, _active) = fixture().await?;
    let before = writer.recovery_anchor().await?;
    let prepared = prepared()?;
    let pending = prepared.operation_digest().clone();
    let expected_memory = prepared.draft.expected_memory_id(&owner()?);
    let expected_source = prepared.source.expected_revision_id(&owner()?);
    let stored = prepared.persist(&writer, &before, &pending).await?;
    stored.mutation.validate()?;
    assert_eq!(stored.mutation.write.memory.id.memory_id, expected_memory);
    assert_eq!(stored.mutation.write.source, expected_source);
    assert_eq!(
        stored.mutation.write.memory.verification,
        MemoryVerification::Provisional
    );
    assert!(!stored.mutation.external_effect);
    assert_eq!(stored.mutation.write.projection.entity_count, 0);
    assert_eq!(stored.mutation.write.projection.relation_count, 0);
    assert_ne!(stored.cut, before);
    assert_eq!(stored.cut, store.recovery_anchor().await?);
    drop(writer);
    store.close().await;
    let fleet = HeptaFleetRoot::parse(directory.path().join("fleet").canonicalize()?)?;
    let reopened = CognitiveStore::open(&fleet.layout().agent(&owner()?)).await?;
    assert_eq!(stored.cut, reopened.recovery_anchor().await?);
    reopened.close().await;
    Ok(())
}

#[tokio::test]
async fn native_record_wrong_pending_and_cut_do_not_change_store() -> anyhow::Result<()> {
    let (_directory, store, writer, _active) = fixture().await?;
    let before = writer.recovery_anchor().await?;
    let candidate = prepared()?;
    assert!(
        candidate
            .persist(
                &writer,
                &before,
                &Sha256Digest::for_bytes(b"another owner Pending"),
            )
            .await
            .is_err()
    );
    assert_eq!(before, store.recovery_anchor().await?);
    let mut stale = before.clone();
    stale.state_digest = Sha256Digest::for_bytes(b"stale cut");
    let candidate = prepared()?;
    let pending = candidate.operation_digest().clone();
    assert!(candidate.persist(&writer, &stale, &pending).await.is_err());
    assert_eq!(before, store.recovery_anchor().await?);
    Ok(())
}

#[tokio::test]
async fn native_record_revocation_after_prepare_prevents_mutation() -> anyhow::Result<()> {
    let (_directory, store, writer, active) = fixture().await?;
    let before = writer.recovery_anchor().await?;
    let candidate = prepared()?;
    let pending = candidate.operation_digest().clone();
    active.store(false, Ordering::SeqCst);
    assert!(candidate.persist(&writer, &before, &pending).await.is_err());
    assert_eq!(before, store.recovery_anchor().await?);
    Ok(())
}
