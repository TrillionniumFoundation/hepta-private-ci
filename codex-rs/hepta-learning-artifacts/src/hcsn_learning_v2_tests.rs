use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;

use super::*;
use crate::hcsn_parameters_v2::HcsnParameterBlockV2;
use crate::test_support::FixtureValue;
use crate::*;

#[path = "hcsn_learning_v2_test_fixture.rs"]
mod fixture;
use fixture::*;

#[test]
fn research_em_and_synthetic_and_real_edits_cross_owner_reopen_and_numeric_use() {
    for record in [EM, EDIT, SHD] {
        let fixture = Fixture::new(record);
        assert_eq!(
            fixture.binding.digest().to_string(),
            field(record, "binding_digest")
        );
        assert_eq!(
            encode_hcsn_parameters_v2(
                fixture.binding.parameter_contract,
                &numbers(record, "weights")
            )
            .fixture("encode"),
            fixture.request.payload
        );
        assert_eq!(
            encode_hcsn_handoff_v2(&fixture.outcome),
            hex(field(record, "handoff"))
        );
        drop(fixture.publish());
        let mut config = fixture.config.clone();
        config.required_current_head = Some(fixture.request.signed_current_head.clone());
        let owner = LearningArtifactOwnerService::open(config).fixture("cold reopen");
        let mut consumer = fixture.load(&owner).fixture("actual typed consumer");
        let features = numbers(record, "features");
        let output = consumer
            .evaluate(
                &owner,
                fixture.binding.parameter_contract.digest(),
                &features,
                11,
            )
            .fixture("actual evaluate");
        let expected = numbers(record, "outputs");
        assert_eq!(output.values.len(), expected.len());
        for (actual, expected) in output.values.iter().zip(expected) {
            assert!((actual - expected).abs() < 2e-14);
        }
        let mut input = fixture
            .binding
            .parameter_contract
            .digest()
            .as_array()
            .to_vec();
        for value in &features {
            input.extend_from_slice(&value.to_be_bytes());
        }
        assert_eq!(
            output,
            HcsnParameterOutputV2 {
                artifact_id: id("hcsn-v2-test-parameters"),
                manifest_digest: fixture.request.admission.validated_manifest.manifest_digest,
                input_digest: Digest32::of_bytes(&input),
                values: output.values.clone(),
                authority: AuthorityPosture::DENY_ALL,
            }
        );
    }
}

#[test]
fn method_relabeling_and_host_input_rebinding_are_rejected() {
    let mut fixture = Fixture::new(EM);
    fixture.outcome.rule = HcsnLearningRuleV2::ProtectedMinimaxEdit;
    assert_eq!(
        fixture.prepare().err(),
        Some(HcsnCandidateErrorV2::LearningRuleMismatch)
    );
    fixture.outcome.rule = fixture.binding.rule;
    let original = fixture.binding.clone();
    for changed in ["dataset", "base", "clock", "features", "code"] {
        let mut forged = original.clone();
        match changed {
            "dataset" => forged.dataset_digest = digest("different source"),
            "base" => forged.base_checkpoint_digest = digest("different model"),
            "clock" => forged.time_profile_digest = digest("persistent membrane clock"),
            "features" => forged.parameter_contract.feature_digest = digest("learned features"),
            "code" => forged.training_code_digest = digest("different solver"),
            _ => panic!("unknown test case"),
        }
        fixture.outcome.binding_digest = forged.digest();
        assert_eq!(
            fixture.prepare().err(),
            Some(HcsnCandidateErrorV2::RequestMismatch)
        );
    }
}

#[test]
fn claimed_completion_does_not_replace_actual_retained_evidence() {
    let mut fixture = Fixture::new(EM);
    fixture.outcome.completed_updates -= 1;
    assert_eq!(
        fixture.prepare().err(),
        Some(HcsnCandidateErrorV2::IncompleteLearning)
    );
    fixture.outcome.completed_updates = fixture.binding.requested_updates;
    fixture.evaluation.push(0);
    assert_eq!(
        fixture.prepare().err(),
        Some(HcsnCandidateErrorV2::EvidenceMismatch)
    );
    fixture.evaluation.pop();
    fixture.solver.clear();
    assert_eq!(
        fixture.prepare().err(),
        Some(HcsnCandidateErrorV2::EvidenceMismatch)
    );
}

