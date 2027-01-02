use std::collections::BTreeSet;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::*;
use crate::AuthorityClock;
use crate::AuthorityFrontierStore;
use crate::AuthorityTrustError;
use crate::FinalUseGrant;
use crate::claim_final_use;
use crate::dispatch_final_use_with_witness;

struct Clock(AtomicU64);
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

// Test custody is a separate real file, not a claim of root deployment or
// power-loss durability. Production keeps its existing protected backend.
struct Frontier(Mutex<File>);
impl Frontier {
    fn write(file: &mut File, value: &FinalUseFrontier) -> std::io::Result<()> {
        file.seek(SeekFrom::Start(0))?;
        file.set_len(/*size*/ 0)?;
        file.write_all(&serde_json::to_vec(value)?)?;
        file.sync_all()
    }

    fn read(file: &mut File) -> std::io::Result<FinalUseFrontier> {
        file.seek(SeekFrom::Start(0))?;
        let mut bytes = Vec::new();
        file.read_to_end(&mut bytes)?;
        Ok(serde_json::from_slice(&bytes)?)
    }
}

impl AuthorityFrontierStore<FinalUseFrontier> for Frontier {
    fn load(&self, _owner_id: &str) -> Result<FinalUseFrontier, AuthorityTrustError> {
        let mut file = self
            .0
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        Self::read(&mut file).map_err(|_| AuthorityTrustError::Unavailable)
    }

    fn compare_and_set(
        &self,
        _owner_id: &str,
        expected: &FinalUseFrontier,
        next: &FinalUseFrontier,
    ) -> Result<(), AuthorityTrustError> {
        let mut file = self
            .0
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        if Self::read(&mut file).map_err(|_| AuthorityTrustError::Unavailable)? != *expected {
            return Err(AuthorityTrustError::Conflict);
        }
        Self::write(&mut file, next).map_err(|_| AuthorityTrustError::Unavailable)
    }
}

struct Fixture {
    directory: tempfile::TempDir,
    frontier: Arc<Frontier>,
    clock: Arc<Clock>,
    issuer: SigningKey,
    head: FinalUseRevocations,
    signed: SignedFinalUseGrant,
}

impl Fixture {
    fn new() -> Result<Self, FinalUseError> {
        let issuer = SigningKey::from_bytes(&[71; 32]);
        let head = FinalUseRevocations {
            authority_epoch: 4,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        };
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "retained-owner".into(),
            authority_epoch: 4,
            grant_id: "replace-task".into(),
            nonce: [72; 32],
            binding: FinalUseBinding {
                subject_id: "agent".into(),
                destination_id: "cell".into(),
                request_sha256: [73; 32],
                scope_sha256: [74; 32],
                payload_sha256: [75; 32],
            },
            not_before_unix_ms: 1_000,
            expires_at_unix_ms: 3_000,
        };
        let signed = SignedFinalUseGrant {
            signature: issuer.sign(&grant.signing_bytes()?).to_bytes().to_vec(),
            grant,
        };
        let directory = tempfile::tempdir().map_err(|_| FinalUseError::Unavailable)?;
        std::fs::set_permissions(
            directory.path(),
            std::fs::Permissions::from_mode(/*mode*/ 0o700),
        )
        .map_err(|_| FinalUseError::Unavailable)?;
        let mut file = tempfile::tempfile().map_err(|_| FinalUseError::Unavailable)?;
        Frontier::write(&mut file, &FinalUseFrontier::for_initial_head(&head)?)
            .map_err(|_| FinalUseError::Unavailable)?;
        Ok(Self {
            directory,
            frontier: Arc::new(Frontier(Mutex::new(file))),
            clock: Arc::new(Clock(AtomicU64::new(/*v*/ 2_000))),
            issuer,
            head,
            signed,
        })
    }

    fn open(&self) -> Result<FinalUseAuthority, FinalUseError> {
        FinalUseAuthority::open_state_dir_with_trust(
            self.directory.path(),
            "retained-owner".into(),
            self.issuer.verifying_key().to_bytes(),
            self.head.clone(),
            self.clock.clone(),
            self.frontier.clone(),
        )
    }

    fn enter(
        &self,
        authority: &FinalUseAuthority,
    ) -> Result<VerifiedUseTokenWitnessV1, FinalUseError> {
        let token = claim_final_use(authority, &self.signed, &self.signed.grant.binding)?;
        let ((), witness) =
            dispatch_final_use_with_witness(authority, token, &self.signed.grant.binding, |_| ())?;
        Ok(witness)
    }
}

