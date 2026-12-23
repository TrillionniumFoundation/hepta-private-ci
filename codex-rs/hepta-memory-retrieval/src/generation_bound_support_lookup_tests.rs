//! Codec injection is an ordinary transport check, not native qualification.

use super::*;
use crate::ActiveEngramNodeV1;
use crate::EngramDynamicsPolicyV1;
use crate::EngramNodeV1;
use crate::EngramPopulationV1;
use crate::EngramSnapshotV1;
use crate::EngramSupportV1;

#[path = "generation_bound_support_lookup_reference.rs"]
mod reference;

fn key(number: usize, version: u64) -> EngramSupportV1 {
    EngramSupportV1 {
        record_id: id(&format!("{number:0128}")),
        record_revision: revision(version),
    }
}

fn packet(candidate_count: usize, active_count: usize) -> RecallPacketV1 {
    let cue = cue();
    let mut policy = policy();
    policy.channel_weights = vec![RetrievalChannelWeightV1 {
        channel: RetrievalChannelV1::Lexical,
        weight: FixedQ32::ONE,
        maximum_candidates: 512,
    }];
    policy.maximum_results = 16;
    policy.minimum_total_score = FixedQ32::ZERO;
    policy.minimum_distinct_channels = 1;
    policy.maximum_ood = ProbabilityQ32::ONE;
    let candidates = (0..candidate_count)
        .map(|index| {
            let identity = key(index / 2, 1 + (index % 2) as u64);
            let mut value = candidate(
                record(index as u64 + 1),
                RetrievalChannelV1::Lexical,
                index as u32 + 1,
            );
            value.record.record_id = identity.record_id;
            value.record.revision = identity.record_revision;
            value.record.predecessor_digest = (index % 2 == 1).then(|| digest("predecessor"));
            value
        })
        .collect::<Vec<_>>();
    let supports = candidates
        .iter()
        .map(|value| EngramSupportV1 {
            record_id: value.record.record_id.clone(),
            record_revision: value.record.revision,
        })
        .collect::<Vec<_>>();
    let populations = [
        EngramPopulationV1::SensoryTrace,
        EngramPopulationV1::EpisodicBinding,
        EngramPopulationV1::SemanticConcept,
        EngramPopulationV1::ProceduralSkill,
        EngramPopulationV1::PredictiveWorld,
        EngramPopulationV1::UtilitySalience,
        EngramPopulationV1::MetaMemory,
    ];
    let nodes = (0..active_count)
        .map(|index| EngramNodeV1 {
            node_id: id(&format!("lookup-node:{index:03}")),
            population: populations[index % populations.len()],
            support: supports.clone(),
            threshold: FixedQ32::from_raw(FixedQ32::ONE.raw() - index as i64 - 1),
            confidence: ProbabilityQ32::ONE,
            generation_vector_digest: cue.snapshot_key.vector_digest,
        })
        .collect();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("lookup-snapshot"),
        nodes,
        Vec::new(),
    )
    .expect("valid complete snapshot");
    let mut dynamics = EngramDynamicsPolicyV1::product_default().expect("dynamics");
    dynamics.maximum_settling_steps = 1;
    dynamics.maximum_graph_hops = 0;
    dynamics.leak = FixedQ32::ZERO;
    dynamics.lateral_inhibition = FixedQ32::ZERO;
    dynamics.minimum_activation = FixedQ32::ZERO;
    crate::recall_with_engram(&cue, &policy, candidates, &snapshot, &dynamics)
        .expect("complete public packet")
}

fn raw_receipt(raws: &[i64]) -> EngramRecallReceiptV1 {
    // Deliberately wider signed inputs than a valid public receipt. The old
    // Option helper remains defined on them; the codec must not clamp them.
    let mut receipt = packet(/*candidate_count*/ 2, /*active_count*/ 1)
        .engram
        .expect("engram");
    receipt.active_nodes = raws
        .iter()
        .enumerate()
        .map(|(index, &raw)| ActiveEngramNodeV1 {
            node_id: id(&format!("raw-node:{index}")),
            population: EngramPopulationV1::SensoryTrace,
            activation: FixedQ32::from_raw(raw),
            confidence: ProbabilityQ32::ONE,
            support: vec![key(/*number*/ 0, /*version*/ 1)],
        })
        .collect();
    receipt
}

