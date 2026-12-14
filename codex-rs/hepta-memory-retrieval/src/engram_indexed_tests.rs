use super::streamed_receipt::indexed_fixture;
use super::*;

#[path = "engram_reference_tests.rs"]
mod reference;

pub(super) fn structural_ceiling_fixture() -> (
    MemoryCueV1,
    Vec<RetrievalChannelCandidateV1>,
    EngramSnapshotV1,
    u128,
) {
    let cue = cue();
    let candidates = (1..=512_u64)
        .map(|number| candidate(number, FixedQ32::ONE.raw()))
        .collect::<Vec<_>>();
    let nodes = (1..=4096_u64)
        .map(|number| {
            node(
                &format!("ceiling-node:{number:04}"),
                EngramPopulationV1::SemanticConcept,
                vec![support(((number - 1) % 512) + 1)],
                FixedQ32::ZERO,
            )
        })
        .collect::<Vec<_>>();
    let mut synapses = Vec::with_capacity(32_768);
    for source in 1..=4096_u64 {
        for offset in 1..=8_u64 {
            let target = ((source - 1 + offset) % 4096) + 1;
            synapses.push(synapse(
                &format!("ceiling-node:{source:04}"),
                &format!("ceiling-node:{target:04}"),
                SynapseRelationV1::Associative,
                FixedQ32::from_raw(1_i64 << 20),
            ));
        }
    }
    assert_eq!(nodes.len(), MAX_ENGRAM_NODES);
    assert_eq!(synapses.len(), MAX_ENGRAM_SYNAPSES);

    let build_started = std::time::Instant::now();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("qualification-full-structural-ceiling"),
        nodes,
        synapses,
    )
    .expect("full structural-ceiling snapshot");
    let build_us = build_started.elapsed().as_micros();

    (cue, candidates, snapshot, build_us)
}

#[test]
fn indexed_settling_matches_reference_across_hops_populations_and_limits() {
    let snapshot = indexed_fixture();
    assert_eq!(
        snapshot.compute_snapshot_digest(),
        snapshot.compute_reference_digest()
    );
    let cue = cue();
    let unit = FixedQ32::ONE.raw();
    let retrieval = retrieval_policy(/*maximum_results*/ 9);
    for count in [0, 1, 13, 77] {
        let candidates = (1..=count)
            .map(|n| {
                let i = usize::try_from(n % 5).expect("small index");
                candidate(n, [0, unit, unit / 4, 1, unit][i])
            })
            .collect::<Vec<_>>();
        let union = build_candidate_union(&cue, &retrieval, candidates.clone()).expect("union");
        for hops in 0..=MAX_ENGRAM_GRAPH_HOPS {
            for steps in 1..=MAX_ENGRAM_SETTLING_STEPS {
                let mut policy = EngramDynamicsPolicyV1::product_default().expect("policy");
                policy.maximum_graph_hops = hops;
                policy.maximum_settling_steps = steps;
                policy.maximum_active_per_population = if steps % 2 == 0 { 3 } else { 64 };
                policy.maximum_active_nodes = if hops == 0 { 7 } else { 64 };
                policy.maximum_activation_paths = if hops == 2 { 3 } else { 64 };
                policy.lateral_inhibition = if steps == 3 {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                };
                policy.minimum_activation = if steps == 2 {
                    FixedQ32::from_raw(unit / 3)
                } else {
                    FixedQ32::ZERO
                };
                let expected =
                    reference::settle_engram(&cue, &union, &snapshot, &policy).expect("reference");
                let actual = settle_engram(&cue, &union, &snapshot, &policy).expect("indexed");
                assert_eq!(
                    actual, expected,
                    "count {count}, hops {hops}, steps {steps}"
                );
                let before = reference::recall_with_engram(
                    &cue,
                    &retrieval,
                    candidates.clone(),
                    &snapshot,
                    &policy,
                );
                let after =
                    recall_with_engram(&cue, &retrieval, candidates.clone(), &snapshot, &policy);
                assert_eq!(after, before, "count {count}, hops {hops}, steps {steps}");
            }
        }
    }
}

