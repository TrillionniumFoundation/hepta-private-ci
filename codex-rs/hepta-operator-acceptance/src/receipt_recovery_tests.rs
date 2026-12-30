use std::fs::File;
use std::os::unix::fs::MetadataExt;
use std::path::PathBuf;

use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::challenge;
use super::evidence;
use super::operator;
use super::verified_signature;
use crate::AcceptanceError;
use crate::CLAIM_FILE;
use crate::RECEIPT_FILE;
use crate::durable::SidecarLock;
use crate::durable::canonical_json;
use crate::durable::lock_sidecar;
use crate::durable::recover_receipt_files_with_sync;
use crate::durable::sha256;
use crate::durable::write_new_with_parent_sync;
use crate::durable::write_private_new;
use crate::model::AcceptanceChallenge;
use crate::model::NonceClaim;
use crate::model::SealedAcceptance;
use crate::model::SignatureBinding;
use crate::receipt_store::persist_final_acceptance;
use crate::receipt_store::signature_binding;
use crate::receipt_store::validate_idempotent_replay;
use crate::receipt_store::validate_idempotent_replay_with_recovery;
use crate::test_support::private_tempdir;

struct ReplayFixture {
    _lock: SidecarLock,
    _temporary: TempDir,
    receipt_path: PathBuf,
    claim_path: PathBuf,
    challenge: AcceptanceChallenge,
    challenge_sha256: String,
    signature: SignatureBinding,
    sealed: SealedAcceptance,
}

impl ReplayFixture {
    fn new() -> Self {
        let temporary = private_tempdir("receipt recovery");
        let root = temporary.path().canonicalize().unwrap();
        let lock = lock_sidecar(&root).unwrap();
        let operator = operator();
        let challenge = challenge(&evidence(), &operator);
        let challenge_sha256 = sha256(&canonical_json(&challenge).unwrap());
        let verified = verified_signature("d");
        let receipt_path = root.join(RECEIPT_FILE);
        let claim_path = root.join(CLAIM_FILE);
        let sealed = persist_final_acceptance(
            &receipt_path,
            &claim_path,
            &challenge,
            &challenge_sha256,
            &operator,
            &verified,
            /*accepted_at_unix_seconds*/ 150,
        )
        .unwrap();
        Self {
            _lock: lock,
            _temporary: temporary,
            receipt_path,
            claim_path,
            challenge,
            challenge_sha256,
            signature: signature_binding(&operator, &verified),
            sealed,
        }
    }
}

#[test]
fn visible_receipt_after_parent_sync_failure_requires_recovery_barrier() {
    let fixture = ReplayFixture::new();
    let receipt_bytes = std::fs::read(&fixture.receipt_path).unwrap();
    let claim_bytes = std::fs::read(&fixture.claim_path).unwrap();
    std::fs::remove_file(&fixture.receipt_path).unwrap();
    let failed_write = write_new_with_parent_sync(&fixture.receipt_path, &receipt_bytes, |_| {
        Err(std::io::Error::other("publication parent sync failed"))
    });
    assert!(matches!(
        failed_write,
        Err(AcceptanceError::Io(error)) if error.to_string() == "publication parent sync failed"
    ));
    assert_eq!(std::fs::read(&fixture.receipt_path).unwrap(), receipt_bytes);

    let mut attempted = false;
    let failed_replay = validate_idempotent_replay_with_recovery(
        &fixture.receipt_path,
        &fixture.claim_path,
        &fixture.challenge,
        &fixture.challenge_sha256,
        &fixture.signature,
        |files| {
            recover_receipt_files_with_sync(files, |directory| {
                attempted = true;
                let fd = directory.metadata().unwrap();
                let path = std::fs::metadata(fixture.receipt_path.parent().unwrap()).unwrap();
                assert_eq!((fd.dev(), fd.ino()), (path.dev(), path.ino()));
                Err(std::io::Error::other("recovery parent sync failed"))
            })
        },
    );
    assert!(attempted);
    assert!(matches!(
        failed_replay,
        Err(AcceptanceError::Io(error)) if error.to_string() == "recovery parent sync failed"
    ));
    let sealed = validate_idempotent_replay(
        &fixture.receipt_path,
        &fixture.claim_path,
        &fixture.challenge,
        &fixture.challenge_sha256,
        &fixture.signature,
    )
    .unwrap();
    assert_eq!(sealed, fixture.sealed);
    assert_eq!(
        (
            std::fs::read(&fixture.receipt_path).unwrap(),
            std::fs::read(&fixture.claim_path).unwrap(),
        ),
        (receipt_bytes, claim_bytes),
    );
}

#[test]
fn conflicting_claim_never_attempts_recovery() {
    let fixture = ReplayFixture::new();
    let mut claim: NonceClaim =
        serde_json::from_slice(&std::fs::read(&fixture.claim_path).unwrap()).unwrap();
    claim.nonce = "2".repeat(64);
    std::fs::write(&fixture.claim_path, canonical_json(&claim).unwrap()).unwrap();
    let mut attempted = false;
    let result = validate_idempotent_replay_with_recovery(
        &fixture.receipt_path,
        &fixture.claim_path,
        &fixture.challenge,
        &fixture.challenge_sha256,
        &fixture.signature,
        |_| {
            attempted = true;
            Ok(())
        },
    );
    assert!(matches!(
        result,
        Err(AcceptanceError::Invalid(message))
            if message == "stored nonce claim conflicts with the exact replay"
    ));
    assert!(!attempted);
}

#[test]
fn recovery_rejects_bytes_changed_after_validation() {
    let fixture = ReplayFixture::new();
    let mut attempted = false;
    let result = validate_idempotent_replay_with_recovery(
        &fixture.receipt_path,
        &fixture.claim_path,
        &fixture.challenge,
        &fixture.challenge_sha256,
        &fixture.signature,
        |files| {
            std::fs::write(&fixture.claim_path, b"partial").unwrap();
            recover_receipt_files_with_sync(files, |directory| {
                attempted = true;
                directory.sync_all()
            })
        },
    );
    assert!(matches!(
        result,
        Err(AcceptanceError::Invalid(message))
            if message == "replayed sidecar differs from validated bytes"
    ));
    assert!(!attempted);
}

#[test]
fn recovery_rejects_replacement_during_directory_sync() {
    let fixture = ReplayFixture::new();
    let receipt_bytes = std::fs::read(&fixture.receipt_path).unwrap();
    let mut attempted = false;
    let result = validate_idempotent_replay_with_recovery(
        &fixture.receipt_path,
        &fixture.claim_path,
        &fixture.challenge,
        &fixture.challenge_sha256,
        &fixture.signature,
        |files| {
            recover_receipt_files_with_sync(files, |directory| {
                attempted = true;
                let old = fixture.receipt_path.with_extension("held-old");
                std::fs::rename(&fixture.receipt_path, old)?;
                write_private_new(&fixture.receipt_path, &receipt_bytes)
                    .map_err(std::io::Error::other)?;
                File::sync_all(directory)
            })
        },
    );
    assert!(attempted);
    assert!(matches!(
        result,
        Err(AcceptanceError::Invalid(message))
            if message == "replayed sidecar changed during recovery sync"
    ));
}
