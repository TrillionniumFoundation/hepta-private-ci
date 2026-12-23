//! Original-map and complete-consumer checks for bounded support maxima.
//! Injected replies exercise transport, not HIA execution or native admission.

use std::cell::Cell;

use super::*;

use crate::GeneratedCandidateInputV1;
use crate::GeneratedRecallV1;
use crate::RetrievalAssignmentCompletenessV1;
use crate::RetrievalAssignmentObservationV1;
use crate::RetrievalCandidateIdentityV1;
use crate::RetrievalGeneratorBatchV1;
use crate::RetrievalGeneratorOwnerV1;
use crate::RetrievalGeneratorReceiptV1;
use crate::RetrievalSourceCompletenessV1;
use crate::observe_retrieval_assignment;
use crate::recall_generated_with_engram;

type Fixture = (
    MemoryCueV1,
    RetrievalPolicyV1,
    Vec<RetrievalChannelCandidateV1>,
    EngramSnapshotV1,
    EngramDynamicsPolicyV1,
);

fn fixture(candidate_count: usize, nodes_per_population: usize) -> Result<Fixture, EngramErrorV1> {
    let cue = cue();
    let policy = retrieval_policy(/*maximum_results*/ 16);
    let candidates = (0..candidate_count)
        .map(|index| {
            let mut value = candidate(
                u64::try_from(index + 1).expect("bounded candidate number"),
                FixedQ32::ONE.raw(),
            );
            let name = index / 2;
            let rev = 1 + u64::try_from(index % 2).expect("revision offset");
            value.record.record_id = id(&format!("{name:0128}"));
            value.record.revision = revision(rev);
            value.record.predecessor_digest =
                (rev > 1).then(|| digest(&format!("predecessor:{name}:{rev}")));
            value
        })
        .collect::<Vec<_>>();
    let mut supports = candidates
        .iter()
        .map(|candidate| EngramSupportV1 {
            record_id: candidate.record.record_id.clone(),
            record_revision: candidate.record.revision,
        })
        .collect::<Vec<_>>();
    supports.sort();
    let mut nodes = Vec::new();
    if !supports.is_empty() {
        for (population_index, population) in EngramPopulationV1::ALL.into_iter().enumerate() {
            for index in 0..nodes_per_population {
                let raw = i64::try_from(nodes.len() + 1).expect("bounded activation");
                nodes.push(node(
                    &format!("maximum-node:{population_index}:{index:03}"),
                    population,
                    supports.clone(),
                    FixedQ32::from_raw(FixedQ32::ONE.raw() - raw),
                ));
            }
        }
    }
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("support-strength-generation"),
        nodes,
        Vec::new(),
    )?;
    let mut dynamics = EngramDynamicsPolicyV1::product_default()?;
    dynamics.maximum_settling_steps = 1;
    dynamics.maximum_graph_hops = 0;
    dynamics.leak = FixedQ32::ZERO;
    dynamics.lateral_inhibition = FixedQ32::ZERO;
    dynamics.minimum_activation = FixedQ32::ZERO;
    Ok((cue, policy, candidates, snapshot, dynamics))
}

fn original_frames(
    union: &CandidateUnionV1,
    receipt: &EngramRecallReceiptV1,
) -> Vec<(Vec<u8>, Vec<u8>)> {
    // The expected values come from the unchanged original map, never from
    // the adapter or a decode/re-encode of its own request.
    let expected = active_support_strength(union, receipt);
    let identities = union
        .entries
        .iter()
        .map(support_for_entry)
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    identities
        .chunks(/*chunk_size*/ 64)
        .map(|keys| {
            // Linear matching is independent of the adapter's binary probes.
            let mut updates = Vec::new();
            for node in &receipt.active_nodes {
                for (slot, key) in keys.iter().enumerate() {
                    if node.support.iter().any(|support| support == key) {
                        updates.push((slot, node.activation.raw()));
                    }
                }
            }
            let mut source = Vec::new();
            for word in [1, keys.len() as u64, updates.len() as u64, 0] {
                source.extend_from_slice(&word.to_le_bytes());
            }
            for _ in keys {
                for word in [2_u64, 1, 0] {
                    source.extend_from_slice(&word.to_le_bytes());
                }
            }
            for (slot, raw) in updates.iter().copied() {
                source.extend_from_slice(&(slot as u64).to_le_bytes());
                source.extend_from_slice(&raw.to_le_bytes());
            }
            let mut reply = Vec::new();
            for word in [1, keys.len() as u64, 0, updates.len() as u64, u64::MAX, 0] {
                reply.extend_from_slice(&word.to_le_bytes());
            }
            for key in keys {
                reply.extend_from_slice(&1_u64.to_le_bytes());
                reply.extend_from_slice(
                    &expected
                        .get(key)
                        .copied()
                        .unwrap_or(FixedQ32::ZERO)
                        .raw()
                        .to_le_bytes(),
                );
            }
            (source, reply)
        })
        .collect()
}

