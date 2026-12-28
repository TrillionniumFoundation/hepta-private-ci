use super::*;
use crate::*;
use pretty_assertions::assert_eq;
use std::sync::atomic::Ordering;
#[path = "cell_head_dual_action_test_support.rs"]
mod support;
use support::*;

#[test]
fn signed_dual_cold_actual_1_65_1024_4096_coordinates_preserve_channels() -> TestResult {
    for (width, actions) in [(1, 2), (65, 6), (1024, 6), (4096, 16)] {
        let f = fixture(width, actions, HeadKind::Coordinates, Abi::SignedIdentity)?;
        let mut port =
            FrozenCellHeadDualActionV1::from_signed_identity_bytes(&f.bytes, f.spec.clone())?;
        assert_eq!(
            port.binding(),
            &CellHeadDualFeatureBindingV1::for_parent(f.spec.clone(), &f.parent)?
        );
        let request = f.request(port.binding())?;
        let original = f.batch(
            f.parent.head().generation(),
            "expected-owner",
            request.input_q24.clone(),
        )?;
        let expected = f.parent.head().evaluate(&original)?;
        let attempt = port.execute(&request);
        assert_eq!(attempt.outcome, Ok(expected));
        assert_eq!(
            attempt.features,
            Some(CellActionHeadFeaturesV1 {
                feature_digest: original.feature_digest(),
                values_q24: original.shared_feature_vector_q24(),
            })
        );
        assert_eq!(
            (
                attempt.cost.encoder_owner_attempts,
                attempt.cost.head_attempts
            ),
            (1, 1)
        );
        assert_eq!(
            attempt.request_digest,
            Some(request.digest_for(port.binding())?)
        );
        assert_eq!(attempt.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(port.last_attempt(), Some(&attempt));
    }
    Ok(())
}

#[test]
fn signed_dual_cold_refuses_relabelling_opaque_or_old_abi_and_changed_spec() -> TestResult {
    let f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        HeadKind::Zero,
        Abi::Opaque,
    )?;
    assert_eq!(
        FrozenCellHeadDualActionV1::from_signed_identity_bytes(&f.bytes, f.spec.clone())
            .map(|_| ()),
        Err(CellHeadDualActionErrorV1::Binding),
    );
    // The actual opaque owner may still be used explicitly and checked each call.
    let mut port =
        FrozenCellHeadDualActionV1::from_bytes(&f.bytes, f.spec.clone(), f.owner(Mode::Identity)?)?;
    assert!(port.execute(&f.request(port.binding())?).outcome.is_ok());
    assert_eq!(f.calls.load(Ordering::SeqCst), 1);
    let f = fixture(
        /*width*/ 65,
        /*actions*/ 6,
        HeadKind::Zero,
        Abi::SignedIdentity,
    )?;
    let old = CellActionHeadSpecV1 {
        artifact_digest: f.spec.artifact_digest,
        source_profile_digest: f.spec.source_profile_digest,
        source_input_width: f.spec.feature_input_width,
        candidate_ids: f.spec.candidate_ids.clone(),
    };
    assert_eq!(
        FrozenCellActionHeadV1::from_activation_identity_bytes(&f.bytes, old).map(|_| ()),
        Err(CellActionHeadErrorV1::Binding),
    );
    for mutation in 0..5 {
        let mut spec = f.spec.clone();
        match mutation {
            0 => spec.artifact_digest = Digest32::of_bytes(b"another-artifact"),
            1 => spec.source_profile_digest = Digest32::of_bytes(b"another-profile"),
            2 => spec.feature_input_width += 1,
            3 => {
                let _ = spec.candidate_ids.pop();
            }
            4 => spec.candidate_ids[1] = spec.candidate_ids[0].clone(),
            _ => unreachable!(),
        }
        assert!(FrozenCellHeadDualActionV1::from_signed_identity_bytes(&f.bytes, spec).is_err());
    }
    let mut reordered = f.spec.clone();
    reordered.candidate_ids.reverse();
    let a = FrozenCellHeadDualActionV1::from_signed_identity_bytes(&f.bytes, f.spec.clone())?;
    let b = FrozenCellHeadDualActionV1::from_signed_identity_bytes(&f.bytes, reordered)?;
    assert_ne!(a.binding(), b.binding());
    assert_eq!(
        f.request(a.binding())?.digest_for(b.binding()),
        Err(CellHeadDualActionErrorV1::Request)
    );
    let wrong_generation = CellHeadDualIdentityEncoderV1::new(
        f.spec.source_profile_digest,
        f.parent.head().generation().next()?,
        f.spec.feature_input_width,
    )?
    .into_owner()?;
    assert_eq!(
        FrozenCellHeadDualActionV1::from_bytes(&f.bytes, f.spec, wrong_generation).map(|_| ()),
        Err(CellHeadDualActionErrorV1::Binding),
    );
    Ok(())
}

