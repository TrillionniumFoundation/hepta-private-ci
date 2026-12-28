//! Fixed structural regression cases; not natural preference calibration.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn exact_origin_successor_and_same_snapshot_staleness_use_real_authority() {
    let mut auth = Auth::new();
    let first = intent(&auth, payload());
    auth.publish(&first, NduProjectionKindV1::Preference);
    let mut l = ledger(&first.payload);
    let before = l.snapshot();
    bind(&mut auth, &mut l, &first);
    assert_eq!(
        l.preference_assurance(),
        NduPreferenceAssuranceV1::ExternalAuthorized
    );
    assert!(matches!(
        l.update_preference(
            l.snapshot(),
            hash("forged"),
            [FixedQ32::ONE; 2],
            hash("changed-law")
        ),
        Err(RiccatiLedgerErrorV1::RequiresAuthorizedPreference)
    ));
    let next = intent(&auth, successor(&first.payload));
    auth.publish(&next, NduProjectionKindV1::Preference);
    let signed = auth.sign(must(
        l.selected_preference_update_binding(&auth.owner, &next),
    ));
    let reader = Reader::new(&next, Fault::None);
    let mut work = NduPreferenceWorkV1::default();
    let receipt = must(l.adopt_selected_preference_v1(
        &mut auth.owner,
        NduPreferenceUseV1 {
            intent: &next,
            signed: &signed,
            reader: &reader,
            control: &control(),
            work: &mut work,
        },
    ));
    assert_eq!(
        receipt,
        NduPreferenceAdoptionReceiptV1 {
            old_state_digest: first.payload.state.state_digest,
            new_state_digest: next.payload.state.state_digest,
            new_revision: 2,
            selected_entry: must(auth.owner.selected_preference_entry(&next)),
            payload_digest: next.artifact.projection_digest(),
            axes_q32: [FixedQ32::from_raw(2), FixedQ32::ZERO],
        }
    );
    assert_eq!(l.snapshot(), before);
    assert!(
        l.selected_preference_update_binding(&auth.owner, &next)
            .is_err()
    );
}

#[test]
fn failed_and_changed_actual_byte_returns_retain_prefix_without_adoption() {
    for fault in [
        Fault::Unavailable,
        Fault::MetadataOnly,
        Fault::Flip,
        Fault::Short,
        Fault::Extra,
        Fault::NoEof,
        Fault::FailedRead,
        Fault::WrongClock,
    ] {
        let mut auth = Auth::new();
        let i = intent(&auth, payload());
        auth.publish(&i, NduProjectionKindV1::Preference);
        let mut l = ledger(&i.payload);
        let before = unchanged(&l);
        let m = mapping(&i.payload);
        let signed = auth.sign(must(l.external_preference_origin_binding(
            &auth.owner,
            &m,
            &i,
        )));
        let reader = Reader::new(&i, fault);
        let mut work = NduPreferenceWorkV1::default();
        assert!(
            l.bind_external_preference_origin_v1(
                &mut auth.owner,
                m,
                NduPreferenceUseV1 {
                    intent: &i,
                    signed: &signed,
                    reader: &reader,
                    control: &control(),
                    work: &mut work,
                }
            )
            .is_err()
        );
        let after = unchanged(&l);
        assert_eq!(
            (after.0, after.2, after.4, after.5),
            (before.0, before.2, before.4, before.5)
        );
        assert_eq!((after.1, after.3), (RiccatiLedgerPhaseV1::Blocked, None));
        assert_eq!(work.availability_attempts(), 1);
        assert_eq!(
            reader.calls(),
            (
                1,
                if matches!(fault, Fault::Unavailable) {
                    0
                } else {
                    1
                }
            )
        );
        assert!(work.claimed_token_witness_sha256().is_some());
        assert_eq!(work.consumer_entries(), 1);
        if matches!(fault, Fault::FailedRead) {
            assert_eq!(work.returned_prefix(), &reader.bytes[..3]);
            assert_eq!((work.read_attempts(), work.read_returns()), (1, 0));
        }
    }
}

#[test]
fn selected_wrong_or_ambiguous_kind_is_not_a_preference() {
    for kinds in [
        vec![NduProjectionKindV1::Utility],
        vec![
            NduProjectionKindV1::Preference,
            NduProjectionKindV1::Utility,
        ],
    ] {
        let mut auth = Auth::new();
        let i = intent(&auth, payload());
        for kind in kinds {
            auth.publish(&i, kind);
        }
        let l = ledger(&i.payload);
        assert!(
            l.external_preference_origin_binding(&auth.owner, &mapping(&i.payload), &i)
                .is_err()
        );
    }
}

