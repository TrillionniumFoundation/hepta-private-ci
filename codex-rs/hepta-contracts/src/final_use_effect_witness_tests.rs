use super::*;
use pretty_assertions::assert_eq;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;

#[test]
fn effect_witness_holds_the_actual_revocation_fence_until_return() {
    let (authority, signed, _directory) = fixture().unwrap();
    let binding = &signed.grant.binding;
    let token = authority.claim(&signed, binding).unwrap();
    let next = FinalUseRevocations {
        authority_epoch: signed.grant.authority_epoch,
        revision: 2,
        revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
    };
    let before = authority.observe_now_unix_ms().unwrap();
    let (seen, witness) = effect_final_use_with_witness(&authority, token, binding, |witness| {
        assert_eq!(
            authority.update_revocations(next.clone()),
            Err(FinalUseError::DispatchInProgress)
        );
        assert_eq!(authority.capacity().unwrap().revision, 1);
        assert_eq!(authority.0.active_dispatches.load(Ordering::Acquire), 1);
        witness.clone()
    })
    .unwrap();
    let after = authority.observe_now_unix_ms().unwrap();
    witness.validate().unwrap();
    assert_eq!(seen, witness);
    assert_eq!(
        witness,
        VerifiedUseTokenWitnessV1::final_use(
            signed.grant.signer_id.clone(),
            signed.grant.grant_id.clone(),
            signed.grant.authority_epoch,
            /*revocation_revision*/ 1,
            witness.verified_at_unix_ms,
            VerifiedUseBoundaryV1::DispatchEntry,
            final_use_binding_witness_sha256(binding).unwrap(),
        )
    );
    assert!(before <= witness.verified_at_unix_ms);
    assert!(witness.verified_at_unix_ms <= after);
    assert_eq!(authority.0.active_dispatches.load(Ordering::Acquire), 0);
    assert_eq!(authority.update_revocations(next), Ok(()));
}

#[test]
fn effect_witness_unwinding_releases_the_original_guard_without_refunding_claim() {
    let (authority, signed, _directory) = fixture().unwrap();
    let binding = &signed.grant.binding;
    let token = authority.claim(&signed, binding).unwrap();
    let panicked = catch_unwind(AssertUnwindSafe(|| {
        effect_final_use_with_witness::<()>(&authority, token, binding, |_| {
            assert_eq!(authority.0.active_dispatches.load(Ordering::Acquire), 1);
            panic!("effect fixture fails after actual entry");
        })
    }));
    assert!(panicked.is_err());
    assert_eq!(authority.0.active_dispatches.load(Ordering::Acquire), 0);
    assert_eq!(
        authority.claim(&signed, binding).unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
    assert_eq!(
        authority.update_revocations(FinalUseRevocations {
            authority_epoch: signed.grant.authority_epoch,
            revision: 2,
            revoked_grant_ids: BTreeSet::new(),
        }),
        Ok(())
    );
}

#[test]
fn effect_witness_rejects_changed_revocation_heads_before_calling_the_effect() {
    for expected_error in [FinalUseError::Revoked, FinalUseError::StaleRevocationHead] {
        let (authority, signed, _directory) = fixture().unwrap();
        let binding = &signed.grant.binding;
        let token = authority.claim(&signed, binding).unwrap();
        let revoked_grant_ids = match expected_error {
            FinalUseError::Revoked => BTreeSet::from([signed.grant.grant_id.clone()]),
            _ => BTreeSet::new(),
        };
        authority
            .update_revocations(FinalUseRevocations {
                authority_epoch: signed.grant.authority_epoch,
                revision: 2,
                revoked_grant_ids,
            })
            .unwrap();
        let mut called = false;
        assert_eq!(
            effect_final_use_with_witness(&authority, token, binding, |_| called = true),
            Err(expected_error)
        );
        assert!(!called);
        assert_eq!(authority.0.active_dispatches.load(Ordering::Acquire), 0);
    }
}

#[test]
fn effect_witness_rejects_a_foreign_owner_and_an_inexact_binding() {
    let (authority, signed, _directory) = fixture().unwrap();
    let (foreign, foreign_signed, _foreign_directory) = fixture().unwrap();
    let binding = &signed.grant.binding;
    let token = authority.claim(&signed, binding).unwrap();
    let mut called = false;
    assert_eq!(
        effect_final_use_with_witness(&foreign, token, binding, |_| called = true),
        Err(FinalUseError::BindingMismatch)
    );
    assert!(!called);
    assert_eq!(authority.0.active_dispatches.load(Ordering::Acquire), 0);
    assert_eq!(foreign.0.active_dispatches.load(Ordering::Acquire), 0);

    let foreign_binding = &foreign_signed.grant.binding;
    let token = foreign.claim(&foreign_signed, foreign_binding).unwrap();
    let mut changed = foreign_binding.clone();
    changed.payload_sha256[0] ^= 1;
    assert_eq!(
        effect_final_use_with_witness(&foreign, token, &changed, |_| called = true),
        Err(FinalUseError::BindingMismatch)
    );
    assert!(!called);
    assert_eq!(foreign.0.active_dispatches.load(Ordering::Acquire), 0);
    assert_eq!(
        foreign.claim(&foreign_signed, foreign_binding).unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
}
