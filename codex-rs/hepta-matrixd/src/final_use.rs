use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseControlError;
#[cfg(unix)]
use codex_hepta_contracts::FinalUseRevocationFeedVerifier;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_matrix_sdk::MATRIX_FINAL_USE_REQUEST_SCHEMA_VERSION;
use codex_hepta_matrix_sdk::MatrixAuthorityError;
use codex_hepta_matrix_sdk::MatrixFinalUseRequest;
use codex_hepta_matrix_sdk::MatrixGrantFuture;
use codex_hepta_matrix_sdk::MatrixOutboundAuthorizer;
use codex_hepta_paths::HeptaAgentLayout;
use serde::Deserialize;
use serde::Serialize;

#[cfg(unix)]
mod revocation_file;

#[cfg(unix)]
use revocation_file::RevocationFeed;
#[cfg(unix)]
use revocation_file::read_private_json;

const HOST_CONFIG_FILE: &str = "final-use.json";
const REVOCATIONS_FILE: &str = "final-use-revocations.json";
const STATE_DIRECTORY: &str = "final-use-authority-state";
const HOST_CONFIG_MAX_BYTES: usize = 32 * 1024;
const REVOCATIONS_MAX_BYTES: usize = 2 * 1024 * 1024;
const BROKER_FRAME_MAX_BYTES: usize = 128 * 1024;
const MIN_BROKER_TIMEOUT_MS: u64 = 100;
const MAX_BROKER_TIMEOUT_MS: u64 = 10_000;
const HOST_CONFIG_SCHEMA_VERSION: u32 = 2;
const BROKER_WIRE_SCHEMA_VERSION: u32 = MATRIX_FINAL_USE_REQUEST_SCHEMA_VERSION;

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct MatrixFinalUseHostConfig {
    schema_version: u32,
    signer_id: String,
    verifying_key: [u8; 32],
    revocation_distributor_id: String,
    revocation_verifying_key: [u8; 32],
    broker_socket: String,
    request_timeout_ms: u64,
}

#[derive(Serialize)]
#[serde(deny_unknown_fields)]
struct MatrixGrantBrokerRequest<'a> {
    schema_version: u32,
    request: &'a MatrixFinalUseRequest,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct MatrixGrantBrokerResponse {
    schema_version: u32,
    grant: SignedFinalUseGrant,
}

#[cfg(unix)]
pub(crate) struct MatrixFinalUseBroker {
    authority: FinalUseAuthority,
    broker_socket: PathBuf,
    revocation_verifier: FinalUseRevocationFeedVerifier,
    revocations: RevocationFeed,
    request_timeout: Duration,
}

#[cfg(unix)]
impl MatrixFinalUseBroker {
    pub(crate) async fn open(
        layout: &HeptaAgentLayout,
    ) -> Result<Option<Self>, MatrixFinalUseBrokerError> {
        let config_path = layout.matrix_secrets_root().join(HOST_CONFIG_FILE);
        if !is_configured(&config_path)? {
            return Ok(None);
        }
        let revocations_file = layout.matrix_secrets_root().join(REVOCATIONS_FILE);
        let config: MatrixFinalUseHostConfig =
            read_private_json(&config_path, HOST_CONFIG_MAX_BYTES)?;
        if config.schema_version != HOST_CONFIG_SCHEMA_VERSION
            || !(MIN_BROKER_TIMEOUT_MS..=MAX_BROKER_TIMEOUT_MS).contains(&config.request_timeout_ms)
            || config.verifying_key == config.revocation_verifying_key
        {
            return Err(MatrixFinalUseBrokerError::InvalidConfiguration);
        }
        let broker_socket = PathBuf::from(&config.broker_socket);
        validate_private_socket(&broker_socket)?;
        let revocation_verifier = FinalUseRevocationFeedVerifier::new(
            config.revocation_distributor_id,
            config.revocation_verifying_key,
        )?;
        let now = unix_time_millis().ok_or(MatrixFinalUseBrokerError::InvalidClock)?;
        let (revocations, authority) =
            RevocationFeed::open(revocations_file, REVOCATIONS_MAX_BYTES, now, |snapshot| {
                let (authority, receipt) = revocation_verifier.open_authority_from_feed(
                    &layout.matrix_root().join(STATE_DIRECTORY),
                    config.signer_id,
                    config.verifying_key,
                    snapshot,
                    now,
                )?;
                Ok((authority, receipt.valid_until_unix_ms()))
            })?;
        let broker = Self {
            authority,
            broker_socket,
            revocation_verifier,
            revocations,
            request_timeout: Duration::from_millis(config.request_timeout_ms),
        };
        broker.probe().await?;
        Ok(Some(broker))
    }