fn codec_strength(
    union: &CandidateUnionV1,
    receipt: &EngramRecallReceiptV1,
) -> Result<BTreeMap<EngramSupportV1, FixedQ32>, RecallErrorV1> {
    let frames = original_frames(union, receipt);
    let calls = Cell::new(/*value*/ 0);
    let actual = support_strength::collect_with(union, receipt, |source, output, workspace| {
        let index = calls.get();
        calls.set(index + 1);
        let (expected_source, reply) = &frames[index];
        assert_eq!(source, expected_source);
        assert_eq!(output.len(), reply.len());
        assert_eq!(workspace.len(), reply.len() - 48);
        output.copy_from_slice(reply);
        Ok(u32::try_from(reply.len()).expect("bounded reply length"))
    })?;
    assert_eq!(calls.get(), frames.len());
    Ok(actual)
}

#[test]
fn support_strength_codec_keeps_all_candidate_chunks_full_ids_and_raw_values()
-> Result<(), EngramErrorV1> {
    for count in [0, 1, 63, 64, 65, MAX_GENERATION_BOUND_CANDIDATES] {
        let (cue, policy, candidates, snapshot, dynamics) =
            fixture(count, /*nodes_per_population*/ 1)?;
        let union = build_candidate_union(&cue, &policy, candidates.clone())
            .map_err(EngramErrorV1::Recall)?;
        let receipt = settle_engram(&cue, &union, &snapshot, &dynamics)?;
        let before = (union.clone(), receipt.clone());
        let actual = codec_strength(&union, &receipt).map_err(EngramErrorV1::Recall)?;
        assert_eq!(actual, active_support_strength(&union, &receipt));
        assert_eq!(actual.len(), count);
        assert!(actual.keys().all(|key| key.record_id.as_str().len() == 128));
        assert_eq!((union, receipt), before);
    }

    // A valid nonempty candidate cut with no active nodes produces present
    // zero slots, no updates, and an empty retained map.
    let (cue, policy, candidates, snapshot, dynamics) =
        fixture(/*candidate_count*/ 1, /*nodes_per_population*/ 0)?;
    let union = build_candidate_union(&cue, &policy, candidates).map_err(EngramErrorV1::Recall)?;
    let receipt = settle_engram(&cue, &union, &snapshot, &dynamics)?;
    let before = (union.clone(), receipt.clone());
    assert!(receipt.active_nodes.is_empty());
    assert_eq!(
        codec_strength(&union, &receipt).map_err(EngramErrorV1::Recall)?,
        BTreeMap::new(),
    );
    assert_eq!(
        select_engram_candidates(&union, &policy, &receipt).map_err(EngramErrorV1::Recall)?,
        crate::engram::order_tests::original_select_engram_candidates(&union, &policy, &receipt),
    );
    assert_eq!((union, receipt), before);

    // The same complete ID at two revisions must produce different maxima.
    // Other IDs differ only at their last byte. Values include single raw bits.
    let (cue, policy, candidates, _, dynamics) =
        fixture(/*candidate_count*/ 4, /*nodes_per_population*/ 1)?;
    let union = build_candidate_union(&cue, &policy, candidates).map_err(EngramErrorV1::Recall)?;
    let raws = [1, 2, FixedQ32::ONE.raw() - 1, FixedQ32::ONE.raw()];
    let nodes = union
        .entries
        .iter()
        .zip(raws)
        .enumerate()
        .map(|(index, (entry, raw))| {
            node(
                &format!("precision:{index}"),
                EngramPopulationV1::SemanticConcept,
                vec![support_for_entry(entry)],
                FixedQ32::from_raw(FixedQ32::ONE.raw() - raw),
            )
        })
        .collect();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("support-precision"),
        nodes,
        Vec::new(),
    )?;
    let receipt = settle_engram(&cue, &union, &snapshot, &dynamics)?;
    let before = (union.clone(), receipt.clone());
    let expected = union
        .entries
        .iter()
        .zip(raws)
        .map(|(entry, raw)| (support_for_entry(entry), FixedQ32::from_raw(raw)))
        .collect::<BTreeMap<_, _>>();
    assert_eq!(
        codec_strength(&union, &receipt).map_err(EngramErrorV1::Recall)?,
        expected
    );
    assert_eq!(active_support_strength(&union, &receipt), expected);
    assert_eq!(
        select_engram_candidates(&union, &policy, &receipt).map_err(EngramErrorV1::Recall)?,
        crate::engram::order_tests::original_select_engram_candidates(&union, &policy, &receipt),
    );
    assert_eq!((union, receipt), before);

    let (union, policy, receipt) = ranking_fixture_with_outside_support(
        /*nodes_per_population*/ 1, /*supports_per_node*/ 8,
    );
    let before = (union.clone(), policy.clone(), receipt.clone());
    assert_eq!(
        codec_strength(&union, &receipt).map_err(EngramErrorV1::Recall)?,
        BTreeMap::from([
            (support(/*number*/ 1), FixedQ32::from_raw(1_i64 << 31)),
            (support(/*number*/ 2), FixedQ32::from_raw(1_i64 << 30)),
        ]),
    );
    assert_eq!(
        select_engram_candidates(&union, &policy, &receipt).map_err(EngramErrorV1::Recall)?,
        crate::engram::order_tests::original_select_engram_candidates(&union, &policy, &receipt),
    );
    assert_eq!((union, policy, receipt), before);
    Ok(())
}

