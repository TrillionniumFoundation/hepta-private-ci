//! Explicit Linux delivery of one previously approved reconstruction envelope.
//! The host selects the publication and peer. The stream supplies neither a
//! pathname nor a trust profile. No code here signs, claims, queues or executes.

use std::fs::File;
use std::fs::OpenOptions;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;

use codex_hepta_contracts::FinalUseControlEnvelopeV1;
use tokio::net::UnixStream;

use super::*;

const WIRE_VERSION: u32 = 2;
const OPERATION: &str = "neuron.microbatch.worker.v1";

/// Frozen source format. The SHA-256 pins all exact file bytes, including JSON
/// whitespace. The source publisher supplies all three signed records; there
/// is no signing, reissuance or key custody in this package.
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PreapprovedNeuronPublicationV2 {
    pub schema_version: u32,
    pub operation: String,
    pub envelope: FinalUseControlEnvelopeV1,
}

fn decode_publication(bytes: &[u8], pinned: [u8; 32]) -> Result<PreapprovedNeuronPublicationV2> {
    if bytes.is_empty() || bytes.len() > MAX_RESPONSE_BYTES || pinned == [0; 32] {
        return Err("invalid neuron publication length or pin".into());
    }
    let actual: [u8; 32] = Sha256::digest(bytes).into();
    if pinned != actual {
        return Err("neuron publication digest mismatch".into());
    }
    let document: PreapprovedNeuronPublicationV2 = serde_json::from_slice(bytes)?;
    if document.schema_version != WIRE_VERSION
        || document.operation != OPERATION
        || document.envelope.schema_version != 1
        || document.envelope.grant.grant.binding.destination_id != OPERATION
    {
        return Err("unsupported neuron delivery schema or destination".into());
    }
    Ok(document)
}

/// Public transport coordinates come from protected host configuration. The
/// pin must identify the exact selected publication, never a client default.
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NeuronEnvelopeClientConfigV2 {
    pub socket: PathBuf,
    pub peer_uid: u32,
    pub peer_identity: IssuerProcessIdentityConfig,
    pub timeout_ms: u64,
    pub publication_sha256: [u8; 32],
}

/// Transport only: this type has no authority owner and cannot claim a nonce.
/// Acceptance of the returned envelope still requires the controlled worker.
pub struct NeuronEnvelopeClientV2 {
    endpoint: UnixAuthorityEndpointV1,
    pin: [u8; 32],
}

impl NeuronEnvelopeClientV2 {
    pub fn from_config(config: NeuronEnvelopeClientConfigV2) -> Result<Self> {
        if config.publication_sha256 == [0; 32] {
            return Err("missing neuron publication digest".into());
        }
        Ok(Self {
            endpoint: UnixAuthorityEndpointV1::new(
                config.socket,
                config.peer_uid,
                config.timeout_ms,
                Some(config.peer_identity),
            )?,
            pin: config.publication_sha256,
        })
    }

    /// Return the unclaimed proposal. A failed exchange is never retried here.
    pub async fn request(
        &self,
        plan: &NeuronMicrobatchPlanV1,
    ) -> Result<FinalUseControlEnvelopeV1> {
        let binding = plan.final_use_binding();
        let response = self
            .endpoint
            .exchange(&IssuerRequest {
                schema_version: WIRE_VERSION,
                operation: OPERATION.into(),
                binding: binding.clone(),
            })
            .await?;
        let doc = decode_publication(&response, self.pin)?;
        if doc.envelope.grant.grant.binding != binding {
            return Err("neuron publication does not bind the requested plan".into());
        }
        Ok(doc.envelope)
    }
}

/// Protected host selection of one source, one caller identity, and one
/// subject. The SHA-256 and peer pin must come from independent host policy.
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NeuronEnvelopeDeliveryConfigV2 {
    pub publication_path: PathBuf,
    pub publication_owner_uid: u32,
    pub publication_sha256: [u8; 32],
    pub caller_uid: u32,
    pub caller_identity: IssuerProcessIdentityConfig,
    pub permitted_subject: String,
    pub timeout_ms: u64,
}

