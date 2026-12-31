use super::super::confidence;
use super::*;

use std::cell::Cell;

// Independent raw arithmetic from the original 93f helper: no Q32 operation,
// new adapter, probability constructor or per-term truncation is used here.
fn original_raw(rows: &[ActiveEngramNodeV1]) -> Result<u64, EngramErrorV1> {
    if rows.is_empty() {
        return Ok(0);
    }
    let mut total = 0_u128;
    let mut weighted = 0_u128;
    for row in rows {
        let activation =
            u128::try_from(row.activation.raw()).map_err(|_| EngramErrorV1::Arithmetic)?;
        total = total
            .checked_add(activation)
            .ok_or(EngramErrorV1::Arithmetic)?;
        weighted = weighted
            .checked_add(
                activation
                    .checked_mul(u128::from(row.confidence.raw()))
                    .ok_or(EngramErrorV1::Arithmetic)?,
            )
            .ok_or(EngramErrorV1::Arithmetic)?;
    }
    if total == 0 {
        return Err(EngramErrorV1::Arithmetic);
    }
    let raw = u64::try_from(weighted / total).map_err(|_| EngramErrorV1::Arithmetic)?;
    if raw > 1_u64 << 32 {
        return Err(EngramErrorV1::Arithmetic);
    }
    Ok(raw)
}

fn active_rows(pairs: &[(i64, u64)]) -> Vec<ActiveEngramNodeV1> {
    pairs
        .iter()
        .enumerate()
        .map(|(index, &(activation, confidence))| {
            ActiveEngramNodeV1 {
                node_id: id(&format!("{}{index:03}", "n".repeat(/*n*/ 125))),
                population: EngramPopulationV1::ALL[index % EngramPopulationV1::ALL.len()],
                activation: FixedQ32::from_raw(activation),
                confidence: ProbabilityQ32::from_raw(confidence).expect("fixture probability"),
                support: vec![support(/*number*/ 1), support(index as u64 + 2)],
            }
        })
        .collect()
}

fn source_frame(rows: &[ActiveEngramNodeV1]) -> Vec<u8> {
    let mut words = vec![1_u64, rows.len() as u64];
    for row in rows {
        words.push(row.activation.raw() as u64);
        words.push(row.confidence.raw());
    }
    words.into_iter().flat_map(u64::to_le_bytes).collect()
}

fn reply_frame(words: [u64; 3]) -> Vec<u8> {
    words.into_iter().flat_map(u64::to_le_bytes).collect()
}

#[test]
fn bounded_confidence_preserves_single_floor_and_full_integer_width() {
    let one = 1_i64 << 32;
    for pairs in [
        Vec::new(),
        vec![(1, 1)],
        vec![(1, 1), (1, 1)],
        vec![(one, one as u64); 2],
        vec![(one, (one / 2) as u64); 3],
        vec![(1, 0), (2, 1)],
        vec![(one - 1, one as u64); MAX_ACTIVE_NODES],
        vec![(one, one as u64); MAX_ACTIVE_NODES],
    ] {
        let rows = active_rows(&pairs);
        assert_eq!(
            confidence::validated_probability(&rows).map(ProbabilityQ32::raw),
            original_raw(&rows)
        );
    }
    let low_bits = active_rows(&[(1, 1), (1, 1)]);
    assert_eq!(
        confidence::validated_probability(&low_bits).map(ProbabilityQ32::raw),
        Ok(1)
    );
    assert_eq!(original_raw(&low_bits), Ok(1));
}

#[test]
fn confidence_codec_preserves_complete_frames_and_every_node_payload() {
    let one = 1_i64 << 32;
    for count in [0, 1, MAX_ACTIVE_NODES] {
        let pairs = (0..count)
            .map(|index| {
                [
                    (1, 1),
                    (2, 0),
                    (one - 1, one as u64),
                    (one, (one - 1) as u64),
                ][index % 4]
            })
            .collect::<Vec<_>>();
        let rows = active_rows(&pairs);
        let before = rows.clone();
        let expected_raw = original_raw(&rows).expect("original confidence");
        let request = source_frame(&rows);
        let reply = reply_frame([1, 0, expected_raw]);
        let calls = Cell::new(/*value*/ 0);
        let result = confidence::validated_probability_with(&rows, |source, output, workspace| {
            calls.set(calls.get() + 1);
            assert_eq!(source, request);
            assert_eq!(
                (output.to_vec(), workspace.to_vec()),
                (vec![0_u8; 24], Vec::<u8>::new())
            );
            output.copy_from_slice(&reply);
            Ok(24)
        })
        .map(ProbabilityQ32::raw);
        assert_eq!(
            (result, calls.get(), rows),
            (Ok(expected_raw), usize::from(count != 0), before)
        );
    }
}