    async fn probe(&self) -> Result<(), MatrixFinalUseBrokerError> {
        validate_private_socket(&self.broker_socket)?;
        tokio::time::timeout(
            self.request_timeout,
            tokio::net::UnixStream::connect(&self.broker_socket),
        )
        .await
        .map_err(|_| MatrixFinalUseBrokerError::BrokerUnavailable)?
        .map(drop)
        .map_err(|_| MatrixFinalUseBrokerError::BrokerUnavailable)
    }

    fn refresh_revocations(&self) -> Result<(), MatrixAuthorityError> {
        let now = unix_time_millis().ok_or(MatrixAuthorityError::Unavailable)?;
        self.revocations.refresh(now, |snapshot| {
            self.revocation_verifier
                .refresh_authority_from_feed(&self.authority, snapshot, now)
                .map(|receipt| receipt.valid_until_unix_ms())
                .map_err(|_| MatrixAuthorityError::Rejected)
        })
    }

    async fn request_grant(
        &self,
        request: &MatrixFinalUseRequest,
    ) -> Result<SignedFinalUseGrant, MatrixAuthorityError> {
        request.validate()?;
        self.refresh_revocations()?;
        validate_private_socket(&self.broker_socket)
            .map_err(|_| MatrixAuthorityError::Unavailable)?;
        let frame = serde_json::to_vec(&MatrixGrantBrokerRequest {
            schema_version: BROKER_WIRE_SCHEMA_VERSION,
            request,
        })
        .map_err(|_| MatrixAuthorityError::InvalidBinding)?;
        if frame.len() > BROKER_FRAME_MAX_BYTES {
            return Err(MatrixAuthorityError::InvalidBinding);
        }

        let response = tokio::time::timeout(self.request_timeout, async {
            use tokio::io::AsyncReadExt;
            use tokio::io::AsyncWriteExt;

            let mut stream = tokio::net::UnixStream::connect(&self.broker_socket)
                .await
                .map_err(|_| MatrixAuthorityError::Unavailable)?;
            stream
                .write_all(&frame)
                .await
                .map_err(|_| MatrixAuthorityError::Unavailable)?;
            stream
                .write_all(b"\n")
                .await
                .map_err(|_| MatrixAuthorityError::Unavailable)?;
            stream
                .shutdown()
                .await
                .map_err(|_| MatrixAuthorityError::Unavailable)?;
            let mut response = Vec::new();
            stream
                .take((BROKER_FRAME_MAX_BYTES + 1) as u64)
                .read_to_end(&mut response)
                .await
                .map_err(|_| MatrixAuthorityError::Unavailable)?;
            if response.len() > BROKER_FRAME_MAX_BYTES {
                return Err(MatrixAuthorityError::Rejected);
            }
            Ok::<_, MatrixAuthorityError>(response)
        })
        .await
        .map_err(|_| MatrixAuthorityError::Unavailable)??;

        let response: MatrixGrantBrokerResponse =
            serde_json::from_slice(&response).map_err(|_| MatrixAuthorityError::Rejected)?;
        if response.schema_version != BROKER_WIRE_SCHEMA_VERSION
            || response.grant.grant.binding != request.binding
        {
            return Err(MatrixAuthorityError::Rejected);
        }
        Ok(response.grant)
    }
}

