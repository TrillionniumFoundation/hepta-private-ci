//! Typed transport for HIA-owned profile and evaluator preimages.
//! Existing callers validate shape; only admitted bytes reach standard hashing.
use crate::qualified::CanonicalPolicyProfileV1;
use crate::qualified::CanonicalRiskRuleV1;
use crate::qualified::canonical_policy_profile_digest_v1;
use crate::runtime_commitment::RuntimeCommitmentError;
use codex_hepta_types::Digest32;

#[path = "profile_encoding_reply.rs"]
mod reply;

const SENTINEL: u8 = 0xa5;
const OUTPUT_CAPACITY: usize = 2048;

#[derive(Clone, Copy)]
enum Operation {
    Profile,
    Qualification(Digest32),
}

impl Operation {
    const fn code(self) -> u64 {
        match self {
            Self::Profile => 0,
            Self::Qualification(_) => 1,
        }
    }
    const fn source_len(self) -> usize {
        match self {
            Self::Profile => 584,
            Self::Qualification(_) => 616,
        }
    }
}

pub(crate) fn profile_digest(profile: &CanonicalPolicyProfileV1) -> Digest32 {
    Digest32::of_bytes(&encode(profile, Operation::Profile))
}

pub(crate) fn qualification_payload(
    profile: &CanonicalPolicyProfileV1,
) -> Result<Vec<u8>, RuntimeCommitmentError> {
    let profile_digest = canonical_policy_profile_digest_v1(profile)?;
    Ok(encode(profile, Operation::Qualification(profile_digest)))
}

fn profile_digests(profile: &CanonicalPolicyProfileV1) -> [Digest32; 11] {
    [
        profile.policy_digest,
        profile.objective_class_digest,
        profile.scorer.model_digest,
        profile.scorer.feature_schema_digest,
        profile.scorer.output_schema_digest,
        profile.scorer.score_semantics_digest,
        profile.scorer.scorer_contract_digest,
        profile.calibration_dataset_digest,
        profile.ood_dataset_digest,
        profile.calibration_artifact_digest,
        profile.ood_artifact_digest,
    ]
}

const fn risk_tag(rule: CanonicalRiskRuleV1) -> u64 {
    match rule {
        CanonicalRiskRuleV1::HighOnlySlowPath => 13001,
        CanonicalRiskRuleV1::ElevatedAndHighSlowPath => 13002,
        CanonicalRiskRuleV1::AlwaysSlowPath => 13003,
    }
}

fn words(bytes: &mut Vec<u8>, values: &[u64]) {
    for value in values {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
}

fn source_frame(profile: &CanonicalPolicyProfileV1, operation: Operation) -> Vec<u8> {
    let mut bytes = Vec::with_capacity(operation.source_len());
    words(&mut bytes, &[1, operation.code(), 0, 0]);
    let id = profile.profile_id.as_str().as_bytes();
    let length =
        u64::try_from(id.len()).unwrap_or_else(|_| panic!("bounded profile identifier length"));
    assert!((1..=128).contains(&id.len()), "original StableId bound");
    words(&mut bytes, &[length]);
    bytes.extend_from_slice(id);
    bytes.resize(168, 0);
    for digest in profile_digests(profile) {
        bytes.extend_from_slice(digest.as_array());
    }
    words(
        &mut bytes,
        &[
            profile.generation,
            profile.valid_from_sequence,
            profile.expires_after_sequence,
            profile.minimum_confidence.raw(),
            u64::from(profile.maximum_ece_ppm),
            u64::from(profile.maximum_ood_false_acceptance_ppm),
            profile.maximum_in_domain_score.raw(),
            risk_tag(profile.risk_rule),
        ],
    );
    if let Operation::Qualification(profile_digest) = operation {
        bytes.extend_from_slice(profile_digest.as_array());
    }
    assert!(bytes.len() == operation.source_len(), "profile frame size");
    bytes
}

fn encode(profile: &CanonicalPolicyProfileV1, operation: Operation) -> Vec<u8> {
    let source = source_frame(profile, operation);
    let original = source.clone();
    let mut output = vec![SENTINEL; OUTPUT_CAPACITY];
    let written = codex_utils_hia_native::intuition_profile_encoding(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("HIA profile encoding ABI failed: {error}"));
    assert!(source == original, "HIA profile encoding changed its input");
    reply::admit(profile, operation, &original, written, &output)
        .unwrap_or_else(|| panic!("HIA profile encoding reply differs"))
        .to_vec()
}

#[cfg(test)]
#[path = "profile_encoding_reply_tests.rs"]
mod tests;