#[test]
fn indexed_validation_rejects_changes_and_preserves_error_priority() {
    let cue = cue();
    let union = build_candidate_union(
        &cue,
        &retrieval_policy(/*maximum_results*/ 1),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
    )
    .expect("union");
    let policy = EngramDynamicsPolicyV1::product_default().expect("policy");
    let snapshot = indexed_fixture();
    let reject = |value: &EngramSnapshotV1, error: EngramErrorV1| {
        assert_eq!(value.validate_reference(), Err(error.clone()));
        assert_eq!(value.validate(), Err(error.clone()));
        assert_eq!(settle_engram(&cue, &union, value, &policy), Err(error));
    };
    let mut modified = snapshot.clone();
    modified.validate().expect("initial state");
    modified.synapses[0].support_digest = digest("changed");
    reject(&modified, EngramErrorV1::DigestMismatch("engram_snapshot"));
    modified.snapshot_digest = modified.compute_snapshot_digest();
    modified.validate().expect("new state");
    modified.synapses[0].generation_vector_digest = digest("wrong-generation");
    assert_eq!(modified.compute_snapshot_digest(), modified.snapshot_digest);
    reject(&modified, EngramErrorV1::GenerationMismatch);
    let mut modified = snapshot.clone();
    modified.synapses[2] = modified.synapses[0].clone();
    reject(&modified, EngramErrorV1::DuplicateSynapse);
    modified.synapses[2].support_digest = Digest32::ZERO;
    reject(&modified, EngramErrorV1::EmptyDigest("synapse_support"));
    let mut modified = snapshot.clone();
    modified.synapses.swap(1, 2);
    reject(&modified, EngramErrorV1::NonCanonical("synapses"));
    modified.synapses[2].target_node_id = id("absent");
    reject(&modified, EngramErrorV1::MissingSynapseEndpoint);
    let mut modified = snapshot.clone();
    modified.nodes.swap(0, 1);
    modified.nodes[0].support.clear();
    reject(&modified, EngramErrorV1::NonCanonical("nodes"));
    let mut modified = snapshot.clone();
    modified.synapses[0].source_node_id = id("missing-source");
    reject(&modified, EngramErrorV1::MissingSynapseEndpoint);
    modified.synapses[0].target_node_id = id("missing-source");
    reject(
        &modified,
        EngramErrorV1::SelfSynapse("missing-source".to_owned()),
    );
    let mut modified = snapshot.clone();
    modified.synapses[0].weight = FixedQ32::from_raw(i64::MIN);
    reject(&modified, EngramErrorV1::ScoreOutOfRange("synapse_weight"));
    let mut policy = policy;
    policy.maximum_nodes = 1;
    assert_eq!(
        settle_engram(&cue, &union, &snapshot, &policy),
        Err(EngramErrorV1::PolicyBoundExceeded)
    );
}

#[test]
#[ignore = "target-host alternating reference and indexed full-ceiling recall"]
fn target_host_hnmf_indexed_alternating_full_ceiling() {
    let (cue, candidates, snapshot, _) = structural_ceiling_fixture();
    let retrieval = retrieval_policy(/*maximum_results*/ 16);
    let policy = EngramDynamicsPolicyV1::product_default().expect("policy");
    let before = || {
        let t = std::time::Instant::now();
        let packet =
            reference::recall_with_engram(&cue, &retrieval, candidates.clone(), &snapshot, &policy)
                .expect("reference recall");
        (packet, t.elapsed().as_micros())
    };
    let after = || {
        let t = std::time::Instant::now();
        let packet = recall_with_engram(&cue, &retrieval, candidates.clone(), &snapshot, &policy)
            .expect("indexed recall");
        (packet, t.elapsed().as_micros())
    };
    let first = before().0;
    assert_eq!(first, after().0);
    let receipt = first.engram.as_ref().expect("engram");
    assert_eq!(receipt.resources.expanded_nodes, 4096);
    assert_eq!(receipt.resources.traversed_synapses, 131_072);
    assert_eq!(receipt.resources.candidate_records, 512);
    assert_eq!(receipt.resources.settling_steps, 4);
    let mut reference_us = Vec::new();
    let mut indexed_us = Vec::new();
    for pair in 0..50 {
        let (old, new) = if pair % 2 == 0 {
            (before(), after())
        } else {
            let new = after();
            (before(), new)
        };
        assert_eq!(old.0, first);
        assert_eq!(new.0, first);
        reference_us.push(old.1);
        indexed_us.push(new.1);
    }
    let packet_digest = first.packet_digest;
    let receipt_digest = receipt.receipt_digest;
    let resource_digest = receipt.resources.receipt_digest;
    eprintln!(
        "{{\"schema\":\"hepta.memory-retrieval.target-host.v1\",\"phase\":\"hnmf-indexed-alternating\",\"pairs\":50,\"nodes\":4096,\"synapses\":32768,\"traversed_synapses\":131072,\"packet_digest\":\"{packet_digest}\",\"receipt_digest\":\"{receipt_digest}\",\"resource_digest\":\"{resource_digest}\",\"reference_us\":{reference_us:?},\"indexed_us\":{indexed_us:?}}}"
    );
}