#[test]
fn changed_generation_and_frozen_mapping_reject_the_old_exact_grant() {
    for change_generation in [true, false] {
        let mut auth = Auth::new();
        let i = intent(&auth, payload());
        auth.publish(&i, NduProjectionKindV1::Preference);
        let mut l = ledger(&i.payload);
        let before = unchanged(&l);
        let mut m = mapping(&i.payload);
        let signed = auth.sign(must(l.external_preference_origin_binding(
            &auth.owner,
            &m,
            &i,
        )));
        if change_generation {
            auth = auth.reopen(/*generation*/ 8);
        } else {
            m.axes.swap(/*a*/ 0, /*b*/ 1);
        }
        let reader = Reader::new(&i, Fault::None);
        let mut work = NduPreferenceWorkV1::default();
        assert!(
            l.bind_external_preference_origin_v1(
                &mut auth.owner,
                m,
                NduPreferenceUseV1 {
                    intent: &i,
                    signed: &signed,
                    reader: &reader,
                    control: &control(),
                    work: &mut work,
                }
            )
            .is_err()
        );
        assert_eq!(unchanged(&l), before);
        assert_eq!(work.read_attempts(), 0);
    }
}

#[test]
fn revocation_and_changed_objective_or_subject_never_reach_the_byte_reader() {
    enum Change {
        Revoke,
        Objective,
        Subject,
    }
    for change in [Change::Revoke, Change::Objective, Change::Subject] {
        let mut auth = Auth::new();
        let mut i = intent(&auth, payload());
        auth.publish(&i, NduProjectionKindV1::Preference);
        let mut l = ledger(&i.payload);
        let before = unchanged(&l);
        let m = mapping(&i.payload);
        let signed = auth.sign(must(l.external_preference_origin_binding(
            &auth.owner,
            &m,
            &i,
        )));
        match change {
            Change::Revoke => must(auth.authority.update_revocations(FinalUseRevocations {
                authority_epoch: 1,
                revision: 2,
                revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
            })),
            Change::Objective => i.payload.objective_digest = hash("other-objective"),
            Change::Subject => i.payload.subject_digest = hash("other-subject"),
        }
        let reader = Reader::new(&i, Fault::None);
        let mut work = NduPreferenceWorkV1::default();
        assert!(
            l.bind_external_preference_origin_v1(
                &mut auth.owner,
                m,
                NduPreferenceUseV1 {
                    intent: &i,
                    signed: &signed,
                    reader: &reader,
                    control: &control(),
                    work: &mut work,
                }
            )
            .is_err()
        );
        assert_eq!(unchanged(&l), before);
        assert_eq!(work.read_attempts(), 0);
    }
}

#[test]
fn cancelled_or_insufficient_work_is_rejected_before_adoption_read_and_copy() {
    for cancelled in [true, false] {
        let mut auth = Auth::new();
        let i = intent(&auth, payload());
        auth.publish(&i, NduProjectionKindV1::Preference);
        let mut l = ledger(&i.payload);
        let before = unchanged(&l);
        let m = mapping(&i.payload);
        let signed = auth.sign(must(l.external_preference_origin_binding(
            &auth.owner,
            &m,
            &i,
        )));
        let (c, cancel) = must(WorkControlV1::new(
            /*max_duration_millis*/ 10_000,
            if cancelled { 2_000_000 } else { 1 },
        ));
        if cancelled {
            cancel.cancel();
        }
        let reader = Reader::new(&i, Fault::None);
        let mut work = NduPreferenceWorkV1::default();
        assert!(
            l.bind_external_preference_origin_v1(
                &mut auth.owner,
                m,
                NduPreferenceUseV1 {
                    intent: &i,
                    signed: &signed,
                    reader: &reader,
                    control: &c,
                    work: &mut work,
                }
            )
            .is_err()
        );
        assert_eq!(unchanged(&l), before);
        assert_eq!(work.read_attempts(), 0);
        assert_eq!((work.charged_units(), work.owner_entries()), (COPY_WORK, 0));
        assert_eq!(reader.calls(), (0, 0));
    }
}

#[test]
fn caller_declared_mode_retains_the_original_setter_contract() {
    let mut l = ledger(&payload());
    must(l.update_preference(
        l.snapshot(),
        hash("caller-P"),
        [FixedQ32::ONE; 2],
        hash("caller-continuation"),
    ));
    assert_eq!(
        l.preference_assurance(),
        NduPreferenceAssuranceV1::CallerDeclared
    );
}