/// Reads one private, bounded regular file without following the final symlink
/// or blocking on a FIFO. The immutable snapshot outlives the short source FD.
/// There is no network-selected path, directory search, or refresh callback.
pub struct PreapprovedNeuronDeliveryV2 {
    bytes: Vec<u8>,
    binding: FinalUseBinding,
    caller_uid: u32,
    caller_identity: IssuerProcessIdentityConfig,
    timeout: Duration,
}

fn source_metadata(file: &File, uid: u32) -> Result<(u64, u64, i64, i64)> {
    let m = file.metadata()?;
    if !m.is_file()
        || m.nlink() != 1
        || m.uid() != uid
        || !matches!(m.mode() & 0o7777, 0o400 | 0o600)
        || m.len() == 0
        || m.len() > MAX_RESPONSE_BYTES as u64
    {
        return Err("expected one private bounded regular neuron publication".into());
    }
    Ok((m.ino(), m.len(), m.ctime(), m.ctime_nsec()))
}

impl PreapprovedNeuronDeliveryV2 {
    pub fn open(config: NeuronEnvelopeDeliveryConfigV2) -> Result<Self> {
        let duration = Duration::from_millis(config.timeout_ms);
        if duration.is_zero()
            || duration > MAX_ISSUER_TIMEOUT
            || !config.publication_path.is_absolute()
        {
            return Err("invalid neuron publication path or delivery timeout".into());
        }
        validate_process_identity_config(&config.caller_identity)?;
        let parent = config
            .publication_path
            .parent()
            .ok_or("neuron publication has no parent")?;
        validate_pinned_issuer_ancestors(parent, config.publication_owner_uid)?;
        let mut file = OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
            .open(&config.publication_path)?;
        let before = source_metadata(&file, config.publication_owner_uid)?;
        let mut bytes = Vec::new();
        (&mut file)
            .take(MAX_RESPONSE_BYTES as u64 + 1)
            .read_to_end(&mut bytes)?;
        if before != source_metadata(&file, config.publication_owner_uid)?
            || bytes.len() as u64 != before.1
        {
            return Err("neuron publication changed while reading".into());
        }
        let binding = decode_publication(&bytes, config.publication_sha256)?
            .envelope
            .grant
            .grant
            .binding;
        if config.permitted_subject.is_empty() || binding.subject_id != config.permitted_subject {
            return Err("published neuron binding does not match host subject".into());
        }
        Ok(Self {
            bytes,
            binding,
            caller_uid: config.caller_uid,
            caller_identity: config.caller_identity,
            timeout: duration,
        })
    }

    /// Deliver at most one response on a host-accepted stream. The connected
    /// peer is checked before reading, then rechecked directly before release.
    /// Failure closes the stream; no signing, fallback or alternate response.
    /// The host owns socket permissions, accept limits and service lifecycle.
    pub async fn serve_one(self, mut stream: UnixStream) -> Result<()> {
        timeout(self.timeout, async move {
            let peer = stream.peer_cred()?;
            if peer.uid() != self.caller_uid {
                return Err("neuron delivery caller UID mismatch".into());
            }
            let expected = self.caller_identity;
            let pid = peer.pid().map(u32::try_from).transpose()?;
            let guard = tokio::task::spawn_blocking(move || {
                validate_connected_issuer_process(pid, Some(&expected))
            })
            .await??
            .ok_or("missing neuron delivery caller pin")?;
            let mut header = [0u8; 4];
            stream.read_exact(&mut header).await?;
            let len = usize::try_from(u32::from_be_bytes(header))?;
            if len == 0 || len > MAX_REQUEST_BYTES {
                return Err("invalid neuron delivery request length".into());
            }
            let mut bytes = vec![0; len];
            stream.read_exact(&mut bytes).await?;
            let request: IssuerRequest = serde_json::from_slice(&bytes)?;
            if request.schema_version != WIRE_VERSION
                || request.operation != OPERATION
                || request.binding != self.binding
            {
                return Err("neuron delivery requires the complete published plan binding".into());
            }
            tokio::task::spawn_blocking(move || guard.revalidate()).await??;
            stream
                .write_all(&u32::try_from(self.bytes.len())?.to_be_bytes())
                .await?;
            stream.write_all(&self.bytes).await?;
            stream.flush().await?;
            Ok::<(), Box<dyn StdError + Send + Sync>>(())
        })
        .await
        .map_err(|_| "neuron envelope delivery timed out")?
    }
}
