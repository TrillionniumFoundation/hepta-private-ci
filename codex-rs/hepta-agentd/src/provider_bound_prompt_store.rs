//! Durable metadata codec and recovery for provider-bound requests.
use super::AgentdProviderBoundPromptRuntimeErrorV2;
use super::LOCK_FILE;
use super::MAX_DURABLE_STATE_BYTES;
use super::MAX_RUNTIME_ENTRIES;
use super::NEXT_FILE;
use super::ProviderBoundDispatchClaimV2;
use super::ProviderBoundPromptStageV2;
use super::ProviderBoundRuntimeEntryV2;
use super::ProviderBoundRuntimeStateV2;
use super::ProviderBoundTerminalRecordV2;
use super::RUNTIME_SCHEMA;
use super::STATE_FILE;
use super::disposition_code;
use super::validate_state;
use base64::Engine as _;
use base64::engine::general_purpose::STANDARD_NO_PAD;
use codex_hepta_context_compiler::ContextDeliveryDispositionV2;
use codex_hepta_context_compiler::provider_bound::MAX_PROVIDER_REQUEST_BYTES_V2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredProviderBoundRuntimeStateV2 {
    schema: u32,
    entries: Vec<StoredProviderBoundRuntimeEntryV2>,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredProviderBoundRuntimeEntryV2 {
    stage: StoredProviderBoundPromptStageV2,
    dispatch: Option<StoredProviderBoundDispatchClaimV2>,
    terminal: Option<StoredProviderBoundTerminalRecordV2>,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredProviderBoundPromptStageV2 {
    dispatch_id: String,
    generation: u64,
    bundle_digest: [u8; 32],
    canonical_serialization_proof_digest: [u8; 32],
    canonical_payload_digest: [u8; 32],
    attachment_digest: [u8; 32],
    snapshot_successor_digest: [u8; 32],
    preparation_digest: [u8; 32],
    provider_request_digest: [u8; 32],
    provider_request_coverage_digest: [u8; 32],
    wire_semantic_digest: [u8; 32],
    tokenizer_identity_digest: [u8; 32],
    tokenizer_attestation_digest: [u8; 32],
    exact_token_count: u64,
    #[serde(default)]
    exact_request_bytes_len: u64,
    #[serde(default, rename = "exact_request_base64", skip_serializing)]
    legacy_exact_request_base64: Option<String>,
    stage_digest: [u8; 32],
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredProviderBoundDispatchClaimV2 {
    dispatch_id: String,
    generation: u64,
    attempt_id: String,
    stage_digest: [u8; 32],
    claimed_at_unix_ms: u64,
    claim_digest: [u8; 32],
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredProviderBoundTerminalRecordV2 {
    dispatch_id: String,
    generation: u64,
    attempt_id: String,
    stage_digest: [u8; 32],
    claim_digest: [u8; 32],
    preparation_digest: [u8; 32],
    attachment_digest: [u8; 32],
    canonical_serialization_proof_digest: [u8; 32],
    canonical_payload_digest: [u8; 32],
    provider_request_digest: [u8; 32],
    provider_request_coverage_digest: [u8; 32],
    wire_semantic_digest: [u8; 32],
    tokenizer_identity_digest: [u8; 32],
    tokenizer_attestation_digest: [u8; 32],
    delivery_receipt_digest: [u8; 32],
    disposition: u8,
    terminal_observed: bool,
    observed_unix_ms: u64,
    terminal_digest: [u8; 32],
}

pub(super) struct ProviderBoundRuntimeStoreV2 {
    root: PathBuf,
    _lock: File,
}

impl ProviderBoundRuntimeStoreV2 {
    pub(super) fn open(
        directory: &Path,
    ) -> Result<(Self, ProviderBoundRuntimeStateV2), AgentdProviderBoundPromptRuntimeErrorV2> {
        prepare_state_directory(directory)?;
        let lock_path = directory.join(LOCK_FILE);
        let lock = OpenOptions::new()
            .create(true)
            .truncate(false)
            .read(true)
            .write(true)
            .open(&lock_path)
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::Unavailable)?;
        set_private_file_permissions(&lock_path)?;
        lock.try_lock()
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::StateLocked)?;
        let store = Self {
            root: directory.to_path_buf(),
            _lock: lock,
        };
        store.recover_next_file()?;
        let state_path = directory.join(STATE_FILE);
        if !state_path.exists() {
            return Ok((store, ProviderBoundRuntimeStateV2::default()));
        }
        let mut bytes = Vec::new();
        File::open(&state_path)
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::Unavailable)?
            .take(MAX_DURABLE_STATE_BYTES + 1)
            .read_to_end(&mut bytes)
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::Unavailable)?;
        if u64::try_from(bytes.len()).unwrap_or(u64::MAX) > MAX_DURABLE_STATE_BYTES {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::CorruptState);
        }
        let stored: StoredProviderBoundRuntimeStateV2 = serde_json::from_slice(&bytes)
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::CorruptState)?;
        let stored_schema = stored.schema;
        let state = restore_state(stored)?;
        if stored_schema < RUNTIME_SCHEMA {
            // Rewrite validated legacy state before releasing the directory
            // owner. Raw request material is never carried into restored state.
            store.persist(&state)?;
        }
        Ok((store, state))
    }

    fn recover_next_file(&self) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
        let next_path = self.root.join(NEXT_FILE);
        if !next_path.exists() {
            return Ok(());
        }
        let state_path = self.root.join(STATE_FILE);
        if state_path.exists() {
            std::fs::remove_file(&next_path)
                .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::Unavailable)?;
            return Ok(());
        }
        std::fs::rename(&next_path, &state_path)
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::Unavailable)?;
        sync_state_directory(&self.root)
    }

    pub(super) fn persist(
        &self,
        state: &ProviderBoundRuntimeStateV2,
    ) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
        let bytes = serde_json::to_vec(&stored_state(state))
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::Unavailable)?;
        if u64::try_from(bytes.len()).unwrap_or(u64::MAX) > MAX_DURABLE_STATE_BYTES {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::CapacityExceeded);
        }
        let next_path = self.root.join(NEXT_FILE);
        let mut next = OpenOptions::new()
            .create(true)
            .truncate(true)
            .write(true)
            .open(&next_path)
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::Unavailable)?;
        set_private_file_permissions(&next_path)?;
        next.write_all(&bytes)
            .and_then(|()| next.sync_all())
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::Unavailable)?;
        std::fs::rename(&next_path, self.root.join(STATE_FILE))
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::Unavailable)?;
        #[cfg(test)]
        super::tests::before_directory_sync()?;
        sync_state_directory(&self.root)
    }
}