#[test]
fn support_strength_rejects_complete_reply_errors_and_late_batches_atomically()
-> Result<(), EngramErrorV1> {
    let (cue, policy, candidates, snapshot, dynamics) = fixture(
        /*candidate_count*/ 512, /*nodes_per_population*/ 1,
    )?;
    let union = build_candidate_union(&cue, &policy, candidates).map_err(EngramErrorV1::Recall)?;
    let receipt = settle_engram(&cue, &union, &snapshot, &dynamics)?;
    let before = (union.clone(), receipt.clone());
    let frames = original_frames(&union, &receipt);
    assert_eq!(frames.len(), 8);
    for (word, value) in [
        (0_usize, 0_u64),
        (1, 63),
        (2, 1),
        (2, 2),
        (3, 0),
        (4, 0),
        (5, 1),
        (6, 0),
        (6, 2),
        (7, 0),
        (7, u64::MAX),
        (7, FixedQ32::ONE.raw() as u64 + 1),
    ] {
        let calls = Cell::new(/*value*/ 0);
        let result = support_strength::collect_with(&union, &receipt, |source, output, _| {
            calls.set(calls.get() + 1);
            assert_eq!(source, &frames[0].0);
            output.copy_from_slice(&frames[0].1);
            output[8 * word..8 * (word + 1)].copy_from_slice(&value.to_le_bytes());
            Ok(u32::try_from(output.len()).expect("bounded reply length"))
        });
        assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
        assert_eq!(calls.get(), 1);
        assert_eq!((&union, &receipt), (&before.0, &before.1));
    }
    for written in [0_u32, 1071, 1073, u32::MAX - 1, u32::MAX] {
        let calls = Cell::new(/*value*/ 0);
        let result = support_strength::collect_with(&union, &receipt, |_, output, _| {
            calls.set(calls.get() + 1);
            output.copy_from_slice(&frames[0].1);
            Ok(written)
        });
        assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
        assert_eq!(calls.get(), 1);
        assert_eq!((&union, &receipt), (&before.0, &before.1));
    }

    #[derive(Clone, Copy)]
    enum LateFailure {
        Domain,
        Invocation,
        LastSlot,
    }
    for failure in [
        LateFailure::Domain,
        LateFailure::Invocation,
        LateFailure::LastSlot,
    ] {
        let calls = Cell::new(/*value*/ 0);
        let result = support_strength::collect_with(&union, &receipt, |source, output, _| {
            let index = calls.get();
            calls.set(index + 1);
            assert_eq!(source, &frames[index].0);
            output.copy_from_slice(&frames[index].1);
            if index == 7 {
                match failure {
                    LateFailure::Domain => return Err(RecallErrorV1::Arithmetic),
                    LateFailure::Invocation => return Err(RecallErrorV1::NativeBoundary),
                    LateFailure::LastSlot => {
                        let start = output.len() - 8;
                        output[start..].copy_from_slice(&u64::MAX.to_le_bytes());
                    }
                }
            }
            Ok(u32::try_from(output.len()).expect("bounded reply length"))
        });
        let expected = match failure {
            LateFailure::Domain => RecallErrorV1::Arithmetic,
            LateFailure::Invocation | LateFailure::LastSlot => RecallErrorV1::NativeBoundary,
        };
        assert_eq!(result, Err(expected));
        assert_eq!(calls.get(), 8);
        assert_eq!((&union, &receipt), (&before.0, &before.1));
    }

    // The final candidate is unsupported by every active node. It stays zero
    // in the initialized native slot and must not be invented by a reply.
    let missing = support_for_entry(union.entries.last().expect("nonempty union"));
    let mut nodes = snapshot.nodes;
    for node in &mut nodes {
        node.support.retain(|support| support != &missing);
    }
    let sparse_snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("support-last-unsupported"),
        nodes,
        Vec::new(),
    )?;
    let sparse_receipt = settle_engram(&cue, &union, &sparse_snapshot, &dynamics)?;
    let sparse_before = sparse_receipt.clone();
    let expected_sparse = active_support_strength(&union, &sparse_receipt);
    assert_eq!(expected_sparse.len(), 511);
    assert!(!expected_sparse.contains_key(&missing));
    assert_eq!(
        codec_strength(&union, &sparse_receipt).map_err(EngramErrorV1::Recall)?,
        expected_sparse,
    );
    assert_eq!(
        select_engram_candidates(&union, &policy, &sparse_receipt)
            .map_err(EngramErrorV1::Recall)?,
        crate::engram::order_tests::original_select_engram_candidates(
            &union,
            &policy,
            &sparse_receipt
        ),
    );
    let sparse_frames = original_frames(&union, &sparse_receipt);
    let calls = Cell::new(/*value*/ 0);
    let result = support_strength::collect_with(&union, &sparse_receipt, |source, output, _| {
        let index = calls.get();
        calls.set(index + 1);
        assert_eq!(source, &sparse_frames[index].0);
        output.copy_from_slice(&sparse_frames[index].1);
        if index == 7 {
            let start = output.len() - 8;
            assert_eq!(&output[start..], &0_u64.to_le_bytes());
            output[start..].copy_from_slice(&1_u64.to_le_bytes());
        }
        Ok(u32::try_from(output.len()).expect("bounded reply length"))
    });
    assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
    assert_eq!(calls.get(), 8);
    assert_eq!(sparse_receipt, sparse_before);
    assert_eq!((union, receipt), before);
    Ok(())
}

