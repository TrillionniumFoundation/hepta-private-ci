use super::*;

// Frozen from the pre-migration function. Qualified calls below cannot shadow
// production calls in the parent tests or their shared reference validators.
fn frozen_abs_fixed(value: FixedQ32) -> Result<FixedQ32, EngramErrorV1> {
    if value.raw() == i64::MIN {
        return Err(EngramErrorV1::Arithmetic);
    }
    Ok(FixedQ32::from_raw(value.raw().abs()))
}

fn raw_absolute(raw: i64) -> Result<i64, EngramErrorV1> {
    let wide = i128::from(raw);
    let magnitude = if wide < 0 { -wide } else { wide };
    i64::try_from(magnitude).map_err(|_| EngramErrorV1::Arithmetic)
}

fn raw_contribution(
    source: i64,
    weight: i64,
    relation: SynapseRelationV1,
) -> Result<FixedQ32, EngramErrorV1> {
    let absolute_weight = raw_absolute(weight)?;
    let scaled = (i128::from(source) * i128::from(absolute_weight)) / (1_i128 << 32);
    let magnitude = i64::try_from(scaled).map_err(|_| EngramErrorV1::Arithmetic)?;
    let negative = matches!(
        relation,
        SynapseRelationV1::Inhibitory | SynapseRelationV1::Contradicts
    ) || weight < 0;
    let signed = if negative {
        -i128::from(magnitude)
    } else {
        i128::from(magnitude)
    };
    i64::try_from(signed)
        .map(FixedQ32::from_raw)
        .map_err(|_| EngramErrorV1::Arithmetic)
}

#[test]
fn absolute_value_matches_frozen_and_wide_oracles_across_i64_patterns() {
    let mut cases = vec![i64::MIN, i64::MIN + 1, -1, 0, 1, i64::MAX - 1, i64::MAX];
    for shift in 0..63 {
        let power = 1_i64 << shift;
        for center in [power, -power] {
            for offset in [-1, 0, 1] {
                cases.push(center.saturating_add(offset));
            }
        }
    }
    let mut bits = 0x9e37_79b9_7f4a_7c15_u64;
    for _ in 0..4096 {
        bits ^= bits << 13;
        bits ^= bits >> 7;
        bits ^= bits << 17;
        cases.push(i64::from_le_bytes(bits.to_le_bytes()));
    }
    for raw in cases {
        let value = FixedQ32::from_raw(raw);
        let expected = raw_absolute(raw).map(FixedQ32::from_raw);
        assert_eq!(frozen_abs_fixed(value), expected, "frozen raw={raw}");
        assert_eq!(
            crate::engram::abs_fixed(value),
            expected,
            "actual raw={raw}"
        );
    }
}

#[test]
fn contribution_preserves_raw_magnitude_sign_and_overflow_order() {
    let words = [
        i64::MIN,
        i64::MIN + 1,
        -FixedQ32::ONE.raw(),
        -1,
        0,
        1,
        FixedQ32::ONE.raw(),
        i64::MAX - 1,
        i64::MAX,
    ];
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
    for source in words {
        for weight in words {
            for relation in relations {
                let edge = synapse("abs:a", "abs:b", relation, FixedQ32::from_raw(weight));
                assert_eq!(
                    crate::engram::contribution(&edge, FixedQ32::from_raw(source)),
                    raw_contribution(source, weight, relation),
                    "source={source} weight={weight} relation={relation:?}"
                );
            }
        }
    }
}

struct NegativeWeightFixture {
    cue: MemoryCueV1,
    retrieval: RetrievalPolicyV1,
    candidates: Vec<RetrievalChannelCandidateV1>,
    snapshot: EngramSnapshotV1,
    dynamics: EngramDynamicsPolicyV1,
    union: CandidateUnionV1,
    expected_receipt: EngramRecallReceiptV1,
    expected_packet: RecallPacketV1,
}

fn selection(entry: &CandidateUnionEntryV1) -> RecallSelectionV1 {
    RecallSelectionV1 {
        record_id: entry.record.record_id.clone(),
        record_revision: entry.record.revision,
        record_digest: entry.record.record_digest(),
        weighted_score: entry.weighted_score,
        maximum_ood: entry.maximum_ood,
        channels: entry.channels.clone(),
        support_digests: entry.support_digests.clone(),
        contradiction_evidence: entry.contradiction_evidence.clone(),
    }
}

