//! Host transport and actual receipt-validation fixtures.
//! Injected replies prove neither HIA execution nor native qualification.

use std::cell::Cell;

use super::*;

fn path(
    source: &str,
    target: &str,
    relation: SynapseRelationV1,
    raw: i64,
) -> EngramActivationPathV1 {
    EngramActivationPathV1 {
        source_node_id: id(source),
        target_node_id: id(target),
        relation,
        contribution: FixedQ32::from_raw(raw),
    }
}

fn independent_before(left: &EngramActivationPathV1, right: &EngramActivationPathV1) -> bool {
    (
        -i128::from(left.contribution.raw()).abs(),
        left.source_node_id.as_str(),
        left.target_node_id.as_str(),
        left.relation,
    ) < (
        -i128::from(right.contribution.raw()).abs(),
        right.source_node_id.as_str(),
        right.target_node_id.as_str(),
        right.relation,
    )
}

fn codec_before(
    left: &EngramActivationPathV1,
    right: &EngramActivationPathV1,
) -> Result<bool, EngramErrorV1> {
    let ids = [
        left.source_node_id.as_str(),
        left.target_node_id.as_str(),
        right.source_node_id.as_str(),
        right.target_node_id.as_str(),
    ];
    let mut expected_frame = Vec::new();
    for word in [
        1,
        left.contribution.raw() as u64,
        right.contribution.raw() as u64,
        left.relation as u64,
        right.relation as u64,
        ids[0].len() as u64,
        ids[1].len() as u64,
        ids[2].len() as u64,
        ids[3].len() as u64,
    ] {
        expected_frame.extend_from_slice(&word.to_le_bytes());
    }
    for value in ids {
        expected_frame.extend_from_slice(value.as_bytes());
    }
    let expected = independent_before(left, right);
    path_compare::before_with(left, right, |source, output, workspace| {
        assert_eq!(source, expected_frame);
        assert_eq!(output.len(), 16);
        assert!(workspace.is_empty());
        output[..8].copy_from_slice(&1_u64.to_le_bytes());
        output[8..].copy_from_slice(&u64::from(expected).to_le_bytes());
        Ok(16)
    })
}

fn fixture(
    edge_count: usize,
) -> Result<
    (
        MemoryCueV1,
        RetrievalPolicyV1,
        Vec<RetrievalChannelCandidateV1>,
        EngramSnapshotV1,
        EngramDynamicsPolicyV1,
    ),
    EngramErrorV1,
> {
    let cue = cue();
    let names = (0..9).map(|i| format!("{i:0128}")).collect::<Vec<_>>();
    let nodes = names
        .iter()
        .map(|name| {
            node(
                name,
                EngramPopulationV1::SemanticConcept,
                vec![support(/*number*/ 1)],
                FixedQ32::ZERO,
            )
        })
        .collect();
    let mut edges = Vec::new();
    for source in &names {
        for target in &names {
            if source == target {
                continue;
            }
            for relation in [SynapseRelationV1::Temporal, SynapseRelationV1::Supports] {
                edges.push(synapse(
                    source,
                    target,
                    relation,
                    FixedQ32::from_raw([1, -1, 2, -2][edges.len() % 4]),
                ));
            }
        }
    }
    edges.truncate(edge_count);
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("receipt-path-comparison"),
        nodes,
        edges,
    )?;
    let mut dynamics = EngramDynamicsPolicyV1::product_default()?;
    dynamics.maximum_settling_steps = 2;
    dynamics.maximum_graph_hops = 0;
    dynamics.leak = FixedQ32::ZERO;
    dynamics.lateral_inhibition = FixedQ32::ZERO;
    dynamics.minimum_activation = FixedQ32::ZERO;
    Ok((
        cue,
        retrieval_policy(/*maximum_results*/ 1),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
        snapshot,
        dynamics,
    ))
}