#[test]
fn confidence_codec_refuses_noncanonical_replies_and_backend_errors() {
    let rows = active_rows(&[(1, 1), (1, 1)]);
    let request = source_frame(&rows);
    for (written, words) in [
        (0, [1, 0, 1]),
        (16, [1, 0, 1]),
        (23, [1, 0, 1]),
        (25, [1, 0, 1]),
        (u32::MAX, [1, 0, 1]),
        (24, [2, 0, 1]),
        (24, [1, 1, 1]),
        (24, [1, 0, (1_u64 << 32) + 1]),
    ] {
        let before = rows.clone();
        let reply = reply_frame(words);
        let calls = Cell::new(/*value*/ 0);
        let result = confidence::validated_probability_with(&rows, |source, output, workspace| {
            calls.set(calls.get() + 1);
            assert_eq!((source, workspace.len()), (request.as_slice(), 0));
            output.copy_from_slice(&reply);
            Ok(written)
        });
        assert_eq!(
            (result, calls.get(), rows.clone()),
            (Err(EngramErrorV1::Arithmetic), 1, before)
        );
    }
    let before = rows.clone();
    let calls = Cell::new(/*value*/ 0);
    let result = confidence::validated_probability_with(&rows, |source, output, _| {
        calls.set(calls.get() + 1);
        assert_eq!(source, request);
        output.copy_from_slice(&reply_frame([1, 0, 1]));
        Err(EngramErrorV1::Arithmetic)
    });
    assert_eq!(
        (result, calls.get(), rows),
        (Err(EngramErrorV1::Arithmetic), 1, before)
    );
}

#[test]
fn confidence_empty_and_domain_errors_precede_every_backend_call() {
    let calls = Cell::new(/*value*/ 0);
    assert_eq!(
        confidence::validated_probability_with(&[], |_, _, _| {
            calls.set(calls.get() + 1);
            Err(EngramErrorV1::Arithmetic)
        }),
        Ok(ProbabilityQ32::ZERO)
    );
    assert_eq!(
        (confidence::validated_probability(&[]), calls.get()),
        (Ok(ProbabilityQ32::ZERO), 0)
    );
    let one = 1_i64 << 32;
    for pairs in [
        vec![(0, 1)],
        vec![(-1, 1)],
        vec![(i64::MIN, 1)],
        vec![(one + 1, 1)],
        vec![(1, 1); MAX_ACTIVE_NODES + 1],
    ] {
        let rows = active_rows(&pairs);
        let before = rows.clone();
        let calls = Cell::new(/*value*/ 0);
        let result = confidence::validated_probability_with(&rows, |_, output, _| {
            calls.set(calls.get() + 1);
            output.copy_from_slice(&reply_frame([1, 0, 1]));
            Ok(24)
        });
        assert_eq!(
            (result, calls.get(), rows.clone()),
            (Err(EngramErrorV1::Arithmetic), 0, before)
        );
        assert_eq!(
            confidence::validated_probability(&rows),
            Err(EngramErrorV1::Arithmetic)
        );
    }
}

#[test]
fn original_confidence_retains_the_unrestricted_wide_helper_domain() {
    let one = 1_u64 << 32;
    for pairs in [
        vec![(i64::MAX, one)],
        vec![(0, one), (1, 1)],
        vec![(1, one); MAX_ACTIVE_NODES + 1],
        vec![(0, 0)],
        vec![(-1, 1)],
    ] {
        let rows = active_rows(&pairs);
        assert_eq!(
            crate::engram::active_confidence(&rows).map(ProbabilityQ32::raw),
            original_raw(&rows)
        );
    }
    for pairs in [vec![(i64::MAX, one)], vec![(1, one); MAX_ACTIVE_NODES + 1]] {
        let rows = active_rows(&pairs);
        assert_eq!(
            crate::engram::active_confidence(&rows).map(ProbabilityQ32::raw),
            Ok(one)
        );
        assert_eq!(
            confidence::validated_probability(&rows),
            Err(EngramErrorV1::Arithmetic)
        );
    }
    let zero_weight = active_rows(&[(0, one), (1, 1)]);
    assert_eq!(
        crate::engram::active_confidence(&zero_weight).map(ProbabilityQ32::raw),
        Ok(1)
    );
    assert_eq!(
        confidence::validated_probability(&zero_weight),
        Err(EngramErrorV1::Arithmetic)
    );
}

