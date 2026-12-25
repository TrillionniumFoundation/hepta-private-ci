use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseControlError;
use codex_hepta_contracts::FinalUseControlProfileV1;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::FinalUseFrontier;
use codex_hepta_contracts::FinalUseIssuerTrustKey;
use codex_hepta_contracts::FinalUseRevocationFeedVerifier;
use codex_hepta_contracts::FinalUseRevocationUpdate;
use codex_hepta_contracts::FinalUseTrustKey;
use codex_hepta_contracts::SignedFinalUseRevocationUpdate;
use pretty_assertions::assert_eq;

use super::*;
use crate::NduCurrentProjectionV1;
use crate::NduProjectionReadRequestV1;

struct Clock(AtomicU64);
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        match self.0.load(Ordering::SeqCst) {
            0 => Err(AuthorityTrustError::Unavailable),
            now => Ok(now),
        }
    }
}

fn feed(now: u64, epoch: u64, revision: u64, revoked: &[&str]) -> SignedFinalUseRevocationUpdate {
    let update = FinalUseRevocationUpdate::new(
        "ndu-feed".into(),
        FinalUseRevocations {
            authority_epoch: epoch,
            revision,
            revoked_grant_ids: revoked.iter().map(|id| (*id).to_owned()).collect(),
        },
        now - 1_000,
        now + 120_000,
    );
    let signature = SigningKey::from_bytes(&[92; 32])
        .sign(&must(update.signing_bytes()))
        .to_bytes()
        .to_vec();
    SignedFinalUseRevocationUpdate { update, signature }
}

fn current_fixture() -> (Fixture, Arc<Clock>) {
    let mut fixture = fixture();
    for label in ["first", "second"] {
        let mutation = append_mutation(label);
        let signed = fixture.sign(&mutation, label);
        must(fixture.owner.apply_mutation(&signed, mutation));
    }
    select(&mut fixture, "first", "select-first");
    let now = must(SystemTime::now().duration_since(UNIX_EPOCH)).as_millis() as u64;
    let clock = Arc::new(Clock(AtomicU64::new(now)));
    let verifier = must(FinalUseRevocationFeedVerifier::new(
        "ndu-feed".into(),
        SigningKey::from_bytes(&[92; 32]).verifying_key().to_bytes(),
    ));
    fixture.owner = fixture.owner.with_current_reads(verifier, clock.clone());
    (fixture, clock)
}

fn select(fixture: &mut Fixture, label: &str, operation: &str) {
    let mutation = NduOwnerMutationV1::SelectProjection {
        identity_digest: digest(operation),
        objective_digest: digest("objective"),
        subject_digest: digest("subject"),
        projection_digest: digest(&format!("{label}-projection")),
    };
    let signed = fixture.sign(&mutation, operation);
    must(fixture.owner.apply_mutation(&signed, mutation));
}

fn request(label: &str) -> NduProjectionReadRequestV1 {
    NduProjectionReadRequestV1 {
        request_id: digest(label),
        objective_digest: digest("objective"),
        subject_digest: digest("subject"),
    }
}

fn read(fixture: &mut Fixture, label: &str) -> NduCurrentProjectionV1 {
    let request = request(label);
    let binding = must(fixture.owner.current_projection_binding(&request));
    let signed = fixture.sign_binding(binding, label);
    must(fixture.owner.read_current_projection(&request, &signed))
}

#[test]
fn current_read_requires_local_authenticated_feed_and_exact_single_use_grant() {
    let plain = fixture();
    assert!(
        plain
            .owner
            .current_projection_binding(&request("plain"))
            .is_err()
    );
    let (mut fixture, clock) = current_fixture();
    assert!(
        fixture
            .owner
            .current_projection_binding(&request("missing-feed"))
            .is_err()
    );
    let now = clock.0.load(Ordering::SeqCst);
    let signed_feed = feed(now, /*epoch*/ 1, /*revision*/ 2, &[]);
    let mut forged = signed_feed.clone();
    forged.signature[0] ^= 1;
    assert!(fixture.owner.apply_read_revocation_update(&forged).is_err());
    assert!(
        fixture
            .owner
            .current_projection_binding(&request("forged-feed"))
            .is_err()
    );
    must(fixture.owner.apply_read_revocation_update(&signed_feed));
    let requested = request("read-first");
    let binding = must(fixture.owner.current_projection_binding(&requested));
    let signed = fixture.sign_binding(binding, "read-first");
    assert!(matches!(
        fixture
            .owner
            .read_current_projection(&request("wrong-request"), &signed),
        Err(NduOwnerError::Authority(FinalUseError::BindingMismatch))
    ));
    let proof = must(fixture.owner.read_current_projection(&requested, &signed));
    let before = must(fixture.authority.frontier());
    for _ in 0..3 {
        must(fixture.owner.revalidate_current_projection(&proof));
    }
    assert_eq!(must(fixture.authority.frontier()), before);
    assert_eq!(proof.request(), &requested);
    assert!(matches!(
        fixture.owner.read_current_projection(&requested, &signed),
        Err(NduOwnerError::Authority(FinalUseError::AlreadyClaimed))
    ));
    let another = read(&mut fixture, "read-second");
    assert_eq!(proof.digest(), another.digest());
}