#[test]
fn signed_dual_refuses_bad_inputs_before_actual_dispatch_and_keeps_old_nonnegative_domain()
-> TestResult {
    let f = fixture(
        /*width*/ 65,
        /*actions*/ 6,
        HeadKind::Coordinates,
        Abi::SignedIdentity,
    )?;
    let mut port =
        FrozenCellHeadDualActionV1::from_bytes(&f.bytes, f.spec.clone(), f.owner(Mode::Identity)?)?;
    for mutation in 0..7 {
        let mut request = f.request(port.binding())?;
        match mutation {
            0 => request.input_q24[0] += 1,
            1 => request.input_q24 = vec![0; 4097],
            2 => request.input_q24.clear(),
            3 => request.input_q24[0] = -MAX_CELL_HEAD_Q24_V1 - 1,
            4 => request.source_profile_digest = Digest32::of_bytes(b"other-source"),
            5 => request.binding_digest = Digest32::of_bytes(b"other-binding"),
            6 => request.source_evidence_digest = Digest32::ZERO,
            _ => unreachable!(),
        }
        let attempt = port.execute(&request);
        assert_eq!(attempt.outcome, Err(CellHeadDualActionErrorV1::Request));
        assert_eq!(attempt.request_digest, None);
        assert_eq!(attempt.features, None);
        assert_eq!(
            (
                attempt.cost.encoder_owner_attempts,
                attempt.cost.head_attempts
            ),
            (0, 0)
        );
    }
    assert_eq!(f.calls.load(Ordering::SeqCst), 0);
    let old = CellActionHeadBindingV1::for_head(
        CellActionHeadSpecV1 {
            artifact_digest: f.spec.artifact_digest,
            source_profile_digest: f.spec.source_profile_digest,
            source_input_width: f.spec.feature_input_width,
            candidate_ids: f.spec.candidate_ids.clone(),
        },
        f.parent.head(),
        f.parent.head().generation(),
    )?;
    let new_request = f.request(port.binding())?;
    let old_request = CellActionHeadRequestV1 {
        request_id: new_request.request_id,
        binding_digest: old.binding_digest,
        source_cell_id: new_request.source_cell_id,
        source_evidence_digest: new_request.source_evidence_digest,
        source_profile_digest: new_request.source_profile_digest,
        input_digest: new_request.input_digest,
        input_q24: new_request.input_q24,
    };
    assert_eq!(
        old_request.digest_for(&old),
        Err(CellActionHeadErrorV1::Request)
    );
    Ok(())
}

#[test]
fn signed_dual_actual_nonidentity_and_head_failures_retain_features_and_costs() -> TestResult {
    for mode in [Mode::Shift, Mode::Short] {
        let f = fixture(
            /*width*/ 1024,
            /*actions*/ 6,
            HeadKind::Coordinates,
            Abi::SignedIdentity,
        )?;
        let mut port =
            FrozenCellHeadDualActionV1::from_bytes(&f.bytes, f.spec.clone(), f.owner(mode)?)?;
        let request = f.request(port.binding())?;
        let attempt = port.execute(&request);
        assert_eq!(
            attempt.outcome,
            Err(CellHeadDualActionErrorV1::IdentityFeatureMismatch)
        );
        let mut observed = request.input_q24.clone();
        match mode {
            Mode::Shift => observed[0] += 1,
            Mode::Short => {
                observed.pop();
            }
            Mode::Identity | Mode::Indeterminate => unreachable!(),
        }
        assert_eq!(
            attempt.features,
            Some(CellActionHeadFeaturesV1 {
                feature_digest: canonical_shared_encoder_feature_digest_v1(&observed),
                values_q24: std::sync::Arc::from(observed),
            })
        );
        assert_eq!(
            (
                attempt.cost.encoder_owner_attempts,
                attempt.cost.head_attempts
            ),
            (1, 0)
        );
        assert_eq!(f.calls.load(Ordering::SeqCst), 1);
        assert_eq!(port.last_attempt(), Some(&attempt));
    }
    let f = fixture(
        /*width*/ 65,
        /*actions*/ 6,
        HeadKind::Overflow,
        Abi::SignedIdentity,
    )?;
    let mut port =
        FrozenCellHeadDualActionV1::from_signed_identity_bytes(&f.bytes, f.spec.clone())?;
    let mut request = f.request(port.binding())?;
    request.input_q24[0] = 8 * Q;
    request.input_digest = canonical_shared_encoder_input_digest_v1(&request.input_q24);
    let attempt = port.execute(&request);
    assert!(matches!(
        attempt.outcome,
        Err(CellHeadDualActionErrorV1::Head(_))
    ));
    assert!(attempt.features.is_some());
    assert_eq!(
        (
            attempt.cost.encoder_owner_attempts,
            attempt.cost.head_attempts
        ),
        (1, 1)
    );
    assert_eq!(port.last_attempt(), Some(&attempt));
    Ok(())
}