fn stored_state(state: &ProviderBoundRuntimeStateV2) -> StoredProviderBoundRuntimeStateV2 {
    StoredProviderBoundRuntimeStateV2 {
        schema: RUNTIME_SCHEMA,
        entries: state
            .entries
            .values()
            .map(|entry| StoredProviderBoundRuntimeEntryV2 {
                stage: stored_stage(&entry.stage),
                dispatch: entry.dispatch.as_ref().map(stored_claim),
                terminal: entry.terminal.as_ref().map(stored_terminal),
            })
            .collect(),
    }
}

fn stored_stage(stage: &ProviderBoundPromptStageV2) -> StoredProviderBoundPromptStageV2 {
    StoredProviderBoundPromptStageV2 {
        dispatch_id: stage.dispatch_id.to_string(),
        generation: stage.generation,
        bundle_digest: stage.bundle_digest.into_array(),
        canonical_serialization_proof_digest: stage
            .canonical_serialization_proof_digest
            .into_array(),
        canonical_payload_digest: stage.canonical_payload_digest.into_array(),
        attachment_digest: stage.attachment_digest.into_array(),
        snapshot_successor_digest: stage.snapshot_successor_digest.into_array(),
        preparation_digest: stage.preparation_digest.into_array(),
        provider_request_digest: stage.provider_request_digest.into_array(),
        provider_request_coverage_digest: stage.provider_request_coverage_digest.into_array(),
        wire_semantic_digest: stage.wire_semantic_digest.into_array(),
        tokenizer_identity_digest: stage.tokenizer_identity_digest.into_array(),
        tokenizer_attestation_digest: stage.tokenizer_attestation_digest.into_array(),
        exact_token_count: stage.exact_token_count,
        exact_request_bytes_len: stage.exact_request_bytes_len,
        legacy_exact_request_base64: None,
        stage_digest: stage.stage_digest.into_array(),
    }
}

fn stored_claim(claim: &ProviderBoundDispatchClaimV2) -> StoredProviderBoundDispatchClaimV2 {
    StoredProviderBoundDispatchClaimV2 {
        dispatch_id: claim.dispatch_id.to_string(),
        generation: claim.generation,
        attempt_id: claim.attempt_id.to_string(),
        stage_digest: claim.stage_digest.into_array(),
        claimed_at_unix_ms: claim.claimed_at_unix_ms,
        claim_digest: claim.claim_digest.into_array(),
    }
}

