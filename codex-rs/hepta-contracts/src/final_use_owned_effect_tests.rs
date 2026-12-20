//! Lifecycle checks for the owned wrapper around the original active-effect guard.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn owned_effect_guard_survives_unpolled_and_pending_futures() {
    for poll_once in [false, true] {
        let (authority, signed, _directory) = fixture().unwrap();
        let token = authority.claim(&signed, &signed.grant.binding).unwrap();
        let guard = authority
            .enter_verified_effect_guard(token, &signed.grant.binding)
            .unwrap();
        let mut future = Box::pin(async move {
            let _guard = guard;
            std::future::pending::<()>().await;
        });
        if poll_once {
            let mut context = Context::from_waker(Waker::noop());
            assert!(matches!(future.as_mut().poll(&mut context), Poll::Pending));
        }
        let revoked = FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
        };
        assert_eq!(
            authority.update_revocations(revoked.clone()),
            Err(FinalUseError::DispatchInProgress)
        );
        drop(future);
        assert_eq!(authority.update_revocations(revoked), Ok(()));
        assert_eq!(authority.capacity().unwrap().used_nonces, 1);
    }
}

#[test]
fn owned_effect_guard_rechecks_same_owner_binding_and_live_revocation() {
    let (authority, signed, _directory) = fixture().unwrap();
    let (foreign, _, _foreign_directory) = fixture().unwrap();
    let token = authority.claim(&signed, &signed.grant.binding).unwrap();
    assert_eq!(
        foreign
            .enter_verified_effect_guard(token, &signed.grant.binding)
            .map(|_| ()),
        Err(FinalUseError::BindingMismatch),
    );
    let (authority, signed, _directory) = fixture().unwrap();
    let token = authority.claim(&signed, &signed.grant.binding).unwrap();
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
        })
        .unwrap();
    assert_eq!(
        authority
            .enter_verified_effect_guard(token, &signed.grant.binding)
            .map(|_| ()),
        Err(FinalUseError::Revoked),
    );
}

#[test]
fn owned_effect_guard_releases_active_count_on_unwind_without_refunding_nonce() {
    let (authority, signed, _directory) = fixture().unwrap();
    let token = authority.claim(&signed, &signed.grant.binding).unwrap();
    let guard = authority
        .enter_verified_effect_guard(token, &signed.grant.binding)
        .unwrap();
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(move || {
        let _guard = guard;
        panic!("fixture unwind after actual entry");
    }));
    assert!(result.is_err());
    assert_eq!(authority.capacity().unwrap().used_nonces, 1);
    assert_eq!(
        authority.claim(&signed, &signed.grant.binding).unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
    assert_eq!(
        authority.update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id]),
        }),
        Ok(())
    );
}