#[test]
fn malformed_state_bytes_and_unregistered_revision_gaps_cannot_be_adopted() {
    let mut auth = Auth::new();
    let first = intent(&auth, payload());
    auth.publish(&first, NduProjectionKindV1::Preference);
    let mut l = ledger(&first.payload);
    bind(&mut auth, &mut l, &first);
    let before = unchanged(&l);
    let gap = intent(&auth, successor(&successor(&first.payload)));
    auth.publish(&gap, NduProjectionKindV1::Preference);
    assert!(
        l.selected_preference_update_binding(&auth.owner, &gap)
            .is_err()
    );
    assert_eq!(unchanged(&l), before);
    let mut malformed = first.payload.clone();
    malformed.state.values.swap(/*a*/ 0, /*b*/ 1);
    assert!(malformed.canonical_bytes().is_err());
    malformed = first.payload.clone();
    malformed.state.values = vec![malformed.state.values[0].clone(); 65];
    assert!(malformed.canonical_bytes().is_err());
    malformed = first.payload.clone();
    malformed.state.state_digest = hash("self-asserted-state-digest");
    assert!(malformed.canonical_bytes().is_err());
}

#[test]
fn changed_or_revoked_actual_selection_rejects_the_previously_signed_intent() {
    enum Change {
        NewPayload,
        ReissuedSelection,
        RevokedProjection,
    }
    for change in [
        Change::NewPayload,
        Change::ReissuedSelection,
        Change::RevokedProjection,
    ] {
        let mut auth = Auth::new();
        let i = intent(&auth, payload());
        auth.publish(&i, NduProjectionKindV1::Preference);
        let mut l = ledger(&i.payload);
        let before = unchanged(&l);
        let m = mapping(&i.payload);
        let signed = auth.sign(must(l.external_preference_origin_binding(
            &auth.owner,
            &m,
            &i,
        )));
        match change {
            Change::NewPayload => {
                let other = intent(&auth, successor(&i.payload));
                auth.publish(&other, NduProjectionKindV1::Preference);
            }
            Change::ReissuedSelection => auth.publish(&i, NduProjectionKindV1::Preference),
            Change::RevokedProjection => auth.mutation(NduOwnerMutationV1::RevokeProjection {
                identity_digest: hash("revoke"),
                objective_digest: i.payload.objective_digest,
                subject_digest: i.payload.subject_digest,
                projection_digest: i.artifact.projection_digest(),
            }),
        }
        let reader = Reader::new(&i, Fault::None);
        let mut work = NduPreferenceWorkV1::default();
        assert!(
            l.bind_external_preference_origin_v1(
                &mut auth.owner,
                m,
                NduPreferenceUseV1 {
                    intent: &i,
                    signed: &signed,
                    reader: &reader,
                    control: &control(),
                    work: &mut work,
                }
            )
            .is_err()
        );
        assert_eq!(unchanged(&l), before);
        assert_eq!(work.read_attempts(), 0);
    }
}

#[test]
fn boundary_rejection_charges_once_and_the_same_work_cannot_be_reused() {
    let mut auth = Auth::new();
    let valid = intent(&auth, payload());
    auth.publish(&valid, NduProjectionKindV1::Preference);
    let mut l = ledger(&valid.payload);
    let before = unchanged(&l);
    let m = mapping(&valid.payload);
    let signed = auth.sign(must(l.external_preference_origin_binding(
        &auth.owner,
        &m,
        &valid,
    )));
    let mut wrong = valid.clone();
    wrong.payload.objective_digest = hash("wrong-boundary-objective");
    let reader = Reader::new(&valid, Fault::None);
    let c = control();
    let mut work = NduPreferenceWorkV1::default();
    assert!(
        l.bind_external_preference_origin_v1(
            &mut auth.owner,
            m.clone(),
            NduPreferenceUseV1 {
                intent: &wrong,
                signed: &signed,
                reader: &reader,
                control: &c,
                work: &mut work,
            }
        )
        .is_err()
    );
    assert_eq!(work.charged_units(), COPY_WORK);
    assert_eq!(
        (
            work.owner_entries(),
            work.availability_attempts(),
            work.read_attempts()
        ),
        (0, 0, 0)
    );
    assert_eq!(unchanged(&l), before);
    assert_eq!(reader.calls(), (0, 0));
    let result = l.bind_external_preference_origin_v1(
        &mut auth.owner,
        m,
        NduPreferenceUseV1 {
            intent: &valid,
            signed: &signed,
            reader: &reader,
            control: &c,
            work: &mut work,
        },
    );
    assert!(matches!(
        result,
        Err(NduPreferenceAdoptionErrorV1::Binding("work already used"))
    ));
    assert_eq!(work.charged_units(), COPY_WORK);
    assert_eq!(
        (
            work.owner_entries(),
            work.availability_attempts(),
            work.read_attempts()
        ),
        (0, 0, 0)
    );
    assert!(work.claimed_token_witness_sha256().is_none());
    assert_eq!(work.consumer_entries(), 0);
    assert_eq!(unchanged(&l), before);
    assert_eq!(reader.calls(), (0, 0));
}
