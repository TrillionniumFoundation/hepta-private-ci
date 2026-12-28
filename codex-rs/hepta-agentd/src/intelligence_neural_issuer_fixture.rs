//! Test-only independent key and real protected Unix transport, adapted from
//! c128 final_use_feature_issuer_test_support.rs. No deployed issuer is installed.
use super::*;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig;
use codex_hepta_infer_worker_host::final_use_authorizer::NeuronFeatureGrantOutcomeV2;
use codex_hepta_infer_worker_host::final_use_authorizer::NeuronFeatureGrantRequestV2;
use codex_hepta_infer_worker_host::final_use_authorizer::NeuronFeatureGrantResponseV2;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::collections::BTreeSet;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::UnixListener;
use tokio::net::UnixStream;

pub(crate) fn endpoint(
    root: &std::path::Path,
) -> TestResult<(UnixFinalUseAuthorizer, UnixListener)> {
    std::fs::set_permissions(root, std::fs::Permissions::from_mode(0o700))?;
    let socket = root.join("feature.sock");
    let listener = UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o600))?;
    let authorizer = UnixFinalUseAuthorizer::from_config(FinalUseAuthorizerConfig {
        issuer_socket: socket,
        issuer_uid: std::fs::metadata(root)?.uid(),
        signer_id: "test.issuer".into(),
        verifying_key: SigningKey::from_bytes(&[23; 32]).verifying_key().to_bytes(),
        authority_state_dir: root.join("authority"),
        authority_epoch: 1,
        revocation_revision: 1,
        revoked_grant_ids: BTreeSet::new(),
        issuer_timeout_ms: 2000,
        issuer_process_identity: None,
    })?;
    Ok((authorizer, listener))
}

pub(crate) async fn read_request(
    stream: &mut UnixStream,
) -> TestResult<NeuronFeatureGrantRequestV2> {
    let length = stream.read_u32().await? as usize;
    if length == 0 || length > 16 * 1024 {
        return Err("request frame bound".into());
    }
    let mut bytes = vec![0; length];
    stream.read_exact(&mut bytes).await?;
    let request: NeuronFeatureGrantRequestV2 = serde_json::from_slice(&bytes)?;
    request.validate()?;
    Ok(request)
}

pub(crate) async fn grant(
    stream: &mut UnixStream,
    request: &NeuronFeatureGrantRequestV2,
) -> TestResult<()> {
    let now = wall_clock_ms()?;
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "test.issuer".into(),
        authority_epoch: request.proposal.authority_epoch,
        grant_id: "test.feature-grant".into(),
        nonce: [97; 32],
        binding: request.binding.clone(),
        not_before_unix_ms: now.saturating_sub(1000),
        expires_at_unix_ms: request.proposal.deadline_unix_ms.min(now + 30_000),
    };
    let key = SigningKey::from_bytes(&[23; 32]);
    let signed = SignedFinalUseGrant {
        signature: key.sign(&grant.signing_bytes()?).to_bytes().to_vec(),
        grant,
    };
    let response = NeuronFeatureGrantResponseV2 {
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
    let bytes = serde_json::to_vec(&response)?;
    stream.write_u32(u32::try_from(bytes.len())?).await?;
    stream.write_all(&bytes).await?;
    stream.flush().await?;
    Ok(())
}
