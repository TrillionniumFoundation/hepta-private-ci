use super::*;
use crate::FinalUseApproval;
use crate::FinalUseApprovalVerifier;
use crate::FinalUseRevocationAck;
use crate::FinalUseRevocationConvergenceVerifier;
use crate::FinalUseRevocationFeedVerifier;
use crate::FinalUseRevocationUpdate;
use crate::PqAuthorityTrustKey;
use crate::PqFinalUseRevocationNodeTrust;
use crate::SignedFinalUseApproval;
use crate::SignedFinalUseRevocationAck;
use crate::SignedFinalUseRevocationUpdate;
use crate::pq_auth::PqNativeSigningKey;
use crate::pq_auth::ml_dsa_65_key_id_from_spki;
use pretty_assertions::assert_eq;
use zeroize::Zeroizing;

#[path = "final_use_pq_capacity_tests.rs"]
mod capacity_tests;

#[path = "final_use_pq_frontier_tests.rs"]
mod frontier_tests;

#[path = "final_use_pq_recovery_tests.rs"]
mod recovery_tests;

#[path = "final_use_pq_entry_tests.rs"]
mod entry_tests;

type PqTestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn key(seed: u8, id: &str) -> PqTestResult<(PqNativeSigningKey, PqAuthorityTrustKey)> {
    let seed = Zeroizing::new([seed; 32]);
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let public_key_id = ml_dsa_65_key_id_from_spki(&spki)?;
    let key = PqNativeSigningKey::from_owned_seed(seed, public_key_id)?;
    let trust = PqAuthorityTrustKey {
        key_id: id.into(),
        public_key_id,
        public_key_spki: spki.to_vec(),
        not_before_authority_epoch: 9,
        not_after_authority_epoch: 9,
    };
    Ok((key, trust))
}

struct PqFixture {
    directory: tempfile::TempDir,
    key: PqNativeSigningKey,
    trust: PqAuthorityTrustKey,
    frontier: Arc<MemoryFinalUseFrontier>,
    authority: FinalUseAuthority,
    signed: SignedFinalUseGrant,
}

fn pq_fixture() -> PqTestResult<PqFixture> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(
        directory.path(),
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )?;
    let (key, trust) = key(/*seed*/ 17, "issuer-key")?;
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let frontier = Arc::new(MemoryFinalUseFrontier(Mutex::new(
        FinalUseFrontier::for_initial_head_with_profile(
            &head,
            FinalUseAuthenticationProfile::MlDsa65V2,
        )?,
    )));
    let authority = FinalUseAuthority::open_pq_state_dir_with_issuer_keys(
        directory.path(),
        "security-owner".into(),
        vec![trust.clone()],
        head,
        Arc::new(FixedClock(2_000)),
        frontier.clone(),
    )?;
    let grant = FinalUseGrant {
        schema_version: 2,
        signer_id: "security-owner".into(),
        authority_epoch: 9,
        grant_id: "pq-grant".into(),
        nonce: [3; 32],
        binding: FinalUseBinding {
            subject_id: "subject".into(),
            destination_id: "destination".into(),
            request_sha256: [1; 32],
            scope_sha256: [2; 32],
            payload_sha256: [3; 32],
        },
        not_before_unix_ms: 1_000,
        expires_at_unix_ms: 3_000,
    };
    let signed = SignedFinalUseGrant {
        signature: key.sign_exact_message(&grant.signing_bytes()?)?.to_vec(),
        grant,
    };
    Ok(PqFixture {
        directory,
        key,
        trust,
        frontier,
        authority,
        signed,
    })
}