#[cfg(unix)]
fn unix_time_millis() -> Option<u64> {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .ok()?
        .as_millis()
        .try_into()
        .ok()
}

#[cfg(unix)]
impl MatrixOutboundAuthorizer for MatrixFinalUseBroker {
    fn authority(&self) -> &FinalUseAuthority {
        &self.authority
    }

    fn signed_grant<'a>(&'a self, request: &'a MatrixFinalUseRequest) -> MatrixGrantFuture<'a> {
        Box::pin(async move { self.request_grant(request).await })
    }

    fn refresh_revocations(&self) -> Result<(), MatrixAuthorityError> {
        MatrixFinalUseBroker::refresh_revocations(self)
    }
}

#[cfg(not(unix))]
pub(crate) struct MatrixFinalUseBroker;

#[cfg(not(unix))]
impl MatrixFinalUseBroker {
    pub(crate) async fn open(
        layout: &HeptaAgentLayout,
    ) -> Result<Option<Self>, MatrixFinalUseBrokerError> {
        if is_configured(&layout.matrix_secrets_root().join(HOST_CONFIG_FILE))? {
            Err(MatrixFinalUseBrokerError::UnsupportedPlatform)
        } else {
            Ok(None)
        }
    }
}

fn is_configured(path: &Path) -> Result<bool, MatrixFinalUseBrokerError> {
    match std::fs::symlink_metadata(path) {
        Ok(_) => Ok(true),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(false),
        Err(_) => Err(MatrixFinalUseBrokerError::UnsafePath),
    }
}

#[cfg(not(unix))]
impl MatrixOutboundAuthorizer for MatrixFinalUseBroker {
    fn authority(&self) -> &FinalUseAuthority {
        panic!("Matrix final-use authority cannot open on this platform")
    }

    fn signed_grant<'a>(&'a self, _request: &'a MatrixFinalUseRequest) -> MatrixGrantFuture<'a> {
        Box::pin(async { Err(MatrixAuthorityError::Unavailable) })
    }

    fn refresh_revocations(&self) -> Result<(), MatrixAuthorityError> {
        Err(MatrixAuthorityError::Unavailable)
    }
}

#[cfg(unix)]
fn validate_private_socket(path: &Path) -> Result<(), MatrixFinalUseBrokerError> {
    use std::os::unix::fs::FileTypeExt;
    use std::os::unix::fs::MetadataExt;

    if !path.is_absolute() {
        return Err(MatrixFinalUseBrokerError::UnsafePath);
    }
    let parent = path.parent().ok_or(MatrixFinalUseBrokerError::UnsafePath)?;
    if std::fs::canonicalize(parent).map_err(|_| MatrixFinalUseBrokerError::UnsafePath)? != parent {
        return Err(MatrixFinalUseBrokerError::UnsafePath);
    }
    let parent_metadata =
        std::fs::symlink_metadata(parent).map_err(|_| MatrixFinalUseBrokerError::UnsafePath)?;
    if !parent_metadata.is_dir()
        || parent_metadata.mode() & 0o077 != 0
        || parent_metadata.uid() != rustix::process::geteuid().as_raw()
    {
        return Err(MatrixFinalUseBrokerError::UnsafePath);
    }
    let metadata = match std::fs::symlink_metadata(path) {
        Ok(metadata) => metadata,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            return Err(MatrixFinalUseBrokerError::BrokerUnavailable);
        }
        Err(_) => return Err(MatrixFinalUseBrokerError::UnsafePath),
    };
    if !metadata.file_type().is_socket()
        || metadata.mode() & 0o077 != 0
        || metadata.uid() != rustix::process::geteuid().as_raw()
    {
        return Err(MatrixFinalUseBrokerError::UnsafePath);
    }
    if std::fs::canonicalize(path).map_err(|_| MatrixFinalUseBrokerError::UnsafePath)? != path {
        return Err(MatrixFinalUseBrokerError::UnsafePath);
    }
    Ok(())
}