#[test]
fn selection_aba_and_revocation_invalidate_same_payload_proof() {
    let (mut fixture, clock) = current_fixture();
    must(fixture.owner.apply_read_revocation_update(&feed(
        clock.0.load(Ordering::SeqCst),
        /*epoch*/ 1,
        /*revision*/ 2,
        &[],
    )));
    let proof = read(&mut fixture, "before-aba");
    select(&mut fixture, "second", "select-second");
    select(&mut fixture, "first", "select-first-again");
    let later = read(&mut fixture, "after-aba");
    assert_eq!(proof.projection_digest(), later.projection_digest());
    assert!(later.selection_sequence() > proof.selection_sequence());
    assert!(later.journal_sequence() > proof.journal_sequence());
    assert!(fixture.owner.revalidate_current_projection(&proof).is_err());
    must(fixture.owner.revalidate_current_projection(&later));
    let mutation = NduOwnerMutationV1::RevokeProjection {
        identity_digest: digest("revoke-first"),
        objective_digest: digest("objective"),
        subject_digest: digest("subject"),
        projection_digest: later.projection_digest(),
    };
    let signed = fixture.sign(&mutation, "revoke-first");
    must(fixture.owner.apply_mutation(&signed, mutation));
    assert!(fixture.owner.revalidate_current_projection(&later).is_err());
}

#[test]
fn refreshed_feed_revoked_grant_and_epoch_change_fence_old_proofs() {
    let (mut fixture, clock) = current_fixture();
    let now = clock.0.load(Ordering::SeqCst);
    must(fixture.owner.apply_read_revocation_update(&feed(
        now,
        /*epoch*/ 1,
        /*revision*/ 2,
        &[],
    )));
    let old = read(&mut fixture, "old-read");
    must(fixture.owner.apply_read_revocation_update(&feed(
        now,
        /*epoch*/ 1,
        /*revision*/ 3,
        &[],
    )));
    assert!(fixture.owner.revalidate_current_projection(&old).is_err());
    let revoked = read(&mut fixture, "revoked-read");
    must(fixture.owner.apply_read_revocation_update(&feed(
        now,
        /*epoch*/ 1,
        /*revision*/ 4,
        &["revoked-read"],
    )));
    assert!(matches!(
        fixture.owner.revalidate_current_projection(&revoked),
        Err(NduOwnerError::Authority(FinalUseError::Revoked))
    ));
    must(fixture.owner.apply_read_revocation_update(&feed(
        now,
        /*epoch*/ 2,
        /*revision*/ 5,
        &[],
    )));
    assert!(matches!(
        fixture.owner.revalidate_current_projection(&revoked),
        Err(NduOwnerError::Authority(FinalUseError::EpochMismatch))
    ));
}

#[test]
fn grant_expiry_feed_expiry_clock_failure_and_other_owner_refuse() {
    let (mut fixture, clock) = current_fixture();
    let now = clock.0.load(Ordering::SeqCst);
    must(fixture.owner.apply_read_revocation_update(&feed(
        now,
        /*epoch*/ 1,
        /*revision*/ 2,
        &[],
    )));
    let proof = read(&mut fixture, "timed-read");
    clock.0.store(now - 1, Ordering::SeqCst);
    assert!(matches!(
        fixture.owner.revalidate_current_projection(&proof),
        Err(NduOwnerError::Authority(FinalUseError::NotYetValid))
    ));
    clock.0.store(now + 61_000, Ordering::SeqCst);
    assert!(matches!(
        fixture.owner.revalidate_current_projection(&proof),
        Err(NduOwnerError::Authority(FinalUseError::Expired))
    ));
    clock.0.store(now + 120_000, Ordering::SeqCst);
    assert!(matches!(
        fixture.owner.revalidate_current_projection(&proof),
        Err(NduOwnerError::InvalidContext(
            "authenticated revocation feed stale"
        ))
    ));
    clock.0.store(/*val*/ 0, Ordering::SeqCst);
    assert!(matches!(
        fixture.owner.revalidate_current_projection(&proof),
        Err(NduOwnerError::Authority(FinalUseError::Unavailable))
    ));
    clock.0.store(now, Ordering::SeqCst);
    let (other, _) = current_fixture();
    assert!(matches!(
        other.owner.revalidate_current_projection(&proof),
        Err(NduOwnerError::InvalidContext("current projection owner"))
    ));
    must(fixture.owner.revalidate_current_projection(&proof));
}

