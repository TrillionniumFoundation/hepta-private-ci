//! Resource-budget transport and real resource/recall validation regressions.
//! Injected replies are codec evidence, not native execution evidence.

use super::*;

fn resource(counters: [u32; 4], settling_steps: u8) -> EngramResourceReceiptV1 {
    let [
        candidate_records,
        expanded_nodes,
        traversed_synapses,
        active_nodes,
    ] = counters;
    let mut value = EngramResourceReceiptV1 {
        candidate_records,
        expanded_nodes,
        traversed_synapses,
        active_nodes,
        settling_steps,
        receipt_digest: Digest32::ZERO,
    };
    // The resource digest uses the original big-endian representation, not the
    // little-endian native request. Keep the actual Digest32 implementation.
    let mut bytes = b"hepta.engram-resource-receipt.v1".to_vec();
    for counter in counters {
        bytes.extend_from_slice(&u64::from(counter).to_be_bytes());
    }
    bytes.push(settling_steps);
    value.receipt_digest = Digest32::of_bytes(&bytes);
    value
}

fn independent_budget(value: &EngramResourceReceiptV1) -> Result<(), EngramErrorV1> {
    let steps = u64::from(value.settling_steps);
    if !(1..=4).contains(&steps) {
        return Err(EngramErrorV1::SettlingStepLimitExceeded);
    }
    // Supported ordinary hosts have at least 32-bit usize; the native route is
    // explicitly Linux x86-64. Keep all five typed fields at their full width.
    if value.candidate_records > 512 {
        return Err(EngramErrorV1::PolicyBoundExceeded);
    }
    if value.expanded_nodes > 4096 {
        return Err(EngramErrorV1::NodeLimitExceeded);
    }
    if value.active_nodes > 448 || value.active_nodes > value.expanded_nodes {
        return Err(EngramErrorV1::ActiveNodeLimitExceeded);
    }
    if u64::from(value.traversed_synapses) > 32768 * steps {
        return Err(EngramErrorV1::SynapseLimitExceeded);
    }
    Ok(())
}

fn codec_budget(value: &EngramResourceReceiptV1) -> Result<(), EngramErrorV1> {
    let expected = independent_budget(value);
    let expected_frame = [
        1,
        u64::from(value.candidate_records),
        u64::from(value.expanded_nodes),
        u64::from(value.traversed_synapses),
        u64::from(value.active_nodes),
        u64::from(value.settling_steps),
    ]
    .into_iter()
    .flat_map(u64::to_le_bytes)
    .collect::<Vec<_>>();
    crate::engram::resource_budget::validate_with(value, |source, output, workspace| {
        assert_eq!(source, expected_frame);
        assert_eq!(output.len(), 16);
        assert!(workspace.is_empty());
        let tag = match expected {
            Ok(()) => 0_u64,
            Err(EngramErrorV1::SettlingStepLimitExceeded) => 1,
            Err(EngramErrorV1::PolicyBoundExceeded) => 2,
            Err(EngramErrorV1::NodeLimitExceeded) => 3,
            Err(EngramErrorV1::ActiveNodeLimitExceeded) => 4,
            Err(EngramErrorV1::SynapseLimitExceeded) => 5,
            Err(error) => panic!("unexpected independent budget error: {error}"),
        };
        output[..8].copy_from_slice(&1_u64.to_le_bytes());
        output[8..].copy_from_slice(&tag.to_le_bytes());
        Ok(16)
    })
}

fn fixture(
    node_count: usize,
) -> Result<
    (
        MemoryCueV1,
        RetrievalPolicyV1,
        Vec<RetrievalChannelCandidateV1>,
        EngramSnapshotV1,
        EngramDynamicsPolicyV1,
        EngramRecallReceiptV1,
    ),
    EngramErrorV1,
