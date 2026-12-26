use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;

use super::*;
use crate::test_support::FixtureValue;
use crate::*;

#[path = "hcsn_fisher_v3_test_fixture.rs"]
mod fixture;
use fixture::*;

#[path = "hcsn_coupled_consumer_v3_tests.rs"]
mod consumer_tests;

#[test]
fn actual_sixteen_adaptive_fisher_candidates_reopen_and_match_native_drift_bits() {
    for record in FISHER.trim().split("\n\n") {
        let fixture = Fixture::new(record);
        assert_eq!(
            fixture.binding.digest().to_string(),
            field(record, "binding_digest")
        );
        assert_eq!(
            encode_hcsn_coupled_parameters_v3(
                fixture.binding.parameter_contract,
                numbers(record, "weights")
                    .try_into()
                    .fixture("five weights"),
            )
            .fixture("encode actual selected weights"),
            fixture.request.payload,
        );
        assert_eq!(
            encode_hcsn_fisher_handoff_v3(&fixture.outcome),
            hex(field(record, "handoff"))
        );
        assert!(fixture.outcome.completed_updates < fixture.binding.max_updates);
        drop(fixture.publish());
        let mut config = fixture.config.clone();
        config.required_current_head = Some(fixture.request.signed_current_head.clone());
        let owner = LearningArtifactOwnerService::open(config).fixture("cold reopen");
        let mut consumer = fixture.load(&owner).fixture("typed consumer");
        let features = numbers(record, "features");
        let contract = fixture.binding.parameter_contract.digest();
        let output = consumer
            .evaluate(&owner, contract, &features, 11)
            .fixture("actual drift");
        let expected = u64::from_str_radix(field(record, "output_word"), 16).fixture("native word");
        assert_eq!(output.drift.to_bits(), expected);
        let mut input = contract.as_array().to_vec();
        for value in &features {
            input.extend_from_slice(&value.to_be_bytes());
        }
        assert_eq!(
            output,
            HcsnCoupledOutputV3 {
                artifact_id: id("hcsn-v3-test-parameters"),
                manifest_digest: fixture.request.admission.validated_manifest.manifest_digest,
                input_digest: Digest32::of_bytes(&input),
                drift: f64::from_bits(expected),
                authority: AuthorityPosture::DENY_ALL,
            }
        );
    }
}

#[test]
fn adaptive_completion_enforces_update_and_actual_filter_attempt_bounds() {
    let mut fixture = Fixture::new(FISHER);
    let original = fixture.outcome.clone();
    for (updates, calls) in [
        (
            fixture.binding.max_updates + 1,
            fixture.binding.max_full_filter_calls,
        ),
        (
            original.completed_updates,
            fixture.binding.max_full_filter_calls + 1,
        ),
        (original.completed_updates, 2 * original.completed_updates),
        (0, 0),
        (u64::MAX, u64::MAX),
    ] {
        fixture.outcome.completed_updates = updates;
        fixture.outcome.full_filter_attempts = calls;
        assert_eq!(
            fixture.prepare().err(),
            Some(HcsnFisherCandidateErrorV3::InvalidCompletion)
        );
    }
    fixture.outcome = original;
    for (updates, calls) in [(0, 96), (4097, 96), (40, 0), (40, 1_000_001)] {
        fixture.binding.max_updates = updates;
        fixture.binding.max_full_filter_calls = calls;
        assert_eq!(
            fixture.prepare().err(),
            Some(HcsnFisherCandidateErrorV3::InvalidBinding)
        );
    }
}

#[test]
fn actual_solver_evaluation_cost_and_native_evidence_are_all_bound() {
    for evidence_index in 0..4 {
        let mut fixture = Fixture::new(FISHER);
        let evidence = [
            &mut fixture.solver,
            &mut fixture.evaluation,
            &mut fixture.cost,
            &mut fixture.native,
        ];
        evidence[evidence_index].push(0);
        assert_eq!(
            fixture.prepare().err(),
            Some(HcsnFisherCandidateErrorV3::EvidenceMismatch)
        );
    }
    let mut fixture = Fixture::new(FISHER);
    fixture.outcome.native_parity_digest = digest("unrelated native execution");
    assert_eq!(
        fixture.prepare().err(),
        Some(HcsnFisherCandidateErrorV3::EvidenceMismatch)
    );
    fixture.outcome.native_parity_digest = fixture.binding.native_parity_digest;
    fixture.solver.clear();
    assert_eq!(
        fixture.prepare().err(),
        Some(HcsnFisherCandidateErrorV3::EvidenceMismatch)
    );
}