#[test]
fn rehashed_nonfinite_wrong_shape_or_extra_payloads_still_fail() {
    for mutation in ["nan", "shape", "family", "tail"] {
        let mut fixture = Fixture::new(EM);
        let payload = &mut fixture.request.payload;
        match mutation {
            "nan" => {
                let start = payload.len() - 8;
                payload[start..].copy_from_slice(&f64::NAN.to_be_bytes());
            }
            "shape" => payload[12] ^= 1,
            "family" => payload[8] = 1,
            "tail" => payload.push(0),
            _ => panic!("unknown mutation"),
        }
        fixture.outcome.candidate_digest = Digest32::of_bytes(payload);
        fixture
            .request
            .admission
            .validated_manifest
            .manifest
            .bytes_digest = fixture.outcome.candidate_digest;
        fixture
            .request
            .admission
            .validated_manifest
            .manifest
            .encoded_size_bytes = payload.len() as u64;
        assert_eq!(
            fixture.prepare().err(),
            Some(HcsnCandidateErrorV2::PayloadMismatch)
        );
    }
}

#[test]
fn profiles_objectives_and_required_source_lineage_are_checked() {
    let mut fixture = Fixture::new(EDIT);
    fixture.request.admission.validated_manifest.manifest.kind = ArtifactKind::Model;
    assert_eq!(
        fixture.prepare().err(),
        Some(HcsnCandidateErrorV2::ManifestMismatch)
    );
    fixture.request.admission.validated_manifest.manifest.kind = ArtifactKind::Parameters;
    fixture
        .request
        .admission
        .validated_manifest
        .manifest
        .objective_class_digest = digest("wrong objective");
    assert_eq!(
        fixture.prepare().err(),
        Some(HcsnCandidateErrorV2::ManifestMismatch)
    );
    fixture
        .request
        .admission
        .validated_manifest
        .manifest
        .objective_class_digest = fixture.binding.objective_class_digest;
    fixture
        .request
        .admission
        .validated_manifest
        .manifest
        .lineage_digests
        .retain(|value| *value != fixture.binding.parameter_contract.feature_digest);
    assert_eq!(
        fixture.prepare().err(),
        Some(HcsnCandidateErrorV2::MissingLineage)
    );
}

#[test]
fn v2_cannot_be_parsed_as_v1_bp_or_accept_unknown_or_trailing_handoffs() {
    let fixture = Fixture::new(EM);
    let handoff = encode_hcsn_handoff_v2(&fixture.outcome);
    assert_eq!(
        decode_hcsn_handoff_v1(&fixture.binding.operation_id, &handoff).err(),
        Some(HcsnCandidateErrorV1::InvalidHandoff)
    );
    let mut extra = handoff.clone();
    extra.push(0);
    assert_eq!(
        decode_hcsn_handoff_v2(&extra).err(),
        Some(HcsnCandidateErrorV2::InvalidHandoff)
    );
    let mut unknown = handoff;
    unknown[HANDOFF_MAGIC.len()] = 255;
    assert_eq!(
        decode_hcsn_handoff_v2(&unknown).err(),
        Some(HcsnCandidateErrorV2::InvalidHandoff)
    );
}

#[test]
fn signatures_are_rechecked_by_the_existing_owner_after_content_preparation() {
    let mut fixture = Fixture::new(EDIT);
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
    let correct = fixture.request.signed_current_head.signature;
    fixture.request.signed_current_head.signature[0] ^= 1;
    assert!(
        fixture
            .prepare()
            .fixture("content prepare")
            .publish(&mut owner)
            .is_err()
    );
    fixture.request.signed_current_head.signature = correct;
    assert!(
        fixture
            .prepare()
            .fixture("correct prepare")
            .publish(&mut owner)
            .is_ok()
    );
}

#[test]
fn withdrawal_blocks_publication_and_a_warm_consumer_cannot_revive_from_backup() {
    let fixture = Fixture::new(EM);
    let prepared = fixture.prepare().fixture("prepare before withdrawal");
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
    fixture.withdraw(&mut owner);
    assert!(prepared.publish(&mut owner).is_err());
    drop(owner);
    let mut owner = fixture.publish();
    let mut consumer = fixture.load(&owner).fixture("load");
    let contract = fixture.binding.parameter_contract.digest();
    consumer
        .evaluate(&owner, contract, &numbers(EM, "features"), 10)
        .fixture("first use");
    fixture.withdraw(&mut owner);
    assert!(matches!(
        consumer.evaluate(&owner, contract, &numbers(EM, "features"), 11),
        Err(HcsnParameterConsumerErrorV2::Manifest(
            ArtifactClosureError::WithdrawnDataset
        ))
    ));
    drop(owner);
    let mut config = fixture.config.clone();
    config.required_current_head = Some(fixture.request.signed_current_head.clone());
    let backup = LearningArtifactOwnerService::open(config).fixture("test old withdrawal backup");
    assert!(matches!(
        consumer.evaluate(&backup, contract, &numbers(EM, "features"), 12),
        Err(HcsnParameterConsumerErrorV2::Unavailable)
    ));
}

