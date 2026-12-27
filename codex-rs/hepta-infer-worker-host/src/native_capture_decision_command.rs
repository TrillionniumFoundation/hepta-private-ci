//! Explicit producer for the capture owner's original Generator intent port.
//! It owns no provider, FinalUse authority, Generator key or learning writer.

use std::path::Path;
#[cfg(target_os = "linux")]
use std::path::PathBuf;
#[cfg(target_os = "linux")]
use std::time::Duration;

#[cfg(target_os = "linux")]
use codex_hepta_agentd::NativeCaptureDecisionAdmissionV1;
#[cfg(target_os = "linux")]
use codex_hepta_agentd::NativeCaptureProcessClientV1;
#[cfg(target_os = "linux")]
use codex_hepta_agentd::SharedTerminalRuntimeRecoveryV1 as Recovery;
#[cfg(target_os = "linux")]
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
#[cfg(target_os = "linux")]
use codex_hepta_agentd::native_capture_socket_path_v1;
use codex_hepta_types::Digest32;
#[cfg(target_os = "linux")]
use serde::Deserialize;
use serde_json::Value;
#[cfg(target_os = "linux")]
use serde_json::json;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeCaptureDecisionOperationV1 {
    Admit,
    History,
}

#[cfg(target_os = "linux")]
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Config {
    schema: String,
    agentd_socket: PathBuf,
    owner_descriptor_digest: String,
    timeout_ms: u64,
    original: NativeCaptureDecisionAdmissionV1,
}

/// Send once or read back an already supplied complete intent. The input must
/// remain in its owner-controlled namespace for later reconciliation. Retain
/// the complete validated bytes and their expected digest unchanged; syncing
/// the file does not make its contents immutable to its owner. No result grants
/// provider dispatch: the ordinary Worker still requires fresh preflight.
#[cfg(target_os = "linux")]
pub async fn run_native_capture_decision_command_v1(
    path: &Path,
    expected_digest: Digest32,
    operation: NativeCaptureDecisionOperationV1,
) -> Result<Value> {
    use std::os::unix::fs::MetadataExt;

    let (file, bytes) = crate::final_use_authorizer::open_private_config(path)?;
    if expected_digest.is_zero() || Digest32::of_bytes(&bytes) != expected_digest {
        return Err("capture Decision original configuration digest".into());
    }
    let value: Config = serde_json::from_slice(&bytes)?;
    if value.schema != "hepta.worker.capture-decision.v1" {
        return Err("capture Decision configuration schema".into());
    }
    let parent = path.parent().ok_or("capture Decision input parent")?;
    let directory = std::fs::File::open(parent)?;
    let parent_meta = directory.metadata()?;
    let file_meta = file.metadata()?;
    if path.canonicalize()? != path
        || !parent_meta.is_dir()
        || parent_meta.mode() & 0o077 != 0
        || file_meta.mode() & 0o077 != 0
        || parent_meta.uid() != file_meta.uid()
    {
        return Err(
            "capture Decision intent requires its canonical private owner directory".into(),
        );
    }
    let client = NativeCaptureProcessClientV1::new(
        native_capture_socket_path_v1(&value.agentd_socket),
        value.owner_descriptor_digest.parse()?,
        Duration::from_millis(value.timeout_ms),
    )?;
    let record_id = value
        .original
        .decision
        .original
        .decision
        .record_id
        .to_string();
    let reply = match operation {
        NativeCaptureDecisionOperationV1::Admit => {
            // Persist exactly the validated descriptor before the only send.
            // This is the caller's original intent, not a second ledger writer.
            file.sync_all()?;
            directory.sync_all()?;
            let named = std::fs::symlink_metadata(path)?;
            if (named.dev(), named.ino()) != (file_meta.dev(), file_meta.ino()) {
                return Err("capture Decision input changed before send".into());
            }
            client.admit_decision(value.original).await
        }
        NativeCaptureDecisionOperationV1::History => {
            client
                .historical_decision(value.original.ledger_binding, value.original.decision)
                .await
        }
    };
    let result = match reply {
        Ok(Reply::Append(receipt)) => json!({
            "state":"witness_acknowledged", "sequence":receipt.sequence.get(),
            "event_digest":receipt.event_digest.to_string(), "chain_digest":receipt.chain_digest.to_string(),
        }),
        Ok(Reply::HistoricalAppend(Some(receipt))) => json!({
            "state":"historical_decision_receipt", "historical_state":format!("{:?}", receipt.state),
            "ledger_binding_digest":receipt.ledger_binding_digest.to_string(),
            "sequence":receipt.append.sequence.get(), "event_digest":receipt.append.event_digest.to_string(),
            "chain_digest":receipt.append.chain_digest.to_string(),
            "witness_sequence":receipt.witness.anchor.sequence,
            "witness_chain_digest":receipt.witness.anchor.chain_digest.to_string(),
        }),
        Ok(Reply::HistoricalAppend(None)) => json!({"state":"no_receipt_observed"}),
        Err(error) => match error.recovery() {
            Some(Recovery::LedgerCommittedUnacknowledged(receipt)) => json!({
                "state":"ledger_committed_unacknowledged", "sequence":receipt.sequence.get(),
                "event_digest":receipt.event_digest.to_string(), "chain_digest":receipt.chain_digest.to_string(),
            }),
            _ => return Err(format!("capture Decision response unavailable/refused: {error}; retain the original configuration and query history; no retry or provider dispatch is authorized").into()),
        },
        _ => return Err("capture Decision unexpected owner reply; reconcile original history".into()),
    };
    Ok(
        json!({"original_config_digest":expected_digest.to_string(), "record_id":record_id, "receipt":result}),
    )
}

#[cfg(not(target_os = "linux"))]
pub async fn run_native_capture_decision_command_v1(
    _path: &Path,
    _expected_digest: Digest32,
    _operation: NativeCaptureDecisionOperationV1,
) -> Result<Value> {
    Err("capture Decision intent durability is currently qualified only on Linux".into())
}