fn original_frame(
    receipt: &EngramRecallReceiptV1,
    record_id: &StableId,
    version: Revision,
) -> (Vec<u8>, Vec<u8>) {
    // Linear full-identity matching and raw i64 max are independent of the
    // adapter's binary probes. Neither the request nor reply is decoded from
    // the adapter's own output to construct its expected value.
    let values = receipt
        .active_nodes
        .iter()
        .filter(|node| {
            node.support
                .iter()
                .any(|entry| entry.record_id == *record_id && entry.record_revision == version)
        })
        .map(|node| node.activation.raw())
        .collect::<Vec<_>>();
    let expected = values.iter().copied().max();
    let mut source = Vec::new();
    for value in [1, 1, values.len() as u64, 0, 2, 0, 0] {
        source.extend_from_slice(&value.to_le_bytes());
    }
    for value in &values {
        source.extend_from_slice(&0_u64.to_le_bytes());
        source.extend_from_slice(&value.to_le_bytes());
    }
    let mut reply = Vec::new();
    for value in [
        1,
        1,
        0,
        values.len() as u64,
        u64::MAX,
        0,
        u64::from(expected.is_some()),
    ] {
        reply.extend_from_slice(&value.to_le_bytes());
    }
    reply.extend_from_slice(&expected.unwrap_or(/*default*/ 0).to_le_bytes());
    (source, reply)
}

fn codec(
    receipt: &EngramRecallReceiptV1,
    record_id: &StableId,
    version: Revision,
) -> Result<Option<FixedQ32>, RecallErrorV1> {
    let (expected_source, expected_reply) = original_frame(receipt, record_id, version);
    support_lookup::maximum_with(receipt, record_id, version, |source, output, workspace| {
        assert_eq!(source, expected_source);
        assert_eq!((output.len(), workspace.len()), (64, 16));
        output.copy_from_slice(&expected_reply);
        Ok(64)
    })
}

#[test]
fn support_lookup_codec_preserves_absence_signed_extremes_and_full_identity() {
    let query = key(/*number*/ 0, /*version*/ 1);
    for (raws, expected) in [
        (Vec::new(), None),
        (vec![i64::MIN], Some(i64::MIN)),
        (vec![i64::MIN, -2, -1], Some(-1)),
        (vec![0], Some(0)),
        (vec![-1, 0, 1], Some(1)),
        (vec![i64::MAX, i64::MIN], Some(i64::MAX)),
        (vec![i64::MIN; crate::MAX_ACTIVE_NODES], Some(i64::MIN)),
    ] {
        let receipt = raw_receipt(&raws);
        let before = receipt.clone();
        let expected = expected.map(FixedQ32::from_raw);
        assert_eq!(
            reference::maximum(&receipt, &query.record_id, query.record_revision),
            expected
        );
        assert_eq!(
            receipt.support_strength(&query.record_id, query.record_revision),
            expected
        );
        assert_eq!(
            codec(&receipt, &query.record_id, query.record_revision),
            Ok(expected)
        );
        assert_eq!(receipt, before);
    }
    let mut receipt = raw_receipt(&[i64::MIN, i64::MAX, 7]);
    receipt.active_nodes[1].support = vec![key(/*number*/ 0, /*version*/ u64::MAX)];
    receipt.active_nodes[2].support = vec![key(/*number*/ 1, /*version*/ 1)];
    let before = receipt.clone();
    for (identity, raw) in [
        (query, i64::MIN),
        (key(/*number*/ 0, /*version*/ u64::MAX), i64::MAX),
        (key(/*number*/ 1, /*version*/ 1), 7),
    ] {
        assert_eq!(identity.record_id.as_str().len(), 128);
        assert_eq!(
            codec(&receipt, &identity.record_id, identity.record_revision),
            Ok(Some(FixedQ32::from_raw(raw)))
        );
    }
    let missing = key(/*number*/ 0, /*version*/ 2);
    assert_eq!(
        codec(&receipt, &missing.record_id, missing.record_revision),
        Ok(None)
    );
    assert_eq!(receipt, before);
    receipt.active_nodes[0].support = (0..512).map(|i| key(i, /*version*/ 1)).collect();
    let last = key(/*number*/ 511, /*version*/ 1);
    assert_eq!(
        codec(&receipt, &last.record_id, last.record_revision),
        Ok(Some(FixedQ32::from_raw(i64::MIN)))
    );
}