#[derive(Debug, thiserror::Error)]
pub(crate) enum MatrixFinalUseBrokerError {
    #[error("Matrix final-use configuration is invalid")]
    InvalidConfiguration,
    #[error("Matrix final-use trust or broker path is unsafe")]
    UnsafePath,
    #[error("Matrix final-use broker is unavailable")]
    BrokerUnavailable,
    #[cfg(not(unix))]
    #[error("Matrix final-use authority is unsupported on this platform")]
    UnsupportedPlatform,
    #[error("Matrix final-use authority clock is unavailable")]
    InvalidClock,
    #[error(transparent)]
    Authority(#[from] FinalUseControlError),
}

#[cfg(test)]
mod tests {
    use super::*;

    #[cfg(unix)]
    use std::error::Error;
    #[cfg(unix)]
    use std::os::unix::fs::PermissionsExt;

    #[cfg(unix)]
    use codex_hepta_contracts::FinalUseRevocationUpdate;
    #[cfg(unix)]
    use codex_hepta_contracts::FinalUseRevocations;
    #[cfg(unix)]
    use codex_hepta_contracts::SignedFinalUseRevocationUpdate;
    #[cfg(unix)]
    use ed25519_dalek::Signer;
    #[cfg(unix)]
    use ed25519_dalek::SigningKey;
    #[cfg(unix)]
    use tempfile::TempDir;

    #[cfg(unix)]
    type TestResult<T = ()> = Result<T, Box<dyn Error>>;

    #[cfg(unix)]
    fn head(epoch: u64, revision: u64, revoked: &[&str]) -> FinalUseRevocations {
        FinalUseRevocations {
            authority_epoch: epoch,
            revision,
            revoked_grant_ids: revoked.iter().map(|value| (*value).to_string()).collect(),
        }
    }