#[test]
fn support_strength_public_recall_and_assignment_match_original_at_full_domain()
-> Result<(), EngramErrorV1> {
    for count in [0, 1, MAX_GENERATION_BOUND_CANDIDATES] {
        let per_population = if count == MAX_GENERATION_BOUND_CANDIDATES {
            64
        } else {
            1
        };
        let (cue, policy, candidates, snapshot, dynamics) = fixture(count, per_population)?;
        let generator_receipt = RetrievalGeneratorReceiptV1::new(
            RetrievalGeneratorOwnerV1::CognitiveLexical,
            cue.snapshot_key.vector_digest,
            digest("support-strength-owner-generation"),
            u32::try_from(candidates.len()).expect("bounded candidate count"),
            RetrievalSourceCompletenessV1::Exhausted,
        )
        .expect("valid generator receipt");
        let input = GeneratedCandidateInputV1::new(vec![RetrievalGeneratorBatchV1 {
            receipt: generator_receipt,
            candidates,
        }])
        .expect("valid generated input");
        let before = (
            cue.clone(),
            policy.clone(),
            input.clone(),
            snapshot.clone(),
            dynamics.clone(),
        );
        let flattened = input
            .flattened_candidates()
            .expect("flattened original input");
        {
            let union = build_candidate_union(&cue, &policy, flattened.clone())
                .map_err(EngramErrorV1::Recall)?;
            let receipt = settle_engram(&cue, &union, &snapshot, &dynamics)?;
            let expected_active = if count == 0 { 0 } else { 7 * per_population };
            assert_eq!(receipt.active_nodes.len(), expected_active);
            assert_eq!(
                codec_strength(&union, &receipt).map_err(EngramErrorV1::Recall)?,
                union
                    .entries
                    .iter()
                    .map(|entry| {
                        (
                            support_for_entry(entry),
                            FixedQ32::from_raw(expected_active as i64),
                        )
                    })
                    .collect::<BTreeMap<_, _>>(),
            );
            if count == MAX_GENERATION_BOUND_CANDIDATES {
                assert_eq!(receipt.active_nodes.len(), MAX_ACTIVE_NODES);
                assert!(
                    receipt
                        .active_nodes
                        .iter()
                        .all(|node| node.support.len() == count)
                );
            }
        }

        // This reference retains the original settle body and the frozen
        // selector, which still calls the untouched wide Rust maximum helper.
        let packet =
            reference::recall_with_engram(&cue, &policy, flattened.clone(), &snapshot, &dynamics)?;
        let mut expected = GeneratedRecallV1 {
            packet,
            generator_receipts: input
                .batches
                .iter()
                .map(|batch| batch.receipt.clone())
                .collect(),
            source_completeness_digest: input.source_completeness_digest,
            receipt_digest: Digest32::ZERO,
            authority: AuthorityPosture::DENY_ALL,
        };
        expected.receipt_digest = expected.compute_receipt_digest();
        expected
            .validate()
            .expect("valid original generated receipt");
        let actual = recall_generated_with_engram(&cue, &policy, &input, &snapshot, &dynamics)
            .expect("actual generated recall");
        assert_eq!(actual, expected);

        let mut enumerated = flattened
            .iter()
            .map(|candidate| RetrievalCandidateIdentityV1 {
                record_id: candidate.record.record_id.clone(),
                record_revision: candidate.record.revision,
                record_digest: candidate.record.record_digest(),
            })
            .collect::<Vec<_>>();
        enumerated.sort();
        let mut selected = expected
            .packet
            .selections
            .iter()
            .map(|selection| RetrievalCandidateIdentityV1 {
                record_id: selection.record_id.clone(),
                record_revision: selection.record_revision,
                record_digest: selection.record_digest,
            })
            .collect::<Vec<_>>();
        selected.sort();
        let mut expected_assignment = RetrievalAssignmentObservationV1 {
            cue_digest: cue.digest(),
            policy_digest: policy.digest(),
            source_completeness_digest: input.source_completeness_digest,
            candidate_union_digest: expected.packet.candidate_union_digest,
            recall_packet_digest: expected.packet.packet_digest,
            enumerated_candidates: enumerated.clone(),
            legal_candidates: enumerated,
            selected_candidates: selected,
            omitted_by_policy_limits: 0,
            completeness: RetrievalAssignmentCompletenessV1::Complete,
            assignment_propensity: ProbabilityQ32::ONE,
            observation_digest: Digest32::ZERO,
            authority: AuthorityPosture::DENY_ALL,
        };
        expected_assignment.observation_digest = expected_assignment.compute_observation_digest();
        expected_assignment
            .validate()
            .expect("valid original assignment");
        assert_eq!(
            observe_retrieval_assignment(&cue, &policy, &input, &actual)
                .expect("actual assignment observation"),
            expected_assignment,
        );

        let receipt = actual.packet.engram.as_ref().expect("engram receipt");
        let active_count = if count == 0 { 0 } else { 7 * per_population };
        let mut resources = EngramResourceReceiptV1 {
            candidate_records: count as u32,
            expanded_nodes: active_count as u32,
            traversed_synapses: 0,
            active_nodes: active_count as u32,
            settling_steps: 1,
            receipt_digest: Digest32::ZERO,
        };
        resources.receipt_digest = resources.compute_digest();
        assert_eq!(receipt.resources, resources);
        let probability = if count == 0 {
            ProbabilityQ32::ZERO
        } else {
            ProbabilityQ32::ONE
        };
        assert_eq!(
            (receipt.coverage, receipt.confidence),
            (probability, probability)
        );
        if count == MAX_GENERATION_BOUND_CANDIDATES {
            assert_eq!(actual.packet.selections.len(), 16);
            assert_eq!(actual.packet.omitted_count, 496);
            assert_eq!(receipt.selected_support.len(), count);
        }
        assert_eq!((cue, policy, input, snapshot, dynamics), before);
    }
    Ok(())
}

