use super::*;
use std::fmt;

use crate::anchored_head_campaign::tests::fixture;
use crate::anchored_head_campaign::tests::part;
use crate::anchored_head_campaign::tests::removal;
use crate::canonical_cell_head_digest_v1;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("payload fixture: {error:?}"),
    }
}
fn pin(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn campaign() -> AnchoredCellHeadCampaignV1 {
    let empty = fixture(Q / 4, 7);
    let a = part(&empty, "a", 1, Q);
    let b = part(&empty, "b", 2, -Q);
    let first = must(empty.revise(empty.digest(), &[], &[a]));
    must(first.revise(first.digest(), &[], &[b]))
}
fn decode(bytes: &[u8]) -> Result<LoadedAnchoredCellHeadPayloadV1, Error> {
    LoadedAnchoredCellHeadPayloadV1::from_payload(bytes, Digest32::of_bytes(bytes))
}
fn changed(mutator: impl FnOnce(&mut Payload)) -> Vec<u8> {
    let bytes = must(encode_cell_head_campaign_payload_v1(&campaign()));
    let mut wire: Payload = must(serde_json::from_slice(&bytes));
    mutator(&mut wire);
    must(serde_json::to_vec(&wire))
}
fn rehash(wire: &mut Payload) {
    wire.head.head_digest = canonical_cell_head_digest_v1(
        &must(StableId::new(&wire.head.cell_id)),
        must(Generation::new(wire.head.generation)),
        Digest32::from_array(wire.contract.encoder_digest),
        wire.contract.feature_width,
        wire.contract.action_ids.len(),
        &wire.head.weights_q24,
        &wire.head.bias_q24,
        wire.head.abstain_threshold_q24,
    )
    .into_array();
}

#[test]
fn cold_payload_keeps_fixed_contract_and_actual_second_successor() {
    let current = campaign();
    let expected = current.head().clone();
    let bytes = must(encode_cell_head_campaign_payload_v1(&current));
    let loaded = must(decode(&bytes));
    assert_eq!(loaded.campaign_digest(), current.digest());
    assert_eq!(loaded.parent_campaign_digest(), current.parent_digest());
    assert_eq!(loaded.window_digest(), current.window().digest());
    let statistics = must(current.window().statistics().ok_or("expected statistics"));
    assert_eq!(loaded.statistics_digest(), Some(must(statistics.digest())));
    assert_eq!(
        loaded.partition_source_bindings().collect::<Vec<_>>(),
        current
            .window()
            .partitions()
            .map(|part| (part.partition_id(), part.source_binding_digest()))
            .collect::<Vec<_>>()
    );
    assert_eq!(loaded.declaration(), current.anchor_declaration());
    assert_eq!(loaded.declaration().contract.generation.get(), 7);
    assert_eq!(loaded.head().generation().get(), 9);
    assert_eq!(loaded.head().bias_q24()[0], 1_398_101);
    assert_eq!(loaded.authority(), AuthorityPosture::DENY_ALL);
    drop(current);
    assert_eq!(loaded.head(), &expected);
}

#[test]
fn full_withdrawal_serializes_anchor_without_statistics_or_solver() {
    let current = campaign();
    let removals = current
        .window()
        .partitions()
        .map(removal)
        .collect::<Vec<_>>();
    let cleared = must(current.revise(current.digest(), &removals, &[]));
    let bytes = must(encode_cell_head_campaign_payload_v1(&cleared));
    let loaded = must(decode(&bytes));
    assert_eq!(loaded.statistics_digest(), None);
    assert_eq!(loaded.partition_source_bindings().len(), 0);
    assert_eq!(loaded.head().generation().get(), 10);
    assert_eq!(loaded.declaration().contract.generation.get(), 7);
    assert_eq!(
        loaded.head().weights_q24(),
        loaded.anchor_head().weights_q24()
    );
    assert_eq!(loaded.head().bias_q24(), loaded.anchor_head().bias_q24());
    let mut wire: Payload = must(serde_json::from_slice(&bytes));
    wire.head.bias_q24[0] += 1;
    rehash(&mut wire);
    assert_eq!(
        decode(&must(serde_json::to_vec(&wire))),
        Err(Error::Contract)
    );
    assert_eq!(
        encode_cell_head_campaign_payload_v1(&fixture(0, 7)),
        Err(Error::Contract)
    );
}

#[test]
fn exact_pin_canonical_encoding_and_size_bound_are_required() {
    let bytes = must(encode_cell_head_campaign_payload_v1(&campaign()));
    for expected in [Digest32::ZERO, pin("wrong")] {
        assert_eq!(
            LoadedAnchoredCellHeadPayloadV1::from_payload(&bytes, expected),
            Err(Error::PayloadDigest)
        );
    }
    let mut padded = b" ".to_vec();
    padded.extend_from_slice(&bytes);
    assert_eq!(decode(&padded), Err(Error::Encoding));
    let mut unknown = bytes;
    unknown.pop();
    unknown.extend_from_slice(br#","unknown":true}"#);
    assert_eq!(decode(&unknown), Err(Error::Encoding));
    assert_eq!(decode(&[]), Err(Error::Bounds));
    assert_eq!(
        decode(&vec![b' '; MAX_PAYLOAD_BYTES + 1]),
        Err(Error::Bounds)
    );
}

#[test]
fn identity_and_generation_reject_independent_field_changes() {
    let cases: &[fn(&mut Payload)] = &[
        |w| w.schema.push('x'),
        |w| w.authority = "ALLOW".into(),
        |w| w.semantic_owner_record_digest = [0; 32],
        |w| w.source_head_digest = pin("other-anchor").into_array(),
        |w| w.parent_campaign_digest = pin("other-parent").into_array(),
        |w| w.lambda_q24 = 2 * Q,
        |w| w.contract.generation += 1,
        |w| w.head.generation += 1,
        |w| w.window.revision = u64::MAX,
        |w| w.window.window_id.push('x'),
        |w| w.window.maximum_partitions -= 1,
        |w| w.window.partitions[0].partition_id.push('x'),
        |w| w.window.partitions[0].source_binding_digest = pin("other-source").into_array(),
        |w| w.window.partitions[0].statistics_digest = pin("other-data").into_array(),
        |w| w.window.partitions.swap(0, 1),
        |w| w.window.statistics_digest = None,
        |w| w.solver_digest = Some(pin("other-solve").into_array()),
        |w| w.solver_digest = None,
        |w| w.maximum_anchor_delta_l2_q24 = 0,
        |w| w.maximum_step_delta_l2_q24 = 0,
        |w| w.step_squared_l2_q48 += 1,
    ];
    for (index, mutate) in cases.iter().enumerate() {
        assert!(decode(&changed(mutate)).is_err(), "mutation {index}");
    }
}

#[test]
fn canonical_head_cannot_change_non_action_rows_or_threshold() {
    assert_eq!(
        decode(&changed(|wire| {
            wire.head.bias_q24[1] += 1;
            rehash(wire);
        })),
        Err(Error::Contract)
    );
    assert_eq!(
        decode(&changed(|wire| {
            wire.head.weights_q24[1] += 1;
            rehash(wire);
        })),
        Err(Error::Contract)
    );
    assert_eq!(
        decode(&changed(|wire| {
            wire.head.abstain_threshold_q24 += 1;
            rehash(wire);
        })),
        Err(Error::Contract)
    );
}

#[test]
fn maximum_native_shape_roundtrips_real_step_norm_larger_than_u64() {
    let width = 64;
    let actions = 16;
    let cell = must(StableId::new("cell:maximum-payload"));
    let generation = must(Generation::new(7));
    let encoder = pin("fixture:maximum-encoder");
    let mut weights = vec![0; (actions + 2) * width];
    let mut bias = vec![0; actions + 2];
    weights[..actions * width].fill(-8 * Q);
    bias[..actions].fill(-8 * Q);
    let head_digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, actions, &weights, &bias, 0,
    );
    let anchor = must(CellHeadV1::new(
        cell,
        generation,
        encoder,
        head_digest,
        width,
        actions,
        weights,
        bias,
        0,
    ));
    let action_ids = (0..actions)
        .map(|n| must(StableId::new(format!("action:{n}"))))
        .collect::<Vec<_>>();
    let prior = must(AnchoredHeadPriorV1::from_cell_head(
        &anchor,
        action_ids.clone(),
        Q,
    ));
    let declaration = CellHeadLearningDeclarationV1 {
        semantic_owner_record_digest: pin("fixture:maximum-owner"),
        source_head_digest: head_digest,
        contract: HeadLearningContractV1 {
            encoder_digest: encoder,
            feature_schema_digest: pin("fixture:64-features"),
            normalization_digest: pin("fixture:identity"),
            target_units_digest: pin("fixture:targets"),
            objective_digest: anchored_head_ridge_objective_v1(),
            prior_digest: prior.digest(),
            generation,
            feature_width: width,
            action_ids,
        },
    };
    let initial = must(AnchoredCellHeadCampaignV1::new(
        must(StableId::new("campaign:maximum-payload")),
        anchor,
        declaration,
        Q,
        crate::AnchoredHeadCampaignLimitsV1 {
            maximum_partitions: 1,
            maximum_anchor_delta_l2_q24: 1024 * Q as u64,
            maximum_step_delta_l2_q24: 1024 * Q as u64,
        },
    ));
    let statistics = must(crate::HeadStatisticsV1::from_rows(
        initial.window().contract().clone(),
        &[crate::HeadTrainingRowV1 {
            sample_id: pin("maximum-shape"),
            features_q24: vec![Q; width],
            targets_q24: vec![8 * Q; actions],
        }],
    ));
    let partition = must(crate::HeadStatisticsPartitionV1::new(
        must(StableId::new("maximum-shape")),
        pin("maximum-source"),
        statistics,
    ));
    let next = must(initial.revise(initial.digest(), &[], &[partition]));
    // A=I+11^T and C=8*1-8*1=0, so every action coefficient is exactly zero.
    let expected_squared = 16_u128 * 65 * (8_u128 * Q as u128).pow(2);
    assert_eq!(next.step_squared_l2_q48(), expected_squared);
    assert!(expected_squared > u128::from(u64::MAX));
    let bytes = must(encode_cell_head_campaign_payload_v1(&next));
    let loaded = must(decode(&bytes));
    assert_eq!(loaded.head(), next.head());
    assert!(bytes.len() < MAX_PAYLOAD_BYTES);
}
