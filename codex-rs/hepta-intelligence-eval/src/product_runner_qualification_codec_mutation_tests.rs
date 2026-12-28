//! Literal-field coverage. Modified requests here are codec inputs, not evidence.

use super::*;
use pretty_assertions::assert_eq;

fn mutate_principal(principal: &mut AuthenticatedPrincipalV1, field: usize) {
    match field {
        0 => principal.principal_id = id("changed-principal"),
        1 => principal.credential_chain_digest = digest("changed-credential"),
        2 => principal.signing_key_digest = digest("changed-key"),
        3 => principal.scope_digest = digest("changed-scope"),
        4 => principal.authority_epoch = u64::MAX,
        5 => principal.authenticated_at = u64::MAX,
        6 => principal.expires_at = u64::MAX,
        _ => unreachable!("seven principal fields"),
    }
}

fn mutate_evidence(evidence: &mut SignedLearningEvidenceV1, field: usize) {
    match field {
        0 => evidence.evidence_id = id("changed-evidence"),
        1 => evidence.principal_id = id("changed-signer"),
        2 => evidence.role = LearningEvidenceRoleV1::Selector,
        3 => evidence.trust_digest = digest("changed-trust"),
        4 => evidence.scope_digest = digest("changed-scope"),
        5 => evidence.objective_digest = digest("changed-objective"),
        6 => evidence.authority_epoch = u64::MAX,
        7 => evidence.issued_at = u64::MAX,
        8 => evidence.expires_at = u64::MAX,
        9 => evidence.payload_digest = digest("changed-payload"),
        10 => evidence.signature[63] ^= 1,
        _ => unreachable!("eleven signed evidence fields"),
    }
}

fn changed_request_is_preserved(
    changed: &StoredQualificationCapsuleV1,
    original_request: &[u8],
) -> Result<(), ResultCodecErrorV1> {
    assert!(
        encode_request(&changed.request, &changed.receipt.decision, limits())? != original_request
    );
    // A private historical codec preserves raw attestation bytes. Only the
    // actual owner/anchor and current verifier can admit their provenance/use.
    roundtrip(changed)?;
    Ok(())
}

#[test]
fn both_complete_principals_are_bound_and_must_equal_the_original_receipt()
-> Result<(), ResultCodecErrorV1> {
    let original = qualified_fixture(fixture()).capsule;
    let request = encode_request(&original.request, &original.receipt.decision, limits())?;
    for principal_index in 0..2 {
        for field in 0..7 {
            let mut changed = original.clone();
            let principal = match principal_index {
                0 => &mut changed.request.context.generator,
                1 => &mut changed.request.context.evaluator,
                _ => unreachable!("two principals"),
            };
            mutate_principal(principal, field);
            assert!(
                encode_request(&changed.request, &changed.receipt.decision, limits())? != request
            );
            assert!(matches!(
                encode_capsule(&changed, limits()),
                Err(ResultCodecErrorV1::Integrity("qualification principals"))
            ));

            let mut changed = original.clone();
            let principal = match principal_index {
                0 => &mut changed.receipt.generator,
                1 => &mut changed.receipt.evaluator,
                _ => unreachable!("two principals"),
            };
            mutate_principal(principal, field);
            assert!(matches!(
                encode_capsule(&changed, limits()),
                Err(ResultCodecErrorV1::Integrity("qualification receipt"))
            ));
        }
    }
    Ok(())
}

#[test]
fn all_three_attestations_keep_every_raw_field_and_full_signature() -> Result<(), ResultCodecErrorV1>
{
    let mut source = fixture();
    source.cross_fold.claim_scope = EvaluationClaimScopeV1::SystemLongitudinal;
    let original = qualified_fixture(source).capsule;
    let request = encode_request(&original.request, &original.receipt.decision, limits())?;
    for attestation in 0..3 {
        for field in 0..11 {
            let mut changed = original.clone();
            let evidence = match attestation {
                0 => &mut changed.request.evidence.generator_plan,
                1 => &mut changed.request.evidence.evaluator_bundle,
                2 => match &mut changed.request.timing {
                    StoredQualificationTimingV1::SystemLongitudinal { timing, .. } => {
                        &mut timing.observer
                    }
                    StoredQualificationTimingV1::Qualification => {
                        unreachable!("longitudinal fixture")
                    }
                },
                _ => unreachable!("three attestations"),
            };
            mutate_evidence(evidence, field);
            changed_request_is_preserved(&changed, &request)?;
        }
    }
    for role in [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Observer,
        LearningEvidenceRoleV1::Evaluator,
        LearningEvidenceRoleV1::CreditAllocator,
        LearningEvidenceRoleV1::UnlearningAuthority,
        LearningEvidenceRoleV1::Selector,
    ] {
        let mut changed = original.clone();
        changed.request.evidence.generator_plan.role = role;
        roundtrip(&changed)?;
    }
    for byte in [0, 31, 32, 63] {
        let mut changed = original.clone();
        changed.request.evidence.evaluator_bundle.signature[byte] ^= 1;
        changed_request_is_preserved(&changed, &request)?;
    }
    Ok(())
}

