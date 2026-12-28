//! Controlled capture plus actual sealed-writer receipts over a real local socket.
//! The fixture grant and mock daemon are not the independent owner/Agentd integration.
use super::*;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::AgentdMethod;
use codex_hepta_agentd::AgentdPayload;
use codex_hepta_agentd::AgentdRequest;
use codex_hepta_agentd::AgentdResponse;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::KgFactSetDraft;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_memory::ProductionAuthorityVerifier;
use codex_hepta_memory::ProductionCognitiveMutation;
use codex_hepta_memory::ProductionDurableWriter;
use codex_hepta_memory::SourceDraft;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;
use tokio::net::UnixListener;

use replay_tests::FixtureInput;
use replay_tests::fixture_observation;

fn document(observed: &NativeObservedTurnV1) -> Result<String> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let path = directory.path().canonicalize()?.join("record.json");
    NativeTurnRecordDestinationV1::prepare(path.clone())?.publish(observed)?;
    Ok(std::fs::read_to_string(path)?)
}

async fn actual_writer_receipt(
    observed: &NativeObservedTurnV1,
) -> Result<(String, serde_json::Value)> {
    let record = document(observed)?;
    let directory = tempfile::tempdir()?;
    let owner = observed.owner().clone();
    let layout = HeptaFleetRoot::parse(directory.path().canonicalize()?)?
        .layout()
        .agent(&owner);
    let store = CognitiveStore::open(&layout).await?;
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
    let authority = ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(b"controlled-worker-receipt-grant"),
        1,
        1,
        now + 3600,
        ProductionAuthorityToken::from_verified_bytes(b"controlled-worker-receipt-token".to_vec())?,
    )?;
    let expected = authority.clone();
    let expected_owner = owner.clone();
    let verifier: Arc<dyn ProductionAuthorityVerifier> =
        Arc::new(move |lease: &ProductionAuthorityLease, agent: &AgentId| {
            if lease == &expected && agent == &expected_owner {
                Ok(())
            } else {
                Err("controlled receipt fixture binding differs".into())
            }
        });
    let writer = Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            authority,
            verifier,
            "controlled-worker-receipt",
            observed.generation(),
        )
        .await?,
    );
    let saved_at = i64::try_from(now)?;
    let source = SourceDraft {
        scope: CognitiveScope::AgentPrivate,
        kind: LedgerSourceKind::PersistedToolResult,
        event_key: format!("native-turn:{}", observed.digest()),
        content: record.as_bytes().to_vec(),
        observed_at_unix_seconds: saved_at,
    };
    let draft = MemoryDraft {
        stable_key: source.event_key.clone(),
        revision: MemoryRevisionDraft {
            scope: CognitiveScope::AgentPrivate,
            content: record.clone(),
            verification: MemoryVerification::Provisional,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: saved_at,
            valid_to_unix_seconds: None,
            citations: Vec::new(),
        },
    };
    let mutation = writer
        .cognitive_mutation_capability()?
        .remember_with_kg(
            &CognitiveAccess::agent_private(owner.clone()),
            &source,
            &draft,
            &KgFactSetDraft::default(),
        )
        .await?;
    mutation.validate()?;
    let record_sha = Sha256Digest::for_bytes(record.as_bytes());
    let pending = Sha256Digest::for_bytes(&serde_json::to_vec(&(
        "hepta.dev.native-record-memory-operation.v1",
        &owner,
        observed.generation(),
        saved_at,
        &record_sha,
    ))?);
    let response = serde_json::json!({
        "profile": "hepta.dev.owner-approved-native-record.v1",
        "observation_digest": observed.digest().to_string(), "record_sha256": record_sha,
        "operation_digest": pending, "mutation": mutation, "cut": writer.recovery_anchor().await?,
    });
    drop(writer);
    store.close().await;
    Ok((record, response))
}

async fn exchange(
    observed: NativeObservedTurnV1,
    expected_record: String,
    response: Option<serde_json::Value>,
) -> Result<Result<NativeDevOwnerStoredTurnV1>> {
    let directory = tempfile::tempdir()?;
    let socket = directory.path().canonicalize()?.join("control.sock");
    let listener = UnixListener::bind(&socket)?;
    let owner = observed.owner().clone();
    let generation = observed.generation();
    let client = AgentdClient::new(socket, owner.clone(), generation)?;
    let server = tokio::spawn(async move {
        let (stream, _) = tokio::time::timeout(Duration::from_secs(3), listener.accept()).await??;
        let (reader, mut writer) = stream.into_split();
        let mut reader = BufReader::new(reader).take(65_537);
        let mut bytes = Vec::new();
        reader.read_until(b'\n', &mut bytes).await?;
        assert!(bytes.len() <= 65_536 && bytes.ends_with(b"\n"));
        let request: AgentdRequest = serde_json::from_slice(&bytes)?;
        assert_eq!(request.spawn_generation, generation);
        assert!(
            matches!(&request.method, AgentdMethod::DevNativeRecordRemember {record_json} if record_json == &expected_record)
        );
        if let Some(record) = response {
            let response = AgentdResponse {
                schema_version: request.schema_version,
                request_id: request.request_id,
                agent_id: owner,
                spawn_generation: generation,
                // The record keeps the spawn identity; the control envelope
                // reports the daemon's subsequent Running generation.
                current_generation: generation
                    .checked_add(/*rhs*/ 1)
                    .ok_or("fixture Running generation overflow")?,
                payload: AgentdPayload::DevNativeRecordStored { record },
            };
            let mut bytes = serde_json::to_vec(&response)?;
            bytes.push(b'\n');
            assert!(bytes.len() <= 65_536);
            writer.write_all(&bytes).await?;
        }
        drop(reader);
        drop(writer);
        // A single failed/invalid acknowledgement must never cause an automatic reconnect.
        assert!(
            tokio::time::timeout(Duration::from_millis(100), listener.accept())
                .await
                .is_err()
        );
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>(())
    });
    let result = observed.remember_with_dev_owner(&client).await;
    server.await??;
    Ok(result)
}