struct ConfidenceFixture {
    cue: MemoryCueV1,
    retrieval: RetrievalPolicyV1,
    candidates: Vec<RetrievalChannelCandidateV1>,
    union: CandidateUnionV1,
    snapshot: EngramSnapshotV1,
    policy: EngramDynamicsPolicyV1,
}

fn confidence_fixture(pairs: &[(i64, u64)]) -> ConfidenceFixture {
    let cue = cue();
    let retrieval = retrieval_policy(/*maximum_results*/ 16);
    let candidates = vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())];
    let union = build_candidate_union(&cue, &retrieval, candidates.clone()).expect("fixture union");
    let nodes = pairs
        .iter()
        .enumerate()
        .map(|(index, &(activation, confidence))| {
            let mut value = node(
                &format!("{}{index:03}", "n".repeat(/*n*/ 125)),
                EngramPopulationV1::ALL[index % EngramPopulationV1::ALL.len()],
                vec![support(/*number*/ 1)],
                FixedQ32::from_raw(FixedQ32::ONE.raw() - activation),
            );
            value.confidence = ProbabilityQ32::from_raw(confidence).expect("fixture confidence");
            value
        })
        .collect();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("exact-wide-confidence"),
        nodes,
        Vec::new(),
    )
    .expect("fixture snapshot");
    let mut policy = EngramDynamicsPolicyV1::product_default().expect("fixture policy");
    policy.maximum_settling_steps = 1;
    policy.maximum_graph_hops = 0;
    policy.leak = FixedQ32::ZERO;
    policy.lateral_inhibition = FixedQ32::ZERO;
    policy.minimum_activation = FixedQ32::ZERO;
    ConfidenceFixture {
        cue,
        retrieval,
        candidates,
        union,
        snapshot,
        policy,
    }
}

#[test]
fn confidence_preserves_complete_original_receipts_and_recall_packets() {
    let one = 1_i64 << 32;
    for pairs in [
        Vec::new(),
        vec![(1, 1)],
        vec![(1, 1), (1, 1)],
        vec![(one, one as u64); 2],
        vec![(one, (one / 2) as u64); 3],
        vec![(1, 0), (2, 1)],
        (0..MAX_ACTIVE_NODES)
            .map(|index| {
                [
                    (1, 1),
                    (2, 0),
                    (one - 1, one as u64),
                    (one, (one - 1) as u64),
                ][index % 4]
            })
            .collect(),
    ] {
        let fixture = confidence_fixture(&pairs);
        let before = (
            fixture.union.clone(),
            fixture.snapshot.clone(),
            fixture.policy.clone(),
        );
        // The frozen reference still ends in production receipt validation.
        // The numeric expectation below is independent, and both full results
        // must succeed; two shared failures cannot satisfy these comparisons.
        let expected = reference::settle_engram(
            &fixture.cue,
            &fixture.union,
            &fixture.snapshot,
            &fixture.policy,
        )
        .expect("original settling succeeds");
        let receipt = settle_engram(
            &fixture.cue,
            &fixture.union,
            &fixture.snapshot,
            &fixture.policy,
        )
        .expect("current settling succeeds");
        let raw = original_raw(&active_rows(&pairs)).expect("independent full weighted sum");
        assert_eq!(
            (expected.confidence.raw(), receipt.confidence.raw()),
            (raw, raw)
        );
        let expected_packet = reference::recall_with_engram(
            &fixture.cue,
            &fixture.retrieval,
            fixture.candidates.clone(),
            &fixture.snapshot,
            &fixture.policy,
        )
        .expect("original recall succeeds");
        let packet = recall_with_engram(
            &fixture.cue,
            &fixture.retrieval,
            fixture.candidates,
            &fixture.snapshot,
            &fixture.policy,
        )
        .expect("current recall succeeds");
        assert_eq!((receipt, packet), (expected, expected_packet));
        assert_eq!((fixture.union, fixture.snapshot, fixture.policy), before);
    }
}