#[test]
fn retained_entry_survives_grant_expiry_and_cold_owner_reopen_without_claiming_again() {
    let fixture = Fixture::new().unwrap();
    let authority = fixture.open().unwrap();
    let witness = fixture.enter(&authority).unwrap();
    let before = authority.current_external_frontier().unwrap();
    let claims = std::fs::read(fixture.directory.path().join("authority.claims")).unwrap();
    fixture.clock.0.store(/*val*/ 9_000, Ordering::SeqCst);
    assert_eq!(
        authority.verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness),
        Ok(fixture.head.clone())
    );
    assert_eq!(authority.current_external_frontier().unwrap(), before);
    drop(authority);
    let reopened = fixture.open().unwrap();
    assert_eq!(
        reopened.verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness),
        Ok(fixture.head.clone())
    );
    assert_eq!(
        std::fs::read(fixture.directory.path().join("authority.claims")).unwrap(),
        claims
    );
    assert_eq!(reopened.capacity().unwrap().used_nonces, 1);
    assert_eq!(
        claim_final_use(&reopened, &fixture.signed, &fixture.signed.grant.binding).unwrap_err(),
        FinalUseError::Expired
    );
}

#[test]
fn retained_entry_rejects_another_owner_unspent_nonce_and_changed_signature() {
    let fixture = Fixture::new().unwrap();
    let authority = fixture.open().unwrap();
    let witness = fixture.enter(&authority).unwrap();
    let other = Fixture::new().unwrap();
    assert_eq!(
        other.open().unwrap().verify_retained_use(
            &fixture.signed,
            &fixture.signed.grant.binding,
            &witness
        ),
        Err(FinalUseError::InvalidGrant)
    );
    let mut unsigned_nonce = fixture.signed.clone();
    unsigned_nonce.grant.nonce = [80; 32];
    unsigned_nonce.signature = fixture
        .issuer
        .sign(&unsigned_nonce.grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    assert_eq!(
        authority.verify_retained_use(&unsigned_nonce, &unsigned_nonce.grant.binding, &witness),
        Err(FinalUseError::InvalidGrant)
    );
    let mut bad_signature = fixture.signed;
    bad_signature.signature[0] ^= 1;
    assert_eq!(
        authority.verify_retained_use(&bad_signature, &bad_signature.grant.binding, &witness),
        Err(FinalUseError::InvalidSignature)
    );
    assert_eq!(authority.capacity().unwrap().used_nonces, 1);
}

#[test]
fn retained_classical_owner_rejects_a_resigned_pq_schema() {
    let fixture = Fixture::new().unwrap();
    let authority = fixture.open().unwrap();
    let witness = fixture.enter(&authority).unwrap();
    let before = authority.current_external_frontier().unwrap();
    let mut changed = fixture.signed.clone();
    changed.grant.schema_version = 2;
    changed.signature = fixture
        .issuer
        .sign(&changed.grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();

    assert_eq!(
        authority.verify_retained_use(&changed, &changed.grant.binding, &witness),
        Err(FinalUseError::InvalidGrant)
    );
    assert_eq!(authority.current_external_frontier().unwrap(), before);
    assert_eq!(authority.capacity().unwrap().used_nonces, 1);
}

#[test]
fn retained_witness_must_match_original_dispatch_binding_and_entry_window() {
    let fixture = Fixture::new().unwrap();
    let authority = fixture.open().unwrap();
    let witness = fixture.enter(&authority).unwrap();
    let mut changed = witness.clone();
    changed.boundary = VerifiedUseBoundaryV1::ConsumerEntry;
    assert_eq!(
        authority.verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &changed),
        Err(FinalUseError::BindingMismatch)
    );
    changed = witness.clone();
    changed.verified_at_unix_ms = fixture.signed.grant.expires_at_unix_ms;
    assert_eq!(
        authority.verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &changed),
        Err(FinalUseError::BindingMismatch)
    );
    let mut binding = fixture.signed.grant.binding.clone();
    binding.payload_sha256 = [90; 32];
    assert_eq!(
        authority.verify_retained_use(&fixture.signed, &binding, &witness),
        Err(FinalUseError::BindingMismatch)
    );
}

#[test]
fn actual_revocation_and_epoch_rollover_deny_retained_use() {
    let fixture = Fixture::new().unwrap();
    let authority = fixture.open().unwrap();
    let witness = fixture.enter(&authority).unwrap();
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 4,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([fixture.signed.grant.grant_id.clone()]),
        })
        .unwrap();
    assert_eq!(
        authority.verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness),
        Err(FinalUseError::Revoked)
    );
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 5,
            revision: 3,
            revoked_grant_ids: BTreeSet::new(),
        })
        .unwrap();
    assert_eq!(
        authority.verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness),
        Err(FinalUseError::EpochMismatch)
    );
}

