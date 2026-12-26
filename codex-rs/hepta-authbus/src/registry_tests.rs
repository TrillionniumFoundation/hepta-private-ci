#![cfg(unix)]

use std::fs;
use std::fs::File;
use std::io::Seek;
use std::io::SeekFrom;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;

use codex_hepta_types::AuthorityPosture;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use serde_json::Value;
use serde_json::json;

use super::*;
use crate::Error;
use crate::IssuerRecord;
use crate::SignedMessage;
use crate::SignedMessageClaims;

struct Fixture {
    _home: tempfile::TempDir,
    parent: PathBuf,
    path: PathBuf,
    key: SigningKey,
    document: Value,
}

impl Fixture {
    fn new() -> Self {
        let home = tempfile::tempdir().unwrap();
        let parent = home.path().canonicalize().unwrap();
        fs::set_permissions(&parent, fs::Permissions::from_mode(/*mode*/ 0o700)).unwrap();
        let path = parent.join("trust.json");
        let key = SigningKey::from_bytes(&[7; 32]);
        let public_key_hex = key
            .verifying_key()
            .to_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();
        let document = json!({
            "schema_version": 1,
            "agent_id": "agent:one",
            "issuer_id": "issuer:one",
            "key_epoch": 1,
            "public_key_hex": public_key_hex,
            "revoked": false,
            "thread_ids": ["thread:one"]
        });
        let fixture = Self {
            _home: home,
            parent,
            path,
            key,
            document,
        };
        fixture.write(&fixture.document);
        fixture
    }

    fn write(&self, document: &Value) {
        fs::write(&self.path, serde_json::to_vec(document).unwrap()).unwrap();
        fs::set_permissions(&self.path, fs::Permissions::from_mode(/*mode*/ 0o600)).unwrap();
    }

    fn load(&self) -> Result<MessageIssuerRegistrySnapshot, AuthBusAuthorityError> {
        MessageIssuerRegistrySnapshot::load(&self.path, self.parent.as_path(), "agent:one")
    }

    fn message(&self) -> SignedMessage {
        let claims = SignedMessageClaims {
            issuer_id: StableId::new("issuer:one").unwrap(),
            key_epoch: Generation::new(/*value*/ 1).unwrap(),
            message_id: StableId::new("message:one").unwrap(),
            subject_id: StableId::new("subject:one").unwrap(),
            scope_digest: Digest32::of_bytes(b"scope"),
            payload_digest: Digest32::of_bytes(b"payload"),
            sequence: 1,
            expires_at_ms: 2_000,
        };
        let signature = self.key.sign(&claims.signing_bytes()).to_bytes().into();
        SignedMessage { claims, signature }
    }
}

#[test]
fn private_registry_rejects_ambiguous_routes_and_unsafe_files() {
    let fixture = Fixture::new();
    for routes in [
        json!([]),
        json!(["thread:one", "thread:one"]),
        json!(["thread:one\nother"]),
    ] {
        let mut document = fixture.document.clone();
        document["thread_ids"] = routes;
        fixture.write(&document);
        assert!(matches!(
            fixture.load(),
            Err(AuthBusAuthorityError::InvalidIssuerRegistry)
        ));
    }
    fixture.write(&fixture.document);
    fs::set_permissions(&fixture.path, fs::Permissions::from_mode(/*mode*/ 0o644)).unwrap();
    assert!(matches!(
        fixture.load(),
        Err(AuthBusAuthorityError::InvalidIssuerRegistry)
    ));
    fixture.write(&fixture.document);
    let alias = fixture.parent.as_path().join("alias.json");
    fs::hard_link(&fixture.path, &alias).unwrap();
    assert!(matches!(
        fixture.load(),
        Err(AuthBusAuthorityError::InvalidIssuerRegistry)
    ));
    fs::remove_file(&alias).unwrap();
    fs::rename(&fixture.path, &alias).unwrap();
    std::os::unix::fs::symlink(&alias, &fixture.path).unwrap();
    assert!(matches!(
        fixture.load(),
        Err(AuthBusAuthorityError::InvalidIssuerRegistry)
    ));
}

#[test]
fn refreshed_snapshot_binds_file_identity_and_revocation_without_granting_effects() {
    let fixture = Fixture::new();
    let snapshot = fixture.load().unwrap();
    let message = fixture.message();
    let receipt = message
        .authenticate_verified(
            snapshot.issuer(),
            message.claims.scope_digest,
            message.claims.payload_digest,
            /*now_ms*/ 1_000,
        )
        .unwrap();
    assert_eq!(receipt.receipt().authority, AuthorityPosture::DENY_ALL);
    assert!(snapshot.permits_route("thread:one"));
    assert!(!snapshot.permits_route("thread:two"));
    assert_eq!(snapshot.issuer().purpose(), IssuerPurpose::Message);
    assert_eq!(
        snapshot.issuer().registry_digest(),
        snapshot.document_digest()
    );
    assert_eq!(
        snapshot.issuer().verifying_key_bytes(),
        fixture.key.verifying_key().to_bytes()
    );
    let mut revoked = fixture.document.clone();
    revoked["revoked"] = json!(true);
    fixture.write(&revoked);
    let refreshed = fixture.load().unwrap();
    assert_ne!(snapshot.document_digest(), refreshed.document_digest());
    assert!(!refreshed.permits_route("thread:one"));
    assert!(matches!(
        message.authenticate_verified(
            refreshed.issuer(),
            message.claims.scope_digest,
            message.claims.payload_digest,
            /*now_ms*/ 1_000,
        ),
        Err(Error::Revoked)
    ));
}