#[test]
fn support_strength_preserves_validation_precedence_and_private_wide_domain()
-> Result<(), EngramErrorV1> {
    let (valid_cue, valid_policy, valid_candidates, valid_snapshot, valid_dynamics) =
        fixture(/*candidate_count*/ 1, /*nodes_per_population*/ 1)?;
    let mut cue = valid_cue.clone();
    let mut policy = valid_policy.clone();
    let mut candidates = valid_candidates.clone();
    let mut snapshot = valid_snapshot.clone();
    let mut dynamics = valid_dynamics.clone();
    cue.objective_digest = Digest32::ZERO;
    policy.maximum_results = 0;
    candidates[0].channel_rank = 0;
    snapshot.snapshot_digest = Digest32::ZERO;
    dynamics.maximum_settling_steps = 0;

    enum Repair {
        Cue,
        Policy,
        Candidate,
        Snapshot,
        Dynamics,
    }
    for (repair, expected) in [
        (
            Repair::Cue,
            EngramErrorV1::Recall(RecallErrorV1::EmptyDigest("objective")),
        ),
        (
            Repair::Policy,
            EngramErrorV1::Recall(RecallErrorV1::InvalidMaximumResults),
        ),
        (
            Repair::Candidate,
            EngramErrorV1::Recall(RecallErrorV1::ZeroChannelRank),
        ),
        (
            Repair::Snapshot,
            EngramErrorV1::DigestMismatch("engram_snapshot"),
        ),
        (Repair::Dynamics, EngramErrorV1::SettlingStepLimitExceeded),
    ] {
        let before = (
            cue.clone(),
            policy.clone(),
            candidates.clone(),
            snapshot.clone(),
            dynamics.clone(),
        );
        assert_eq!(
            recall_with_engram(&cue, &policy, candidates.clone(), &snapshot, &dynamics),
            Err(expected.clone()),
        );
        assert_eq!(
            reference::recall_with_engram(&cue, &policy, candidates.clone(), &snapshot, &dynamics),
            Err(expected),
        );
        assert_eq!(
            (&cue, &policy, &candidates, &snapshot, &dynamics),
            (&before.0, &before.1, &before.2, &before.3, &before.4)
        );
        match repair {
            Repair::Cue => cue = valid_cue.clone(),
            Repair::Policy => policy = valid_policy.clone(),
            Repair::Candidate => candidates = valid_candidates.clone(),
            Repair::Snapshot => snapshot = valid_snapshot.clone(),
            Repair::Dynamics => dynamics = valid_dynamics.clone(),
        }
    }

    let union = build_candidate_union(&cue, &policy, candidates).map_err(EngramErrorV1::Recall)?;
    let receipt = settle_engram(&cue, &union, &snapshot, &dynamics)?;
    let before = (union.clone(), receipt.clone());

    // This old helper deliberately keeps its larger private domain, including
    // signed extrema and nonpositive nodes, instead of inheriting ABI bounds.
    for raw in [i64::MIN, -1, 0, FixedQ32::ONE.raw() + 1, i64::MAX] {
        let mut wide = receipt.clone();
        for node in &mut wide.active_nodes {
            node.activation = FixedQ32::from_raw(raw);
        }
        let expected = if raw > 0 {
            BTreeMap::from([(
                support_for_entry(&union.entries[0]),
                FixedQ32::from_raw(raw),
            )])
        } else {
            BTreeMap::new()
        };
        assert_eq!(active_support_strength(&union, &wide), expected);
        let wide_before = wide.clone();
        let calls = Cell::new(/*value*/ 0);
        assert_eq!(
            support_strength::collect_with(&union, &wide, |_, _, _| {
                calls.set(calls.get() + 1);
                Err(RecallErrorV1::Arithmetic)
            }),
            Err(RecallErrorV1::Arithmetic),
        );
        assert_eq!(calls.get(), 0);
        assert_eq!(wide, wide_before);
    }

    let mut too_many_nodes = receipt.clone();
    too_many_nodes.active_nodes = vec![receipt.active_nodes[0].clone(); MAX_ACTIVE_NODES + 1];
    let mut too_many_candidates = union.clone();
    too_many_candidates.entries =
        vec![union.entries[0].clone(); MAX_GENERATION_BOUND_CANDIDATES + 1];
    for (wide_union, wide_receipt) in [
        (union.clone(), too_many_nodes),
        (too_many_candidates, receipt.clone()),
    ] {
        let expected = BTreeMap::from([(
            support_for_entry(&union.entries[0]),
            receipt.active_nodes[0].activation,
        )]);
        assert_eq!(
            active_support_strength(&wide_union, &wide_receipt),
            expected
        );
        let wide_before = (wide_union.clone(), wide_receipt.clone());
        let calls = Cell::new(/*value*/ 0);
        assert_eq!(
            support_strength::collect_with(&wide_union, &wide_receipt, |_, _, _| {
                calls.set(calls.get() + 1);
                Err(RecallErrorV1::Arithmetic)
            }),
            Err(RecallErrorV1::Arithmetic),
        );
        assert_eq!(calls.get(), 0);
        assert_eq!((wide_union, wide_receipt), wide_before);
    }
    assert_eq!((union, receipt), before);
    Ok(())
}