#[test]
fn independent_frontier_rollback_fences_readers_and_all_owner_clones() {
    let fixture = Fixture::new().unwrap();
    let authority = fixture.open().unwrap();
    let before = authority.current_external_frontier().unwrap();
    let witness = fixture.enter(&authority).unwrap();
    let clone = authority.clone();
    let after = authority.current_external_frontier().unwrap();
    Frontier::write(&mut fixture.frontier.0.lock().unwrap(), &before).unwrap();
    assert_eq!(
        authority.verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness),
        Err(FinalUseError::AntiRollbackViolation)
    );
    Frontier::write(&mut fixture.frontier.0.lock().unwrap(), &after).unwrap();
    assert_eq!(
        clone.current_external_frontier(),
        Err(FinalUseError::Unavailable)
    );
}

#[test]
fn compatibility_owner_cannot_substitute_for_external_frontier_custody() {
    let fixture = Fixture::new().unwrap();
    let authority = FinalUseAuthority::open_state_dir_with_clock(
        fixture.directory.path(),
        "retained-owner".into(),
        fixture.issuer.verifying_key().to_bytes(),
        fixture.head.clone(),
        fixture.clock.clone(),
    )
    .unwrap();
    let witness = fixture.enter(&authority).unwrap();
    assert_eq!(
        authority.current_external_frontier(),
        Err(FinalUseError::InvalidTrust)
    );
    assert_eq!(
        authority.verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness),
        Err(FinalUseError::InvalidTrust)
    );
}

#[test]
fn retained_classical_owner_rejects_pq_schema_with_a_classical_signature()
-> Result<(), FinalUseError> {
    let fixture = Fixture::new()?;
    let authority = fixture.open()?;
    let witness = fixture.enter(&authority)?;
    let before = authority.current_external_frontier()?;
    let mut wrong_profile = fixture.signed.clone();
    wrong_profile.grant.schema_version = 2;
    wrong_profile.signature = fixture
        .issuer
        .sign(&wrong_profile.grant.signing_bytes()?)
        .to_bytes()
        .to_vec();
    assert_eq!(
        authority.verify_retained_use(&wrong_profile, &wrong_profile.grant.binding, &witness,),
        Err(FinalUseError::InvalidGrant),
    );
    assert_eq!(authority.current_external_frontier()?, before);
    assert_eq!(authority.capacity()?.used_nonces, 1);
    Ok(())
}

#[test]
fn scoped_retained_signature_keeps_entry_window_revocation_and_epoch_checks() {
    let fixture = Fixture::new().unwrap();
    let authority = fixture.open().unwrap();
    let witness = fixture.enter(&authority).unwrap();
    assert_eq!(signature_scope::verifications(), None);
    authority.with_retained_use_signature_scope(|| {
        assert_eq!(signature_scope::verifications(), Some(0));
        for _ in 0..2 {
            assert_eq!(
                authority.verify_retained_use(
                    &fixture.signed,
                    &fixture.signed.grant.binding,
                    &witness,
                ),
                Ok(fixture.head.clone()),
            );
        }
        assert_eq!(signature_scope::verifications(), Some(1));
        let mut expired_entry = witness.clone();
        expired_entry.verified_at_unix_ms = fixture.signed.grant.expires_at_unix_ms;
        assert_eq!(
            authority.verify_retained_use(
                &fixture.signed,
                &fixture.signed.grant.binding,
                &expired_entry,
            ),
            Err(FinalUseError::BindingMismatch),
        );
        fixture.clock.0.store(/*val*/ 9_000, Ordering::SeqCst);
        // Old completed history is readable; an expired grant cannot re-enter.
        assert_eq!(
            authority
                .verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness,),
            Ok(fixture.head.clone()),
        );
        assert_eq!(
            claim_final_use(&authority, &fixture.signed, &fixture.signed.grant.binding)
                .unwrap_err(),
            FinalUseError::Expired,
        );
        authority
            .update_revocations(FinalUseRevocations {
                authority_epoch: 4,
                revision: 2,
                revoked_grant_ids: BTreeSet::from([fixture.signed.grant.grant_id.clone()]),
            })
            .unwrap();
        assert_eq!(
            authority
                .verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness,),
            Err(FinalUseError::Revoked),
        );
        authority
            .update_revocations(FinalUseRevocations {
                authority_epoch: 5,
                revision: 3,
                revoked_grant_ids: BTreeSet::new(),
            })
            .unwrap();
        assert_eq!(
            authority
                .verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness,),
            Err(FinalUseError::EpochMismatch),
        );
        assert_eq!(signature_scope::verifications(), Some(1));
    });
    assert_eq!(signature_scope::verifications(), None);
}

