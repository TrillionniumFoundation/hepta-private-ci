//! Explicit research-only independent key holder using the existing Unix
//! FinalUse protocol. No key or permission here belongs to a deployed issuer.
use super::clock::Clock;
use super::files;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_worker_host::final_use_authorizer::*;
use codex_hepta_types::Digest32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::json;
use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::UnixListener;

pub fn config(root: &Path, socket: PathBuf) -> FinalUseAuthorizerConfig {
    FinalUseAuthorizerConfig {
        issuer_socket: socket,
        issuer_uid: rustix::process::geteuid().as_raw(),
        signer_id: "research.har.fixture-issuer".into(),
        verifying_key: SigningKey::from_bytes(&[23; 32]).verifying_key().to_bytes(),
        authority_state_dir: root.join("final-use-authority"),
        authority_epoch: 1,
        revocation_revision: 1,
        revoked_grant_ids: BTreeSet::new(),
        issuer_timeout_ms: 2000,
        issuer_process_identity: None,
    }
}
pub fn listen(root: &Path, index: usize) -> Result<(UnixListener, PathBuf)> {
    let socket = root.join(format!("issuer-{index:03}.sock"));
    let listener = UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o600))?;
    Ok((listener, socket))
}
pub async fn serve(
    listener: UnixListener,
    root: PathBuf,
    index: usize,
    plan: Digest32,
    clock: Clock,
) -> Result<()> {
    let remaining = clock.remaining_micros()?;
    // Bound the complete fixture exchange, including a partially sent frame.
    // Cancelling this issuer future never declares the model/owner terminated;
    // the original canonical worker and its permit retain their own lifetime.
    tokio::time::timeout(
        std::time::Duration::from_micros(remaining.min(10_000_000)),
        exchange(listener, root, index, plan, clock),
    )
    .await?
}
async fn exchange(
    listener: UnixListener,
    root: PathBuf,
    index: usize,
    plan: Digest32,
    clock: Clock,
) -> Result<()> {
    let (mut stream, _) = listener.accept().await?;
    let length = stream.read_u32().await? as usize;
    ensure!(
        (1..=16_384).contains(&length),
        "original issuer request bound"
    );
    let mut bytes = vec![0; length];
    stream.read_exact(&mut bytes).await?;
    let request: NeuronFeatureGrantRequestV2 = serde_json::from_slice(&bytes)?;
    request.validate()?;
    ensure!(
        request.plan_digest == plan.into_array(),
        "original selected plan only"
    );
    let now = clock.sample()?.unix_ms;
    let nonce = *Digest32::of_parts(&[b"hepta.research.har.original-grant.v1\0", plan.as_array()])
        .as_array();
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "research.har.fixture-issuer".into(),
        authority_epoch: request.proposal.authority_epoch,
        grant_id: format!("har.{plan}"),
        nonce,
        binding: request.binding.clone(),
        not_before_unix_ms: now.saturating_sub(1),
        expires_at_unix_ms: request.proposal.deadline_unix_ms.min(clock.expiry_ms()),
    };
    let signed = SignedFinalUseGrant {
        signature: SigningKey::from_bytes(&[23; 32])
            .sign(&grant.signing_bytes()?)
            .to_bytes()
            .to_vec(),
        grant,
    };
    let reply = NeuronFeatureGrantResponseV2 {
        schema_version: request.schema_version,
        operation: request.operation.clone(),
        plan_digest: request.plan_digest,
        revocations: FinalUseRevocations {
            authority_epoch: request.proposal.authority_epoch,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
        result: NeuronFeatureGrantOutcomeV2::Granted {
            grant: Box::new(signed),
        },
    };
    files::json(
        &root.join(format!("ISSUER_{index:03}.json")),
        &json!({
            "request":request,"response":reply,"actual_clock":clock.sample()?,"fixture":true,
        }),
        32_768,
    )?;
    let payload = serde_json::to_vec(&reply)?;
    stream.write_u32(u32::try_from(payload.len())?).await?;
    stream.write_all(&payload).await?;
    stream.flush().await?;
    Ok(())
}
