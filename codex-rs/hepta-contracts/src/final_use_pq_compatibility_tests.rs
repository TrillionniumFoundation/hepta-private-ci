//! Cross-profile composition preserves the current durable and controlled owner.
use pretty_assertions::assert_eq;

use super::*;
use crate::FinalUseControlEnvelopeV1;
use crate::FinalUseControlError;
use crate::FinalUseControlProfileV1;
use crate::FinalUseIssuerTrustKey;
use crate::FinalUseTrustKey;

fn durable_bytes(directory: &std::path::Path) -> PqTestResult<(Vec<u8>, Vec<u8>)> {
    Ok((
        std::fs::read(directory.join("authority.json"))?,
        std::fs::read(directory.join("authority.claims"))?,
    ))
}

#[test]
fn signed_cross_profile_feeds_do_not_change_either_durable_owner() -> PqTestResult {
    let pq = pq_fixture()?;
    let (classic, _, classic_directory) = super::super::fixture()?;
    let (pq_key, pq_trust) = key(/*seed*/ 61, "pq-feed")?;
    let pq_feed =
        FinalUseRevocationFeedVerifier::new_pq_with_keys("distributor".into(), vec![pq_trust])?;
    let pq_update = FinalUseRevocationUpdate::new_pq(
        "distributor".into(),
        FinalUseRevocations {
            revision: 2,
            ..classic.revocation_head()?
        },
        /*issued_at_unix_ms*/ 1_900,
        /*expires_at_unix_ms*/ 2_500,
    );
    let pq_signed = SignedFinalUseRevocationUpdate {
        signature: pq_key
            .sign_exact_message(&pq_update.signing_bytes()?)?
            .to_vec(),
        update: pq_update,
    };
    assert_eq!(
        pq_feed.authenticate_fresh_head(&pq_signed, /*now_unix_ms*/ 2_000)?,
        pq_signed.update.head
    );

    let classic_key = SigningKey::from_bytes(&[62; 32]);
    let classic_feed = FinalUseRevocationFeedVerifier::new(
        "distributor".into(),
        classic_key.verifying_key().to_bytes(),
    )?;
    let classic_update = FinalUseRevocationUpdate::new(
        "distributor".into(),
        FinalUseRevocations {
            revision: 2,
            ..pq.authority.revocation_head()?
        },
        /*issued_at_unix_ms*/ 1_900,
        /*expires_at_unix_ms*/ 2_500,
    );
    let classic_signed = SignedFinalUseRevocationUpdate {
        signature: classic_key
            .sign(&classic_update.signing_bytes()?)
            .to_bytes()
            .to_vec(),
        update: classic_update,
    };
    assert_eq!(
        classic_feed.authenticate_fresh_head(&classic_signed, /*now_unix_ms*/ 2_000)?,
        classic_signed.update.head
    );
    let before_pq = durable_bytes(pq.directory.path())?;
    let before_classic = durable_bytes(classic_directory.path())?;
    let pq_frontier = pq.authority.current_external_frontier()?;
    let classic_frontier = classic.frontier()?;
    for (feed, owner, signed) in [
        (&pq_feed, &classic, &pq_signed),
        (&classic_feed, &pq.authority, &classic_signed),
    ] {
        assert_eq!(
            feed.apply(owner, signed, /*now_unix_ms*/ 2_000),
            Err(FinalUseControlError::InvalidTrust)
        );
        assert_eq!(
            feed.refresh_authority_from_feed(owner, signed, /*now_unix_ms*/ 2_000),
            Err(FinalUseControlError::InvalidTrust)
        );
        assert_eq!(
            feed.apply_or_confirm_current(owner, signed, /*now_unix_ms*/ 2_000),
            Err(FinalUseControlError::InvalidTrust)
        );
    }
    assert_eq!(durable_bytes(pq.directory.path())?, before_pq);
    assert_eq!(durable_bytes(classic_directory.path())?, before_classic);
    assert_eq!(pq.authority.current_external_frontier()?, pq_frontier);
    assert_eq!(classic.frontier()?, classic_frontier);
    assert_eq!(pq.authority.capacity()?.used_nonces, 0);
    assert_eq!(classic.capacity()?.used_nonces, 0);
    Ok(())
}

#[test]
fn pq_feed_cannot_initialize_the_classic_bootstrap_port() -> PqTestResult {
    let pq = pq_fixture()?;
    let (key, trust) = key(/*seed*/ 63, "pq-feed")?;
    let feed = FinalUseRevocationFeedVerifier::new_pq_with_keys("distributor".into(), vec![trust])?;
    let update = FinalUseRevocationUpdate::new_pq(
        "distributor".into(),
        pq.authority.revocation_head()?,
        /*issued_at_unix_ms*/ 1_900,
        /*expires_at_unix_ms*/ 2_500,
    );
    let signed = SignedFinalUseRevocationUpdate {
        signature: key.sign_exact_message(&update.signing_bytes()?)?.to_vec(),
        update,
    };
    assert_eq!(
        feed.authenticate_fresh_head(&signed, /*now_unix_ms*/ 2_000)?,
        signed.update.head
    );
    let root = tempfile::tempdir()?;
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))?;
    let directory = root.path().join("must-remain-absent");
    assert!(matches!(
        feed.open_authority_from_feed(
            &directory,
            "security-owner".into(),
            SigningKey::from_bytes(&[64; 32]).verifying_key().to_bytes(),
            &signed,
            /*now_unix_ms*/ 2_000,
        ),
        Err(FinalUseControlError::InvalidTrust)
    ));
    assert!(!directory.exists());
    assert_eq!(std::fs::read_dir(root.path())?.count(), 0);
    Ok(())
}

