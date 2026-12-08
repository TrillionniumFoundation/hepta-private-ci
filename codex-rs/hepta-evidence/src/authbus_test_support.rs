use std::path::Path;
use std::sync::Arc;

use codex_hepta_authbus::AuthBusAuthorityError;
use codex_hepta_authbus::AuthBusAuthorityHost;
use codex_hepta_authbus::IssuerLifecycleState;
use codex_hepta_authbus::IssuerPurpose;
use codex_hepta_authbus::IssuerRegistration;
use codex_hepta_authbus::IssuerSpec;
use codex_hepta_authbus::SignedMessage;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

pub(crate) fn private_tempdir() -> std::io::Result<tempfile::TempDir> {
    let mut builder = tempfile::Builder::new();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        builder.permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700));
    }
    builder.tempdir()
}

pub(crate) struct TestAuthority {
    pub(crate) host: Arc<AuthBusAuthorityHost>,
    pub(crate) issuer_id: StableId,
    pub(crate) epoch: Generation,
    key: SigningKey,
}

impl TestAuthority {
    pub(crate) async fn open(root: &Path, issuer_id: &str, epoch: u64, seed: u8) -> Self {
        Self::open_with_key(root, issuer_id, epoch, SigningKey::from_bytes(&[seed; 32])).await
    }

    pub(crate) async fn open_with_key(
        root: &Path,
        issuer_id: &str,
        epoch: u64,
        key: SigningKey,
    ) -> Self {
        let suffix = issuer_id.replace([':', '/', '\\'], "-");
        let database = root
            .join(format!("authbus-authority-{suffix}"))
            .join("authority.sqlite");
        let checkpoint = root
            .join(format!("authbus-witness-{suffix}"))
            .join("checkpoint.json");
        let host = Arc::new(
            AuthBusAuthorityHost::open_or_bootstrap(
                &database,
                checkpoint,
                &format!("test:{issuer_id}"),
            )
            .await
            .expect("open test authority"),
        );
        Self::from_host(host, issuer_id, epoch, key).await
    }

    pub(crate) async fn enroll(&self, issuer_id: &str, epoch: u64, seed: u8) -> Self {
        Self::from_host(
            Arc::clone(&self.host),
            issuer_id,
            epoch,
            SigningKey::from_bytes(&[seed; 32]),
        )
        .await
    }

    async fn from_host(
        host: Arc<AuthBusAuthorityHost>,
        issuer_id: &str,
        epoch: u64,
        key: SigningKey,
    ) -> Self {
        let issuer_id = StableId::new(issuer_id).expect("issuer id");
        let epoch = Generation::new(epoch).expect("issuer epoch");
        let record = match host
            .issuer_record(IssuerPurpose::Message, &issuer_id, epoch)
            .await
        {
            Ok(record) => record,
            Err(AuthBusAuthorityError::IssuerMissing) => host
                .enroll_issuer(
                    IssuerPurpose::Message,
                    IssuerSpec {
                        issuer_id: issuer_id.clone(),
                        key_epoch: epoch,
                        verifying_key: key.verifying_key(),
                    },
                )
                .await
                .expect("enroll test issuer"),
            Err(error) => panic!("read test issuer: {error}"),
        };
        // Reopening the crash fixture must retain its exact original issuer.
        assert_eq!(record.issuer_id(), &issuer_id);
        assert_eq!(record.key_epoch(), epoch);
        assert_eq!(record.purpose(), IssuerPurpose::Message);
        assert_eq!(record.state(), IssuerLifecycleState::Active);
        assert_eq!(
            record.verifying_key_digest(),
            Digest32::of_bytes(key.verifying_key().as_bytes()),
        );
        Self {
            host,
            issuer_id,
            epoch,
            key,
        }
    }

    pub(crate) async fn handle(&self) -> IssuerRegistration {
        self.host
            .verify_message_issuer(&self.issuer_id, self.epoch)
            .await
            .expect("resolve test issuer")
    }

    pub(crate) fn message(
        &self,
        message_id: impl Into<String>,
        subject_id: StableId,
        scope_digest: Digest32,
        payload_digest: Digest32,
        sequence: u64,
        expires_at_ms: u64,
    ) -> SignedMessage {
        let claims = SignedMessageClaims {
            issuer_id: self.issuer_id.clone(),
            key_epoch: self.epoch,
            message_id: StableId::new(message_id.into()).expect("message id"),
            subject_id,
            scope_digest,
            payload_digest,
            sequence,
            expires_at_ms,
        };
        SignedMessage {
            signature: self.key.sign(&claims.signing_bytes()).to_bytes(),
            claims,
        }
    }

    pub(crate) async fn revoke(&self) {
        let record = self
            .host
            .issuer_record(IssuerPurpose::Message, &self.issuer_id, self.epoch)
            .await
            .expect("issuer record");
        self.host
            .revoke_issuer(
                IssuerPurpose::Message,
                &self.issuer_id,
                self.epoch,
                record.revision(),
            )
            .await
            .expect("revoke test issuer");
    }
}