#[test]
fn support_strength_last_reply_failure_reaches_recall_without_partial_selection()
-> Result<(), EngramErrorV1> {
    let (cue, policy, candidates, snapshot, dynamics) = fixture(
        /*candidate_count*/ 512, /*nodes_per_population*/ 1,
    )?;
    let union =
        build_candidate_union(&cue, &policy, candidates.clone()).map_err(EngramErrorV1::Recall)?;
    let receipt = settle_engram(&cue, &union, &snapshot, &dynamics)?;
    let frames = original_frames(&union, &receipt);
    assert_eq!(frames.len(), 8);
    let before = (
        cue.clone(),
        policy.clone(),
        candidates.clone(),
        snapshot.clone(),
        dynamics.clone(),
    );

    enum Refusal {
        Invocation,
        MalformedReply,
        Domain,
    }
    for refusal in [
        Refusal::Invocation,
        Refusal::MalformedReply,
        Refusal::Domain,
    ] {
        let calls = Cell::new(/*value*/ 0);
        let ordered = Cell::new(/*value*/ false);
        let actual = recall_with_engram_with(
            &cue,
            &policy,
            candidates.clone(),
            &snapshot,
            &dynamics,
            settle_engram,
            |admitted, policy, engram| {
                assert_eq!(admitted, &union);
                assert_eq!(engram, &receipt);
                select_engram_candidates_with_support(
                    admitted,
                    policy,
                    engram,
                    |union, receipt| {
                        support_strength::collect_with(union, receipt, |source, output, _| {
                            let index = calls.get();
                            calls.set(index + 1);
                            assert_eq!(source, &frames[index].0);
                            output.copy_from_slice(&frames[index].1);
                            if index == 7 {
                                match refusal {
                                    Refusal::Invocation => {
                                        return Err(RecallErrorV1::NativeBoundary);
                                    }
                                    Refusal::Domain => return Err(RecallErrorV1::Arithmetic),
                                    Refusal::MalformedReply => {
                                        let start = output.len() - 8;
                                        output[start..].copy_from_slice(&u64::MAX.to_le_bytes());
                                    }
                                }
                            }
                            Ok(u32::try_from(output.len()).expect("bounded reply"))
                        })
                    },
                    |_| {
                        ordered.set(/*val*/ true);
                        Ok(())
                    },
                )
            },
        );
        let expected = match refusal {
            Refusal::Invocation | Refusal::MalformedReply => RecallErrorV1::NativeBoundary,
            Refusal::Domain => RecallErrorV1::Arithmetic,
        };
        assert_eq!(calls.get(), 8);
        assert!(!ordered.get());
        assert_eq!(actual, Err(EngramErrorV1::Recall(expected)));
        assert_eq!(
            (&cue, &policy, &candidates, &snapshot, &dynamics),
            (&before.0, &before.1, &before.2, &before.3, &before.4)
        );
    }
    Ok(())
}
