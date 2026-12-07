//! Native signature and real nonce-file controls. The injected clock/frontier
//! are deterministic test owners, not an independent deployment qualification.

use codex_hepta_contracts::*;
use ml_dsa::KeyExport;
use ml_dsa::KeyInit;
use ml_dsa::Keypair;
use ml_dsa::MlDsa65;
use ml_dsa::SignatureEncoding as _;
use ml_dsa::Signer;
use ml_dsa::SigningKey;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

#[derive(Debug)]
struct Clock(AtomicU64);
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

#[derive(Debug)]
struct Frontier {
    current: Mutex<FinalUseFrontier>,
    clock: Arc<Clock>,
    advance_time: AtomicU64,
}
impl AuthorityFrontierStore<FinalUseFrontier> for Frontier {
    fn load(&self, _owner: &str) -> Result<FinalUseFrontier, AuthorityTrustError> {
        Ok(*self.current.lock().unwrap())
    }
    fn compare_and_set(
        &self,
        _owner: &str,
        expected: &FinalUseFrontier,
        next: &FinalUseFrontier,
    ) -> Result<(), AuthorityTrustError> {
        let mut current = self.current.lock().unwrap();
        if *current != *expected {
            return Err(AuthorityTrustError::Conflict);
        }
        *current = *next;
        let time = self.advance_time.load(Ordering::SeqCst);
        if time != 0 {
            self.clock.0.fetch_max(time, Ordering::SeqCst);
        }
        Ok(())
    }
}

struct Fixture {
    directory: tempfile::TempDir,
    issuer: SigningKey<MlDsa65>,
    trust: Vec<MlDsa65FinalUseIssuerTrustKeyV1>,
    clock: Arc<Clock>,
    frontier: Arc<Frontier>,
    head: FinalUseRevocations,
}
impl Fixture {
    fn new() -> Self {
        let issuer = SigningKey::<MlDsa65>::new_from_slice(&[41; 32]).unwrap();
        let trust = vec![MlDsa65FinalUseIssuerTrustKeyV1 {
            key_id: "issuer-generation-one".into(),
            public_key: issuer.verifying_key().to_bytes().to_vec(),
            not_before_authority_epoch: 7,
            not_after_authority_epoch: 8,
        }];
        let head = FinalUseRevocations {
            authority_epoch: 7,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        };
        let clock = Arc::new(Clock(AtomicU64::new(1000)));
        let frontier = Arc::new(Frontier {
            current: Mutex::new(FinalUseFrontier::for_initial_head(&head).unwrap()),
            clock: Arc::clone(&clock),
            advance_time: AtomicU64::new(0),
        });
        Self {
            directory: tempfile::tempdir().unwrap(),
            issuer,
            trust,
            clock,
            frontier,
            head,
        }
    }
    fn open(&self) -> Result<FinalUseAuthority, FinalUseError> {
        FinalUseAuthority::open_state_dir_with_ml_dsa65_issuer_keys(
            &self.directory.path().join("authority"),
            "original-issuer".into(),
            self.trust.clone(),
            self.head.clone(),
            self.clock.clone(),
            self.frontier.clone(),
        )
    }
    fn unsigned(&self) -> FinalUseGrant {
        FinalUseGrant {
            schema_version: 1,
            signer_id: "original-issuer".into(),
            authority_epoch: 7,
            grant_id: "one-real-dispatch".into(),
            nonce: [23; 32],
            binding: FinalUseBinding {
                subject_id: "agent-owner".into(),
                destination_id: "task-destination".into(),
                request_sha256: [1; 32],
                scope_sha256: [2; 32],
                payload_sha256: [3; 32],
            },
            not_before_unix_ms: 500,
            expires_at_unix_ms: 2000,
        }
    }
    fn sign(&self, grant: FinalUseGrant) -> SignedMlDsa65FinalUseGrantV1 {
        let signature = self
            .issuer
            .sign(&grant.ml_dsa65_signing_bytes_v1().unwrap())
            .to_bytes()
            .to_vec();
        SignedMlDsa65FinalUseGrantV1 { grant, signature }
    }
}