> {
    let cue = cue();
    let retrieval = retrieval_policy(/*maximum_results*/ 1);
    let candidates = if node_count == 0 {
        Vec::new()
    } else {
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())]
    };
    let nodes = (0..node_count)
        .map(|index| {
            node(
                &format!("node:budget:{index}"),
                EngramPopulationV1::SemanticConcept,
                vec![support(/*number*/ 1)],
                FixedQ32::ZERO,
            )
        })
        .collect::<Vec<_>>();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("resource-budget-fixture"),
        nodes,
        Vec::new(),
    )?;
    let mut dynamics = EngramDynamicsPolicyV1::product_default()?;
    dynamics.maximum_settling_steps = 1;
    dynamics.maximum_graph_hops = 0;
    dynamics.leak = FixedQ32::ZERO;
    dynamics.lateral_inhibition = FixedQ32::ZERO;
    dynamics.minimum_activation = FixedQ32::ZERO;
    let count = u32::try_from(node_count).map_err(|_| EngramErrorV1::Arithmetic)?;
    let candidate_count = u32::from(node_count != 0);
    let mut expected = EngramRecallReceiptV1 {
        generation_vector_digest: cue.snapshot_key.vector_digest,
        engram_snapshot_digest: snapshot.snapshot_digest,
        dynamics_policy_digest: dynamics.digest(),
        active_nodes: snapshot
            .nodes
            .iter()
            .map(|node| ActiveEngramNodeV1 {
                node_id: node.node_id.clone(),
                population: node.population,
                activation: FixedQ32::ONE,
                confidence: ProbabilityQ32::ONE,
                support: vec![support(/*number*/ 1)],
            })
            .collect(),
        activation_paths: Vec::new(),
        contradictions: Vec::new(),
        selected_support: if node_count == 0 {
            Vec::new()
        } else {
            vec![support(/*number*/ 1)]
        },
        coverage: if node_count == 0 {
            ProbabilityQ32::ZERO
        } else {
            ProbabilityQ32::ONE
        },
        confidence: if node_count == 0 {
            ProbabilityQ32::ZERO
        } else {
            ProbabilityQ32::ONE
        },
        settling_steps: 1,
        resources: resource(
            [candidate_count, count, 0, count],
            /*settling_steps*/ 1,
        ),
        receipt_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    // Full semantic fields above are handwritten. The unchanged real receipt
    // digest is intentionally shared; this is not a separate hash oracle.
    expected.receipt_digest = expected.compute_receipt_digest();
    Ok((cue, retrieval, candidates, snapshot, dynamics, expected))
}

#[test]
fn resource_budget_preserves_full_typed_frames_and_boundary_priority() {
    let mut cases = vec![
        resource([0, 0, 0, 0], /*settling_steps*/ 1),
        resource([512, 4096, 131072, 448], /*settling_steps*/ 4),
        resource([u32::MAX; 4], /*settling_steps*/ 0),
        resource([u32::MAX; 4], /*settling_steps*/ 1),
        resource([u32::MAX; 4], /*settling_steps*/ 255),
    ];
    for count in [0, 511, 512, 513, u32::MAX] {
        cases.push(resource(
            [count, 4096, 131072, 448],
            /*settling_steps*/ 4,
        ));
    }
    for count in [0, 1, 447, 448, 4095, 4096, 4097, u32::MAX] {
        cases.push(resource([512, count, 0, 0], /*settling_steps*/ 4));
    }
    for count in [0, 1, 447, 448, 449, u32::MAX] {
        cases.push(resource([512, 4096, 0, count], /*settling_steps*/ 4));
    }
    for expanded in [0, 1, 447, 448] {
        cases.push(resource(
            [512, expanded, 0, expanded],
            /*settling_steps*/ 4,
        ));
        cases.push(resource(
            [512, expanded, 0, expanded + 1],
            /*settling_steps*/ 4,
        ));
    }
    for steps in 0_u8..=u8::MAX {
        cases.push(resource([512, 4096, 32768 * u32::from(steps), 448], steps));
    }
    for steps in 1_u8..=4 {
        let limit = 32768 * u32::from(steps);
        for traversals in [limit - 1, limit, limit + 1, u32::MAX] {
            cases.push(resource([512, 4096, traversals, 448], steps));
        }
    }
    for value in cases {
        let before = value.clone();
        let expected = independent_budget(&value);
        assert_eq!(codec_budget(&value), expected);
        assert_eq!(value.validate(), expected);
        assert_eq!(value.compute_digest(), value.receipt_digest);
        assert_eq!(value, before);
    }
}

#[test]
fn resource_budget_rejects_bad_replies_without_mutating_complete_resources() {
    let value = resource([u32::MAX; 4], /*settling_steps*/ u8::MAX);
    let before = value.clone();
    for (written, version, tag) in [
        (0_u32, 1_u64, 0_u64),
        (15, 1, 0),
        (17, 1, 0),
        (u32::MAX, 1, 0),
        (u32::MAX - 1, 1, 0),
        (16, 0, 0),
        (16, 2, 0),
        (16, u64::MAX, 0),
        (16, 1, 6),
        (16, 1, u64::MAX),
    ] {
        let result = crate::engram::resource_budget::validate_with(&value, |_, output, _| {
            output[..8].copy_from_slice(&version.to_le_bytes());
            output[8..].copy_from_slice(&tag.to_le_bytes());
            Ok(written)
        });
        assert_eq!(
            result,
            Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary))
        );
        assert_eq!(value, before);
    }
    for failure in [
        EngramErrorV1::Arithmetic,
        EngramErrorV1::Recall(RecallErrorV1::NativeBoundary),
    ] {
        assert_eq!(
            crate::engram::resource_budget::validate_with(&value, |_, _, _| Err(failure.clone())),
            Err(failure),
        );
        assert_eq!(value, before);
    }
}