#[test]
fn lineage_order_repetition_time_policy_and_each_window_field_are_literal()
-> Result<(), ResultCodecErrorV1> {
    let mut source = fixture();
    source.cross_fold.claim_scope = EvaluationClaimScopeV1::SystemLongitudinal;
    let original = qualified_fixture(source).capsule;
    let request = encode_request(&original.request, &original.receipt.decision, limits())?;
    for field in 0..7 {
        let mut changed = original.clone();
        match field {
            0 => changed.request.context.retention_receipt_digests.reverse(),
            1 => changed
                .request
                .context
                .retention_receipt_digests
                .push(digest("extra-retention")),
            2 => {
                let first = changed.request.context.retention_receipt_digests[0];
                changed
                    .request
                    .context
                    .retention_receipt_digests
                    .push(first);
            }
            3 => changed.request.context.unlearning_receipt_digest = digest("changed-unlearning"),
            4 => changed.request.qualified_at = u64::MAX,
            5 => {
                if let StoredQualificationTimingV1::SystemLongitudinal {
                    minimum_window_micros,
                    ..
                } = &mut changed.request.timing
                {
                    *minimum_window_micros = u64::MAX;
                }
            }
            6 => {
                if let StoredQualificationTimingV1::SystemLongitudinal { timing, .. } =
                    &mut changed.request.timing
                {
                    timing.frozen_unix_micros = u64::MAX;
                }
            }
            _ => unreachable!("seven request fields"),
        }
        changed_request_is_preserved(&changed, &request)?;
    }
    for field in 0..8 {
        let mut changed = original.clone();
        let StoredQualificationTimingV1::SystemLongitudinal { timing, .. } =
            &mut changed.request.timing
        else {
            unreachable!("longitudinal fixture");
        };
        match field {
            0 => timing.windows[0].window_id = id("changed-window"),
            1 => timing.windows[0].snapshot_id = id("changed-snapshot"),
            2 => timing.windows[0].starts_unix_micros = u64::MAX,
            3 => timing.windows[0].ends_unix_micros = u64::MAX,
            4 => timing.windows[0].observation_count = u64::MAX,
            5 => timing.windows[0].observed_source_cut = digest("changed-cut"),
            6 => timing.windows.reverse(),
            7 => timing.windows.push(timing.windows[0].clone()),
            _ => unreachable!("window fields and order"),
        }
        changed_request_is_preserved(&changed, &request)?;
    }
    Ok(())
}

#[test]
fn complete_decision_is_in_prepublication_bytes_and_original_seal() -> Result<(), ResultCodecErrorV1>
{
    let original = qualified_fixture(fixture()).capsule;
    let request = encode_request(&original.request, &original.receipt.decision, limits())?;
    for field in 0..8 {
        let mut changed = original.clone();
        let signed = &mut changed.receipt.decision;
        match field {
            0 => signed.decision.evaluation_id = id("changed-evaluation"),
            1 => signed.decision.candidate_id = id("changed-candidate"),
            2 => signed.decision.baseline_id = id("changed-baseline"),
            3 => {
                signed.decision.disposition = match signed.decision.disposition {
                    IndependentEvaluationDispositionV1::EligibleForIndependentSelection => {
                        IndependentEvaluationDispositionV1::Ineligible
                    }
                    IndependentEvaluationDispositionV1::Ineligible => {
                        IndependentEvaluationDispositionV1::InsufficientEvidence
                    }
                    IndependentEvaluationDispositionV1::InsufficientEvidence => {
                        IndependentEvaluationDispositionV1::EligibleForIndependentSelection
                    }
                };
                assert!(
                    signed.decision.disposition != original.receipt.decision.decision.disposition
                );
            }
            4 => signed.decision.failed_metrics = vec![id("z"), id("a"), id("z")],
            5 => signed.decision.evidence_digest = digest("changed-decision-evidence"),
            6 => signed.trust_digest = digest("changed-decision-trust"),
            7 => signed.authentication_digest = digest("changed-authentication"),
            _ => unreachable!("eight mutable decision fields"),
        }
        assert!(encode_request(&changed.request, &changed.receipt.decision, limits())? != request);
        assert!(matches!(
            encode_capsule(&changed, limits()),
            Err(ResultCodecErrorV1::Integrity("qualification receipt"))
        ));
        if field == 4 {
            let previous = encode_request(&changed.request, &changed.receipt.decision, limits())?;
            changed.receipt.decision.decision.failed_metrics.swap(0, 1);
            assert!(
                encode_request(&changed.request, &changed.receipt.decision, limits())? != previous
            );
        }
    }
    Ok(())
}

#[test]
fn every_remaining_receipt_field_and_private_seal_is_original() -> Result<(), ResultCodecErrorV1> {
    let original = qualified_fixture(fixture()).capsule;
    for field in 0..9 {
        let mut changed = original.clone();
        let receipt = &mut changed.receipt;
        match field {
            0 => receipt.temporal_execution_digest = digest("changed-execution"),
            1 => receipt.candidate_id = id("changed-candidate"),
            2 => receipt.objective_digest = digest("changed-objective"),
            3 => receipt.dataset_digest = digest("changed-dataset"),
            4 => receipt.snapshot_ids.push(id("changed-snapshot")),
            5 => receipt.claim_scope = EvaluationClaimScopeV1::SystemLongitudinal,
            6 => receipt.publication_digest = digest("changed-publication"),
            7 => receipt.evidence_digest = digest("changed-receipt-evidence"),
            8 => receipt.receipt_seal = digest("changed-private-seal"),
            _ => unreachable!("nine remaining receipt fields"),
        }
        assert!(matches!(
            encode_capsule(&changed, limits()),
            Err(ResultCodecErrorV1::Integrity("qualification receipt"))
        ));
    }
    let mut changed = original;
    changed.receipt.snapshot_ids.clear();
    assert_eq!(
        encode_capsule(&changed, limits()),
        Err(ResultCodecErrorV1::Integrity("qualification receipt"))
    );
    Ok(())
}