#[test]
fn retained_registry_reads_the_original_readonly_file_without_changing_its_cursor() {
    let fixture = Fixture::new();
    let expected = fixture.load().unwrap().document_digest();
    let mut original = File::open(&fixture.path).unwrap();
    const ORIGINAL_CURSOR: u64 = 5;
    original.seek(SeekFrom::Start(ORIGINAL_CURSOR)).unwrap();
    let metadata = original.metadata().unwrap();
    let retained_path = fixture.parent.as_path().join("retained.json");
    fs::rename(&fixture.path, &retained_path).unwrap();
    let mut replacement = fixture.document.clone();
    replacement["revoked"] = json!(true);
    fixture.write(&replacement);
    let retained = MessageIssuerRegistrySnapshot::from_retained_file(
        &original,
        "agent:one",
        metadata.uid(),
        metadata.gid(),
    )
    .unwrap();
    assert_eq!(retained.document_digest(), expected);
    assert_eq!(original.stream_position().unwrap(), ORIGINAL_CURSOR);
    assert!(retained.issuer().is_active());
    assert!(!fixture.load().unwrap().issuer().is_active());
    let writable = fs::OpenOptions::new()
        .read(true)
        .write(true)
        .open(&retained_path)
        .unwrap();
    assert!(matches!(
        MessageIssuerRegistrySnapshot::from_retained_file(
            &writable,
            "agent:one",
            metadata.uid(),
            metadata.gid(),
        ),
        Err(AuthBusAuthorityError::InvalidIssuerRegistry)
    ));
    fs::hard_link(
        &retained_path,
        fixture.parent.as_path().join("second-link.json"),
    )
    .unwrap();
    assert!(matches!(
        MessageIssuerRegistrySnapshot::from_retained_file(
            &original,
            "agent:one",
            metadata.uid(),
            metadata.gid(),
        ),
        Err(AuthBusAuthorityError::InvalidIssuerRegistry)
    ));
}

#[test]
fn role_registry_keeps_epoch_role_and_revoked_entries_distinct() {
    let fixture = Fixture::new();
    let issuer = json!({
        "issuer_id": "issuer:one",
        "key_epoch": 1,
        "public_key_hex": fixture.document["public_key_hex"],
        "revoked": false,
        "roles": ["observation"]
    });
    let mut second = issuer.clone();
    second["key_epoch"] = json!(2);
    second["revoked"] = json!(true);
    second["roles"] = json!(["decision"]);
    let mut document = json!({
        "schema_version": 1, "agent_id": "agent:one", "issuers": [issuer, second]
    });
    fixture.write(&document);
    let snapshot =
        RoleIssuerRegistrySnapshot::load(&fixture.path, fixture.parent.as_path(), "agent:one")
            .unwrap();
    assert_eq!(
        snapshot.configured_roles().collect::<Vec<_>>(),
        ["observation", "decision"]
    );
    assert_eq!(snapshot.active_bindings().count(), 1);
    assert!(
        snapshot
            .issuer_for("issuer:one", /*key_epoch*/ 1, "observation")
            .unwrap()
            .is_active()
    );
    assert!(
        snapshot
            .issuer_for("issuer:one", /*key_epoch*/ 2, "decision")
            .unwrap()
            .is_revoked()
    );
    assert!(matches!(
        snapshot.issuer_for("issuer:one", /*key_epoch*/ 1, "decision"),
        Err(AuthBusAuthorityError::IssuerMissing)
    ));
    document["issuers"][1]["key_epoch"] = json!(1);
    fixture.write(&document);
    assert!(matches!(
        RoleIssuerRegistrySnapshot::load(&fixture.path, fixture.parent.as_path(), "agent:one"),
        Err(AuthBusAuthorityError::InvalidIssuerRegistry)
    ));
}

#[test]
fn verified_admission_rejects_a_durable_record_for_another_purpose() {
    let fixture = Fixture::new();
    let record = IssuerRecord {
        issuer_id: StableId::new("issuer:one").unwrap(),
        purpose: IssuerPurpose::Settlement,
        key_epoch: Generation::new(/*value*/ 1).unwrap(),
        verifying_key: fixture.key.verifying_key().into(),
        state: IssuerLifecycleState::Active,
        revision: 1,
    };
    let issuer = VerifiedIssuerHandle::from_record(&record).unwrap();
    let message = fixture.message();
    assert!(matches!(
        message.authenticate_verified(
            &issuer,
            message.claims.scope_digest,
            message.claims.payload_digest,
            /*now_ms*/ 1_000,
        ),
        Err(Error::IssuerMismatch)
    ));
}