    #[cfg(unix)]
    fn write_private_json(path: &Path, value: &SignedFinalUseRevocationUpdate) -> TestResult {
        std::fs::write(path, serde_json::to_vec(value)?)?;
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))?;
        Ok(())
    }

    #[cfg(unix)]
    fn replace_private_json(path: &Path, value: &SignedFinalUseRevocationUpdate) -> TestResult {
        let replacement = path.with_extension("replacement");
        write_private_json(&replacement, value)?;
        std::fs::rename(replacement, path)?;
        Ok(())
    }

    #[cfg(unix)]
    fn test_broker(
        initial: FinalUseRevocations,
        file_head: FinalUseRevocations,
    ) -> TestResult<(TempDir, MatrixFinalUseBroker)> {
        let directory = TempDir::new()?;
        std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
        let root = directory.path().canonicalize()?;
        let signer = SigningKey::from_bytes(&[71; 32]);
        let distributor = SigningKey::from_bytes(&[29; 32]);
        let distributor_id = "matrix-feed-test";
        let now = unix_time_millis().ok_or(MatrixFinalUseBrokerError::InvalidClock)?;
        let signed = |head| -> TestResult<SignedFinalUseRevocationUpdate> {
            let update =
                FinalUseRevocationUpdate::new(distributor_id.to_string(), head, now, now + 60_000);
            let signature = distributor
                .sign(&update.signing_bytes()?)
                .to_bytes()
                .to_vec();
            Ok(SignedFinalUseRevocationUpdate { update, signature })
        };
        let revocation_verifier = FinalUseRevocationFeedVerifier::new(
            distributor_id.to_string(),
            distributor.verifying_key().to_bytes(),
        )?;
        let revocations_file = root.join("revocations.json");
        write_private_json(&revocations_file, &signed(initial)?)?;
        let (revocations, authority) = RevocationFeed::open(
            revocations_file.clone(),
            REVOCATIONS_MAX_BYTES,
            now,
            |snapshot| {
                let (authority, receipt) = revocation_verifier.open_authority_from_feed(
                    &root.join("authority"),
                    "matrix-broker-test".to_string(),
                    signer.verifying_key().to_bytes(),
                    snapshot,
                    now,
                )?;
                Ok((authority, receipt.valid_until_unix_ms()))
            },
        )?;
        replace_private_json(&revocations_file, &signed(file_head)?)?;
        let broker = MatrixFinalUseBroker {
            authority,
            broker_socket: root.join("broker.sock"),
            revocation_verifier,
            revocations,
            request_timeout: Duration::from_millis(MIN_BROKER_TIMEOUT_MS),
        };
        Ok((directory, broker))
    }

    #[test]
    fn config_constants_remain_bounded() {
        assert_eq!(HOST_CONFIG_SCHEMA_VERSION, 2);
        assert_eq!(
            BROKER_WIRE_SCHEMA_VERSION,
            MATRIX_FINAL_USE_REQUEST_SCHEMA_VERSION
        );
        const {
            assert!(HOST_CONFIG_MAX_BYTES <= BROKER_FRAME_MAX_BYTES);
            assert!(MIN_BROKER_TIMEOUT_MS > 0);
            assert!(MAX_BROKER_TIMEOUT_MS <= 10_000);
            assert!(REVOCATIONS_MAX_BYTES <= 2 * 1024 * 1024);
        }
    }

    #[cfg(unix)]
    #[test]
    fn revocation_file_rollback_and_stale_head_fail_closed() -> TestResult {
        let (_directory, broker) = test_broker(
            head(/*epoch*/ 17, /*revision*/ 3, &["revoked-a"]),
            head(/*epoch*/ 17, /*revision*/ 2, &[]),
        )?;
        assert_eq!(
            broker.refresh_revocations(),
            Err(MatrixAuthorityError::Rejected),
        );
        assert_eq!(broker.authority.revocation_head()?.revision, 3);
        Ok(())
    }

    #[cfg(unix)]
    #[test]
    fn same_revision_content_drift_fails_closed() -> TestResult {
        let (_directory, broker) = test_broker(
            head(/*epoch*/ 17, /*revision*/ 3, &["revoked-a"]),
            head(/*epoch*/ 17, /*revision*/ 3, &["revoked-b"]),
        )?;
        assert_eq!(
            broker.refresh_revocations(),
            Err(MatrixAuthorityError::Rejected),
        );
        let frontier = broker.authority.revocation_head()?;
        assert!(frontier.revoked_grant_ids.contains("revoked-a"));
        assert!(!frontier.revoked_grant_ids.contains("revoked-b"));
        Ok(())
    }

    #[cfg(unix)]
    #[test]
    fn stronger_revocation_file_is_adopted_monotonically() -> TestResult {
        let (_directory, broker) = test_broker(
            head(/*epoch*/ 17, /*revision*/ 1, &[]),
            head(/*epoch*/ 17, /*revision*/ 2, &["revoked-a"]),
        )?;
        broker.refresh_revocations()?;
        let frontier = broker.authority.revocation_head()?;
        assert_eq!(frontier.authority_epoch, 17);
        assert_eq!(frontier.revision, 2);
        Ok(())
    }

    #[cfg(unix)]
    #[tokio::test]
    async fn broker_socket_death_fails_probe_closed() -> TestResult {
        let (directory, mut broker) = test_broker(
            head(/*epoch*/ 17, /*revision*/ 1, &[]),
            head(/*epoch*/ 17, /*revision*/ 1, &[]),
        )?;
        let socket = directory.path().canonicalize()?.join("broker.sock");
        let listener = tokio::net::UnixListener::bind(&socket)?;
        std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o700))?;
        broker.broker_socket = socket;
        broker.probe().await?;
        drop(listener);
        assert!(matches!(
            broker.probe().await,
            Err(MatrixFinalUseBrokerError::BrokerUnavailable)
        ));
        Ok(())
    }
}