#[test]
fn ml_dsa_claim_dispatch_and_real_nonce_journal_survive_owner_reopen() {
    let f = Fixture::new();
    let owner = f.open().unwrap();
    let signed = f.sign(f.unsigned());
    let token = owner
        .claim_ml_dsa65(&signed, &signed.grant.binding)
        .unwrap();
    let effect = f.directory.path().join("actual-effect");
    let result = owner.with_verified_effect(token, &signed.grant.binding, || {
        std::fs::write(&effect, b"one dispatch")
    });
    result.unwrap().unwrap();
    assert_eq!(std::fs::read(&effect).unwrap(), b"one dispatch");
    assert_eq!(
        owner
            .claim_ml_dsa65(&signed, &signed.grant.binding)
            .unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
    drop(owner);
    let reopened = f.open().unwrap();
    assert_eq!(
        reopened
            .claim_ml_dsa65(&signed, &signed.grant.binding)
            .unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
}

#[test]
fn invalid_signatures_and_wrong_domain_do_not_spend_the_original_nonce() {
    let f = Fixture::new();
    let owner = f.open().unwrap();
    let signed = f.sign(f.unsigned());
    let initial = owner.frontier().unwrap();
    let attacker = SigningKey::<MlDsa65>::new_from_slice(&[42; 32]).unwrap();
    let mut variants = vec![vec![0; 64], vec![0; 3308], vec![0; 3310]];
    let mut corrupt = signed.signature.clone();
    corrupt[0] ^= 1;
    variants.push(corrupt);
    variants.push(
        attacker
            .sign(&signed.grant.ml_dsa65_signing_bytes_v1().unwrap())
            .to_bytes()
            .to_vec(),
    );
    variants.push(
        f.issuer
            .sign(&signed.grant.signing_bytes().unwrap())
            .to_bytes()
            .to_vec(),
    );
    for signature in variants {
        let forged = SignedMlDsa65FinalUseGrantV1 {
            grant: signed.grant.clone(),
            signature,
        };
        assert_eq!(
            owner
                .claim_ml_dsa65(&forged, &forged.grant.binding)
                .unwrap_err(),
            FinalUseError::InvalidSignature
        );
        assert_eq!(owner.frontier().unwrap(), initial);
    }
    let mut substituted = signed.clone();
    substituted.grant.binding.payload_sha256 = [9; 32];
    assert_eq!(
        owner
            .claim_ml_dsa65(&substituted, &substituted.grant.binding)
            .unwrap_err(),
        FinalUseError::InvalidSignature
    );
    owner
        .claim_ml_dsa65(&signed, &signed.grant.binding)
        .unwrap();
}

#[test]
fn selected_algorithm_and_durable_namespace_cannot_downgrade() {
    let f = Fixture::new();
    let owner = f.open().unwrap();
    let signed = f.sign(f.unsigned());
    let classical_key = ed25519_dalek::SigningKey::from_bytes(&[9; 32]);
    let old_grant = SignedFinalUseGrant {
        grant: signed.grant.clone(),
        signature: ed25519_dalek::Signer::sign(
            &classical_key,
            &signed.grant.signing_bytes().unwrap(),
        )
        .to_bytes()
        .to_vec(),
    };
    assert_eq!(
        owner
            .claim(&old_grant, &old_grant.grant.binding)
            .unwrap_err(),
        FinalUseError::InvalidTrust
    );
    drop(owner);
    assert_eq!(
        FinalUseAuthority::open_state_dir_with_trust(
            &f.directory.path().join("authority"),
            "original-issuer".into(),
            classical_key.verifying_key().to_bytes(),
            f.head.clone(),
            f.clock.clone(),
            f.frontier.clone(),
        )
        .unwrap_err(),
        FinalUseError::InvalidTrust
    );
    let other_dir = tempfile::tempdir().unwrap();
    let legacy = FinalUseAuthority::open_state_dir_with_clock(
        &other_dir.path().join("authority"),
        "original-issuer".into(),
        classical_key.verifying_key().to_bytes(),
        f.head.clone(),
        f.clock.clone(),
    )
    .unwrap();
    assert_eq!(
        legacy
            .claim_ml_dsa65(&signed, &signed.grant.binding)
            .unwrap_err(),
        FinalUseError::InvalidTrust
    );
    drop(legacy);
    assert_eq!(
        FinalUseAuthority::open_state_dir_with_ml_dsa65_issuer_keys(
            &other_dir.path().join("authority"),
            "original-issuer".into(),
            f.trust.clone(),
            f.head.clone(),
            f.clock.clone(),
            f.frontier.clone(),
        )
        .unwrap_err(),
        FinalUseError::InvalidTrust
    );
    f.open().unwrap();
}

#[test]
fn original_revocation_and_dispatch_fences_apply_to_ml_dsa_tokens() {
    let mut f = Fixture::new();
    let owner = f.open().unwrap();
    let signed = f.sign(f.unsigned());
    let token = owner
        .claim_ml_dsa65(&signed, &signed.grant.binding)
        .unwrap();
    f.head.revision += 1;
    f.head
        .revoked_grant_ids
        .insert(signed.grant.grant_id.clone());
    owner.update_revocations(f.head.clone()).unwrap();
    let mut called = false;
    assert_eq!(
        owner.with_verified_effect(token, &signed.grant.binding, || called = true),
        Err(FinalUseError::Revoked)
    );
    assert!(!called);
    assert_eq!(
        owner
            .claim_ml_dsa65(&signed, &signed.grant.binding)
            .unwrap_err(),
        FinalUseError::Revoked
    );
    f.head.authority_epoch = 8;
    f.head.revision += 1;
    f.head.revoked_grant_ids.clear();
    owner.update_revocations(f.head.clone()).unwrap();
    let mut next = f.unsigned();
    next.authority_epoch = 8;
    let next = f.sign(next);
    let token = owner.claim_ml_dsa65(&next, &next.grant.binding).unwrap();
    let mut update = f.head.clone();
    update.revision += 1;
    assert_eq!(
        owner.with_verified_effect(token, &next.grant.binding, || owner
            .update_revocations(update)),
        Ok(Err(FinalUseError::DispatchInProgress))
    );
}

#[test]
fn complete_key_ring_pins_and_epoch_windows_are_enforced() {
    let mut f = Fixture::new();
    let owner = f.open().unwrap();
    let mut outside = f.unsigned();
    outside.authority_epoch = 9;
    let signed = f.sign(outside);
    assert_eq!(
        owner
            .claim_ml_dsa65(&signed, &signed.grant.binding)
            .unwrap_err(),
        FinalUseError::InvalidSignature
    );
    drop(owner);
    f.trust[0].not_after_authority_epoch = 9;
    assert_eq!(f.open().unwrap_err(), FinalUseError::InvalidTrust);
    f.trust[0].not_after_authority_epoch = 8;
    let mut duplicate = f.trust[0].clone();
    duplicate.key_id = "different-label-same-key".into();
    f.trust.push(duplicate);
    assert_eq!(f.open().unwrap_err(), FinalUseError::InvalidTrust);
    f.trust.pop();
    f.open().unwrap();
}

#[test]
fn expiry_during_external_persistence_keeps_nonce_consumed() {
    let f = Fixture::new();
    let owner = f.open().unwrap();
    let signed = f.sign(f.unsigned());
    f.frontier.advance_time.store(3000, Ordering::SeqCst);
    assert_eq!(
        owner
            .claim_ml_dsa65(&signed, &signed.grant.binding)
            .unwrap_err(),
        FinalUseError::Expired
    );
    let mut renewed = signed.grant;
    renewed.grant_id = "new-grant-same-consumed-nonce".into();
    renewed.not_before_unix_ms = 2500;
    renewed.expires_at_unix_ms = 4000;
    let renewed = f.sign(renewed);
    assert_eq!(
        owner
            .claim_ml_dsa65(&renewed, &renewed.grant.binding)
            .unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
    drop(owner);
    assert_eq!(
        f.open()
            .unwrap()
            .claim_ml_dsa65(&renewed, &renewed.grant.binding)
            .unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
}

// A separate implementation on the ROG host produced this public fixture.
// No private key is retained, and this does not claim FIPS module validation.
#[test]
fn openssl_35_signature_is_accepted_by_the_real_owner() {
    fn decode_hex(value: &str) -> Vec<u8> {
        assert_eq!(value.len() % 2, 0);
        value
            .as_bytes()
            .chunks_exact(2)
            .map(|pair| {
                let high = (pair[0] as char).to_digit(16).unwrap();
                let low = (pair[1] as char).to_digit(16).unwrap();
                ((high << 4) | low) as u8
            })
            .collect()
    }
    let vector: serde_json::Value =
        serde_json::from_str(include_str!("../fixtures/final_use_mldsa65_openssl35.json")).unwrap();
    assert_eq!(
        vector["schema"],
        "hepta-final-use-mldsa65-openssl-interop-v1"
    );
    let mut f = Fixture::new();
    let grant: FinalUseGrant = serde_json::from_value(vector["grant"].clone()).unwrap();
    assert_eq!(grant, f.unsigned());
    assert_eq!(
        grant.ml_dsa65_signing_bytes_v1().unwrap(),
        decode_hex(vector["message_hex"].as_str().unwrap())
    );
    f.trust[0].public_key = decode_hex(vector["public_key_hex"].as_str().unwrap());
    let owner = f.open().unwrap();
    let signed = SignedMlDsa65FinalUseGrantV1 {
        grant,
        signature: decode_hex(vector["signature_hex"].as_str().unwrap()),
    };
    let mut corrupt = signed.clone();
    corrupt.signature[0] ^= 1;
    assert_eq!(
        owner
            .claim_ml_dsa65(&corrupt, &corrupt.grant.binding)
            .unwrap_err(),
        FinalUseError::InvalidSignature
    );
    let token = owner
        .claim_ml_dsa65(&signed, &signed.grant.binding)
        .unwrap();
    let effect = f.directory.path().join("openssl-authorized-effect");
    owner
        .with_verified_effect(token, &signed.grant.binding, || {
            std::fs::write(&effect, b"independent issuer")
        })
        .unwrap()
        .unwrap();
    assert_eq!(std::fs::read(&effect).unwrap(), b"independent issuer");
}