#[test]
fn authenticated_current_read_revalidates_without_claiming_another_nonce() {
    let (mut fixture, clock) = current_fixture();
    let signed_feed = feed(
        clock.0.load(Ordering::SeqCst),
        /*epoch*/ 1,
        /*revision*/ 2,
        &[],
    );
    must(fixture.owner.apply_read_revocation_update(&signed_feed));
    let requested = request("positive-current-read");
    let binding = must(fixture.owner.current_projection_binding(&requested));
    let signed = fixture.sign_binding(binding.clone(), "positive-current-read");
    let before = must(fixture.authority.capacity());
    let proof = must(fixture.owner.read_current_projection(&requested, &signed));
    let after = codex_hepta_contracts::FinalUseCapacity {
        used_nonces: before.used_nonces + 1,
        ..before
    };
    assert_eq!(must(fixture.authority.capacity()), after);
    assert_eq!(proof.request(), &requested);
    assert_eq!(proof.projection_digest(), digest("first-projection"));
    assert_eq!(proof.selection_sequence(), 3);
    assert_eq!(proof.journal_sequence(), 3);
    assert_eq!(proof.digest().as_array(), &binding.payload_sha256);

    let frontier = must(fixture.authority.frontier());
    for _ in 0..3 {
        must(fixture.owner.revalidate_current_projection(&proof));
        assert_eq!(must(fixture.authority.capacity()), after);
        assert_eq!(must(fixture.authority.frontier()), frontier);
        assert_eq!(
            must(fixture.owner.current_projection_binding(&requested)),
            binding
        );
    }
}

struct MemoryFrontier(Mutex<FinalUseFrontier>);

impl AuthorityFrontierStore<FinalUseFrontier> for MemoryFrontier {
    fn load(&self, _owner_id: &str) -> Result<FinalUseFrontier, AuthorityTrustError> {
        self.0
            .lock()
            .map(|frontier| *frontier)
            .map_err(|_| AuthorityTrustError::Unavailable)
    }

    fn compare_and_set(
        &self,
        _owner_id: &str,
        expected: &FinalUseFrontier,
        next: &FinalUseFrontier,
    ) -> Result<(), AuthorityTrustError> {
        let mut current = self
            .0
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        if *current != *expected {
            return Err(AuthorityTrustError::Conflict);
        }
        *current = *next;
        Ok(())
    }
}