fn negative_weight_fixture() -> NegativeWeightFixture {
    let cue = cue();
    let retrieval = retrieval_policy(/*maximum_results*/ 2);
    let candidates = vec![
        candidate(/*number*/ 1, FixedQ32::ONE.raw()),
        candidate(/*number*/ 2, FixedQ32::ONE.raw()),
    ];
    let union = build_candidate_union(&cue, &retrieval, candidates.clone()).expect("union");
    let half = FixedQ32::from_raw(FixedQ32::ONE.raw() / 2);
    let negative_half = FixedQ32::from_raw(-half.raw());
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("absolute-negative-weight"),
        vec![
            node(
                "abs:a",
                EngramPopulationV1::SensoryTrace,
                vec![support(/*number*/ 2)],
                FixedQ32::ZERO,
            ),
            node(
                "abs:b",
                EngramPopulationV1::SemanticConcept,
                vec![support(/*number*/ 1)],
                FixedQ32::ZERO,
            ),
        ],
        vec![synapse(
            "abs:a",
            "abs:b",
            SynapseRelationV1::Supports,
            negative_half,
        )],
    )
    .expect("snapshot");
    let mut dynamics = EngramDynamicsPolicyV1::product_default().expect("dynamics");
    dynamics.maximum_settling_steps = 2;
    dynamics.maximum_graph_hops = 0;
    dynamics.leak = FixedQ32::ZERO;
    dynamics.lateral_inhibition = FixedQ32::ZERO;

    // Both nodes receive unit direct drive. With zero leak and inhibition,
    // step one is (1, 1), and the single negative edge makes step two (1, 1/2).
    // These complete expected objects never call settle, contribution, abs,
    // or a receipt/packet validator. Existing constructors bind input identity.
    let mut resources = EngramResourceReceiptV1 {
        candidate_records: 2,
        expanded_nodes: 2,
        traversed_synapses: 2,
        active_nodes: 2,
        settling_steps: 2,
        receipt_digest: Digest32::ZERO,
    };
    resources.receipt_digest = resources.compute_digest();
    let mut expected_receipt = EngramRecallReceiptV1 {
        generation_vector_digest: cue.snapshot_key.vector_digest,
        engram_snapshot_digest: snapshot.snapshot_digest,
        dynamics_policy_digest: dynamics.digest(),
        active_nodes: vec![
            ActiveEngramNodeV1 {
                node_id: id("abs:a"),
                population: EngramPopulationV1::SensoryTrace,
                activation: FixedQ32::ONE,
                confidence: ProbabilityQ32::ONE,
                support: vec![support(/*number*/ 2)],
            },
            ActiveEngramNodeV1 {
                node_id: id("abs:b"),
                population: EngramPopulationV1::SemanticConcept,
                activation: half,
                confidence: ProbabilityQ32::ONE,
                support: vec![support(/*number*/ 1)],
            },
        ],
        activation_paths: vec![EngramActivationPathV1 {
            source_node_id: id("abs:a"),
            target_node_id: id("abs:b"),
            relation: SynapseRelationV1::Supports,
            contribution: negative_half,
        }],
        contradictions: Vec::new(),
        selected_support: vec![support(/*number*/ 1), support(/*number*/ 2)],
        coverage: ProbabilityQ32::ONE,
        confidence: ProbabilityQ32::ONE,
        settling_steps: 2,
        resources,
        receipt_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    expected_receipt.receipt_digest = expected_receipt.compute_receipt_digest();
    let mut expected_packet = RecallPacketV1 {
        cue_digest: union.cue_digest,
        policy_digest: union.policy_digest,
        candidate_union_digest: union.union_digest,
        generation_vector_digest: union.generation_vector_digest,
        disposition: RecallDispositionV1::Recalled,
        selections: vec![selection(&union.entries[1]), selection(&union.entries[0])],
        omitted_count: 0,
        distinct_channels: 1,
        engram: Some(expected_receipt.clone()),
        packet_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    expected_packet.packet_digest = expected_packet.compute_packet_digest();
    NegativeWeightFixture {
        cue,
        retrieval,
        candidates,
        snapshot,
        dynamics,
        union,
        expected_receipt,
        expected_packet,
    }
}

#[test]
fn negative_weight_settling_and_recall_match_complete_handwritten_objects() {
    let fixture = negative_weight_fixture();
    assert_eq!(
        crate::engram::settle_engram(
            &fixture.cue,
            &fixture.union,
            &fixture.snapshot,
            &fixture.dynamics,
        ),
        Ok(fixture.expected_receipt)
    );
    assert_eq!(
        crate::engram::recall_with_engram(
            &fixture.cue,
            &fixture.retrieval,
            fixture.candidates,
            &fixture.snapshot,
            &fixture.dynamics,
        ),
        Ok(fixture.expected_packet)
    );
}

#[test]
fn receipt_keeps_endpoint_magnitude_sign_and_late_digest_error_priority() {
    let fixture = negative_weight_fixture();
    let base = fixture.expected_receipt;
    assert_eq!(base.validate(), Ok(()));
    for raw in [
        i64::MIN,
        i64::MIN + 1,
        -FixedQ32::ONE.raw() - 1,
        -FixedQ32::ONE.raw(),
        -1,
        0,
        1,
        FixedQ32::ONE.raw(),
        FixedQ32::ONE.raw() + 1,
        i64::MAX,
    ] {
        let mut receipt = base.clone();
        receipt.activation_paths[0].contribution = FixedQ32::from_raw(raw);
        receipt.receipt_digest = receipt.compute_receipt_digest();
        let expected = if raw == 0 {
            Err(EngramErrorV1::ScoreOutOfRange(
                "activation_path_contribution",
            ))
        } else {
            raw_absolute(raw).and_then(|magnitude| {
                if magnitude > FixedQ32::ONE.raw() {
                    Err(EngramErrorV1::ScoreOutOfRange(
                        "activation_path_contribution",
                    ))
                } else {
                    Ok(())
                }
            })
        };
        assert_eq!(receipt.validate(), expected, "raw={raw}");
    }
    let mut missing = base.clone();
    missing.activation_paths[0].source_node_id = id("abs:missing");
    missing.activation_paths[0].contribution = FixedQ32::from_raw(i64::MIN);
    assert_eq!(
        missing.validate(),
        Err(EngramErrorV1::MissingSynapseEndpoint)
    );

    let mut sign = base.clone();
    sign.activation_paths[0].relation = SynapseRelationV1::Inhibitory;
    sign.activation_paths[0].contribution = FixedQ32::from_raw(/*raw*/ 1);
    assert_eq!(
        sign.validate(),
        Err(EngramErrorV1::NonCanonical("activation_path_sign"))
    );
    sign.activation_paths[0].contribution = FixedQ32::from_raw(i64::MIN);
    assert_eq!(sign.validate(), Err(EngramErrorV1::Arithmetic));

    let mut late = base;
    late.receipt_digest = Digest32::ZERO;
    assert_eq!(
        late.validate(),
        Err(EngramErrorV1::DigestMismatch("engram_recall"))
    );
}