fn handwritten_low_bit_receipt(fixture: &ConfidenceFixture) -> EngramRecallReceiptV1 {
    let mut resources = EngramResourceReceiptV1 {
        candidate_records: 1,
        expanded_nodes: 2,
        traversed_synapses: 0,
        active_nodes: 2,
        settling_steps: 1,
        receipt_digest: Digest32::ZERO,
    };
    resources.receipt_digest = resources.compute_digest();
    let active_nodes = fixture
        .snapshot
        .nodes
        .iter()
        .map(|node| ActiveEngramNodeV1 {
            node_id: node.node_id.clone(),
            population: node.population,
            activation: FixedQ32::from_raw(/*raw*/ 1),
            confidence: ProbabilityQ32::from_raw(/*raw*/ 1).expect("one raw confidence"),
            support: vec![support(/*number*/ 1)],
        })
        .collect();
    let mut receipt = EngramRecallReceiptV1 {
        generation_vector_digest: fixture.cue.snapshot_key.vector_digest,
        engram_snapshot_digest: fixture.snapshot.snapshot_digest,
        dynamics_policy_digest: fixture.policy.digest(),
        active_nodes,
        activation_paths: Vec::new(),
        contradictions: Vec::new(),
        selected_support: vec![support(/*number*/ 1)],
        coverage: ProbabilityQ32::ONE,
        confidence: ProbabilityQ32::from_raw(/*raw*/ 1).expect("exact 2 / 2 raw confidence"),
        settling_steps: 1,
        resources,
        receipt_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    receipt.receipt_digest = receipt.compute_receipt_digest();
    receipt
}

#[test]
fn confidence_low_bits_match_a_complete_handwritten_receipt() {
    let fixture = confidence_fixture(&[(1, 1), (1, 1)]);
    let expected = handwritten_low_bit_receipt(&fixture);
    assert_eq!(expected.validate(), Ok(()));
    assert_eq!(
        settle_engram(
            &fixture.cue,
            &fixture.union,
            &fixture.snapshot,
            &fixture.policy,
        ),
        Ok(expected)
    );
}

#[test]
fn confidence_validation_preserves_earlier_fields_and_late_digest_priority() {
    let fixture = confidence_fixture(&[(1, 1), (1, 1)]);
    let valid = handwritten_low_bit_receipt(&fixture);
    assert_eq!(valid.validate(), Ok(()));
    let mut digest_first = valid.clone();
    digest_first.generation_vector_digest = Digest32::ZERO;
    digest_first.confidence = ProbabilityQ32::ZERO;
    let mut activation_first = valid.clone();
    activation_first.active_nodes[0].activation = FixedQ32::ZERO;
    activation_first.confidence = ProbabilityQ32::ZERO;
    let mut coverage_first = valid.clone();
    coverage_first.coverage = ProbabilityQ32::ZERO;
    coverage_first.confidence = ProbabilityQ32::ZERO;
    coverage_first.receipt_digest = Digest32::ZERO;
    let mut confidence_first = valid.clone();
    confidence_first.confidence = ProbabilityQ32::ZERO;
    confidence_first.receipt_digest = Digest32::ZERO;
    let mut digest_last = valid;
    digest_last.receipt_digest = Digest32::ZERO;
    for (receipt, error) in [
        (
            digest_first,
            EngramErrorV1::EmptyDigest("engram_generation_vector"),
        ),
        (
            activation_first,
            EngramErrorV1::ScoreOutOfRange("active_node_activation"),
        ),
        (
            coverage_first,
            EngramErrorV1::NonCanonical("engram_coverage"),
        ),
        (
            confidence_first,
            EngramErrorV1::NonCanonical("engram_confidence"),
        ),
        (digest_last, EngramErrorV1::DigestMismatch("engram_recall")),
    ] {
        let before = receipt.clone();
        assert_eq!((receipt.validate(), receipt), (Err(error), before));
    }
}

mod settling_confidence {
    use crate::engram::ActiveEngramNodeV1;
    use crate::engram::EngramErrorV1;
    use crate::engram::EngramPopulationV1;
    use crate::engram::MAX_ACTIVE_NODES;
    use crate::engram::active_confidence;
    use crate::engram::confidence::probability;
    use crate::engram::confidence::probability_with;
    use codex_hepta_types::ProbabilityQ32;

    use codex_hepta_types::FixedQ32;
    use codex_hepta_types::StableId;
    use pretty_assertions::assert_eq;

    fn node(activation: i64, confidence: u64) -> ActiveEngramNodeV1 {
        ActiveEngramNodeV1 {
            node_id: StableId::new("node:confidence").expect("valid stable id"),
            population: EngramPopulationV1::SensoryTrace,
            activation: FixedQ32::from_raw(activation),
            confidence: ProbabilityQ32::from_raw(confidence).expect("bounded confidence"),
            support: Vec::new(),
        }
    }

    fn reply(output: &mut [u8], version: u64, tag: u64, value: u64) {
        for (chunk, word) in output.chunks_exact_mut(8).zip([version, tag, value]) {
            chunk.copy_from_slice(&word.to_le_bytes());
        }
    }

    #[test]
    fn confidence_codec_encodes_original_weights_and_floor_result() {
        let half = FixedQ32::ONE.raw() / 2;
        let nodes = [node(half, 1), node(half, 1)];
        let expected: Vec<u8> = [1_u64, 2, 0, 0, 1 << 31, 1, 1 << 31, 1]
            .into_iter()
            .flat_map(u64::to_le_bytes)
            .collect();
        let result = probability_with(&nodes, |source, output, workspace| {
            assert_eq!(source, expected.as_slice());
            assert_eq!(output.len(), 24);
            assert!(workspace.is_empty());
            reply(output, 1, 0, 1);
            Ok(24)
        });
        assert_eq!(result, active_confidence(&nodes));
        assert_eq!(result.expect("one final floor").raw(), 1);
    }

    #[test]
    fn confidence_reply_rejects_malformed_or_failed_native_frames() {
        let nodes = [node(FixedQ32::ONE.raw(), 1)];
        for (written, version, tag, value) in [
            (23_u32, 1_u64, 0_u64, 1_u64),
            (25, 1, 0, 1),
            (24, 0, 0, 1),
            (24, 2, 0, 1),
            (24, 1, 2, 0),
            (24, 1, 0, (1_u64 << 32) + 1),
            (24, 1, 1, 1),
            (24, 1, 1, 0),
        ] {
            assert_eq!(
                probability_with(&nodes, |_, output, _| {
                    reply(output, version, tag, value);
                    Ok(written)
                }),
                Err(EngramErrorV1::Arithmetic),
            );
        }
        assert_eq!(
            probability_with(&nodes, |_, _, _| Err(EngramErrorV1::Arithmetic)),
            Err(EngramErrorV1::Arithmetic),
        );
    }

    #[test]
    fn confidence_codec_rejects_out_of_domain_before_invocation() {
        let oversized = vec![node(1, 1); MAX_ACTIVE_NODES + 1];
        let negative = [node(-1, 1)];
        let over_unit = [node(FixedQ32::ONE.raw() + 1, 1)];
        for nodes in [
            oversized.as_slice(),
            negative.as_slice(),
            over_unit.as_slice(),
        ] {
            assert_eq!(
                probability_with(nodes, |_, _, _| panic!(
                    "invalid input reached native execution"
                )),
                Err(EngramErrorV1::Arithmetic),
            );
        }
    }

    #[test]
    fn confidence_feature_route_matches_original_rust_at_boundaries() {
        let scale = FixedQ32::ONE.raw();
        let full = ProbabilityQ32::ONE.raw();
        let mut unequal = vec![(scale, full); MAX_ACTIVE_NODES - 1];
        unequal.push((scale - 1, 1));
        let cases: Vec<Vec<(i64, u64)>> = vec![
            vec![],
            vec![(0, full)],
            vec![(1, 0), (2, full)],
            vec![(scale / 2, 1), (scale / 2, 1)],
            vec![(1, 1), (1, 2)],
            vec![(scale, full); MAX_ACTIVE_NODES],
            unequal,
        ];
        for pairs in cases {
            let nodes: Vec<_> = pairs
                .into_iter()
                .map(|(activation, confidence)| node(activation, confidence))
                .collect();
            assert_eq!(probability(&nodes), active_confidence(&nodes));
        }
    }
}