#[test]
fn current_reads_never_downgrade_a_controlled_authority() {
    let store_dir = must(tempfile::tempdir());
    let authority_dir = must(tempfile::tempdir());
    for directory in [&store_dir, &authority_dir] {
        must(std::fs::set_permissions(
            directory.path(),
            std::fs::Permissions::from_mode(0o700),
        ));
    }
    let signing = SigningKey::from_bytes(&[91; 32]);
    let distributor = SigningKey::from_bytes(&[92; 32]);
    let approver = SigningKey::from_bytes(&[93; 32]);
    let head = FinalUseRevocations {
        authority_epoch: 1,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let profile = must(FinalUseControlProfileV1::new(
        "ndu-issuer".to_string(),
        vec![FinalUseIssuerTrustKey {
            key_id: "issuer-key".to_string(),
            verifying_key: signing.verifying_key().to_bytes(),
            not_before_authority_epoch: 1,
            not_after_authority_epoch: 1,
        }],
        "ndu-approver".to_string(),
        vec![FinalUseTrustKey {
            key_id: "approver-key".to_string(),
            verifying_key: approver.verifying_key().to_bytes(),
            not_before_authority_epoch: 1,
            not_after_authority_epoch: 1,
        }],
        "ndu-feed".to_string(),
        vec![FinalUseTrustKey {
            key_id: "distributor-key".to_string(),
            verifying_key: distributor.verifying_key().to_bytes(),
            not_before_authority_epoch: 1,
            not_after_authority_epoch: 1,
        }],
    ));
    let initial = must(profile.initial_frontier(&head));
    let frontier = Arc::new(MemoryFrontier(Mutex::new(initial)));
    let now = must(SystemTime::now().duration_since(UNIX_EPOCH)).as_millis() as u64;
    let clock = Arc::new(Clock(AtomicU64::new(now)));
    let authority = must(FinalUseAuthority::open_state_dir_with_control_profile(
        authority_dir.path(),
        profile,
        head.clone(),
        clock.clone(),
        frontier.clone(),
    ));
    let owner = must(NduAuthenticatedOwnerV1::open(
        store_dir.path(),
        authority.clone(),
        NduOwnerContextV1 {
            principal_id: id("agentd-principal"),
            owner_id: id("utility.ndu"),
            host_generation: 7,
            principal_scope_digest: digest("principal-scope"),
            fence_digest: digest("host-fence"),
            revocation_frontier_digest: Digest32::from_array(must(
                authority.revocation_head_sha256(),
            )),
        },
        policy(),
    ));
    let mut fixture = Fixture {
        owner,
        authority,
        signing,
        next_nonce: 1,
        _store_dir: store_dir,
        _authority_dir: authority_dir,
    };
    let verifier = must(FinalUseRevocationFeedVerifier::new(
        "ndu-feed".to_string(),
        distributor.verifying_key().to_bytes(),
    ));
    fixture.owner = fixture.owner.with_current_reads(verifier, clock);
    let context = fixture.owner.context().clone();
    let mutation = append_mutation("controlled");
    let signed = fixture.sign(&mutation, "controlled-read");
    assert!(matches!(
        fixture.authority.claim(&signed, &signed.grant.binding),
        Err(FinalUseError::ControlRequired)
    ));
    assert!(matches!(
        fixture.owner.apply_mutation(&signed, mutation),
        Err(NduOwnerError::Authority(FinalUseError::ControlRequired))
    ));
    assert!(matches!(
        fixture.owner.apply_read_revocation_update(&feed(
            now,
            /*epoch*/ 1,
            /*revision*/ 2,
            &[]
        )),
        Err(NduOwnerError::ReadTrust(FinalUseControlError::Authority(
            FinalUseError::ControlRequired
        )))
    ));
    // No authenticated feed was installed. The wrapper refuses before claim;
    // it does not manufacture a legacy authority or silently change profiles.
    assert!(matches!(
        fixture
            .owner
            .read_current_projection(&request("controlled-read"), &signed),
        Err(NduOwnerError::InvalidContext(
            "authenticated revocation feed unavailable"
        ))
    ));
    assert_eq!(fixture.owner.context(), &context);
    assert_eq!(must(fixture.authority.revocation_head()), head);
    assert_eq!(must(fixture.authority.frontier()), initial);
    assert_eq!(must(frontier.load("ndu-issuer")), initial);
}

#[test]
fn authenticated_feed_updates_the_owner_context_and_scope_without_mutating_other_context() {
    let (mut fixture, clock) = current_fixture();
    let mutation = append_mutation("frontier-context");
    let before_context = fixture.owner.context().clone();
    let before_binding = must(fixture.owner.final_use_binding(&mutation));
    let now = clock.0.load(Ordering::SeqCst);
    let signed_feed = feed(now, /*epoch*/ 1, /*revision*/ 2, &[]);

    must(fixture.owner.apply_read_revocation_update(&signed_feed));
    let head_digest = Digest32::from_array(must(fixture.authority.revocation_head_sha256()));
    let mut expected_context = before_context;
    expected_context.revocation_frontier_digest = head_digest;
    assert_eq!(fixture.owner.context(), &expected_context);
    let after_binding = must(fixture.owner.final_use_binding(&mutation));
    assert_ne!(after_binding.scope_sha256, before_binding.scope_sha256);
    assert_eq!(after_binding.request_sha256, before_binding.request_sha256);
    assert_eq!(after_binding.payload_sha256, before_binding.payload_sha256);

    let retained_context = fixture.owner.context().clone();
    let retained_head = must(fixture.authority.revocation_head());
    let retained_frontier = must(fixture.authority.frontier());
    let mut forged = feed(now, /*epoch*/ 1, /*revision*/ 3, &[]);
    forged.signature[0] ^= 1;
    assert!(fixture.owner.apply_read_revocation_update(&forged).is_err());
    assert_eq!(fixture.owner.context(), &retained_context);
    assert_eq!(must(fixture.authority.revocation_head()), retained_head);
    assert_eq!(must(fixture.authority.frontier()), retained_frontier);
}