#[test]
fn foreign_owner_frontier_and_expired_or_backwards_time_close_consumers() {
    let fixture = Fixture::new(EM);
    let owner = fixture.publish();
    let other = Fixture::new(EDIT);
    let foreign_owner = other.publish();
    let contract = fixture.binding.parameter_contract.digest();
    let mut consumer = fixture.load(&owner).fixture("load");
    assert!(
        consumer
            .evaluate(&foreign_owner, contract, &numbers(EM, "features"), 11)
            .is_err()
    );
    assert!(matches!(
        consumer.evaluate(&owner, contract, &numbers(EM, "features"), 12),
        Err(HcsnParameterConsumerErrorV2::Unavailable)
    ));
    for now in [9, 1001] {
        let mut consumer = fixture.load(&owner).fixture("reload");
        assert!(matches!(
            consumer.evaluate(&owner, contract, &numbers(EM, "features"), now),
            Err(HcsnParameterConsumerErrorV2::OwnerUnavailable)
        ));
    }
}

#[test]
fn input_contract_nonfinite_values_and_numeric_overflow_close_consumers() {
    let fixture = Fixture::new(EM);
    let owner = fixture.publish();
    let contract = fixture.binding.parameter_contract.digest();
    let mut consumer = fixture.load(&owner).fixture("load");
    assert!(matches!(
        consumer.evaluate(
            &owner,
            digest("different feature model"),
            &numbers(EM, "features"),
            11
        ),
        Err(HcsnParameterConsumerErrorV2::InputContractMismatch)
    ));
    let mut consumer = fixture.load(&owner).fixture("reload");
    assert!(matches!(
        consumer.evaluate(&owner, contract, &[f64::NAN, 0.0, 0.0], 11),
        Err(HcsnParameterConsumerErrorV2::Numeric(
            HcsnParameterErrorV2::InvalidInput
        ))
    ));
    assert!(matches!(
        consumer.evaluate(&owner, contract, &numbers(EM, "features"), 12),
        Err(HcsnParameterConsumerErrorV2::Unavailable)
    ));
    let mut consumer = fixture.load(&owner).fixture("reload");
    assert!(matches!(
        consumer.evaluate(&owner, contract, &[f64::MAX; 3], 11),
        Err(HcsnParameterConsumerErrorV2::Numeric(
            HcsnParameterErrorV2::NonFiniteOutput
        ))
    ));
}

#[test]
fn bounded_family_shapes_and_cold_payload_tampering_are_rejected() {
    let mut contract = binding(EM).parameter_contract;
    contract.input_width = 4097;
    assert_eq!(
        encode_hcsn_parameters_v2(contract, &[]),
        Err(HcsnParameterErrorV2::InvalidContract)
    );
    contract.input_width = 3;
    contract.output_width = 2;
    assert!(HcsnParameterBlockV2::decode(&hex(field(EM, "payload")), contract).is_err());
    let fixture = Fixture::new(EM);
    let owner = fixture.publish();
    drop(fixture.load(&owner).fixture("first load"));
    std::fs::write(
        fixture.root.path().join("consumer-payload"),
        b"replacement payload",
    )
    .fixture("tamper");
    assert!(fixture.load(&owner).is_err());
}

#[test]
fn cold_loading_rechecks_host_source_and_model_bindings() {
    let mut fixture = Fixture::new(EM);
    let owner = fixture.publish();
    fixture.binding.time_profile_digest = digest("new membrane clock");
    assert!(matches!(
        fixture.load(&owner),
        Err(HcsnParameterConsumerErrorV2::Binding(
            HcsnCandidateErrorV2::MissingLineage
        ))
    ));
    fixture.binding = binding(EM);
    fixture.binding.dataset_digest = digest("unadmitted dataset");
    assert!(matches!(
        fixture.load(&owner),
        Err(HcsnParameterConsumerErrorV2::Binding(
            HcsnCandidateErrorV2::ManifestMismatch
        ))
    ));
}