#[test]
fn pq_extension_preserves_controlled_claim_and_namespace_requirements() -> PqTestResult {
    let pq = pq_fixture()?;
    let issuer = SigningKey::from_bytes(&[65; 32]);
    let approver = SigningKey::from_bytes(&[66; 32]);
    let distributor = SigningKey::from_bytes(&[67; 32]);
    let control_key = |name: &str, key: &SigningKey| FinalUseTrustKey {
        key_id: name.into(),
        verifying_key: key.verifying_key().to_bytes(),
        not_before_authority_epoch: 9,
        not_after_authority_epoch: 9,
    };
    let profile = FinalUseControlProfileV1::new(
        "security-owner".into(),
        vec![FinalUseIssuerTrustKey {
            key_id: "issuer".into(),
            verifying_key: issuer.verifying_key().to_bytes(),
            not_before_authority_epoch: 9,
            not_after_authority_epoch: 9,
        }],
        "operator".into(),
        vec![control_key("approval", &approver)],
        "distributor".into(),
        vec![control_key("feed", &distributor)],
    )?;
    let head = pq.authority.revocation_head()?;
    let frontier = Arc::new(MemoryFinalUseFrontier(Mutex::new(
        profile.initial_frontier(&head)?,
    )));
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let owner = FinalUseAuthority::open_state_dir_with_control_profile(
        directory.path(),
        profile.clone(),
        head.clone(),
        Arc::new(FixedClock(2_000)),
        frontier.clone(),
    )?;
    assert_eq!(
        owner.authentication_profile(),
        FinalUseAuthenticationProfile::ClassicalV1
    );
    let mut grant = pq.signed.grant.clone();
    grant.schema_version = 1;
    let signed = SignedFinalUseGrant {
        signature: issuer.sign(&grant.signing_bytes()?).to_bytes().to_vec(),
        grant,
    };
    let approval = FinalUseApproval::for_grant("operator".into(), &signed.grant)?;
    let approval = SignedFinalUseApproval {
        signature: approver
            .sign(&approval.signing_bytes()?)
            .to_bytes()
            .to_vec(),
        approval,
    };
    let update = FinalUseRevocationUpdate::new(
        "distributor".into(),
        head.clone(),
        /*issued_at_unix_ms*/ 1_900,
        /*expires_at_unix_ms*/ 2_500,
    );
    let revocation_feed = SignedFinalUseRevocationUpdate {
        signature: distributor
            .sign(&update.signing_bytes()?)
            .to_bytes()
            .to_vec(),
        update,
    };
    let envelope = FinalUseControlEnvelopeV1 {
        schema_version: 1,
        grant: signed,
        approval,
        revocation_feed,
    };
    let binding = &envelope.grant.grant.binding;
    let before = durable_bytes(directory.path())?;
    assert!(matches!(
        owner.claim(&envelope.grant, binding),
        Err(FinalUseError::ControlRequired)
    ));
    let mut wrong_profile = envelope.clone();
    wrong_profile.grant = pq.signed.clone();
    assert!(matches!(
        owner.claim_controlled(&wrong_profile, binding),
        Err(FinalUseError::InvalidGrant)
    ));
    assert_eq!(durable_bytes(directory.path())?, before);
    assert_eq!(owner.capacity()?.used_nonces, 0);
    let token = owner.claim_controlled(&envelope, binding)?;
    let ((), witness) = crate::dispatch_final_use_with_witness(&owner, token, binding, |_| ())?;
    assert_eq!(owner.capacity()?.used_nonces, 1);
    assert_eq!(
        owner.verify_retained_use(&envelope.grant, binding, &witness),
        Err(FinalUseError::ControlRequired)
    );
    assert_eq!(
        owner.update_revocations(head.clone()),
        Err(FinalUseError::ControlRequired)
    );
    let retained = durable_bytes(directory.path())?;
    drop(owner);
    assert!(matches!(
        FinalUseAuthority::open_pq_state_dir_with_issuer_keys(
            directory.path(),
            "security-owner".into(),
            vec![pq.trust],
            head.clone(),
            Arc::new(FixedClock(2_000)),
            pq.frontier,
        ),
        Err(FinalUseError::InvalidTrust)
    ));
    assert_eq!(durable_bytes(directory.path())?, retained);
    let reopened = FinalUseAuthority::open_state_dir_with_control_profile(
        directory.path(),
        profile,
        head,
        Arc::new(FixedClock(2_000)),
        frontier,
    )?;
    assert!(matches!(
        reopened.claim_controlled(&envelope, binding),
        Err(FinalUseError::AlreadyClaimed)
    ));
    assert_eq!(reopened.capacity()?.used_nonces, 1);
    assert_eq!(durable_bytes(directory.path())?, retained);
    Ok(())
}