fn stored_terminal(
    terminal: &ProviderBoundTerminalRecordV2,
) -> StoredProviderBoundTerminalRecordV2 {
    StoredProviderBoundTerminalRecordV2 {
        dispatch_id: terminal.dispatch_id.to_string(),
        generation: terminal.generation,
        attempt_id: terminal.attempt_id.to_string(),
        stage_digest: terminal.stage_digest.into_array(),
        claim_digest: terminal.claim_digest.into_array(),
        preparation_digest: terminal.preparation_digest.into_array(),
        attachment_digest: terminal.attachment_digest.into_array(),
        canonical_serialization_proof_digest: terminal
            .canonical_serialization_proof_digest
            .into_array(),
        canonical_payload_digest: terminal.canonical_payload_digest.into_array(),
        provider_request_digest: terminal.provider_request_digest.into_array(),
        provider_request_coverage_digest: terminal.provider_request_coverage_digest.into_array(),
        wire_semantic_digest: terminal.wire_semantic_digest.into_array(),
        tokenizer_identity_digest: terminal.tokenizer_identity_digest.into_array(),
        tokenizer_attestation_digest: terminal.tokenizer_attestation_digest.into_array(),
        delivery_receipt_digest: terminal.delivery_receipt_digest.into_array(),
        disposition: disposition_code(terminal.disposition),
        terminal_observed: terminal.terminal_observed,
        observed_unix_ms: terminal.observed_unix_ms,
        terminal_digest: terminal.terminal_digest.into_array(),
    }
}

fn restore_state(
    stored: StoredProviderBoundRuntimeStateV2,
) -> Result<ProviderBoundRuntimeStateV2, AgentdProviderBoundPromptRuntimeErrorV2> {
    if !matches!(stored.schema, 1 | RUNTIME_SCHEMA) || stored.entries.len() > MAX_RUNTIME_ENTRIES {
        return Err(AgentdProviderBoundPromptRuntimeErrorV2::CorruptState);
    }
    let mut state = ProviderBoundRuntimeStateV2::default();
    for stored_entry in stored.entries {
        let stage = restore_stage(stored_entry.stage, stored.schema)?;
        let dispatch = stored_entry.dispatch.map(restore_claim).transpose()?;
        let terminal = stored_entry.terminal.map(restore_terminal).transpose()?;
        let key = stage.dispatch_id.to_string();
        let entry = ProviderBoundRuntimeEntryV2 {
            stage,
            dispatch,
            terminal,
        };
        if state.entries.insert(key, entry).is_some() {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::CorruptState);
        }
    }
    validate_state(&state)?;
    Ok(state)
}

fn restore_stage(
    stored: StoredProviderBoundPromptStageV2,
    schema: u32,
) -> Result<ProviderBoundPromptStageV2, AgentdProviderBoundPromptRuntimeErrorV2> {
    let exact_request_bytes_len = if schema == 1 {
        let encoded = stored
            .legacy_exact_request_base64
            .as_deref()
            .ok_or(AgentdProviderBoundPromptRuntimeErrorV2::CorruptState)?;
        if encoded.len() > MAX_PROVIDER_REQUEST_BYTES_V2.div_ceil(3) * 4 {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::RequestTooLarge);
        }
        let bytes = STANDARD_NO_PAD
            .decode(encoded)
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::CorruptState)?;
        let length = u64::try_from(bytes.len())
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::RequestTooLarge)?;
        if Digest32::of_bytes(&bytes) != Digest32::from_array(stored.provider_request_digest)
            || (stored.exact_request_bytes_len != 0 && stored.exact_request_bytes_len != length)
        {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::RequestDigestMismatch);
        }
        length
    } else {
        if stored.legacy_exact_request_base64.is_some() {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::CorruptState);
        }
        stored.exact_request_bytes_len
    };
    let stage = ProviderBoundPromptStageV2 {
        dispatch_id: parse_id(stored.dispatch_id)?,
        generation: stored.generation,
        bundle_digest: Digest32::from_array(stored.bundle_digest),
        canonical_serialization_proof_digest: Digest32::from_array(
            stored.canonical_serialization_proof_digest,
        ),
        canonical_payload_digest: Digest32::from_array(stored.canonical_payload_digest),
        attachment_digest: Digest32::from_array(stored.attachment_digest),
        snapshot_successor_digest: Digest32::from_array(stored.snapshot_successor_digest),
        preparation_digest: Digest32::from_array(stored.preparation_digest),
        provider_request_digest: Digest32::from_array(stored.provider_request_digest),
        provider_request_coverage_digest: Digest32::from_array(
            stored.provider_request_coverage_digest,
        ),
        wire_semantic_digest: Digest32::from_array(stored.wire_semantic_digest),
        tokenizer_identity_digest: Digest32::from_array(stored.tokenizer_identity_digest),
        tokenizer_attestation_digest: Digest32::from_array(stored.tokenizer_attestation_digest),
        exact_token_count: stored.exact_token_count,
        exact_request_bytes_len,
        exact_request_bytes: None,
        stage_digest: Digest32::from_array(stored.stage_digest),
    };
    stage.validate()?;
    Ok(stage)
}

