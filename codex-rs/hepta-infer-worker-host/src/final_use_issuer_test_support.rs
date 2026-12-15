//! The signed authority fixture shared by unit and process-bound integration tests.

use std::error::Error as StdError;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_types::Digest32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde::Deserialize;
use serde::Serialize;
use tokio::io::AsyncRead;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWrite;
use tokio::io::AsyncWriteExt;

type Result<T> = std::result::Result<T, Box<dyn StdError + Send + Sync>>;
const AUTHORITY_PORT_SCHEMA_VERSION: u32 = 1;
const AUTHORITY_PORT_OPERATION: &str = "runtime.codex.turn_start";
const MAX_REQUEST_BYTES: usize = 16 * 1024;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct IssuerRequest {
    schema_version: u32,
    operation: String,
    binding: FinalUseBinding,
}

#[derive(Serialize)]
struct IssuerResponse {
    schema_version: u32,
    revocations: FinalUseRevocations,
    grant: Option<SignedFinalUseGrant>,
    denial_reason: Option<String>,
}

pub(crate) async fn serve_connection<R: AsyncRead + Unpin, W: AsyncWrite + Unpin>(
    mut reader: R,
    mut writer: W,
    signer: Option<&SigningKey>,
    head: FinalUseRevocations,
    grant_sequence: u8,
    denial_reason: Option<&str>,
) -> Result<W> {
    let mut length = [0_u8; 4];
    reader.read_exact(&mut length).await?;
    let request_len = usize::try_from(u32::from_be_bytes(length))?;
    if request_len == 0 || request_len > MAX_REQUEST_BYTES {
        return Err("invalid test authority request length".into());
    }
    let mut request_bytes = vec![0_u8; request_len];
    reader.read_exact(&mut request_bytes).await?;
    let request: IssuerRequest = serde_json::from_slice(&request_bytes)?;
    if request.schema_version != AUTHORITY_PORT_SCHEMA_VERSION
        || request.operation != AUTHORITY_PORT_OPERATION
    {
        return Err("unexpected authority request protocol".into());
    }

    let grant = match signer {
        Some(signer) => {
            let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
            // Derive the synthetic nonce from this connection's private fixture identity.
            let fixture = tempfile::tempdir()?;
            let fixture_nonce = Digest32::of_bytes(fixture.path().as_os_str().as_encoded_bytes());
            let grant = FinalUseGrant {
                schema_version: 1,
                signer_id: "authority-owner".to_string(),
                authority_epoch: head.authority_epoch,
                grant_id: format!("grant-{grant_sequence}"),
                nonce: *fixture_nonce.as_array(),
                binding: request.binding,
                not_before_unix_ms: now.saturating_sub(1_000),
                expires_at_unix_ms: now
                    .checked_add(60_000)
                    .ok_or("test grant expiry overflow")?,
            };
            let signature = signer.sign(&grant.signing_bytes()?).to_bytes().to_vec();
            Some(SignedFinalUseGrant { grant, signature })
        }
        None => None,
    };
    let response = IssuerResponse {
        schema_version: AUTHORITY_PORT_SCHEMA_VERSION,
        revocations: head,
        grant,
        denial_reason: denial_reason.map(str::to_string),
    };
    let response_bytes = serde_json::to_vec(&response)?;
    let response_len = u32::try_from(response_bytes.len())?;
    writer.write_all(&response_len.to_be_bytes()).await?;
    writer.write_all(&response_bytes).await?;
    writer.flush().await?;
    Ok(writer)
}
