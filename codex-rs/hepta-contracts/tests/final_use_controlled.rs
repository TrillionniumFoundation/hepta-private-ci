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

#[test]
fn cloned_owner_shares_consumption_but_other_owner_cannot_enter_its_token() {
    let f = Fixture::new();
    let other = Fixture::new();
    let envelope = f.keys.envelope(12);
    let binding = &envelope.grant.grant.binding;
    let sibling = f.authority.clone();
    let token = f.authority.claim_controlled(&envelope, binding).unwrap();
    assert_eq!(
        sibling.claim_controlled(&envelope, binding).unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
    let original_capacity = f.authority.capacity().unwrap();
    assert_eq!(original_capacity.used_nonces, 1);
    assert_eq!(sibling.capacity().unwrap(), original_capacity);
    let calls = std::cell::Cell::new(0);
    assert_eq!(
        other
            .authority
            .with_verified_effect(token, binding, || calls.set(1)),
        Err(FinalUseError::BindingMismatch)
    );
    assert_eq!(calls.get(), 0);
    other.assert_unclaimed();
}

#[test]
fn unknown_external_cas_preserves_the_original_fail_closed_recovery() {
    let f = Fixture::new();
    let envelope = f.keys.envelope(13);
    f.frontier.fail_after_cas.store(true, Ordering::SeqCst);
    assert_eq!(
        f.authority
            .claim_controlled(&envelope, &envelope.grant.grant.binding)
            .unwrap_err(),
        FinalUseError::Unavailable
    );
    assert_eq!(
        f.authority.capacity().unwrap_err(),
        FinalUseError::Unavailable
    );
    assert_eq!(
        std::fs::read(f.directory.path().join("authority.claims")).unwrap(),
        Vec::<u8>::new()
    );
    drop(f.authority);
    assert_eq!(
        FinalUseAuthority::open_state_dir_with_control_profile(
            f.directory.path(),
            f.profile,
            head(),
            f.clock,
            f.frontier,
        )
        .unwrap_err(),
        FinalUseError::AntiRollbackViolation
    );
}

#[test]
fn original_active_effect_fence_still_orders_signed_revocation() {
    let f = Fixture::new();
    let envelope = f.keys.envelope(14);
    let binding = &envelope.grant.grant.binding;
    let token = f.authority.claim_controlled(&envelope, binding).unwrap();
    let mut next = head();
    next.revision += 1;
    next.revoked_grant_ids
        .insert(envelope.grant.grant.grant_id.clone());
    let signed = f.keys.feed(next.clone(), NOW + 30_000);
    assert_eq!(
        f.authority.with_verified_effect(token, binding, || {
            assert_eq!(
                f.authority
                    .refresh_controlled_revocations(&signed)
                    .unwrap_err(),
                FinalUseError::DispatchInProgress
            );
            23
        }),
        Ok(23)
    );
    f.authority.refresh_controlled_revocations(&signed).unwrap();
    assert_eq!(f.authority.revocation_head().unwrap(), next);
}

#[test]
fn future_feed_and_unavailable_owner_clock_refuse_before_claim() {
    let f = Fixture::new();
    let envelope = f.keys.envelope(15);
    f.clock.set(NOW - 2_000);
    assert_eq!(
        f.authority
            .claim_controlled(&envelope, &envelope.grant.grant.binding)
            .unwrap_err(),
        FinalUseError::ControlNotYetValid
    );
    f.assert_unclaimed();
    f.clock.unavailable.store(true, Ordering::SeqCst);
    assert_eq!(
        f.authority
            .claim_controlled(&envelope, &envelope.grant.grant.binding)
            .unwrap_err(),
        FinalUseError::Unavailable
    );
    f.assert_unclaimed();
}

#[test]
fn real_file_frontier_cold_reopen_retains_profile_and_nonce_history() {
    let keys = Keys::default();
    let profile = keys.profile();
    let local = private_tempdir();
    let external = private_tempdir();
    let clock = Arc::new(Clock::default());
    clock.set(NOW);
    let frontier = Arc::new(
        FileAuthorityFrontierStoreV1::create(
            std::fs::File::open(external.path()).unwrap(),
            OWNER.into(),
            profile.initial_frontier(&head()).unwrap(),
        )
        .unwrap(),
    );
    let authority = FinalUseAuthority::open_state_dir_with_control_profile(
        local.path(),
        profile.clone(),
        head(),
        clock.clone(),
        frontier.clone(),
    )
    .unwrap();
    let original_claims = std::fs::read(local.path().join("authority.claims")).unwrap();
    let envelope = keys.envelope(16);
    let token = authority
        .claim_controlled(&envelope, &envelope.grant.grant.binding)
        .unwrap();
    authority
        .with_verified_effect(token, &envelope.grant.grant.binding, || ())
        .unwrap();
    let retained = authority.frontier().unwrap();
    drop(authority);
    drop(frontier);
    let frontier = Arc::new(
        FileAuthorityFrontierStoreV1::open(
            std::fs::File::open(external.path()).unwrap(),
            OWNER.into(),
        )
        .unwrap(),
    );
    assert_eq!(frontier.load(OWNER).unwrap(), retained);
    assert_eq!(
        FinalUseAuthority::open_state_dir_with_issuer_keys(
            local.path(),
            OWNER.into(),
            keys.issuer_keys(),
            head(),
            clock.clone(),
            frontier.clone(),
        )
        .unwrap_err(),
        FinalUseError::InvalidTrust
    );
    let changed = FinalUseControlProfileV1::new(
        OWNER.into(),
        keys.issuer_keys(),
        "replacement-approver".into(),
        vec![Keys::control_key(&keys.approver, "approval-key")],
        DISTRIBUTOR.into(),
        vec![Keys::control_key(&keys.distributor, "feed-key")],
    )
    .unwrap();
    assert_ne!(changed.digest(), profile.digest());
    assert_eq!(
        FinalUseAuthority::open_state_dir_with_control_profile(
            local.path(),
            changed,
            head(),
            clock.clone(),
            frontier.clone(),
        )
        .unwrap_err(),
        FinalUseError::InvalidTrust
    );
    let reopened = FinalUseAuthority::open_state_dir_with_control_profile(
        local.path(),
        profile.clone(),
        head(),
        clock.clone(),
        frontier.clone(),
    )
    .unwrap();
    assert_eq!(reopened.frontier().unwrap(), retained);
    assert_eq!(
        reopened
            .claim_controlled(&envelope, &envelope.grant.grant.binding)
            .unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
    drop(reopened);
    // Restore only the old local journal in this isolated fixture, leaving the
    // independently held file frontier untouched. No fresh owner is admitted.
    std::fs::write(local.path().join("authority.claims"), original_claims).unwrap();
    assert_eq!(
        FinalUseAuthority::open_state_dir_with_control_profile(
            local.path(),
            profile,
            head(),
            clock,
            frontier,
        )
        .unwrap_err(),
        FinalUseError::AntiRollbackViolation
    );
}

#[test]
fn profile_rejects_cross_role_key_reuse_and_legacy_external_floor() {
    let keys = Keys::default();
    for (approval_key, feed_key) in [
        (&keys.issuer, &keys.distributor),
        (&keys.approver, &keys.issuer),
        (&keys.approver, &keys.approver),
    ] {
        assert_eq!(
            FinalUseControlProfileV1::new(
                OWNER.into(),
                keys.issuer_keys(),
                APPROVER.into(),
                vec![Keys::control_key(approval_key, "approval-key")],
                DISTRIBUTOR.into(),
                vec![Keys::control_key(feed_key, "feed-key")],
            )
            .unwrap_err(),
            FinalUseError::InvalidTrust
        );
    }
    let clock = Arc::new(Clock::default());
    clock.set(NOW);
    let frontier = Arc::new(Frontier::new(
        FinalUseFrontier::for_initial_head(&head()).unwrap(),
        clock.clone(),
    ));
    let local = private_tempdir();
    assert_eq!(
        FinalUseAuthority::open_state_dir_with_control_profile(
            local.path(),
            keys.profile(),
            head(),
            clock,
            frontier,
        )
        .unwrap_err(),
        FinalUseError::AntiRollbackViolation
    );
}

#[test]
fn legacy_claim_preserves_frozen_c3_journal_frontier_and_witness_bytes() {
    // Fixed algebraic oracle from 622e9da, not a claim that the old binary ran.
    // Exercise the real constructor, claim, effect entry, and cold file reopen.
    let keys = Keys::default();
    let directory = private_tempdir();
    let clock = Arc::new(Clock::default());
    clock.set(NOW);
    let initial = FinalUseFrontier::for_initial_head(&head()).unwrap();
    assert_eq!(
        initial.state_sha256,
        [
            29, 202, 217, 188, 202, 243, 9, 88, 65, 240, 229, 132, 4, 150, 44, 176, 82, 127, 245,
            40, 83, 24, 180, 139, 239, 136, 139, 72, 240, 161, 6, 61
        ]
    );
    let frontier = Arc::new(Frontier::new(initial, clock.clone()));
    let authority = FinalUseAuthority::open_state_dir_with_issuer_keys(
        directory.path(),
        OWNER.into(),
        keys.issuer_keys(),
        head(),
        clock.clone(),
        frontier.clone(),
    )
    .unwrap();
    let envelope = keys.envelope(17);
    // A controlled envelope cannot upgrade a legacy owner implicitly.
    assert_eq!(
        authority
            .claim_controlled(&envelope, &envelope.grant.grant.binding)
            .unwrap_err(),
        FinalUseError::ControlProfileMismatch
    );
    let token = authority
        .claim(&envelope.grant, &envelope.grant.grant.binding)
        .unwrap();
    assert_eq!(
        token.witness_sha256(),
        [
            154, 191, 8, 84, 183, 220, 213, 177, 193, 92, 126, 20, 243, 208, 207, 24, 251, 110, 9,
            163, 165, 108, 22, 198, 122, 236, 144, 188, 64, 198, 249, 240
        ]
    );
    assert_eq!(
        authority.frontier().unwrap().state_sha256,
        [
            193, 201, 137, 32, 199, 85, 114, 23, 143, 123, 251, 236, 85, 243, 50, 159, 115, 209,
            36, 86, 195, 55, 122, 156, 43, 228, 241, 215, 122, 244, 49, 23
        ]
    );
    assert_eq!(
        authority.with_verified_effect(token, &envelope.grant.grant.binding, || 19),
        Ok(19)
    );
    let expected_state = r#"{"schema":3,"signer_id":"controlled-issuer","trust":{"IssuerKeyRing":[18,147,150,240,236,201,191,188,77,79,209,180,104,56,66,213,204,77,250,246,145,154,142,32,112,183,45,91,251,59,121,118]},"head":{"authority_epoch":7,"revision":1,"revoked_grant_ids":[]}}"#;
    assert_eq!(
        std::fs::read(directory.path().join("authority.json")).unwrap(),
        expected_state.as_bytes()
    );
    let mut expected_claim = EPOCH.to_be_bytes().to_vec();
    expected_claim.extend_from_slice(&[17; 32]);
    assert_eq!(
        std::fs::read(directory.path().join("authority.claims")).unwrap(),
        expected_claim
    );
    let retained = authority.frontier().unwrap();
    drop(authority);
    let reopened = FinalUseAuthority::open_state_dir_with_issuer_keys(
        directory.path(),
        OWNER.into(),
        keys.issuer_keys(),
        head(),
        clock,
        frontier,
    )
    .unwrap();
    assert_eq!(reopened.frontier().unwrap(), retained);
    assert_eq!(
        reopened
            .claim(&envelope.grant, &envelope.grant.grant.binding)
            .unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
}

#[test]
fn retained_grant_only_port_cannot_drop_mandatory_control_roles() {
    let f = Fixture::new();
    let envelope = f.keys.envelope(21);
    let binding = &envelope.grant.grant.binding;
    let token = f.authority.claim_controlled(&envelope, binding).unwrap();
    let ((), witness) =
        dispatch_final_use_with_witness(&f.authority, token, binding, |_| ()).unwrap();
    let frontier = f.authority.current_external_frontier().unwrap();
    assert_eq!(frontier, f.frontier.load(OWNER).unwrap());
    let claims = std::fs::read(f.directory.path().join("authority.claims")).unwrap();
    let snapshot = std::fs::read(f.directory.path().join("authority.json")).unwrap();
    assert_eq!(
        f.authority
            .verify_retained_use(&envelope.grant, binding, &witness),
        Err(FinalUseError::ControlRequired),
    );
    assert_eq!(f.authority.current_external_frontier().unwrap(), frontier);
    assert_eq!(f.frontier.commits.load(Ordering::SeqCst), 1);
    assert_eq!(
        std::fs::read(f.directory.path().join("authority.claims")).unwrap(),
        claims
    );
    assert_eq!(
        std::fs::read(f.directory.path().join("authority.json")).unwrap(),
        snapshot
    );
}

#[test]
fn grant_only_readiness_cannot_drop_mandatory_control_roles() {
    let f = Fixture::new();
    let envelope = f.keys.envelope(/*nonce*/ 22);
    let frontier = f.authority.current_external_frontier().unwrap();
    let snapshot = std::fs::read(f.directory.path().join("authority.json")).unwrap();
    assert_eq!(
        f.authority
            .check_unclaimed_grant(&envelope.grant, &envelope.grant.grant.binding),
        Err(FinalUseError::ControlRequired)
    );
    assert_eq!(f.authority.current_external_frontier().unwrap(), frontier);
    assert_eq!(
        std::fs::read(f.directory.path().join("authority.json")).unwrap(),
        snapshot
    );
    f.assert_unclaimed();
}

#[test]
fn grant_only_readiness_fences_a_changed_original_frontier_without_claiming() {
    let keys = Keys::default();
    let directory = private_tempdir();
    let clock = Arc::new(Clock::default());
    clock.set(NOW);
    let initial = FinalUseFrontier::for_initial_head(&head()).unwrap();
    let frontier = Arc::new(Frontier::new(initial, clock.clone()));
    let authority = FinalUseAuthority::open_state_dir_with_issuer_keys(
        directory.path(),
        OWNER.into(),
        keys.issuer_keys(),
        head(),
        clock,
        frontier.clone(),
    )
    .unwrap();
    let envelope = keys.envelope(/*nonce*/ 23);
    let binding = &envelope.grant.grant.binding;
    let claims = std::fs::read(directory.path().join("authority.claims")).unwrap();
    let snapshot = std::fs::read(directory.path().join("authority.json")).unwrap();
    assert_eq!(
        authority.check_unclaimed_grant(&envelope.grant, binding),
        Ok(())
    );
    assert_eq!(frontier.load(OWNER).unwrap(), initial);
    assert_eq!(frontier.commits.load(Ordering::SeqCst), 0);
    // Advance only the fixture's independent publication after the successful
    // readiness read. No nonce claim or replacement authority is manufactured.
    frontier.value.lock().unwrap().revocation_revision += 1;
    assert_eq!(
        authority.check_unclaimed_grant(&envelope.grant, binding),
        Err(FinalUseError::AntiRollbackViolation)
    );
    assert_eq!(
        authority.capacity().unwrap_err(),
        FinalUseError::Unavailable
    );
    assert_eq!(frontier.commits.load(Ordering::SeqCst), 0);
    assert_eq!(
        std::fs::read(directory.path().join("authority.claims")).unwrap(),
        claims
    );
    assert_eq!(
        std::fs::read(directory.path().join("authority.json")).unwrap(),
        snapshot
    );
}

#[test]
fn grant_only_observation_apis_do_not_substitute_for_mandatory_control_evidence() {
    let f = Fixture::new();
    let envelope = f.keys.envelope(/*nonce*/ 19);
    let binding = &envelope.grant.grant.binding;
    assert_eq!(
        f.authority.check_unclaimed_grant(&envelope.grant, binding),
        Err(FinalUseError::ControlRequired)
    );
    f.assert_unclaimed();

    // The complete current envelope can still consume exactly one nonce and
    // cross the original dispatch boundary. Its audit witness carries no
    // independent approval or fresh distributor evidence for another entry.
    let token = f.authority.claim_controlled(&envelope, binding).unwrap();
    let ((), witness) =
        dispatch_final_use_with_witness(&f.authority, token, binding, |_| ()).unwrap();
    let before = f.authority.current_external_frontier().unwrap();
    let claims = std::fs::read(f.directory.path().join("authority.claims")).unwrap();
    assert_eq!(
        f.authority
            .verify_retained_use(&envelope.grant, binding, &witness),
        Err(FinalUseError::ControlRequired)
    );
    assert_eq!(f.authority.current_external_frontier().unwrap(), before);
    assert_eq!(f.authority.capacity().unwrap().used_nonces, 1);
    assert_eq!(
        std::fs::read(f.directory.path().join("authority.claims")).unwrap(),
        claims
    );
}
