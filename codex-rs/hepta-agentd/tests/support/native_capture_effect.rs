//! Qualification issuer on a real Unix socket; unrelated to learning trust.
use std::collections::BTreeSet;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::time::Duration;

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;

use crate::TestResult;

pub(super) async fn start(
    root: &Path,
    agent: String,
    expected_claims: u8,
) -> TestResult<(
    UnixFinalUseAuthorizer,
    tokio::task::JoinHandle<TestResult<()>>,
)> {
    start_named(
        root,
        agent,
        expected_claims,
        "capture-fixture-effect-authority",
        [79; 32],
    )
    .await
}

pub(super) async fn start_named(
    root: &Path,
    agent: String,
    expected_claims: u8,
    signer_id: &str,
    signing_seed: [u8; 32],
) -> TestResult<(
    UnixFinalUseAuthorizer,
    tokio::task::JoinHandle<TestResult<()>>,
)> {
    std::fs::create_dir(root)?;
    std::fs::set_permissions(root, std::fs::Permissions::from_mode(0o700))?;
    let socket = root.join("issuer.sock");
    let listener = tokio::net::UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o660))?;
    let signer = SigningKey::from_bytes(&signing_seed);
    let signer_id = signer_id.to_owned();
    let authorizer = UnixFinalUseAuthorizer::from_config(FinalUseAuthorizerConfig {
        issuer_socket: socket,
        issuer_uid: std::fs::metadata(root)?.uid(),
        signer_id: signer_id.clone(),
        verifying_key: signer.verifying_key().to_bytes(),
        authority_state_dir: root.join("verifier"),
        authority_epoch: 9,
        revocation_revision: 1,
        revoked_grant_ids: BTreeSet::new(),
        issuer_timeout_ms: 2_000,
        issuer_process_identity: None,
    })?;
    let task = tokio::spawn(async move {
        for nonce in 1..=expected_claims {
            tokio::time::timeout(Duration::from_secs(30), async {
                let (mut stream, _) = listener.accept().await?;
                let mut length = [0; 4];
                stream.read_exact(&mut length).await?;
                let length = usize::try_from(u32::from_be_bytes(length))?;
                if length == 0 || length > 16 * 1024 {
                    return Err("fixture authority request bound".into());
                }
                let mut request = vec![0; length];
                stream.read_exact(&mut request).await?;
                let value: serde_json::Value = serde_json::from_slice(&request)?;
                if value["schema_version"] != 1 || value["operation"] != "runtime.codex.turn_start"
                {
                    return Err("fixture authority protocol".into());
                }
                let binding: FinalUseBinding = serde_json::from_value(value["binding"].clone())?;
                if binding.subject_id != agent {
                    return Err("fixture authority subject".into());
                }
                let now = super::owners::now_ms()?;
                let grant = FinalUseGrant {
                    schema_version: 1,
                    signer_id: signer_id.clone(),
                    authority_epoch: 9,
                    grant_id: format!("capture-fixture-effect-{nonce}"),
                    nonce: [nonce; 32],
                    binding,
                    not_before_unix_ms: now.saturating_sub(1_000),
                    expires_at_unix_ms: now + 60_000,
                };
                let signature = signer.sign(&grant.signing_bytes()?).to_bytes().to_vec();
                let response = serde_json::to_vec(&serde_json::json!({
                    "schema_version": 1,
                    "revocations": FinalUseRevocations {
                        authority_epoch: 9,
                        revision: 1,
                        revoked_grant_ids: BTreeSet::<String>::new(),
                    },
                    "grant": SignedFinalUseGrant { grant, signature },
                    "denial_reason": null,
                }))?;
                stream
                    .write_all(&u32::try_from(response.len())?.to_be_bytes())
                    .await?;
                stream.write_all(&response).await?;
                stream.flush().await?;
                Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
            })
            .await
            .map_err(|_| "fixture effect issuer timed out")??;
        }
        Ok(())
    });
    Ok((authorizer, task))
}