#[test]
fn path_comparison_preserves_full_i64_frames_and_complete_identity_ties()
-> Result<(), EngramErrorV1> {
    let long_z = format!("{}Z", "x".repeat(/*n*/ 127));
    let long_a = format!("{}a", "x".repeat(/*n*/ 127));
    for left_raw in [
        i64::MIN,
        i64::MIN + 1,
        -FixedQ32::ONE.raw(),
        -1,
        0,
        1,
        FixedQ32::ONE.raw(),
        i64::MAX,
    ] {
        for right_raw in [
            i64::MIN,
            i64::MIN + 1,
            -FixedQ32::ONE.raw(),
            -1,
            0,
            1,
            FixedQ32::ONE.raw(),
            i64::MAX,
        ] {
            let left = path(&long_z, &long_a, SynapseRelationV1::Temporal, left_raw);
            let right = path(&long_a, &long_z, SynapseRelationV1::Supports, right_raw);
            assert_eq!(
                codec_before(&left, &right)?,
                independent_before(&left, &right)
            );
            assert_eq!(
                activation_path_before(&left, &right),
                independent_before(&left, &right)
            );
        }
    }
    let relations = [
        SynapseRelationV1::Associative,
        SynapseRelationV1::Temporal,
        SynapseRelationV1::Causal,
        SynapseRelationV1::Procedural,
        SynapseRelationV1::Predictive,
        SynapseRelationV1::Supports,
        SynapseRelationV1::Inhibitory,
        SynapseRelationV1::Contradicts,
    ];
    for left_relation in relations {
        for right_relation in relations {
            let left = path("a", &long_z, left_relation, /*raw*/ -1);
            let right = path("a", &long_z, right_relation, /*raw*/ 1);
            assert_eq!(codec_before(&left, &right)?, left_relation < right_relation);
        }
    }
    for (ls, lt, rs, rt) in [
        ("a", "z", "aA", "a"),
        ("A", "z", "a", "a"),
        ("a:", "z", "a_", "a"),
        ("same", "a", "same", "aA"),
        ("same", long_z.as_str(), "same", long_a.as_str()),
        (long_z.as_str(), "z", long_a.as_str(), "a"),
        ("same", "same", "same", "same"),
    ] {
        let left = path(ls, lt, SynapseRelationV1::Temporal, /*raw*/ -1);
        let right = path(rs, rt, SynapseRelationV1::Temporal, /*raw*/ 1);
        let before = (left.clone(), right.clone());
        assert_eq!(
            codec_before(&left, &right)?,
            independent_before(&left, &right)
        );
        assert_eq!((left, right), before);
    }
    Ok(())
}

#[test]
fn path_comparison_rejects_noncanonical_replies_without_mutating_full_inputs() {
    let left = path(
        "source",
        "target",
        SynapseRelationV1::Supports,
        /*raw*/ 1,
    );
    let right = path(
        "source",
        "target:2",
        SynapseRelationV1::Temporal,
        /*raw*/ -1,
    );
    let before = (left.clone(), right.clone());
    for (written, version, decision) in [
        (0_u32, 1_u64, 1_u64),
        (15, 1, 1),
        (17, 1, 1),
        (u32::MAX, 1, 1),
        (u32::MAX - 1, 1, 1),
        (16, 0, 1),
        (16, 2, 1),
        (16, 1, 2),
        (16, 1, u64::MAX),
    ] {
        let result = path_compare::before_with(&left, &right, |_, output, _| {
            output[..8].copy_from_slice(&version.to_le_bytes());
            output[8..].copy_from_slice(&decision.to_le_bytes());
            Ok(written)
        });
        assert_eq!(
            result,
            Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary))
        );
        assert_eq!((&left, &right), (&before.0, &before.1));
    }
    for failure in [
        EngramErrorV1::Arithmetic,
        EngramErrorV1::Recall(RecallErrorV1::NativeBoundary),
    ] {
        assert_eq!(
            path_compare::before_with(&left, &right, |_, _, _| Err(failure.clone())),
            Err(failure)
        );
    }
    assert_eq!((left, right), before);
}

#[test]
fn receipt_comparison_keeps_complete_packets_and_zero_one_sixty_four_paths()
-> Result<(), EngramErrorV1> {
    for count in [0, 1, MAX_ACTIVATION_PATHS] {
        let (cue, retrieval, candidates, snapshot, dynamics) = fixture(count)?;
        let before = (
            cue.clone(),
            retrieval.clone(),
            candidates.clone(),
            snapshot.clone(),
            dynamics.clone(),
        );
        let expected = reference::recall_with_engram(
            &cue,
            &retrieval,
            candidates.clone(),
            &snapshot,
            &dynamics,
        )?;
        let actual =
            recall_with_engram(&cue, &retrieval, candidates.clone(), &snapshot, &dynamics)?;
        assert_eq!(actual, expected);
        let receipt = actual.engram.as_ref().ok_or(EngramErrorV1::Arithmetic)?;
        assert_eq!(receipt.activation_paths.len(), count);
        let receipt_before = receipt.clone();
        let calls = Cell::new(/*value*/ 0);
        receipt.validate_with_path_comparison(|left, right| {
            calls.set(calls.get() + 1);
            codec_before(left, right)
        })?;
        assert_eq!(calls.get(), count.saturating_sub(1));
        assert_eq!(receipt.validate(), receipt.flat_validate());
        assert_eq!(receipt, &receipt_before);
        assert_eq!((cue, retrieval, candidates, snapshot, dynamics), before);
    }
    Ok(())
}