#[test]
fn support_lookup_rejects_complete_malformed_replies_without_mutating_receipts() {
    let query = key(/*number*/ 0, /*version*/ 1);
    for receipt in [raw_receipt(&[]), raw_receipt(&[-1, 0, 1])] {
        let before = receipt.clone();
        let (source_expected, reply) =
            original_frame(&receipt, &query.record_id, query.record_revision);
        for index in 0..8 {
            let actual = support_lookup::maximum_with(
                &receipt,
                &query.record_id,
                query.record_revision,
                |source, output, _| {
                    assert_eq!(source, source_expected);
                    output.copy_from_slice(&reply);
                    let start = index * 8;
                    let old =
                        u64::from_le_bytes(output[start..start + 8].try_into().expect("word"));
                    output[start..start + 8]
                        .copy_from_slice(&old.wrapping_add(/*rhs*/ 2).to_le_bytes());
                    Ok(64)
                },
            );
            assert_eq!(actual, Err(RecallErrorV1::NativeBoundary));
            assert_eq!(receipt, before);
        }
        for written in [0, 63, 65, u32::MAX] {
            assert_eq!(
                support_lookup::maximum_with(
                    &receipt,
                    &query.record_id,
                    query.record_revision,
                    |_, output, _| {
                        output.copy_from_slice(&reply);
                        Ok(written)
                    }
                ),
                Err(RecallErrorV1::NativeBoundary)
            );
        }
        for error in [RecallErrorV1::Arithmetic, RecallErrorV1::NativeBoundary] {
            assert_eq!(
                support_lookup::maximum_with(
                    &receipt,
                    &query.record_id,
                    query.record_revision,
                    |_, _, _| Err(error.clone())
                ),
                Err(error)
            );
        }
        assert_eq!(receipt, before);
    }
    let mut wide = raw_receipt(&vec![-1; crate::MAX_ACTIVE_NODES + 1]);
    assert_eq!(
        reference::maximum(&wide, &query.record_id, query.record_revision),
        Some(FixedQ32::from_raw(/*raw*/ -1))
    );
    assert_eq!(
        wide.support_strength(&query.record_id, query.record_revision),
        Some(FixedQ32::from_raw(/*raw*/ -1))
    );
    for oversized_support in [false, true] {
        if oversized_support {
            wide.active_nodes.truncate(/*len*/ 1);
            wide.active_nodes[0].support = (0..513).map(|i| key(i, /*version*/ 1)).collect();
        }
        let before = wide.clone();
        assert_eq!(
            support_lookup::maximum_with(
                &wide,
                &query.record_id,
                query.record_revision,
                |_, _, _| panic!("transport bounds must precede invocation")
            ),
            Err(RecallErrorV1::Arithmetic)
        );
        assert_eq!(wide, before);
    }
}

#[test]
fn support_lookup_public_packet_validation_matches_complete_original() {
    for (count, active_count) in [(0, 0), (1, 1), (512, crate::MAX_ACTIVE_NODES)] {
        let packet = packet(count, active_count);
        let before = packet.clone();
        assert_eq!(reference::validate(&packet), Ok(()));
        assert_eq!(packet.validate(), reference::validate(&packet));
        let mut queries = Vec::new();
        assert_eq!(
            packet.validate_with_support_lookup(|receipt, id, revision| {
                queries.push((id.clone(), revision));
                assert_eq!(receipt.active_nodes.len(), active_count);
                codec(receipt, id, revision)
            }),
            reference::validate(&packet)
        );
        let mut expected_queries = Vec::new();
        if let Some(first) = packet.selections.first() {
            expected_queries.push((first.record_id.clone(), first.record_revision));
        }
        for pair in packet.selections.windows(/*size*/ 2) {
            expected_queries.extend(
                pair.iter()
                    .map(|s| (s.record_id.clone(), s.record_revision)),
            );
        }
        assert_eq!(queries, expected_queries);
        assert_eq!(packet, before);
    }
}