#[test]
fn pq_final_use_consumes_original_durable_nonce_and_reopen_cannot_replay() -> PqTestResult {
    let fixture = pq_fixture()?;
    let token = fixture
        .authority
        .claim(&fixture.signed, &fixture.signed.grant.binding)
        .unwrap();
    let entered = token.enter(&fixture.signed.grant.binding).unwrap();
    assert!(entered.matches(&fixture.signed.grant.binding));
    drop(entered);
    assert_eq!(fixture.authority.capacity().unwrap().used_nonces, 1);
    let head = fixture.authority.revocation_head().unwrap();
    drop(fixture.authority);
    let reopened = FinalUseAuthority::open_pq_state_dir_with_issuer_keys(
        fixture.directory.path(),
        "security-owner".into(),
        vec![fixture.trust],
        head,
        Arc::new(FixedClock(2_000)),
        fixture.frontier,
    )
    .unwrap();
    assert_eq!(
        reopened
            .claim(&fixture.signed, &fixture.signed.grant.binding)
            .unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
    let snapshot: serde_json::Value = serde_json::from_slice(
        &std::fs::read(fixture.directory.path().join("authority.json")).unwrap(),
    )
    .unwrap();
    assert_eq!(snapshot["schema"], 4);
    Ok(())
}

#[test]
fn pq_retained_use_preserves_profile_frontier_and_consumed_nonce() -> PqTestResult {
    let fixture = pq_fixture()?;
    let binding = &fixture.signed.grant.binding;
    let token = fixture.authority.claim(&fixture.signed, binding)?;
    let ((), witness) =
        crate::dispatch_final_use_with_witness(&fixture.authority, token, binding, |_| ())?;
    let before = fixture.authority.frontier()?;
    assert_eq!(fixture.authority.current_external_frontier()?, before);
    assert_eq!(
        fixture
            .authority
            .verify_retained_use(&fixture.signed, binding, &witness)?,
        fixture.authority.revocation_head()?
    );
    let mut changed = fixture.signed.clone();
    changed.grant.schema_version = 1;
    changed.signature = fixture
        .key
        .sign_exact_message(&changed.grant.signing_bytes()?)?
        .to_vec();
    assert_eq!(
        fixture
            .authority
            .verify_retained_use(&changed, binding, &witness),
        Err(FinalUseError::InvalidGrant)
    );
    assert_eq!(fixture.authority.current_external_frontier()?, before);
    assert_eq!(fixture.authority.capacity()?.used_nonces, 1);

    let mut revoked = fixture.authority.revocation_head()?;
    revoked.revision += 1;
    revoked
        .revoked_grant_ids
        .insert(fixture.signed.grant.grant_id.clone());
    fixture.authority.update_revocations(revoked)?;
    assert_eq!(
        fixture
            .authority
            .verify_retained_use(&fixture.signed, binding, &witness),
        Err(FinalUseError::Revoked)
    );
    Ok(())
}

#[test]
fn pq_final_use_rejects_classic_wire_signatures_and_cross_profile_stores() -> PqTestResult {
    let fixture = pq_fixture()?;
    let before = fixture.authority.frontier().unwrap();
    let classic = SigningKey::from_bytes(&[47; 32]);
    let mut classic_wire = fixture.signed.clone();
    classic_wire.grant.schema_version = 1;
    classic_wire.signature = classic
        .sign(&classic_wire.grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    assert_eq!(
        fixture
            .authority
            .claim(&classic_wire, &classic_wire.grant.binding)
            .unwrap_err(),
        FinalUseError::InvalidGrant
    );
    let mut bad_signature = fixture.signed.clone();
    bad_signature.signature = classic
        .sign(&bad_signature.grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    assert_eq!(
        fixture
            .authority
            .claim(&bad_signature, &bad_signature.grant.binding)
            .unwrap_err(),
        FinalUseError::InvalidSignature
    );
    assert_eq!(fixture.authority.frontier().unwrap(), before);
    let head = fixture.authority.revocation_head().unwrap();
    drop(fixture.authority);
    assert!(
        FinalUseAuthority::open_state_dir_with_clock(
            fixture.directory.path(),
            "security-owner".into(),
            classic.verifying_key().to_bytes(),
            head,
            Arc::new(FixedClock(2_000)),
        )
        .is_err()
    );
    let (old, _, old_directory) = super::fixture().unwrap();
    let old_head = old.revocation_head().unwrap();
    drop(old);
    let old_bytes = std::fs::read(old_directory.path().join("authority.json")).unwrap();
    assert!(
        FinalUseAuthority::open_pq_state_dir_with_issuer_keys(
            old_directory.path(),
            "security-owner".into(),
            vec![fixture.trust],
            old_head,
            Arc::new(FixedClock(2_000)),
            fixture.frontier,
        )
        .is_err()
    );
    assert_eq!(
        std::fs::read(old_directory.path().join("authority.json")).unwrap(),
        old_bytes
    );
    Ok(())
}

#[test]
fn pq_final_use_independent_approval_revocation_and_ack_use_original_owners() -> PqTestResult {
    let fixture = pq_fixture()?;
    let (approver_key, approver_trust) = key(/*seed*/ 18, "approver-key")?;
    let (feed_key, feed_trust) = key(/*seed*/ 19, "feed-key")?;
    let (ack_key, ack_trust) = key(/*seed*/ 20, "node-key")?;
    let approval = FinalUseApproval::for_grant("operator".into(), &fixture.signed.grant).unwrap();
    let signed_approval = SignedFinalUseApproval {
        signature: approver_key
            .sign_exact_message(&approval.signing_bytes().unwrap())
            .unwrap()
            .to_vec(),
        approval,
    };
    let approver =
        FinalUseApprovalVerifier::new_pq_with_keys("operator".into(), vec![approver_trust])
            .unwrap();
    approver.verify(&fixture.signed, &signed_approval).unwrap();
    let mut substitution = fixture.signed.clone();
    substitution.grant.binding.payload_sha256[0] ^= 1;
    assert!(approver.verify(&substitution, &signed_approval).is_err());
    let token = fixture
        .authority
        .claim(&fixture.signed, &fixture.signed.grant.binding)
        .unwrap();
    let update = FinalUseRevocationUpdate::new_pq(
        "distributor".into(),
        FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from(["pq-grant".into()]),
        },
        /*issued_at_unix_ms*/ 1_900,
        /*expires_at_unix_ms*/ 2_500,
    );
    let signed_update = SignedFinalUseRevocationUpdate {
        signature: feed_key
            .sign_exact_message(&update.signing_bytes().unwrap())
            .unwrap()
            .to_vec(),
        update,
    };
    let feed =
        FinalUseRevocationFeedVerifier::new_pq_with_keys("distributor".into(), vec![feed_trust])
            .unwrap();
    let receipt = feed
        .apply(
            &fixture.authority,
            &signed_update,
            /*now_unix_ms*/ 2_000,
        )
        .unwrap();
    assert_eq!(
        token.enter(&fixture.signed.grant.binding).unwrap_err(),
        FinalUseError::Revoked
    );
    let ack = FinalUseRevocationAck::for_applied_update(
        "node".into(),
        &signed_update,
        &receipt,
        /*applied_at_unix_ms*/ 2_000,
    )
    .unwrap();
    let signed_ack = SignedFinalUseRevocationAck {
        signature: ack_key
            .sign_exact_message(&ack.signing_bytes().unwrap())
            .unwrap()
            .to_vec(),
        ack,
    };
    let convergence =
        FinalUseRevocationConvergenceVerifier::new_pq([PqFinalUseRevocationNodeTrust {
            node_id: "node".into(),
            keys: vec![ack_trust],
        }])
        .unwrap();
    assert!(
        convergence
            .verify(
                &feed,
                &signed_update,
                std::slice::from_ref(&signed_ack),
                /*now_unix_ms*/ 2_000
            )
            .unwrap()
            .converged()
    );
    let mut forged = signed_ack;
    forged.signature[0] ^= 1;
    assert!(
        convergence
            .verify(&feed, &signed_update, &[forged], /*now_unix_ms*/ 2_000)
            .is_err()
    );
    Ok(())
}

#[test]
fn pq_final_use_external_frontier_refuses_local_snapshot_rollback() -> PqTestResult {
    let fixture = pq_fixture()?;
    let snapshot = std::fs::read(fixture.directory.path().join("authority.json")).unwrap();
    let claims = std::fs::read(fixture.directory.path().join("authority.claims")).unwrap();
    drop(
        fixture
            .authority
            .claim(&fixture.signed, &fixture.signed.grant.binding)
            .unwrap(),
    );
    let head = fixture.authority.revocation_head().unwrap();
    drop(fixture.authority);
    std::fs::write(fixture.directory.path().join("authority.json"), snapshot).unwrap();
    std::fs::write(fixture.directory.path().join("authority.claims"), claims).unwrap();
    assert_eq!(
        FinalUseAuthority::open_pq_state_dir_with_issuer_keys(
            fixture.directory.path(),
            "security-owner".into(),
            vec![fixture.trust],
            head,
            Arc::new(FixedClock(2_000)),
            fixture.frontier,
        )
        .unwrap_err(),
        FinalUseError::AntiRollbackViolation
    );
    Ok(())
}

#[test]
fn pq_final_use_signature_mutation_and_key_pin_fail_before_nonce_write() -> PqTestResult {
    let fixture = pq_fixture()?;
    let before = fixture.authority.capacity().unwrap();
    for length in [64, 3_308, 3_310] {
        let mut malformed = fixture.signed.clone();
        malformed.signature.resize(length, /*value*/ 0);
        assert_eq!(
            fixture
                .authority
                .claim(&malformed, &malformed.grant.binding)
                .unwrap_err(),
            FinalUseError::InvalidSignature
        );
    }
    let mut tampered = fixture.signed.clone();
    tampered.signature[3308] ^= 1;
    assert_eq!(
        fixture
            .authority
            .claim(&tampered, &tampered.grant.binding)
            .unwrap_err(),
        FinalUseError::InvalidSignature
    );
    assert_eq!(fixture.authority.capacity().unwrap(), before);
    assert!(
        crate::pq_auth::PqNativeVerifier::from_pinned_spki(fixture.key.public_spki(), [0; 32])
            .is_err()
    );
    Ok(())
}

#[test]
fn pq_feed_confirmation_reauthenticates_without_advancing_or_unrevoking() -> PqTestResult {
    let fixture = pq_fixture()?;
    let (key, trust) = key(/*seed*/ 39, "feed-key")?;
    let feed = FinalUseRevocationFeedVerifier::new_pq_with_keys("distributor".into(), vec![trust])
        .unwrap();
    let update = FinalUseRevocationUpdate::new_pq(
        "distributor".into(),
        fixture.authority.revocation_head().unwrap(),
        /*issued_at_unix_ms*/ 1_900,
        /*expires_at_unix_ms*/ 2_500,
    );
    let mut signed = SignedFinalUseRevocationUpdate {
        signature: key
            .sign_exact_message(&update.signing_bytes().unwrap())
            .unwrap()
            .to_vec(),
        update,
    };
    let before = fixture.authority.frontier().unwrap();
    let receipt = feed
        .apply_or_confirm_current(&fixture.authority, &signed, /*now_unix_ms*/ 2_000)
        .unwrap();
    assert_eq!(receipt.revision(), 1);
    assert_eq!(fixture.authority.frontier().unwrap(), before);
    signed.signature[0] ^= 1;
    assert_eq!(
        feed.apply_or_confirm_current(&fixture.authority, &signed, /*now_unix_ms*/ 2_000),
        Err(crate::FinalUseControlError::InvalidSignature)
    );
    signed.signature[0] ^= 1;
    assert_eq!(
        feed.apply_or_confirm_current(&fixture.authority, &signed, /*now_unix_ms*/ 2_500),
        Err(crate::FinalUseControlError::RevocationFeedStale)
    );
    signed.update.head.revision = 2;
    signed
        .update
        .head
        .revoked_grant_ids
        .insert("pq-grant".into());
    signed.signature = key
        .sign_exact_message(&signed.update.signing_bytes().unwrap())
        .unwrap()
        .to_vec();
    feed.apply_or_confirm_current(&fixture.authority, &signed, /*now_unix_ms*/ 2_000)
        .unwrap();
    let revoked = fixture.authority.frontier().unwrap();
    signed.update.head.revoked_grant_ids.clear();
    signed.signature = key
        .sign_exact_message(&signed.update.signing_bytes().unwrap())
        .unwrap()
        .to_vec();
    assert_eq!(
        feed.apply_or_confirm_current(&fixture.authority, &signed, /*now_unix_ms*/ 2_000),
        Err(crate::FinalUseControlError::Authority(
            FinalUseError::StaleRevocationHead
        ))
    );
    assert_eq!(fixture.authority.frontier().unwrap(), revoked);
    Ok(())
}

#[test]
fn pq_retained_entry_survives_expiry_and_reopen_without_new_authority() -> PqTestResult {
    let fixture = pq_fixture()?;
    let token = fixture
        .authority
        .claim(&fixture.signed, &fixture.signed.grant.binding)?;
    let ((), witness) = crate::dispatch_final_use_with_witness(
        &fixture.authority,
        token,
        &fixture.signed.grant.binding,
        |_| (),
    )?;
    let head = fixture.authority.revocation_head()?;
    let frontier = fixture.authority.current_external_frontier()?;
    assert_eq!(
        fixture.authority.verify_retained_use(
            &fixture.signed,
            &fixture.signed.grant.binding,
            &witness,
        )?,
        head,
    );
    let claims_path = fixture.directory.path().join("authority.claims");
    let state_path = fixture.directory.path().join("authority.json");
    let before_claims = std::fs::read(&claims_path)?;
    let before_state = std::fs::read(&state_path)?;
    drop(fixture.authority);
    let reopened = FinalUseAuthority::open_pq_state_dir_with_issuer_keys(
        fixture.directory.path(),
        "security-owner".into(),
        vec![fixture.trust],
        head.clone(),
        Arc::new(FixedClock(9_000)),
        fixture.frontier,
    )?;
    assert_eq!(
        reopened.verify_retained_use(&fixture.signed, &fixture.signed.grant.binding, &witness,)?,
        head,
    );
    assert_eq!(reopened.current_external_frontier()?, frontier);
    assert_eq!(reopened.capacity()?.used_nonces, 1);
    assert!(matches!(
        reopened.claim(&fixture.signed, &fixture.signed.grant.binding),
        Err(FinalUseError::Expired),
    ));
    assert_eq!(std::fs::read(claims_path)?, before_claims);
    assert_eq!(std::fs::read(state_path)?, before_state);
    Ok(())
}

#[test]
fn pq_named_journal_replacement_fences_original_entry_and_shared_owner() -> PqTestResult {
    let fixture = pq_fixture()?;
    let token = fixture
        .authority
        .claim(&fixture.signed, &fixture.signed.grant.binding)?;
    let shared = fixture.authority.clone();
    let claims_path = fixture.directory.path().join("authority.claims");
    let original_claims = std::fs::read(&claims_path)?;
    std::fs::rename(&claims_path, fixture.directory.path().join("saved.claims"))?;
    std::fs::write(&claims_path, &original_claims)?;
    std::fs::set_permissions(
        &claims_path,
        std::fs::Permissions::from_mode(/*mode*/ 0o600),
    )?;
    let entered = std::cell::Cell::new(/*value*/ false);
    assert!(matches!(
        crate::dispatch_final_use_with_witness(
            &fixture.authority,
            token,
            &fixture.signed.grant.binding,
            |_| entered.set(/*val*/ true),
        ),
        Err(FinalUseError::Unavailable),
    ));
    assert!(!entered.get());
    assert!(matches!(
        fixture.authority.capacity(),
        Err(FinalUseError::Unavailable)
    ));
    assert!(matches!(shared.capacity(), Err(FinalUseError::Unavailable)));
    assert_eq!(std::fs::read(claims_path)?, original_claims);
    Ok(())
}