#[test]
fn receipt_comparison_preserves_endpoint_value_sign_duplicate_and_late_error_priority()
-> Result<(), EngramErrorV1> {
    let (cue, retrieval, candidates, snapshot, dynamics) = fixture(/*edge_count*/ 2)?;
    let packet = recall_with_engram(&cue, &retrieval, candidates, &snapshot, &dynamics)?;
    let receipt = packet.engram.ok_or(EngramErrorV1::Arithmetic)?;
    assert_eq!(receipt.activation_paths.len(), 2);
    for (case, expected) in [
        (0, EngramErrorV1::MissingSynapseEndpoint),
        (
            1,
            EngramErrorV1::ScoreOutOfRange("activation_path_contribution"),
        ),
        (2, EngramErrorV1::Arithmetic),
        (
            3,
            EngramErrorV1::ScoreOutOfRange("activation_path_contribution"),
        ),
        (4, EngramErrorV1::NonCanonical("activation_path_sign")),
        (5, EngramErrorV1::DuplicateSynapse),
    ] {
        let mut invalid = receipt.clone();
        invalid.receipt_digest = Digest32::ZERO;
        match case {
            0 => {
                invalid.activation_paths[1].source_node_id =
                    invalid.activation_paths[1].target_node_id.clone();
                invalid.activation_paths[1].contribution = FixedQ32::from_raw(i64::MIN);
            }
            1 => invalid.activation_paths[1].contribution = FixedQ32::ZERO,
            2 => invalid.activation_paths[1].contribution = FixedQ32::from_raw(i64::MIN),
            3 => {
                invalid.activation_paths[1].contribution =
                    FixedQ32::from_raw(FixedQ32::ONE.raw() + 1)
            }
            4 => {
                invalid.activation_paths[1].relation = SynapseRelationV1::Inhibitory;
                invalid.activation_paths[1].contribution = FixedQ32::ONE;
            }
            5 => invalid.activation_paths[1] = invalid.activation_paths[0].clone(),
            _ => unreachable!(),
        }
        let before = invalid.clone();
        let calls = Cell::new(/*value*/ 0);
        assert_eq!(
            invalid.validate_with_path_comparison(|_, _| {
                calls.set(calls.get() + 1);
                Err(EngramErrorV1::Arithmetic)
            }),
            Err(expected.clone())
        );
        assert_eq!(calls.get(), 0);
        assert_eq!(invalid.flat_validate(), Err(expected));
        assert_eq!(invalid, before);
    }
    let mut reversed = receipt.clone();
    reversed.activation_paths.swap(/*a*/ 0, /*b*/ 1);
    reversed.receipt_digest = Digest32::ZERO;
    let mut invalid_tail = reversed.activation_paths[0].clone();
    invalid_tail.source_node_id = invalid_tail.target_node_id.clone();
    reversed.activation_paths.push(invalid_tail);
    let before = reversed.clone();
    assert_eq!(
        reversed.validate_with_path_comparison(codec_before),
        Err(EngramErrorV1::NonCanonical("activation_paths"))
    );
    assert_eq!(
        reversed.flat_validate(),
        Err(EngramErrorV1::NonCanonical("activation_paths"))
    );
    assert_eq!(
        reversed.validate_with_path_comparison(|_, _| Err(EngramErrorV1::Arithmetic)),
        Err(EngramErrorV1::Arithmetic)
    );
    assert_eq!(reversed, before);
    let mut late = receipt;
    late.receipt_digest = Digest32::ZERO;
    assert_eq!(
        late.validate_with_path_comparison(codec_before),
        Err(EngramErrorV1::DigestMismatch("engram_recall"))
    );
    assert_eq!(
        late.flat_validate(),
        Err(EngramErrorV1::DigestMismatch("engram_recall"))
    );
    Ok(())
}

#[test]
fn path_comparison_boundary_failure_survives_receipt_and_recall_validation()
-> Result<(), EngramErrorV1> {
    enum Refusal {
        Invocation,
        MalformedReply,
    }

    let (cue, retrieval, candidates, snapshot, dynamics) = fixture(/*edge_count*/ 2)?;
    let packet = recall_with_engram(&cue, &retrieval, candidates, &snapshot, &dynamics)?;
    assert_eq!(packet.disposition, RecallDispositionV1::Recalled);
    assert_eq!(
        packet
            .engram
            .as_ref()
            .expect("actual Engram receipt")
            .activation_paths
            .len(),
        2
    );
    let before = packet.clone();
    for refusal in [Refusal::Invocation, Refusal::MalformedReply] {
        let calls = Cell::new(/*value*/ 0);
        let result = packet.validate_with_engram(|receipt| {
            receipt.validate_with_path_comparison(|left, right| {
                path_compare::before_with(left, right, |_, output, _| {
                    calls.set(calls.get() + 1);
                    match refusal {
                        Refusal::Invocation => {
                            Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary))
                        }
                        Refusal::MalformedReply => {
                            output[..8].copy_from_slice(&1_u64.to_le_bytes());
                            output[8..].copy_from_slice(&2_u64.to_le_bytes());
                            Ok(16)
                        }
                    }
                })
            })
        });
        assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
        assert_eq!(calls.get(), 1);
        assert_eq!(packet, before);
    }
    Ok(())
}