#[test]
fn support_lookup_keeps_original_error_priority_and_late_rejection_atomic() {
    let good = packet(/*candidate_count*/ 2, /*active_count*/ 1);
    for earlier in 0..4 {
        let mut value = good.clone();
        match earlier {
            0 => value.cue_digest = Digest32::ZERO,
            1 => value.selections[0].weighted_score = FixedQ32::from_raw(/*raw*/ -1),
            2 => value.selections[0].record_id = id("outside-selected-support"),
            _ => {
                let receipt = value.engram.as_mut().expect("engram");
                receipt.active_nodes =
                    vec![receipt.active_nodes[0].clone(); crate::MAX_ACTIVE_NODES + 1];
            }
        }
        let before = value.clone();
        let expected = reference::validate(&value);
        assert!(expected.is_err());
        assert_eq!(value.validate(), expected);
        assert_eq!(
            value.validate_with_support_lookup(|_, _, _| panic!("earlier original error")),
            expected
        );
        assert_eq!(value, before);
    }
    let mut value = good.clone();
    value.selections[1].weighted_score = FixedQ32::from_raw(/*raw*/ -1);
    let before = value.clone();
    let mut calls = 0;
    assert_eq!(
        value.validate_with_support_lookup(|receipt, id, revision| {
            calls += 1;
            codec(receipt, id, revision)
        }),
        reference::validate(&value)
    );
    assert_eq!(calls, 1);
    assert_eq!(value, before);

    // The third query is the second record, after the first record has been
    // looked up twice. A last-field rejection precedes the existing final
    // digest check and cannot expose any partial mutation of the packet.
    enum Refusal {
        Domain,
        Invocation,
        MalformedReply,
    }
    for refusal in [
        Refusal::Domain,
        Refusal::Invocation,
        Refusal::MalformedReply,
    ] {
        let mut value = good.clone();
        value.packet_digest = digest("nonzero-stale-packet");
        let before = value.clone();
        assert_eq!(
            reference::validate(&value),
            Err(RecallErrorV1::DigestMismatch("recall_packet"))
        );
        let mut queries = Vec::new();
        let actual = value.validate_with_support_lookup(|receipt, id, revision| {
            queries.push((id.clone(), revision));
            if queries.len() != 3 {
                return codec(receipt, id, revision);
            }
            let (_, reply) = original_frame(receipt, id, revision);
            support_lookup::maximum_with(receipt, id, revision, |_, output, _| {
                match refusal {
                    Refusal::Domain => return Err(RecallErrorV1::Arithmetic),
                    Refusal::Invocation => return Err(RecallErrorV1::NativeBoundary),
                    Refusal::MalformedReply => {}
                }
                output.copy_from_slice(&reply);
                output[56..64].copy_from_slice(&i64::MIN.to_le_bytes());
                Ok(64)
            })
        });
        let expected = match refusal {
            Refusal::Domain => RecallErrorV1::Arithmetic,
            Refusal::Invocation | Refusal::MalformedReply => RecallErrorV1::NativeBoundary,
        };
        assert_eq!(actual, Err(expected));
        assert_eq!(
            queries,
            vec![
                (
                    good.selections[0].record_id.clone(),
                    good.selections[0].record_revision
                ),
                (
                    good.selections[0].record_id.clone(),
                    good.selections[0].record_revision
                ),
                (
                    good.selections[1].record_id.clone(),
                    good.selections[1].record_revision
                ),
            ]
        );
        assert_eq!(value, before);
    }
}