#[test]
fn host_source_runtime_clock_and_numeric_contract_cannot_be_rebound() {
    let mut fixture = Fixture::new(FISHER);
    let original = fixture.binding.clone();
    let mut changes = Vec::new();
    let mut changed = original.clone();
    changed.dataset_digest = digest("different source");
    changes.push(changed);
    let mut changed = original.clone();
    changed.runtime_tuple_digest = digest("unrecorded runtime");
    changes.push(changed);
    let mut changed = original.clone();
    changed.time_profile_digest = digest("reset at every window");
    changes.push(changed);
    let mut changed = original.clone();
    changed.training_code_digest = digest("different solver source");
    changes.push(changed);
    let mut changed = original;
    changed.parameter_contract.dynamics_digest = digest("uncoupled fixed first passage");
    changes.push(changed);
    for changed in changes {
        fixture.outcome.binding_digest = changed.digest();
        assert_eq!(
            fixture.prepare().err(),
            Some(HcsnFisherCandidateErrorV3::RequestMismatch)
        );
    }
}

#[test]
fn rehashed_nonfinite_out_of_box_wrong_family_and_trailing_payloads_fail() {
    for mutation in 0..5 {
        let mut fixture = Fixture::new(FISHER);
        let payload = &mut fixture.request.payload;
        match mutation {
            0 => {
                let n = payload.len();
                payload[n - 8..].copy_from_slice(&f64::NAN.to_be_bytes());
            }
            1 => {
                let n = payload.len();
                payload[n - 8..].copy_from_slice(&(-0.1_f64).to_be_bytes());
            }
            2 => {
                let n = payload.len();
                payload[n - 8..].copy_from_slice(&1.01_f64.to_be_bytes());
            }
            3 => payload[..8].copy_from_slice(b"HCSNPB02"),
            4 => payload.push(0),
            _ => unreachable!(),
        }
        fixture.outcome.candidate_digest = Digest32::of_bytes(payload);
        let manifest = &mut fixture.request.admission.validated_manifest.manifest;
        manifest.bytes_digest = fixture.outcome.candidate_digest;
        manifest.encoded_size_bytes = payload.len() as u64;
        assert_eq!(
            fixture.prepare().err(),
            Some(HcsnFisherCandidateErrorV3::PayloadMismatch)
        );
    }
}

#[test]
fn version_method_stop_and_trailing_bytes_cannot_be_relabelled_as_v2() {
    let fixture = Fixture::new(FISHER);
    let original = encode_hcsn_fisher_handoff_v3(&fixture.outcome);
    assert_eq!(
        decode_hcsn_handoff_v2(&original).err(),
        Some(HcsnCandidateErrorV2::InvalidHandoff)
    );
    for index in [0, HANDOFF_MAGIC.len(), HANDOFF_MAGIC.len() + 1] {
        let mut changed = original.clone();
        changed[index] = 255;
        assert_eq!(
            decode_hcsn_fisher_handoff_v3(&changed).err(),
            Some(HcsnFisherCandidateErrorV3::InvalidHandoff)
        );
    }
    let mut trailing = original;
    trailing.push(0);
    assert_eq!(
        decode_hcsn_fisher_handoff_v3(&trailing).err(),
        Some(HcsnFisherCandidateErrorV3::InvalidHandoff)
    );
    assert_eq!(
        decode_hcsn_fisher_handoff_v3(&[]).err(),
        Some(HcsnFisherCandidateErrorV3::InvalidHandoff)
    );
}

#[test]
fn actual_manifest_profiles_and_native_lineage_are_required() {
    let mut fixture = Fixture::new(FISHER);
    fixture
        .request
        .admission
        .validated_manifest
        .manifest
        .schema_profile_digest = HcsnParameterContractV2::schema_digest();
    assert_eq!(
        fixture.prepare().err(),
        Some(HcsnFisherCandidateErrorV3::ManifestMismatch)
    );
    fixture
        .request
        .admission
        .validated_manifest
        .manifest
        .schema_profile_digest = HcsnCoupledContractV3::schema_digest();
    fixture
        .request
        .admission
        .validated_manifest
        .manifest
        .lineage_digests
        .retain(|value| *value != fixture.binding.native_parity_digest);
    assert_eq!(
        fixture.prepare().err(),
        Some(HcsnFisherCandidateErrorV3::MissingLineage)
    );
}

#[test]
fn existing_owner_verifies_signatures_after_v3_content_preparation() {
    let mut fixture = Fixture::new(FISHER);
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
    let signature = fixture.request.signed_current_head.signature;
    fixture.request.signed_current_head.signature[0] ^= 1;
    assert!(
        fixture
            .prepare()
            .fixture("content prepare")
            .publish(&mut owner)
            .is_err()
    );
    fixture.request.signed_current_head.signature = signature;
    assert!(
        fixture
            .prepare()
            .fixture("correct prepare")
            .publish(&mut owner)
            .is_ok()
    );
}
