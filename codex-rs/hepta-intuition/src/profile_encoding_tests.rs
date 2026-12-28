use crate::CanonicalPolicyProfileV1;
use crate::CanonicalRiskRuleV1;
use crate::LearnedScorerContractV1;
use crate::canonical_policy_profile_digest_v1;
use crate::canonical_profile_qualification_payload_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

mod original {
    use crate::CalibratedError;
    use crate::CanonicalPolicyProfileV1;
    use crate::CanonicalRiskRuleV1;
    use crate::QualifiedCalibratedError;
    use crate::RuntimeCommitmentError;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::StableId;

    include!(
        "../../../hia/tests/fixtures/intuition_profile_encoding/validate_profile_shape.rs.txt"
    );
    include!("../../../hia/tests/fixtures/intuition_profile_encoding/push_id.rs.txt");
    include!("../../../hia/tests/fixtures/intuition_profile_encoding/risk_rule_code.rs.txt");
    include!(
        "../../../hia/tests/fixtures/intuition_profile_encoding/canonical_policy_profile_digest_v1.rs.txt"
    );
    include!(
        "../../../hia/tests/fixtures/intuition_profile_encoding/canonical_profile_qualification_payload_v1.rs.txt"
    );
}

pub(crate) fn fixture(seed: usize) -> CanonicalPolicyProfileV1 {
    let lengths = [1, 2, 7, 63, 127, 128];
    let length = lengths[seed % lengths.len()];
    let alphabet = b"Az09._-:";
    let name: String = (0..length)
        .map(|index| char::from(alphabet[(index + seed) % alphabet.len()]))
        .collect();
    let digests: [Digest32; 11] = std::array::from_fn(|index| {
        let mut bytes = [0_u8; 32];
        for (position, byte) in bytes.iter_mut().enumerate() {
            *byte = u8::try_from((seed + 19 * index + position) % 256)
                .unwrap_or_else(|_| panic!("bounded fixture octet"));
        }
        bytes[0] =
            u8::try_from(index + 1).unwrap_or_else(|_| panic!("bounded fixture digest index"));
        Digest32::from_array(bytes)
    });
    let generations = [1, 1_u64 << 32, 1_u64 << 63, u64::MAX];
    let windows = [
        (0, 0),
        (0, u64::MAX),
        (1_u64 << 63, u64::MAX),
        (u64::MAX, u64::MAX),
    ];
    let (valid_from_sequence, expires_after_sequence) = windows[(seed / 3) % windows.len()];
    let probabilities = [0, 1, (1_u64 << 32) - 1, 1_u64 << 32];
    let ppm = [0, 1, 1_000_000, 1_000_001, u32::MAX];
    CanonicalPolicyProfileV1 {
        profile_id: StableId::new(name).unwrap_or_else(|error| panic!("original ID: {error}")),
        policy_digest: digests[0],
        objective_class_digest: digests[1],
        generation: generations[(seed / 5) % generations.len()],
        valid_from_sequence,
        expires_after_sequence,
        minimum_confidence: ProbabilityQ32::from_raw(probabilities[seed % probabilities.len()])
            .unwrap_or_else(|error| panic!("original probability: {error}")),
        maximum_ece_ppm: ppm[seed % ppm.len()],
        maximum_ood_false_acceptance_ppm: ppm[(seed / 7) % ppm.len()],
        maximum_in_domain_score: ProbabilityQ32::from_raw(
            probabilities[(seed / 11) % probabilities.len()],
        )
        .unwrap_or_else(|error| panic!("original probability: {error}")),
        risk_rule: match seed % 3 {
            0 => CanonicalRiskRuleV1::HighOnlySlowPath,
            1 => CanonicalRiskRuleV1::ElevatedAndHighSlowPath,
            _ => CanonicalRiskRuleV1::AlwaysSlowPath,
        },
        scorer: LearnedScorerContractV1 {
            model_digest: digests[2],
            feature_schema_digest: digests[3],
            output_schema_digest: digests[4],
            score_semantics_digest: digests[5],
            scorer_contract_digest: digests[6],
        },
        calibration_dataset_digest: digests[7],
        ood_dataset_digest: digests[8],
        calibration_artifact_digest: digests[9],
        ood_artifact_digest: digests[10],
    }
}

fn clear_digest(profile: &mut CanonicalPolicyProfileV1, index: usize) {
    let digest = match index {
        0 => &mut profile.policy_digest,
        1 => &mut profile.objective_class_digest,
        2 => &mut profile.scorer.model_digest,
        3 => &mut profile.scorer.feature_schema_digest,
        4 => &mut profile.scorer.output_schema_digest,
        5 => &mut profile.scorer.score_semantics_digest,
        6 => &mut profile.scorer.scorer_contract_digest,
        7 => &mut profile.calibration_dataset_digest,
        8 => &mut profile.ood_dataset_digest,
        9 => &mut profile.calibration_artifact_digest,
        10 => &mut profile.ood_artifact_digest,
        _ => panic!("fixture digest index"),
    };
    *digest = Digest32::ZERO;
}

fn compare_original(profile: &CanonicalPolicyProfileV1) {
    assert_eq!(
        canonical_policy_profile_digest_v1(profile),
        original::canonical_policy_profile_digest_v1(profile),
    );
    assert_eq!(
        canonical_profile_qualification_payload_v1(profile),
        original::canonical_profile_qualification_payload_v1(profile),
    );
}

#[test]
fn profile_and_evaluator_payload_match_complete_frozen_helpers() {
    for seed in 0..384 {
        compare_original(&fixture(seed));
    }
}

#[test]
fn public_profile_fields_preserve_all_original_first_errors() {
    for first in 0..11 {
        for second in first..11 {
            let mut profile = fixture(first * 11 + second);
            clear_digest(&mut profile, first);
            clear_digest(&mut profile, second);
            profile.generation = 0;
            profile.valid_from_sequence = u64::MAX;
            profile.expires_after_sequence = 0;
            compare_original(&profile);
        }
    }
    let mut profile = fixture(/*seed*/ 0);
    profile.generation = 0;
    profile.valid_from_sequence = 1;
    profile.expires_after_sequence = 0;
    compare_original(&profile);
    profile.generation = u64::MAX;
    compare_original(&profile);
}

#[test]
fn profile_helper_keeps_full_ppm_probability_and_unsigned_window_domains() {
    let mut profile = fixture(/*seed*/ 5);
    profile.maximum_ece_ppm = u32::MAX;
    profile.maximum_ood_false_acceptance_ppm = u32::MAX;
    profile.minimum_confidence = ProbabilityQ32::ONE;
    profile.maximum_in_domain_score = ProbabilityQ32::ONE;
    profile.generation = u64::MAX;
    profile.valid_from_sequence = u64::MAX;
    profile.expires_after_sequence = u64::MAX;
    assert!(canonical_policy_profile_digest_v1(&profile).is_ok());
    compare_original(&profile);
    profile.valid_from_sequence = 0;
    compare_original(&profile);
}
