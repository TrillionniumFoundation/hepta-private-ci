#![cfg(any(target_os = "linux", target_os = "macos"))]

// One controlled Responses turn crosses the real Worker CLI, Agentd control
// socket, separate-UID owner and sealed writer. This establishes no teacher
// correctness, external-user consent, Verified Replay, training or cost grant.
#[cfg(unix)]
#[path = "../../hepta-infer-worker-host/src/final_use_process_identity_test_support.rs"]
mod issuer_process_fixture;

#[path = "../../hepta-infer-worker-host/src/final_use_issuer_test_support.rs"]
mod issuer_fixture;
#[path = "support/dev_memory_owner_fixture.rs"]
mod owner_fixture;
#[path = "../src/dev_memory_owner_protocol.rs"]
mod protocol;
mod support;

use std::collections::BTreeSet;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::process::Output;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use anyhow::Context;
use app_test_support::MockResponsesConfig;
use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::UserInput;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig;
use codex_hepta_infer_worker_host::native_app_server::NativeRunOutput;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryRevisionId;
use codex_hepta_memory::MemoryRevisionRecord;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use codex_hepta_memory::StableMemoryId;
use codex_hepta_supervisor::AgentCommand;
use codex_hepta_types::Digest32;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use core_test_support::responses;
use ed25519_dalek::SigningKey;
use owner_fixture::OwnerFixture;
use protocol::Mutation;
use protocol::Phase;
use serde_json::Value;
use serde_json::json;
use support::fleet::AgentFixture;
use support::fleet::FleetHarness;
use support::fleet::agentd_binary;
use tokio::io::AsyncWriteExt;
use tokio::net::UnixListener;
use tokio::process::Command;
use tokio::time::timeout;

const PROMPT: &str = "controlled physical Worker-to-owner fixture; no training permission";
const ANSWER: &str = "controlled provider answer; no correctness claim";
const REQUEST_ID: &str = "live-worker-dev-owner-once";

fn worker(agent: &AgentFixture, root: &Path) -> anyhow::Result<Command> {
    let mut command = Command::new(codex_utils_cargo_bin::cargo_bin("hepta-infer-worker")?);
    command
        .args(["--profile", "native-app-server", "--agentd-socket"])
        .arg(agent.layout.agentd_control_socket())
        .arg("--agent-id")
        .arg(agent.agent_id.as_str())
        .args(["--generation", "1", "--model", "mock-model", "--journal"])
        .arg(root.join("journal"))
        .args([
            "--request-id",
            REQUEST_ID,
            "--maximum-in-flight",
            "1",
            "--timeout-ms",
            "20000",
            "--final-use-authority-config",
        ])
        .arg(root.join("authority.json"))
        .arg("--remember-native-turn-with-dev-owner");
    Ok(command)
}

async fn invoke(mut command: Command) -> anyhow::Result<Output> {
    let mut child = command
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true)
        .spawn()?;
    child
        .stdin
        .take()
        .context("Worker stdin")?
        .write_all(PROMPT.as_bytes())
        .await?;
    Ok(timeout(Duration::from_secs(30), child.wait_with_output()).await??)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "explicit hosted root-owner/ordinary-client fixture; execute once from the frozen test binary"]