#[test]
fn signed_dual_indeterminate_preserves_original_and_fences_every_new_dispatch() -> TestResult {
    let f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        HeadKind::Zero,
        Abi::SignedIdentity,
    )?;
    let mut port = FrozenCellHeadDualActionV1::from_bytes(
        &f.bytes,
        f.spec.clone(),
        f.owner(Mode::Indeterminate)?,
    )?;
    let request = f.request(port.binding())?;
    let original = port.execute(&request);
    assert_eq!(
        original.outcome,
        Err(CellHeadDualActionErrorV1::Encoder(
            SharedEncoderError::Driver(SharedEncoderDriverError::Indeterminate),
        ))
    );
    for mutation in 0..3 {
        let mut next = request.clone();
        match mutation {
            0 => next.request_id = StableId::new("another-dispatch")?,
            1 => next.source_evidence_digest = Digest32::of_bytes(b"another-observation"),
            2 => next.input_q24[0] += 1,
            _ => unreachable!(),
        }
        let refused = port.execute(&next);
        assert_eq!(
            refused.outcome,
            Err(CellHeadDualActionErrorV1::DispatchFenced)
        );
        assert_eq!(
            (
                refused.cost.encoder_owner_attempts,
                refused.cost.head_attempts
            ),
            (0, 0)
        );
        assert_eq!(port.last_attempt(), Some(&original));
        assert_eq!(port.execute(&request), original);
    }
    assert_eq!(f.calls.load(Ordering::SeqCst), 1);
    Ok(())
}

#[test]
fn signed_dual_actual_fit_successor_cold_read_equals_original_owner_evaluation() -> TestResult {
    let f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        HeadKind::Zero,
        Abi::SignedIdentity,
    )?;
    let generation = f.parent.head().generation();
    let training = (0..2)
        .map(|i| {
            let values = vec![if i == 0 { -Q / 8 } else { Q / 8 }; 1024];
            let mut targets = vec![0; 6];
            targets[i] = Q;
            Ok(CellHeadFitSampleV1 {
                row_id: Digest32::of_bytes(format!("train:{i}").as_bytes()),
                source_digest: Digest32::of_bytes(format!("authored:{i}").as_bytes()),
                features: f.batch(generation, &format!("actual-train:{i}"), values)?,
                targets_q24: targets,
            })
        })
        .collect::<TestResult<Vec<_>>>()?;
    let fit = fit_cell_head_action_only_dual_ridge(
        f.parent.head(),
        &CellHeadRidgePlanV1 {
            ridge: 2.0,
            maximum_parameter_delta_q24: 16 * Q,
            maximum_solver_payload_bytes: 8 * 1_048_576,
            maximum_solver_multiply_adds: 1_000_000_000,
        },
        &training,
    )?;
    let bytes = fit.artifact().to_bytes()?;
    let mut spec = f.spec.clone();
    spec.artifact_digest = Digest32::of_bytes(&bytes);
    let mut port = FrozenCellHeadDualActionV1::from_signed_identity_bytes(&bytes, spec)?;
    assert_eq!(port.binding().head_generation, generation.next()?);
    assert_eq!(
        port.binding().feature_space_digest,
        f.parent.head().encoder_digest()
    );
    for i in 0..2 {
        let mut request = f.request(port.binding())?;
        request.request_id = StableId::new(format!("authored-probe:{i}"))?;
        request.input_q24 = vec![if i == 0 { -Q / 16 } else { Q / 16 }; 1024];
        request.input_digest = canonical_shared_encoder_input_digest_v1(&request.input_q24);
        let actual = f.batch(
            generation.next()?,
            &format!("probe-owner:{i}"),
            request.input_q24.clone(),
        )?;
        let expected = fit.artifact().head().evaluate(&actual)?;
        let attempt = port.execute(&request);
        assert_eq!(attempt.outcome, Ok(expected));
        assert_eq!(
            (
                attempt.cost.encoder_owner_attempts,
                attempt.cost.head_attempts
            ),
            (1, 1)
        );
        assert_eq!(attempt.authority, AuthorityPosture::DENY_ALL);
    }
    Ok(())
}