#[test]
fn resource_budget_keeps_complete_settled_receipts_packets_and_real_digests()
-> Result<(), EngramErrorV1> {
    for count in [0, 1, 2] {
        let (cue, retrieval, candidates, snapshot, dynamics, expected) = fixture(count)?;
        let original_inputs = (
            cue.clone(),
            retrieval.clone(),
            candidates.clone(),
            snapshot.clone(),
            dynamics.clone(),
        );
        let union = build_candidate_union(&cue, &retrieval, candidates.clone())
            .map_err(EngramErrorV1::Recall)?;
        let actual = crate::engram::settle_engram(&cue, &union, &snapshot, &dynamics)?;
        assert_eq!(actual, expected);
        actual.validate()?;
        actual.resources.validate()?;
        assert_eq!(codec_budget(&actual.resources), Ok(()));
        let original_packet = reference::recall_with_engram(
            &cue,
            &retrieval,
            candidates.clone(),
            &snapshot,
            &dynamics,
        )?;
        let packet = crate::engram::recall_with_engram(
            &cue,
            &retrieval,
            candidates.clone(),
            &snapshot,
            &dynamics,
        )?;
        assert_eq!(packet, original_packet);
        assert_eq!(packet.engram.as_ref(), Some(&expected));
        assert_eq!(
            (cue, retrieval, candidates, snapshot, dynamics),
            original_inputs
        );
    }
    Ok(())
}

#[test]
fn resource_budget_preserves_budget_digest_and_outer_validation_error_order()
-> Result<(), EngramErrorV1> {
    let (_, _, _, _, _, base) = fixture(/*node_count*/ 2)?;
    base.validate()?;
    let mut earlier = base.clone();
    earlier.generation_vector_digest = Digest32::ZERO;
    earlier.resources.settling_steps = 0;
    assert_eq!(
        earlier.validate(),
        Err(EngramErrorV1::EmptyDigest("engram_generation_vector"))
    );
    for (counters, steps, expected) in [
        (
            [u32::MAX; 4],
            0_u8,
            EngramErrorV1::SettlingStepLimitExceeded,
        ),
        (
            [513, u32::MAX, u32::MAX, u32::MAX],
            1,
            EngramErrorV1::PolicyBoundExceeded,
        ),
        (
            [512, 4097, u32::MAX, u32::MAX],
            1,
            EngramErrorV1::NodeLimitExceeded,
        ),
        (
            [512, 4096, u32::MAX, 449],
            1,
            EngramErrorV1::ActiveNodeLimitExceeded,
        ),
        ([0, 0, 131073, 0], 4, EngramErrorV1::SynapseLimitExceeded),
    ] {
        let mut invalid = base.clone();
        invalid.resources = resource(counters, steps);
        invalid.resources.receipt_digest = Digest32::ZERO;
        invalid.receipt_digest = Digest32::ZERO;
        let before = invalid.clone();
        assert_eq!(invalid.validate(), Err(expected));
        assert_eq!(invalid, before);
    }
    let mut resource_digest = base.clone();
    resource_digest.resources.receipt_digest = Digest32::ZERO;
    resource_digest.receipt_digest = Digest32::ZERO;
    assert_eq!(
        resource_digest.validate(),
        Err(EngramErrorV1::DigestMismatch("engram_resource"))
    );
    let mut counts = base.clone();
    counts.resources = resource([1, 2, 0, 1], /*settling_steps*/ 1);
    counts.coverage = ProbabilityQ32::ZERO;
    counts.receipt_digest = Digest32::ZERO;
    assert_eq!(
        counts.validate(),
        Err(EngramErrorV1::NonCanonical("engram_resources"))
    );
    let mut coverage = base.clone();
    coverage.coverage = ProbabilityQ32::ZERO;
    coverage.confidence = ProbabilityQ32::ZERO;
    coverage.receipt_digest = Digest32::ZERO;
    assert_eq!(
        coverage.validate(),
        Err(EngramErrorV1::NonCanonical("engram_coverage"))
    );
    let mut confidence = base.clone();
    confidence.confidence = ProbabilityQ32::ZERO;
    confidence.receipt_digest = Digest32::ZERO;
    assert_eq!(
        confidence.validate(),
        Err(EngramErrorV1::NonCanonical("engram_confidence"))
    );
    let mut recall_digest = base;
    recall_digest.receipt_digest = Digest32::ZERO;
    assert_eq!(
        recall_digest.validate(),
        Err(EngramErrorV1::DigestMismatch("engram_recall"))
    );
    Ok(())
}
