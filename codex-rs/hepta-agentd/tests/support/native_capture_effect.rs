//! Qualification issuer on a real Unix socket; unrelated to learning trust.
#[cfg(unix)]
#[path = "../../../hepta-infer-worker-host/src/final_use_process_identity_test_support.rs"]
mod issuer_process_fixture;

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

use super::TestResult;

pub(super) async fn start(
    root: &Path,
    agent: String,
    expected_claims: u8,
) -> TestResult<(
    UnixFinalUseAuthorizer,
    tokio::task::JoinHandle<TestResult<()>>,
)> {
    start_with_socket_directory(root, root, agent, expected_claims).await
}

pub(super) async fn start_with_socket_directory(
    root: &Path,
    socket_directory: &Path,
    agent: String,
    expected_claims: u8,
) -> TestResult<(
    UnixFinalUseAuthorizer,
    tokio::task::JoinHandle<TestResult<()>>,
)> {
    let (authorizer, task, _) =
        start_with_public_config(root, socket_directory, agent, expected_claims).await?;
    Ok((authorizer, task))
}

// Only the public verifier settings go to the independent test caller.
pub(super) async fn start_with_public_config(
    root: &Path,
    socket_directory: &Path,
    agent: String,
    expected_claims: u8,
) -> TestResult<(
    UnixFinalUseAuthorizer,
    tokio::task::JoinHandle<TestResult<()>>,
    FinalUseAuthorizerConfig,
)> {
    start_gated(root, socket_directory, agent, expected_claims, None).await
}
pub(super) async fn start_gated(
    root: &Path,
    socket_directory: &Path,
    agent: String,
    expected_claims: u8,
    mut gate: Option<tokio::sync::oneshot::Receiver<()>>,
) -> TestResult<(
    UnixFinalUseAuthorizer,
    tokio::task::JoinHandle<TestResult<()>>,
    FinalUseAuthorizerConfig,
)> {
    std::fs::create_dir(root)?;
    std::fs::set_permissions(root, std::fs::Permissions::from_mode(0o700))?;
    let socket = socket_directory.join("issuer.sock");
    let listener = tokio::net::UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o660))?;
    let signer = SigningKey::from_bytes(&[79; 32]);
    let config = FinalUseAuthorizerConfig {
        issuer_socket: socket,
        issuer_uid: std::fs::metadata(root)?.uid(),
        signer_id: "capture-fixture-effect-authority".to_string(),
        verifying_key: signer.verifying_key().to_bytes(),
        authority_state_dir: root.join("verifier"),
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
    let authorizer = UnixFinalUseAuthorizer::from_config(config.clone())?;
    let task = tokio::spawn(async move {
        assert!(gate.is_none() || expected_claims == 4);
        let count = expected_claims + u8::from(gate.is_some());
        for nonce in 1..=count {
            if nonce == 5
                && let Some(rx) = gate.take()
            {
                rx.await?;
            }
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
                    signer_id: "capture-fixture-effect-authority".to_string(),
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
    Ok((authorizer, task, config))
}
