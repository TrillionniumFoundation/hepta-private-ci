use super::*;

use crate::AnchoredHeadPriorV1;
use crate::HeadStatisticsV1;
use crate::HeadTrainingRowV1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use crate::propose_cell_head_ridge_v1;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("cell head payload fixture: {error:?}"),
    }
}
fn id(value: &str) -> StableId {
    must(StableId::new(value))
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn fixture() -> CellHeadRidgeCandidateV1 {
    let cell = id("cell:payload");
    let generation = must(Generation::new(7));
    let encoder = digest("fixture:encoder");
    let weights = vec![0; 4];
    let bias = vec![0, 0, Q / 8, Q / 4];
    let head_digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder,
        /*input_width*/ 1,
        /*action_width*/ 2,
        &weights,
        &bias,
        Q / 2,
    );
    let source = must(CellHeadV1::new(
        cell,
        generation,
        encoder,
        head_digest,
        /*input_width*/ 1,
        /*action_width*/ 2,
        weights,
        bias,
        Q / 2,
    ));
    let action_ids = vec![id("left"), id("right")];
    let prior = must(AnchoredHeadPriorV1::from_cell_head(
        &source,
        action_ids.clone(),
        Q,
    ));
    let contract = HeadLearningContractV1 {
        encoder_digest: encoder,
        feature_schema_digest: digest("fixture:feature"),
        normalization_digest: digest("fixture:normalization"),
        target_units_digest: digest("fixture:units"),
        objective_digest: anchored_head_ridge_objective_v1(),
        prior_digest: prior.digest(),
        generation,
        feature_width: 1,
        action_ids,
    };
    let rows = [-Q, Q]
        .iter()
        .enumerate()
        .map(|(index, &x)| HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(&index.to_be_bytes()),
            features_q24: vec![x],
            targets_q24: if index == 0 { vec![Q, 0] } else { vec![0, Q] },
        })
        .collect::<Vec<_>>();
    let statistics = must(HeadStatisticsV1::from_rows(contract.clone(), &rows));
    let declaration = CellHeadLearningDeclarationV1 {
        semantic_owner_record_digest: digest("fixture:semantic-owner-record"),
        source_head_digest: source.head_digest(),
        contract,
    };
    must(propose_cell_head_ridge_v1(
        &source,
        &declaration,
        &statistics,
        Q,
        8 * Q as u64,
    ))
}

fn decode(bytes: &[u8]) -> Result<LoadedCellHeadPayloadV1, CellHeadPayloadErrorV1> {
    LoadedCellHeadPayloadV1::from_payload(bytes, Digest32::of_bytes(bytes))
}

fn changed(mutator: impl FnOnce(&mut Payload)) -> Vec<u8> {
    let bytes = must(encode_cell_head_ridge_payload_v1(&fixture()));
    let mut wire: Payload = must(serde_json::from_slice(&bytes));
    mutator(&mut wire);
    must(serde_json::to_vec(&wire))
}

struct Echo;
impl SharedEncoderDriver for Echo {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

#[test]
fn cell_head_payload_roundtrip_evaluates_after_candidate_drop() {
    let candidate = fixture();
    let expected = candidate.head().clone();
    let declaration = candidate.declaration().clone();
    let bytes = must(encode_cell_head_ridge_payload_v1(&candidate));
    let loaded = must(decode(&bytes));
    assert_eq!(loaded.candidate_digest(), candidate.candidate_digest());
    assert_eq!(
        loaded.statistics_digest(),
        candidate.solution().statistics_digest
    );
    assert_eq!(loaded.declaration(), &declaration);
    assert_eq!(loaded.authority(), AuthorityPosture::DENY_ALL);
    drop(candidate);
    let mut owner = must(SharedEncoderOwnerV1::new(
        expected.encoder_digest(),
        expected.generation(),
        Echo,
    ));
    let input = vec![Q / 2];
    let batch = must(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: id("request:payload"),
            generation: expected.generation(),
            encoder_digest: expected.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_features_q24: input,
        },
        std::slice::from_ref(expected.cell_id()),
    ));
    assert_eq!(loaded.head(), &expected);
    assert_eq!(
        must(loaded.head().evaluate(&batch)),
        must(expected.evaluate(&batch))
    );
}

#[test]
fn cell_head_payload_requires_external_pin_canonical_encoding_and_bounds() {
    let bytes = must(encode_cell_head_ridge_payload_v1(&fixture()));
    assert_eq!(
        LoadedCellHeadPayloadV1::from_payload(&bytes, Digest32::ZERO),
        Err(CellHeadPayloadErrorV1::PayloadDigest)
    );
    assert_eq!(
        LoadedCellHeadPayloadV1::from_payload(&bytes, digest("wrong")),
        Err(CellHeadPayloadErrorV1::PayloadDigest)
    );
    let mut padded = b" ".to_vec();
    padded.extend_from_slice(&bytes);
    assert_eq!(decode(&padded), Err(CellHeadPayloadErrorV1::Encoding));
    let mut unknown = bytes.clone();
    unknown.pop();
    unknown.extend_from_slice(br#","unknown":1}"#);
    assert_eq!(decode(&unknown), Err(CellHeadPayloadErrorV1::Encoding));
    assert_eq!(decode(&[]), Err(CellHeadPayloadErrorV1::Bounds));
    assert_eq!(
        decode(&vec![b' '; MAX_PAYLOAD_BYTES + 1]),
        Err(CellHeadPayloadErrorV1::Bounds)
    );
}

#[test]
fn cell_head_payload_rejects_action_semantic_and_numeric_substitution() {
    let permuted = changed(|wire| wire.contract.action_ids.swap(0, 1));
    assert_eq!(
        decode(&permuted),
        Err(CellHeadPayloadErrorV1::CandidateDigest)
    );
    let altered = changed(|wire| wire.head.weights_q24[0] += 1);
    assert!(matches!(
        decode(&altered),
        Err(CellHeadPayloadErrorV1::Head(_))
    ));
}

#[test]
fn cell_head_payload_rejects_budget_and_statistics_substitution() {
    let altered = changed(|wire| wire.maximum_delta_l2_q24 += 1);
    assert_eq!(
        decode(&altered),
        Err(CellHeadPayloadErrorV1::CandidateDigest)
    );
    let altered = changed(|wire| wire.statistics_digest[0] ^= 1);
    assert_eq!(
        decode(&altered),
        Err(CellHeadPayloadErrorV1::CandidateDigest)
    );
}

#[test]
fn cell_head_payload_rejects_generation_authority_and_source_drift() {
    let altered = changed(|wire| wire.contract.generation += 1);
    assert_eq!(decode(&altered), Err(CellHeadPayloadErrorV1::Contract));
    let altered = changed(|wire| wire.authority = "ALLOW_ALL".to_owned());
    assert_eq!(decode(&altered), Err(CellHeadPayloadErrorV1::Contract));
    let altered = changed(|wire| wire.source_head_digest[0] ^= 1);
    assert_eq!(
        decode(&altered),
        Err(CellHeadPayloadErrorV1::CandidateDigest)
    );
    let altered = changed(|wire| wire.semantic_owner_record_digest = [0; 32]);
    assert_eq!(decode(&altered), Err(CellHeadPayloadErrorV1::Contract));
}
