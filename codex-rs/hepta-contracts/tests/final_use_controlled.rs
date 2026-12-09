#![cfg(unix)]

#[path = "support/controlled_final_use.rs"]
mod support;

use std::sync::Arc;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::*;
use pretty_assertions::assert_eq;
use support::*;

#[test]
fn controlled_claim_burns_once_and_enters_the_original_owner() {
    let f = Fixture::new();
    let envelope = f.keys.envelope(1);
    let binding = &envelope.grant.grant.binding;
    let token = f.authority.claim_controlled(&envelope, binding).unwrap();
    assert_eq!(f.authority.capacity().unwrap().used_nonces, 1);
    let mut expected = EPOCH.to_be_bytes().to_vec();
    expected.extend_from_slice(&envelope.grant.grant.nonce);
    assert_eq!(
        std::fs::read(f.directory.path().join("authority.claims")).unwrap(),
        expected
    );
    assert_eq!(
        f.frontier.load(OWNER).unwrap(),
        f.authority.frontier().unwrap()
    );
    assert_eq!(
        f.authority.with_verified_effect(token, binding, || 17),
        Ok(17)
    );
    assert_eq!(
        f.authority
            .claim_controlled(&envelope, binding)
            .unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
    assert_eq!(f.frontier.commits.load(Ordering::SeqCst), 1);
}

#[test]
fn incomplete_forged_and_rebound_controls_never_consume_a_nonce() {
    for case in 0..8 {
        let f = Fixture::new();
        let mut envelope = f.keys.envelope(2);
        let mut binding = envelope.grant.grant.binding.clone();
        match case {
            0 => envelope.schema_version = 2,
            1 => envelope.grant.signature[0] ^= 1,
            2 => envelope.approval.signature[0] ^= 1,
            3 => envelope.revocation_feed.signature[0] ^= 1,
            4 => envelope.approval = f.keys.approve(&f.keys.envelope(3).grant),
            5 => binding.scope_sha256 = [91; 32],
            6 => envelope.approval.approval.approver_id = "another-approver".into(),
            7 => envelope.revocation_feed.update.head.authority_epoch += 1,
            _ => unreachable!(),
        }
        assert!(
            f.authority.claim_controlled(&envelope, &binding).is_err(),
            "case {case}"
        );
        f.assert_unclaimed();
    }
    let f = Fixture::new();
    let mut value = serde_json::to_value(f.keys.envelope(4)).unwrap();
    value.as_object_mut().unwrap().remove("approval");
    assert!(serde_json::from_value::<FinalUseControlEnvelopeV1>(value).is_err());
    f.assert_unclaimed();
}

#[test]
fn every_role_enforces_its_epoch_key_window() {
    for excluded_role in 0..3 {
        let keys = Keys::default();
        let mut issuer = keys.issuer_keys();
        let mut approval = vec![Keys::control_key(&keys.approver, "approval-key")];
        let mut feed = vec![Keys::control_key(&keys.distributor, "feed-key")];
        match excluded_role {
            0 => issuer[0].not_before_authority_epoch = EPOCH + 1,
            1 => approval[0].not_before_authority_epoch = EPOCH + 1,
            2 => feed[0].not_before_authority_epoch = EPOCH + 1,
            _ => unreachable!(),
        }
        let profile = FinalUseControlProfileV1::new(
            OWNER.into(),
            issuer,
            APPROVER.into(),
            approval,
            DISTRIBUTOR.into(),
            feed,
        )
        .unwrap();
        let f = Fixture::with_profile(profile);
        let envelope = f.keys.envelope(5);
        assert!(
            f.authority
                .claim_controlled(&envelope, &envelope.grant.grant.binding)
                .is_err()
        );
        f.assert_unclaimed();
    }
}

#[test]
fn controlled_owner_refuses_legacy_claim_and_unsigned_revocation() {
    let f = Fixture::new();
    let envelope = f.keys.envelope(6);
    assert_eq!(
        f.authority
            .claim(&envelope.grant, &envelope.grant.grant.binding)
            .unwrap_err(),
        FinalUseError::ControlRequired
    );
    let mut next = head();
    next.revision += 1;
    assert_eq!(
        f.authority.update_revocations(next),
        Err(FinalUseError::ControlRequired)
    );
    f.assert_unclaimed();
}

#[test]
fn same_head_signed_refresh_does_not_invent_an_owner_transition() {
    let f = Fixture::new();
    let before = f.authority.frontier().unwrap();
    let original = std::fs::read(f.directory.path().join("authority.json")).unwrap();
    let old = f.keys.feed(head(), NOW + 10);
    let fresh = f.keys.feed(head(), NOW + 50_000);
    f.authority.refresh_controlled_revocations(&old).unwrap();
    f.clock.set(NOW + 20);
    assert_eq!(
        f.authority
            .refresh_controlled_revocations(&old)
            .unwrap_err(),
        FinalUseError::StaleControlEvidence
    );
    let receipt = f.authority.refresh_controlled_revocations(&fresh).unwrap();
    assert_eq!(receipt.valid_until_unix_ms(), NOW + 50_000);
    assert_eq!(f.authority.frontier().unwrap(), before);
    assert_eq!(
        std::fs::read(f.directory.path().join("authority.json")).unwrap(),
        original
    );
    f.assert_unclaimed();
    let mut envelope = f.keys.envelope(7);
    envelope.revocation_feed = fresh;
    let token = f
        .authority
        .claim_controlled(&envelope, &envelope.grant.grant.binding)
        .unwrap();
    assert!(token.enter(&envelope.grant.grant.binding).is_ok());
}

#[test]
fn expired_head_publication_is_retained_without_a_freshness_receipt() {
    let f = Fixture::new();
    let mut next = head();
    next.revision += 1;
    let expires = NOW + 20;
    f.frontier
        .advance_clock_after_cas
        .store(expires, Ordering::SeqCst);
    assert_eq!(
        f.authority
            .refresh_controlled_revocations(&f.keys.feed(next.clone(), expires))
            .unwrap_err(),
        FinalUseError::StaleControlEvidence
    );
    assert_eq!(f.authority.revocation_head().unwrap(), next);
    assert_eq!(
        f.frontier.load(OWNER).unwrap(),
        f.authority.frontier().unwrap()
    );
    assert_eq!(f.frontier.commits.load(Ordering::SeqCst), 1);
    assert_eq!(f.authority.capacity().unwrap().used_nonces, 0);
    let receipt = f
        .authority
        .refresh_controlled_revocations(&f.keys.feed(next.clone(), NOW + 50_000))
        .unwrap();
    assert_eq!(receipt.revision(), next.revision);
    assert_eq!(f.frontier.commits.load(Ordering::SeqCst), 1);
}

#[test]
fn all_four_original_entry_paths_recheck_feed_freshness() {
    for entry in 0..4 {
        let f = Fixture::new();
        let envelope = f.keys.envelope(8);
        let binding = &envelope.grant.grant.binding;
        let token = f.authority.claim_controlled(&envelope, binding).unwrap();
        f.clock
            .set(envelope.revocation_feed.update.expires_at_unix_ms);
        let calls = std::cell::Cell::new(0);
        let effect = || calls.set(calls.get() + 1);
        let result = match entry {
            0 => token.enter(binding).map(|_| ()),
            1 => f.authority.with_verified_effect(token, binding, effect),
            2 => f.authority.with_verified_use(token, binding, effect),
            3 => f.authority.with_dispatch_boundary(token, binding, effect),
            _ => unreachable!(),
        };
        assert_eq!(
            result,
            Err(FinalUseError::StaleControlEvidence),
            "entry {entry}"
        );
        assert_eq!(calls.get(), 0);
        assert_eq!(f.authority.capacity().unwrap().used_nonces, 1);
    }
}

#[test]
fn complete_head_change_rejects_old_control_at_every_entry() {
    for entry in 0..4 {
        let f = Fixture::new();
        let envelope = f.keys.envelope(9);
        let binding = &envelope.grant.grant.binding;
        let token = f.authority.claim_controlled(&envelope, binding).unwrap();
        let mut next = head();
        next.revision += 1;
        // Even a head that does not revoke this grant changes the evidence set.
        f.authority
            .refresh_controlled_revocations(&f.keys.feed(next, NOW + 30_000))
            .unwrap();
        let calls = std::cell::Cell::new(0);
        let effect = || calls.set(calls.get() + 1);
        let result = match entry {
            0 => token.enter(binding).map(|_| ()),
            1 => f.authority.with_verified_effect(token, binding, effect),
            2 => f.authority.with_verified_use(token, binding, effect),
            3 => f.authority.with_dispatch_boundary(token, binding, effect),
            _ => unreachable!(),
        };
        assert_eq!(result, Err(FinalUseError::StaleRevocationHead));
        assert_eq!(calls.get(), 0);
    }
}

#[test]
fn expiry_during_original_persistence_keeps_the_nonce_burned() {
    for expire_grant in [false, true] {
        let f = Fixture::new();
        let envelope = f.keys.envelope(10);
        let expires = if expire_grant {
            envelope.grant.grant.expires_at_unix_ms
        } else {
            envelope.revocation_feed.update.expires_at_unix_ms
        };
        f.frontier
            .advance_clock_after_cas
            .store(expires, Ordering::SeqCst);
        let error = f
            .authority
            .claim_controlled(&envelope, &envelope.grant.grant.binding)
            .unwrap_err();
        assert_eq!(
            error,
            if expire_grant {
                FinalUseError::Expired
            } else {
                FinalUseError::StaleControlEvidence
            }
        );
        assert_eq!(f.authority.capacity().unwrap().used_nonces, 1);
        assert_eq!(
            std::fs::read(f.directory.path().join("authority.claims"))
                .unwrap()
                .len(),
            40
        );
        assert_eq!(
            f.frontier.load(OWNER).unwrap(),
            f.authority.frontier().unwrap()
        );
        if !expire_grant {
            let mut refreshed = envelope.clone();
            refreshed.revocation_feed = f.keys.feed(head(), NOW + 60_000);
            assert_eq!(
                f.authority
                    .claim_controlled(&refreshed, &refreshed.grant.grant.binding)
                    .unwrap_err(),
                FinalUseError::AlreadyClaimed
            );
        }
    }
}

#[test]
fn stale_or_revoked_feed_cannot_restore_an_older_claim_context() {
    let f = Fixture::new();
    let envelope = f.keys.envelope(11);
    let mut next = head();
    next.revision += 1;
    next.revoked_grant_ids
        .insert(envelope.grant.grant.grant_id.clone());
    f.authority
        .refresh_controlled_revocations(&f.keys.feed(next.clone(), NOW + 30_000))
        .unwrap();
    assert_eq!(
        f.authority
            .claim_controlled(&envelope, &envelope.grant.grant.binding)
            .unwrap_err(),
        FinalUseError::StaleRevocationHead
    );
    let mut revoked = envelope;
    revoked.revocation_feed = f.keys.feed(next, NOW + 30_000);
    assert_eq!(
        f.authority
            .claim_controlled(&revoked, &revoked.grant.grant.binding)
            .unwrap_err(),
        FinalUseError::Revoked
    );
    assert_eq!(f.authority.capacity().unwrap().used_nonces, 0);
}

#[test]
fn a_valid_denying_feed_advances_the_owner_even_when_this_claim_is_refused() {
    let f = Fixture::new();
    let previous = f.keys.envelope(18);
    let mut denied = previous.clone();
    let mut next = head();
    next.revision += 1;
    next.revoked_grant_ids
        .insert(denied.grant.grant.grant_id.clone());
    denied.revocation_feed = f.keys.feed(next.clone(), NOW + 30_000);
    assert_eq!(
        f.authority
            .claim_controlled(&denied, &denied.grant.grant.binding)
            .unwrap_err(),
        FinalUseError::Revoked
    );
    assert_eq!(f.authority.revocation_head().unwrap(), next);
    assert_eq!(f.frontier.commits.load(Ordering::SeqCst), 1);
    assert_eq!(f.authority.capacity().unwrap().used_nonces, 0);
    assert_eq!(
        std::fs::read(f.directory.path().join("authority.claims")).unwrap(),
        Vec::<u8>::new()
    );
    drop(f.authority);
    let reopened = FinalUseAuthority::open_state_dir_with_control_profile(
        f.directory.path(),
        f.profile,
        next.clone(),
        f.clock,
        f.frontier,
    )
    .unwrap();
    assert_eq!(reopened.revocation_head().unwrap(), next);
    assert_eq!(
        reopened
            .claim_controlled(&previous, &previous.grant.grant.binding)
            .unwrap_err(),
        FinalUseError::StaleRevocationHead
    );
    assert_eq!(reopened.capacity().unwrap().used_nonces, 0);
}