#[tokio::test]
async fn native_dev_owner_accepts_actual_sealed_receipt_without_replay_authority() -> Result<()> {
    let observed = fixture_observation(FixtureInput::Plain)?;
    let digest = observed.digest();
    let (record, value) = actual_writer_receipt(&observed).await?;
    assert_eq!(
        value["mutation"]["write"]["memory"]["verification"],
        "provisional"
    );
    assert_eq!(value["mutation"]["write"]["projection"]["node_count"], 0);
    let expected_receipt = value["mutation"]["receipt_sha256"].clone();
    let saved = exchange(observed, record, Some(value)).await??;
    assert_eq!(saved.observation_digest(), digest);
    assert_eq!(
        saved.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(
        serde_json::to_value(saved.receipt())?["mutation_receipt_sha256"],
        expected_receipt
    );
    assert_eq!(saved.receipt().memory_revision, 1);
    let metadata = serde_json::to_string(saved.receipt())?;
    for private in [
        "bounded fixture input",
        "fixture observed output",
        "request_payload",
        "output_payload",
    ] {
        assert!(!metadata.contains(private));
    }
    Ok(())
}

#[tokio::test]
async fn native_dev_owner_rejects_changed_full_receipts_and_lost_replies_without_retry()
-> Result<()> {
    let observed = fixture_observation(FixtureInput::Plain)?;
    let (record, valid) = actual_writer_receipt(&observed).await?;
    let digest = serde_json::to_value(Sha256Digest::for_bytes(b"changed receipt field"))?;
    let cases = [
        // Cut strings are not covered by mutation checksums: these directly
        // exercise strict parsing rather than only triggering a checksum mismatch.
        ("/cut/schema_digest", serde_json::json!("not-a-sha256")),
        ("/cut/state_digest", serde_json::json!("not-a-sha256")),
        ("/profile", serde_json::json!("different-profile")),
        ("/observation_digest", digest.clone()),
        ("/record_sha256", digest.clone()),
        ("/operation_digest", digest.clone()),
        ("/mutation/generation", serde_json::json!(2)),
        ("/mutation/authority_epoch", serde_json::json!(0)),
        ("/mutation/external_effect", serde_json::json!(true)),
        ("/mutation/input_payload_sha256", digest.clone()),
        ("/mutation/source_content_sha256", digest.clone()),
        ("/mutation/write_digest", digest.clone()),
        ("/mutation/operation_digest", digest.clone()),
        ("/mutation/receipt_sha256", digest.clone()),
        (
            "/mutation/write/memory/content",
            serde_json::json!("different data"),
        ),
        (
            "/mutation/write/memory/verification",
            serde_json::json!("verified"),
        ),
        ("/mutation/write/memory/id/revision", serde_json::json!(2)),
        (
            "/mutation/write/projection/generation",
            serde_json::json!(0),
        ),
        ("/mutation/write/projection/output_sha256", digest),
        (
            "/cut/owner_agent_id",
            serde_json::json!("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13"),
        ),
    ];
    for (path, replacement) in cases {
        let mut changed = valid.clone();
        *changed
            .pointer_mut(path)
            .ok_or("test receipt field missing")? = replacement;
        let result = exchange(observed.clone(), record.clone(), Some(changed)).await?;
        let error = result
            .err()
            .ok_or("changed receipt was accepted")?
            .to_string();
        // A valid Running envelope must reach the complete receipt checks.
        assert!(error.starts_with("dev owner receipt did not confirm persistence;"));
        assert!(error.contains("outcome unknown") && error.contains("do not repeat"));
        assert!(!error.contains("bounded fixture input"));
    }
    for missing in [false, true] {
        let mut changed = valid.clone();
        let fields = changed.as_object_mut().ok_or("test receipt object")?;
        if missing {
            fields.remove("operation_digest");
        } else {
            fields.insert("unreviewed_extension".into(), serde_json::json!(true));
        }
        assert!(
            exchange(observed.clone(), record.clone(), Some(changed))
                .await?
                .is_err()
        );
    }
    let lost = exchange(observed, record, None).await?;
    assert!(
        lost.err()
            .ok_or("lost reply accepted")?
            .to_string()
            .contains("outcome unknown")
    );
    Ok(())
}

#[tokio::test]
async fn native_dev_owner_export_and_encoded_frame_refusals_make_no_rpc() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let socket = directory.path().canonicalize()?.join("control.sock");
    let listener = UnixListener::bind(&socket)?;
    let cfg = capture_tests::config();
    let client = AgentdClient::new(socket, cfg.agent_id, cfg.generation)?;
    for mode in [
        FixtureInput::CognitiveBranchPlainPayload,
        FixtureInput::AdditionalContext,
        FixtureInput::Attachment,
        FixtureInput::TextElement,
        FixtureInput::StickyEnvironment,
        FixtureInput::ModelOverride,
        FixtureInput::WireExpansionLimit,
        FixtureInput::RawByteLimit,
    ] {
        assert!(
            fixture_observation(mode)?
                .remember_with_dev_owner(&client)
                .await
                .is_err()
        );
    }
    let expanded = fixture_observation(FixtureInput::OwnerFrameLimit)?;
    let raw = document(&expanded)?;
    assert!(raw.len() <= 65_536);
    assert!(serde_json::to_vec(&raw)?.len() > 57_344);
    assert!(expanded.remember_with_dev_owner(&client).await.is_err());
    assert!(
        tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_err()
    );
    Ok(())
}