fn restore_claim(
    stored: StoredProviderBoundDispatchClaimV2,
) -> Result<ProviderBoundDispatchClaimV2, AgentdProviderBoundPromptRuntimeErrorV2> {
    Ok(ProviderBoundDispatchClaimV2 {
        dispatch_id: parse_id(stored.dispatch_id)?,
        generation: stored.generation,
        attempt_id: parse_id(stored.attempt_id)?,
        stage_digest: Digest32::from_array(stored.stage_digest),
        claimed_at_unix_ms: stored.claimed_at_unix_ms,
        claim_digest: Digest32::from_array(stored.claim_digest),
    })
}

fn restore_terminal(
    stored: StoredProviderBoundTerminalRecordV2,
) -> Result<ProviderBoundTerminalRecordV2, AgentdProviderBoundPromptRuntimeErrorV2> {
    Ok(ProviderBoundTerminalRecordV2 {
        dispatch_id: parse_id(stored.dispatch_id)?,
        generation: stored.generation,
        attempt_id: parse_id(stored.attempt_id)?,
        stage_digest: Digest32::from_array(stored.stage_digest),
        claim_digest: Digest32::from_array(stored.claim_digest),
        preparation_digest: Digest32::from_array(stored.preparation_digest),
        attachment_digest: Digest32::from_array(stored.attachment_digest),
        canonical_serialization_proof_digest: Digest32::from_array(
            stored.canonical_serialization_proof_digest,
        ),
        canonical_payload_digest: Digest32::from_array(stored.canonical_payload_digest),
        provider_request_digest: Digest32::from_array(stored.provider_request_digest),
        provider_request_coverage_digest: Digest32::from_array(
            stored.provider_request_coverage_digest,
        ),
        wire_semantic_digest: Digest32::from_array(stored.wire_semantic_digest),
        tokenizer_identity_digest: Digest32::from_array(stored.tokenizer_identity_digest),
        tokenizer_attestation_digest: Digest32::from_array(stored.tokenizer_attestation_digest),
        delivery_receipt_digest: Digest32::from_array(stored.delivery_receipt_digest),
        disposition: decode_disposition(stored.disposition)?,
        terminal_observed: stored.terminal_observed,
        observed_unix_ms: stored.observed_unix_ms,
        terminal_digest: Digest32::from_array(stored.terminal_digest),
    })
}

fn parse_id(value: String) -> Result<StableId, AgentdProviderBoundPromptRuntimeErrorV2> {
    StableId::new(value).map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::CorruptState)
}

fn decode_disposition(
    value: u8,
) -> Result<ContextDeliveryDispositionV2, AgentdProviderBoundPromptRuntimeErrorV2> {
    match value {
        0 => Ok(ContextDeliveryDispositionV2::Delivered),
        1 => Ok(ContextDeliveryDispositionV2::Rejected),
        2 => Ok(ContextDeliveryDispositionV2::NotDispatched),
        3 => Ok(ContextDeliveryDispositionV2::Indeterminate),
        _ => Err(AgentdProviderBoundPromptRuntimeErrorV2::CorruptState),
    }
}

fn prepare_state_directory(path: &Path) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
    if let Err(error) = std::fs::create_dir(path)
        && error.kind() != std::io::ErrorKind::AlreadyExists
    {
        return Err(AgentdProviderBoundPromptRuntimeErrorV2::Unavailable);
    }
    let metadata = std::fs::symlink_metadata(path)
        .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::Unavailable)?;
    if !metadata.is_dir() || metadata.file_type().is_symlink() {
        return Err(AgentdProviderBoundPromptRuntimeErrorV2::CorruptState);
    }
    set_private_directory_permissions(path)
}

#[cfg(unix)]
fn set_private_directory_permissions(
    path: &Path,
) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
    use std::os::unix::fs::PermissionsExt;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))
        .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::Unavailable)
}

#[cfg(not(unix))]
fn set_private_directory_permissions(
    _path: &Path,
) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
    Ok(())
}

#[cfg(unix)]
fn set_private_file_permissions(
    path: &Path,
) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
    use std::os::unix::fs::PermissionsExt;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))
        .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::Unavailable)
}

#[cfg(not(unix))]
fn set_private_file_permissions(
    _path: &Path,
) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
    Ok(())
}

#[cfg(unix)]
fn sync_state_directory(path: &Path) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
    File::open(path)
        .and_then(|directory| directory.sync_all())
        .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::IndeterminateDurability)
}

#[cfg(not(unix))]
fn sync_state_directory(_path: &Path) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
    Ok(())
}