async fn native_worker_live_capture_reaches_separate_dev_owner_and_cold_memory()
-> anyhow::Result<()> {
    let mut fleet = FleetHarness::new()?;
    let agent = fleet.register("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c25", "live-worker-owner")?;
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let root = directory.path().canonicalize()?;
    let exports = root.join("exports");
    std::fs::create_dir(&exports)?;
    std::fs::set_permissions(&exports, std::fs::Permissions::from_mode(0o700))?;

    let server = responses::start_mock_server().await;
    MockResponsesConfig::new(&server.uri())
        .with_provider_config("supports_websockets = false")
        .write(agent.layout.home_root())?;
    let requests = responses::mount_sse_once(
        &server,
        responses::sse(vec![
            responses::ev_response_created("live-owner-response"),
            responses::ev_message_item_added("live-owner-message", ""),
            responses::ev_output_text_delta(ANSWER),
            responses::ev_assistant_message("live-owner-message", ANSWER),
            responses::ev_completed("live-owner-response"),
        ]),
    )
    .await;

    let initial_store = CognitiveStore::open(&agent.layout).await?;
    let initial_cut = initial_store.recovery_anchor().await?;
    initial_store.close().await;
    let mut owner = OwnerFixture::start(&agent.agent_id, &initial_cut)?;
    let owner_uid = std::fs::metadata(&owner.private_root)?.uid();
    assert_eq!(owner_uid, 0);
    for name in ["signing.key", "owner.json", "current.json"] {
        let error = std::fs::read(owner.private_root.join(name))
            .err()
            .context("ordinary client could read owner-private bytes")?;
        assert_eq!(error.kind(), std::io::ErrorKind::PermissionDenied);
    }
    let command = AgentCommand::new(
        agentd_binary()?,
        vec![
            "--dev-memory-owner-file".into(),
            owner.descriptor.as_os_str().to_owned(),
        ],
    )?;
    fleet
        .supervisor
        .start(&agent.agent_id, command, Instant::now())?;
    let (_client, _) = fleet.wait_ready(&agent, /*generation*/ 1).await?;
    let boot = owner.current().await?;
    assert_eq!(boot.phase, Phase::Ready);
    assert_eq!(boot.revision, 3);
    assert_eq!(
        boot.last_ack
            .as_ref()
            .context("bootstrap Ack")?
            .pending
            .kind,
        Mutation::Bootstrap
    );
    if let Ok(extra) = CognitiveStore::open(&agent.layout).await {
        extra.close().await;
        anyhow::bail!("live dev writer failed to hold its exclusive store fence");
    }

    let signer = SigningKey::from_bytes(&[91; 32]);
    let socket = root.join("authority.sock");
    let listener = UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o660))?;
    let authority = FinalUseAuthorizerConfig {
        issuer_socket: socket,
        issuer_uid: rustix::process::geteuid().as_raw(),
        signer_id: "authority-owner".into(),
        verifying_key: signer.verifying_key().to_bytes(),
        authority_state_dir: root.join("authority-state"),
        authority_epoch: 9,
        revocation_revision: 1,
        revoked_grant_ids: BTreeSet::new(),
        issuer_timeout_ms: 2_000,
        issuer_process_identity: issuer_process_fixture::current_issuer_identity()?.map(
            |observed| {
                codex_hepta_infer_worker_host::final_use_authorizer::IssuerProcessIdentityConfig {
                    executable_sha256: observed.executable_sha256,
                    cgroup_sha256: observed.cgroup_sha256,
                    boot_id_sha256: observed.boot_id_sha256,
                }
            },
        ),
    };
    let authority_path = root.join("authority.json");
    std::fs::write(&authority_path, serde_json::to_vec(&authority)?)?;
    std::fs::set_permissions(&authority_path, std::fs::Permissions::from_mode(0o600))?;
    let issuer = tokio::spawn(async move {
        let (stream, _) = timeout(Duration::from_secs(30), listener.accept()).await??;
        let (reader, writer) = stream.into_split();
        drop(
            issuer_fixture::serve_connection(
                reader,
                writer,
                Some(&signer),
                FinalUseRevocations {
                    authority_epoch: 9,
                    revision: 1,
                    revoked_grant_ids: BTreeSet::new(),
                },
                /*nonce*/ 1,
                /*denial_reason*/ None,
            )
            .await
            .map_err(|error| anyhow::anyhow!("{error}"))?,
        );
        Ok::<_, anyhow::Error>(())
    });

    let exported_path = exports.join("record.json");
    let mut command = worker(&agent, &root)?;
    command
        .arg("--capture-native-turn-record")
        .arg(&exported_path);
    let completed = invoke(command).await?;
    assert!(
        completed.status.success(),
        "{}",
        String::from_utf8_lossy(&completed.stderr)
    );
    issuer.await??;
    let output: NativeRunOutput = serde_json::from_slice(&completed.stdout)?;
    assert!(output.succeeded());
    assert_eq!(output.output, ANSWER);
    assert_eq!(output.model, "mock-model");
    assert_eq!(requests.requests().len(), 1);
    let stderr = std::str::from_utf8(&completed.stderr)?;
    assert!(!stderr.contains(PROMPT) && !stderr.contains(ANSWER));
    let receipts = stderr
        .lines()
        .map(serde_json::from_str::<Value>)
        .collect::<Result<Vec<_>, _>>()?;
    assert_eq!(receipts.len(), 2);
    let exported = &receipts[0];
    let stored = &receipts[1];
    assert_eq!(exported["profile"], "hepta.native.observed-turn-export.v1");
    assert_eq!(
        stored["profile"],
        "hepta.native.dev-owner-stored-record-receipt.v1"
    );
    assert_eq!(stored["owner_agent_id"], agent.agent_id.as_str());
    assert_eq!(stored["generation"], 1);
    assert_eq!(stored["memory_revision"], 1);

    let raw = std::fs::read(&exported_path)?;
    assert!(raw.len() <= 64 * 1024);
    assert_eq!(std::fs::metadata(&exported_path)?.mode() & 0o7777, 0o600);
    let record_sha256 = Sha256Digest::for_bytes(&raw);
    assert_eq!(exported["record_sha256"], record_sha256.as_str());
    assert_eq!(exported["bytes"], raw.len());
    assert_eq!(stored["record_sha256"], record_sha256.as_str());
    let record: Value = serde_json::from_slice(&raw)?;
    let observed = Digest32::from_array(serde_json::from_value(
        record["observation_digest"].clone(),
    )?);
    assert_eq!(exported["observation_digest"], observed.to_string());
    assert_eq!(stored["observation_digest"], observed.to_string());
    assert_eq!(record["owner"], agent.agent_id.as_str());
    assert_eq!(record["generation"], 1);
    let submitted: TurnStartParams = serde_json::from_slice(&serde_json::from_value::<Vec<u8>>(
        record["request_payload"].clone(),
    )?)?;
    assert_eq!(
        submitted.client_user_message_id.as_deref(),
        Some(REQUEST_ID)
    );
    assert!(matches!(submitted.input.as_slice(),
        [UserInput::Text { text, text_elements }] if text == PROMPT && text_elements.is_empty()));
    assert!(submitted.additional_context.is_none());
    assert_eq!(submitted.environments, Some(Vec::new()));
    assert_eq!(
        serde_json::from_slice::<NativeRunOutput>(&serde_json::from_value::<Vec<u8>>(
            record["output_payload"].clone()
        )?,)?,
        output,
    );

    let current = owner.current().await?;
    assert_eq!(current.phase, Phase::Ready);
    assert_eq!(current.revision, 5);
    assert_ne!(current.cut.state_digest, boot.cut.state_digest);
    let ack = current.last_ack.as_ref().context("actual record Ack")?;
    assert_eq!(ack.pending.kind, Mutation::RememberNativeRecord);
    assert_ne!(ack.pending.begin_nonce, [0; 32]);
    assert_eq!(ack.cut, current.cut);
    assert_eq!(
        stored["mutation_receipt_sha256"],
        ack.mutation_receipt_digest
            .as_ref()
            .context("actual mutation digest")?
            .as_str(),
    );
    assert_eq!(
        stored["reported_memory_state_sha256"],
        current.cut.state_digest.as_str()
    );

    // This is a deliberate replay of an already confirmed success, never a
    // retry after UNKNOWN. Reusing the durable request must not create capture,
    // another provider call, a second owner Begin, or another Memory revision.
    let replayed = invoke(worker(&agent, &root)?).await?;
    assert!(!replayed.status.success());
    assert!(String::from_utf8_lossy(&replayed.stderr).contains("journal replay is not capture"));
    assert!(
        !String::from_utf8_lossy(&replayed.stderr)
            .contains("hepta.native.dev-owner-stored-record-receipt")
    );
    assert_eq!(
        serde_json::from_slice::<NativeRunOutput>(&replayed.stdout)?,
        output
    );
    assert_eq!(requests.requests().len(), 1);
    assert_eq!(owner.current().await?, current);
    assert_eq!(std::fs::read_dir(&exports)?.count(), 1);
    assert_eq!(std::fs::read(&exported_path)?, raw);

    fleet.supervisor.kill(&agent.agent_id)?;
    let stop_deadline = Instant::now() + Duration::from_secs(5);
    loop {
        fleet.supervisor.tick(Instant::now());
        if fleet
            .supervisor
            .snapshot(&agent.agent_id)
            .is_none_or(|value| !value.active)
        {
            break;
        }
        anyhow::ensure!(Instant::now() < stop_deadline, "actual Agentd did not stop");
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    let cold = CognitiveStore::open(&agent.layout).await?;
    let cold_cut = cold.recovery_anchor().await?;
    assert_eq!(cold_cut, current.cut);
    let memory_id = StableMemoryId::parse(stored["memory_id"].as_str().context("Memory identity")?)
        .map_err(anyhow::Error::msg)?;
    let memory = cold
        .latest_memory(
            &CognitiveAccess::agent_private(agent.agent_id.clone()),
            &memory_id,
        )
        .await?;
    let source = SourceDraft {
        scope: CognitiveScope::AgentPrivate,
        kind: LedgerSourceKind::PersistedToolResult,
        event_key: format!("native-turn:{observed}"),
        content: raw.clone(),
        observed_at_unix_seconds: memory.valid_from_unix_seconds,
    };
    let citation = source.expected_revision_id(&agent.agent_id);
    let draft = MemoryDraft {
        stable_key: source.event_key.clone(),
        revision: MemoryRevisionDraft {
            scope: CognitiveScope::AgentPrivate,
            content: String::from_utf8(raw.clone())?,
            verification: MemoryVerification::Provisional,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: source.observed_at_unix_seconds,
            valid_to_unix_seconds: None,
            citations: vec![citation.clone()],
        },
    };
    assert!(source.observed_at_unix_seconds > 0);
    assert_eq!(
        memory,
        MemoryRevisionRecord {
            id: MemoryRevisionId {
                memory_id: draft.expected_memory_id(&agent.agent_id),
                revision: 1
            },
            scope: draft.revision.scope.clone(),
            content: draft.revision.content.clone(),
            content_sha256: record_sha256.clone(),
            verification: MemoryVerification::Provisional,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: source.observed_at_unix_seconds,
            valid_to_unix_seconds: None,
            supersedes_revision: None,
            citations: vec![citation.clone()],
        },
    );
    let operation = Sha256Digest::for_bytes(&serde_json::to_vec(&(
        "hepta.dev.native-record-memory-operation.v1",
        &agent.agent_id,
        1_u64,
        source.observed_at_unix_seconds,
        &record_sha256,
    ))?);
    assert_eq!(ack.pending.operation_digest, operation);
    let sqlite = SqliteConfig::from_sqlite_home(AbsolutePathBuf::from_absolute_path(
        agent.layout.cognitive_root(),
    )?);
    let database = sqlite.open_read_only_pool(cold.path()).await?;
    let rows = sqlx::query_as::<_, (i64, Vec<u8>, String, String, i64)>(
        "SELECT source_revision, content, content_sha256, source_kind, observed_at_unix_seconds
         FROM source_ledger WHERE source_id = ?",
    )
    .bind(citation.source_id.as_str())
    .fetch_all(&database)
    .await?;
    assert_eq!(
        rows,
        vec![(
            1,
            raw.clone(),
            record_sha256.as_str().to_string(),
            "persisted_tool_result".to_string(),
            source.observed_at_unix_seconds
        )]
    );
    let revisions: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM memory_revisions WHERE memory_id = ?")
            .bind(memory_id.as_str())
            .fetch_one(&database)
            .await?;
    assert_eq!(revisions, 1);
    let kg_rows: (i64, i64) =
        sqlx::query_as("SELECT (SELECT COUNT(*) FROM kg_nodes), (SELECT COUNT(*) FROM kg_edges)")
            .fetch_one(&database)
            .await?;
    assert_eq!(kg_rows, (0, 0));
    database.close().await;
    assert_eq!(cold.recovery_anchor().await?, cold_cut);
    cold.close().await;
    assert_eq!(owner.current().await?, current);
    owner.stop()?;

    // The retained record is this controlled fixture's actual output, not a
    // re-created NativeObservedTurn or evidence from an external user's agent.
    let worker_exit_codes = [completed.status.code(), replayed.status.code()];
    println!(
        "{}",
        json!({
            "profile": "hepta.native-worker-dev-owner-physical-fixture.v1",
            "provider_requests": requests.requests().len(),
            "worker_invocations": worker_exit_codes.len(),
            "worker_exit_codes": worker_exit_codes,
            "worker_stdout": std::str::from_utf8(&completed.stdout)?,
            "worker_metadata_stderr": stderr,
            "exported_record_json": String::from_utf8(raw)?,
            "owner_uid": owner_uid,
            "bootstrap_signed_head_checked": boot,
            "record_signed_head_checked": current,
            "cold_memory": memory,
            "cold_cut": cold_cut,
            "memory_revisions": revisions,
            "cold_kg_nodes_and_edges": kg_rows,
            "fresh_records": 1,
            "confirmed_replay_refused": true,
            "live_worker_owner_combination": true,
            "external_user_trajectory": false,
            "verified_replay": false,
            "training_authority": false,
            "physical_cost_meter": false,
        })
    );
    Ok(())
}
