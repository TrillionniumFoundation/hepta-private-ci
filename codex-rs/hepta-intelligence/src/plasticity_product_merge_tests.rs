//! Admission and replay regressions using the actual product fixture.
use super::*;
use codex_hepta_plasticity::AppendDisposition;
use pretty_assertions::assert_eq;

#[test]
fn original_v2_signed_admission_validates_appends_and_replays_without_reencoding() {
    let fixture = Fixture::new(false);
    let mut request = fixture.request();
    let original_payload = original16_v2_writer_bytes(&request.admission);
    assert_eq!(
        plasticity_admission_signing_payload_v2(&request.admission),
        original_payload
    );
    request.admission_attestation =
        fixture.sign(1, LearningEvidenceRoleV1::Observer, &original_payload);
    let retained_signature = request.admission_attestation.clone();
    let binding =
        validate_authenticated_parameter_plasticity_v1(request.clone(), &fixture.verifier, 50)
            .expect("original v2 signature passes pure admission");
    let mut writer = writer();
    let mut anchor = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let original = propose_authenticated_parameter_plasticity_v1(
        request.clone(),
        &fixture.verifier,
        &mut writer,
        &mut anchor,
        50,
    )
    .expect("original v2 signature appends one qualified proposal");
    assert!(binding.matches_product(&original));
    assert_eq!(original.qualifications, vec![fixture.qualification.clone()]);
    let replayed = replay_authenticated_parameter_plasticity_v1(
        request.clone(),
        &fixture.verifier,
        &mut writer,
        &mut anchor,
        51,
    )
    .expect("retained v2 signature passes current replay");
    assert_eq!(request.admission_attestation, retained_signature);
    assert_eq!(replayed.registry.disposition, AppendDisposition::Unchanged);
    assert_eq!(replayed.proposal, original.proposal);
    assert_eq!(replayed.qualifications, original.qualifications);
    assert!(binding.matches_product(&replayed));
    assert_eq!(writer.record_count().expect("retained count"), 1);
}

#[test]
fn original_v2_signature_binds_frontiers_and_authenticates_before_writes() {
    let fixture = Fixture::new(false);
    let mut request = fixture.request();
    request.admission_attestation = fixture.sign(
        1,
        LearningEvidenceRoleV1::Observer,
        &original16_v2_writer_bytes(&request.admission),
    );
    let mut writer = writer();
    let mut anchor = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let before = anchor.clone();
    let mut changed = request.clone();
    changed.admission.artifact_registry_head_digest = digest("changed-original-v2-head");
    assert!(matches!(
        propose_authenticated_parameter_plasticity_v1(
            changed,
            &fixture.verifier,
            &mut writer,
            &mut anchor,
            50,
        ),
        Err(ParameterPlasticityProductErrorV1::AdmissionEvidence(
            SignedEvidenceError::PayloadMismatch
        ))
    ));
    request.admission_attestation.signature[0] ^= 1;
    assert!(matches!(
        propose_authenticated_parameter_plasticity_v1(
            request,
            &fixture.verifier,
            &mut writer,
            &mut anchor,
            50,
        ),
        Err(ParameterPlasticityProductErrorV1::AdmissionEvidence(_))
    ));
    assert_eq!(writer.record_count().expect("untouched count"), 0);
    assert_eq!(writer.state(), PlasticityWriterStateV1::Healthy);
    assert_eq!(anchor, before);
}

#[test]
fn pure_binding_matches_exact_qualification_lists_for_update_and_no_update() {
    let fixture = Fixture::new(false);
    for request in [fixture.request(), fixture.no_change_request()] {
        let binding =
            validate_authenticated_parameter_plasticity_v1(request.clone(), &fixture.verifier, 50)
                .expect("pure admission");
        let mut writer = writer();
        let mut anchor = AnchorCommitter {
            accept: true,
            ..AnchorCommitter::default()
        };
        let receipt = propose_authenticated_parameter_plasticity_v1(
            request,
            &fixture.verifier,
            &mut writer,
            &mut anchor,
            50,
        )
        .expect("same product write");
        assert!(binding.matches_product(&receipt));
        let mut changed = receipt.clone();
        if receipt.disposition == ParameterPlasticityDispositionV1::UpdateCandidates {
            assert_eq!(receipt.qualifications, vec![fixture.qualification.clone()]);
            changed.qualifications.clear();
        } else {
            assert!(receipt.qualifications.is_empty());
            changed.qualifications.push(fixture.qualification.clone());
        }
        assert!(!binding.matches_product(&changed));
        assert_eq!(writer.record_count().expect("one exact record"), 1);
    }
}

#[test]
fn retained_replay_revalidates_qualification_before_anchor_or_registry_effects() {
    let fixture = Fixture::new(false);
    let mut writer = writer();
    let mut anchor = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let original = propose_authenticated_parameter_plasticity_v1(
        fixture.request(),
        &fixture.verifier,
        &mut writer,
        &mut anchor,
        50,
    )
    .expect("original qualified proposal");
    let before = anchor.clone();
    let mut changed = fixture.request();
    changed.evaluations[0].qualification.publication_digest = digest("changed-publication");
    assert!(matches!(
        replay_authenticated_parameter_plasticity_v1(
            changed,
            &fixture.verifier,
            &mut writer,
            &mut anchor,
            51,
        ),
        Err(ParameterPlasticityProductErrorV1::Qualification(_))
    ));
    assert_eq!(writer.state(), PlasticityWriterStateV1::Healthy);
    assert_eq!(writer.record_count().expect("unchanged history"), 1);
    assert_eq!(
        writer.current_anchor().expect("healthy anchor"),
        Some(original.committed_registry_anchor)
    );
    assert_eq!(anchor, before);
}

fn original16_v2_writer_bytes(evidence: &PlasticityAdmissionEvidenceV1) -> Vec<u8> {
    let mut bytes = b"hepta.intelligence.plasticity-admission.v2\0".to_vec();
    original_push_id(&mut bytes, &evidence.baseline_id);
    for digest in [
        evidence.objective_digest,
        evidence.selected_artifact_digest,
        evidence.artifact_registry_binding,
        evidence.artifact_registry_head_digest,
        evidence.qualification_evidence_head_digest,
        evidence.owner_evidence_set_digest,
        evidence.generator_coverage_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    original_push_id(&mut bytes, &evidence.window.window_id);
    bytes.extend_from_slice(evidence.window.window_digest.as_array());
    bytes.extend_from_slice(&evidence.baseline_generation.get().to_be_bytes());
    bytes.extend_from_slice(&evidence.candidate_generation.get().to_be_bytes());
    for digest in [
        evidence.dataset_digest,
        evidence.update_rule_digest,
        evidence.modulator_digest,
        evidence.modulator_broadcast_digest,
        evidence.eligibility_digest,
        evidence.generator_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes
}

fn original_push_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(&(value.as_str().len() as u64).to_be_bytes());
    bytes.extend_from_slice(value.as_str().as_bytes());
}