#[test]
fn scoped_retained_signature_cannot_cross_owners_or_changed_signed_inputs() {
    let fixture = Fixture::new().unwrap();
    let authority = fixture.open().unwrap();
    let witness = fixture.enter(&authority).unwrap();
    let mut other = Fixture::new().unwrap();
    other.issuer = SigningKey::from_bytes(&[81; 32]);
    other.signed.signature = other
        .issuer
        .sign(&other.signed.grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    let other_authority = other.open().unwrap();
    let other_witness = other.enter(&other_authority).unwrap();
    authority.with_retained_use_signature_scope(|| {
        assert_eq!(
            authority
                .verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness,),
            Ok(fixture.head.clone()),
        );
        // Same public grant fields and a real spent nonce cannot transfer a
        // positive signature result to another original authority/key.
        assert_eq!(
            other_authority.verify_retained_use(
                &fixture.signed,
                &fixture.signed.grant.binding,
                &other_witness,
            ),
            Err(FinalUseError::InvalidSignature),
        );
        let mut changed = fixture.signed.clone();
        changed.signature[0] ^= 1;
        assert_eq!(
            authority.verify_retained_use(&changed, &changed.grant.binding, &witness),
            Err(FinalUseError::InvalidSignature),
        );
        changed = fixture.signed.clone();
        changed.grant.nonce = [80; 32];
        changed.signature = fixture
            .issuer
            .sign(&changed.grant.signing_bytes().unwrap())
            .to_bytes()
            .to_vec();
        assert_eq!(
            authority.verify_retained_use(&changed, &changed.grant.binding, &witness),
            Err(FinalUseError::InvalidGrant),
        );
        let mut binding = fixture.signed.grant.binding.clone();
        binding.payload_sha256 = [90; 32];
        assert_eq!(
            authority.verify_retained_use(&fixture.signed, &binding, &witness),
            Err(FinalUseError::BindingMismatch),
        );
        assert_eq!(authority.capacity().unwrap().used_nonces, 1);
        assert_eq!(other_authority.capacity().unwrap().used_nonces, 1);
    });
}

#[test]
fn scoped_retained_signature_keeps_physical_frontier_and_permanent_failure_fence() {
    let fixture = Fixture::new().unwrap();
    let authority = fixture.open().unwrap();
    let before = authority.current_external_frontier().unwrap();
    let witness = fixture.enter(&authority).unwrap();
    let after = authority.current_external_frontier().unwrap();
    let clone = authority.clone();
    authority.with_retained_use_signature_scope(|| {
        assert_eq!(
            authority
                .verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness,),
            Ok(fixture.head.clone()),
        );
        Frontier::write(&mut fixture.frontier.0.lock().unwrap(), &before).unwrap();
        assert_eq!(
            clone.verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness,),
            Err(FinalUseError::AntiRollbackViolation),
        );
        Frontier::write(&mut fixture.frontier.0.lock().unwrap(), &after).unwrap();
        assert_eq!(
            authority
                .verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness,),
            Err(FinalUseError::Unavailable),
        );
        assert_eq!(signature_scope::verifications(), Some(1));
    });
}

#[test]
fn scoped_retained_signature_restores_nested_unwind_and_never_crosses_threads_or_calls() {
    let fixture = Fixture::new().unwrap();
    let authority = fixture.open().unwrap();
    let witness = fixture.enter(&authority).unwrap();
    let other = Fixture::new().unwrap();
    let other_authority = other.open().unwrap();
    let other_witness = other.enter(&other_authority).unwrap();
    authority.with_retained_use_signature_scope(|| {
        authority
            .verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness)
            .unwrap();
        assert_eq!(signature_scope::verifications(), Some(1));
        let unwind = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            other_authority.with_retained_use_signature_scope(|| {
                assert_eq!(signature_scope::verifications(), Some(0));
                other_authority
                    .verify_retained_use(&other.signed, &other.signed.grant.binding, &other_witness)
                    .unwrap();
                assert_eq!(signature_scope::verifications(), Some(1));
                panic!("controlled nested scope unwind");
            });
        }));
        assert!(unwind.is_err());
        assert_eq!(signature_scope::verifications(), Some(1));
        authority
            .verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness)
            .unwrap();
        assert_eq!(signature_scope::verifications(), Some(1));
        std::thread::scope(|threads| {
            threads
                .spawn(|| {
                    assert_eq!(signature_scope::verifications(), None);
                    authority
                        .verify_retained_use(
                            &fixture.signed,
                            &fixture.signed.grant.binding,
                            &witness,
                        )
                        .unwrap();
                    assert_eq!(signature_scope::verifications(), None);
                })
                .join()
                .unwrap();
        });
        assert_eq!(signature_scope::verifications(), Some(1));
    });
    assert_eq!(signature_scope::verifications(), None);
    authority.with_retained_use_signature_scope(|| {
        assert_eq!(signature_scope::verifications(), Some(0));
        authority
            .verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness)
            .unwrap();
        assert_eq!(signature_scope::verifications(), Some(1));
    });
    assert_eq!(signature_scope::verifications(), None);
}
