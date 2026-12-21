use super::*;

const EVENT_ID: EventId = 1;
const SOURCE: NodeId = 1;
const TARGET: NodeId = 2;
const EDGE: (NodeId, NodeId, ReferenceSynapseRelation) =
    (SOURCE, TARGET, ReferenceSynapseRelation::Associative);

fn fabric(generation: u64) -> Result<ReferenceHnmfFabric, ReferenceFabricError> {
    let mut fabric = ReferenceHnmfFabric::new(
        generation,
        ReferenceFabricConfig {
            maximum_weight_delta_ppm: 100_000,
            ..ReferenceFabricConfig::default()
        },
    )?;
    fabric.insert_event(ReferenceEventFeatures {
        id: EVENT_ID,
        episode_id: 1,
        canonical_event_id: ContractIdV1::new("reference:event:1".to_string())
            .expect("valid fixture event id"),
        canonical_episode_id: ContractIdV1::new("reference:episode:1".to_string())
            .expect("valid fixture episode id"),
        modalities: BTreeSet::from([ReferenceModalityKind::Text]),
        semantic_keys: BTreeSet::from(["reference".to_string()]),
        source_sha256: BTreeSet::from(["a".repeat(64)]),
        privacy: ReferencePrivacyClass::AgentPrivate,
        valid_from_unix_ms: 1,
        valid_to_unix_ms: None,
        utility_ppm: 100_000,
        risk_ppm: 10_000,
        tombstoned: false,
    })?;
    for (id, population) in [
        (SOURCE, ReferenceEngramPopulation::SensoryTrace),
        (TARGET, ReferenceEngramPopulation::EpisodicBinding),
    ] {
        fabric.insert_node(ReferenceEngramState {
            id,
            population,
            modalities: BTreeSet::from([ReferenceModalityKind::Text]),
            cue_keys: BTreeSet::from(["reference".to_string()]),
            support_events: BTreeSet::from([EVENT_ID]),
            threshold_ppm: 100_000,
            target_activity_ppm: 100_000,
            confidence_ppm: 900_000,
            retired: false,
        })?;
    }
    fabric.insert_synapse(ReferenceSynapseState {
        source: SOURCE,
        target: TARGET,
        relation: ReferenceSynapseRelation::Associative,
        weight_ppm: 400_000,
        eligibility_ppm: 0,
        support_events: BTreeSet::from([EVENT_ID]),
        retired: false,
    })?;
    Ok(fabric)
}

fn packet(fabric: &ReferenceHnmfFabric, active_nodes: &[NodeId]) -> ReferenceRecallState {
    ReferenceRecallState {
        snapshot_generation: fabric.generation(),
        candidate_event_count: 1,
        selected_events: vec![EVENT_ID],
        active_nodes: active_nodes
            .iter()
            .map(|node_id| ReferenceActiveNode {
                node_id: *node_id,
                population: fabric.nodes.get(node_id).expect("fixture node").population,
                activation_ppm: 1_000_000,
            })
            .collect(),
        activation_paths: Vec::new(),
        contradictions: Vec::new(),
        coverage_ppm: 1_000_000,
        confidence_ppm: 900_000,
        ood_ppm: 0,
        settling_steps: 1,
        abstain: None,
        contains_raw_source_payload: false,
    }
}

fn outcome(utility_delta_ppm: i32) -> ReferenceOutcomeFeatures {
    ReferenceOutcomeFeatures {
        utility_delta_ppm,
        prediction_error_ppm: 0,
        novelty_ppm: 0,
        risk_ppm: 0,
        ood_ppm: 0,
    }
}

fn topology(predecessor_generation: u64, next_generation: u64) -> ReferenceTopologyProposal {
    ReferenceTopologyProposal {
        predecessor_generation,
        next_generation,
        operation: ReferenceTopologyOperation::AddNode {
            label: "reference-node".to_string(),
            population: ReferenceEngramPopulation::SensoryTrace,
        },
        capability_typed: true,
        sandbox_only: true,
        operator_accepted: false,
        production_activation_allowed: false,
    }
}

#[test]
fn normal_plasticity_and_forgetting_keep_exact_snapshot_successors()
-> Result<(), ReferenceFabricError> {
    let fabric = fabric(/*generation*/ 2)?;
    let before = fabric.clone();
    let batch = fabric.propose_plasticity(
        &packet(&fabric, &[SOURCE, TARGET]),
        outcome(/*utility_delta_ppm*/ 500_000),
    )?;
    assert_eq!(
        batch,
        ReferencePlasticityProposalSet {
            predecessor_generation: 2,
            next_generation: 3,
            modulator_ppm: 500_000,
            weight_proposals: vec![ReferenceWeightProposal {
                source: SOURCE,
                target: TARGET,
                relation: ReferenceSynapseRelation::Associative,
                old_weight_ppm: 400_000,
                new_weight_ppm: 450_000,
                delta_ppm: 50_000,
                new_eligibility_ppm: 1_000_000,
            }],
            threshold_proposals: [SOURCE, TARGET]
                .into_iter()
                .map(|node_id| ReferenceThresholdProposal {
                    node_id,
                    old_threshold_ppm: 100_000,
                    new_threshold_ppm: 118_000,
                    delta_ppm: 18_000,
                })
                .collect(),
            current_snapshot_immutable: true,
            production_activation_allowed: false,
        }
    );
    let next = fabric.apply_plasticity(&batch)?;
    let mut expected = before.clone();
    expected.generation = 3;
    let expected_synapse = expected.synapses.get_mut(&EDGE).expect("fixture synapse");
    expected_synapse.weight_ppm = 450_000;
    expected_synapse.eligibility_ppm = 1_000_000;
    for node in expected.nodes.values_mut() {
        node.threshold_ppm = 118_000;
    }
    assert_eq!(next, expected);
    assert_eq!(fabric, before);

    let forget = next.propose_forget(EVENT_ID)?;
    assert_eq!(
        forget,
        ReferenceForgetPlan {
            event_id: EVENT_ID,
            predecessor_generation: 3,
            next_generation: 4,
            affected_nodes: vec![SOURCE, TARGET],
            affected_synapses: vec![EDGE],
            projection_rebuild_required: true,
            artifact_revocation_required: true,
            production_activation_allowed: false,
        }
    );
    let forgotten = next.apply_forget(&forget)?;
    assert_eq!(next, expected);
    expected.generation = 4;
    expected
        .events
        .get_mut(&EVENT_ID)
        .expect("fixture event")
        .tombstoned = true;
    for node in expected.nodes.values_mut() {
        node.support_events.clear();
        node.retired = true;
    }
    let expected_synapse = expected.synapses.get_mut(&EDGE).expect("fixture synapse");
    expected_synapse.support_events.clear();
    expected_synapse.retired = true;
    assert_eq!(forgotten, expected);
    topology(
        /*predecessor_generation*/ 2, /*next_generation*/ 3,
    )
    .validate()?;
    Ok(())
}

#[test]
fn final_generation_is_valid_but_has_no_successor() -> Result<(), ReferenceFabricError> {
    let fabric = fabric(u64::MAX - 1)?;
    let before = fabric.clone();
    let batch =
        fabric.propose_plasticity(&packet(&fabric, &[]), outcome(/*utility_delta_ppm*/ 0))?;
    assert_eq!(batch.next_generation, u64::MAX);
    let final_snapshot = fabric.apply_plasticity(&batch)?;
    assert_eq!(final_snapshot.generation(), u64::MAX);
    assert_eq!(fabric, before);
    topology(u64::MAX - 1, u64::MAX).validate()?;

    let before_final = final_snapshot.clone();
    assert_eq!(
        final_snapshot.propose_plasticity(
            &packet(&final_snapshot, &[]),
            outcome(/*utility_delta_ppm*/ 0),
        ),
        Err(ReferenceFabricError::ArithmeticOverflow)
    );
    assert_eq!(
        final_snapshot.propose_forget(EVENT_ID),
        Err(ReferenceFabricError::ArithmeticOverflow)
    );
    let terminal_batch = ReferencePlasticityProposalSet {
        predecessor_generation: u64::MAX,
        next_generation: u64::MAX,
        ..batch
    };
    assert_eq!(
        final_snapshot.apply_plasticity(&terminal_batch),
        Err(ReferenceFabricError::ArithmeticOverflow)
    );
    let terminal_forget = ReferenceForgetPlan {
        predecessor_generation: u64::MAX,
        next_generation: u64::MAX,
        ..fabric.propose_forget(EVENT_ID)?
    };
    assert_eq!(
        final_snapshot.apply_forget(&terminal_forget),
        Err(ReferenceFabricError::ArithmeticOverflow)
    );
    assert_eq!(
        topology(u64::MAX, u64::MAX).validate(),
        Err(ReferenceFabricError::ArithmeticOverflow)
    );
    assert_eq!(final_snapshot, before_final);
    Ok(())
}

#[test]
fn saturated_weights_record_effective_deltas_and_keep_trace_updates()
-> Result<(), ReferenceFabricError> {
    for (old_weight, old_eligibility, utility, new_weight, effective_delta) in [
        (990_000, 0, 1_000_000, 1_000_000, 10_000),
        (-990_000, 0, -1_000_000, -1_000_000, -10_000),
        (1_000_000, 0, 1_000_000, 1_000_000, 0),
        (-1_000_000, 0, -1_000_000, -1_000_000, 0),
        (1_000_000, 1_000_000, 1_000_000, 1_000_000, 0),
    ] {
        let mut fabric = fabric(/*generation*/ 2)?;
        let synapse = fabric.synapses.get_mut(&EDGE).expect("fixture synapse");
        synapse.weight_ppm = old_weight;
        synapse.eligibility_ppm = old_eligibility;
        fabric.validate()?;
        let before = fabric.clone();
        let batch =
            fabric.propose_plasticity(&packet(&fabric, &[SOURCE, TARGET]), outcome(utility))?;
        assert_eq!(
            batch.weight_proposals,
            vec![ReferenceWeightProposal {
                source: SOURCE,
                target: TARGET,
                relation: ReferenceSynapseRelation::Associative,
                old_weight_ppm: old_weight,
                new_weight_ppm: new_weight,
                delta_ppm: effective_delta,
                new_eligibility_ppm: 1_000_000,
            }]
        );
        let next = fabric.apply_plasticity(&batch)?;
        let mut expected = before.clone();
        expected.generation = 3;
        let synapse = expected.synapses.get_mut(&EDGE).expect("fixture synapse");
        synapse.weight_ppm = new_weight;
        synapse.eligibility_ppm = 1_000_000;
        for node in expected.nodes.values_mut() {
            node.threshold_ppm = 118_000;
        }
        assert_eq!(next, expected);
        assert_eq!(fabric, before);
    }
    Ok(())
}

#[test]
fn saturated_thresholds_record_effective_deltas_for_active_and_quiet_nodes()
-> Result<(), ReferenceFabricError> {
    for (old_threshold, active_nodes, new_threshold, effective_delta, new_eligibility) in [
        (999_999, vec![SOURCE, TARGET], 1_000_000, 1, 1_000_000),
        (-999_999, vec![], -1_000_000, -1, 0),
        (1_000_000, vec![SOURCE, TARGET], 1_000_000, 0, 1_000_000),
        (-1_000_000, vec![], -1_000_000, 0, 0),
    ] {
        let mut fabric = fabric(/*generation*/ 2)?;
        for node in fabric.nodes.values_mut() {
            node.threshold_ppm = old_threshold;
        }
        fabric.validate()?;
        let before = fabric.clone();
        let batch = fabric.propose_plasticity(
            &packet(&fabric, &active_nodes),
            outcome(/*utility_delta_ppm*/ 0),
        )?;
        let expected_proposals = [SOURCE, TARGET]
            .into_iter()
            .map(|node_id| ReferenceThresholdProposal {
                node_id,
                old_threshold_ppm: old_threshold,
                new_threshold_ppm: new_threshold,
                delta_ppm: effective_delta,
            })
            .collect::<Vec<_>>();
        assert_eq!(batch.threshold_proposals, expected_proposals);
        let next = fabric.apply_plasticity(&batch)?;
        let mut expected = before.clone();
        expected.generation = 3;
        for node in expected.nodes.values_mut() {
            node.threshold_ppm = new_threshold;
        }
        expected
            .synapses
            .get_mut(&EDGE)
            .expect("fixture synapse")
            .eligibility_ppm = new_eligibility;
        assert_eq!(next, expected);
        assert_eq!(fabric, before);
    }
    Ok(())
}

#[test]
fn successor_checks_keep_generation_conflicts_and_authority_flags()
-> Result<(), ReferenceFabricError> {
    let fabric = fabric(/*generation*/ 2)?;
    let before = fabric.clone();
    let batch =
        fabric.propose_plasticity(&packet(&fabric, &[]), outcome(/*utility_delta_ppm*/ 0))?;
    let mut mismatched = batch.clone();
    mismatched.next_generation = 4;
    assert_eq!(
        fabric.apply_plasticity(&mismatched),
        Err(ReferenceFabricError::Conflict(
            "plasticity generation mismatch"
        ))
    );
    let mut activated = batch;
    activated.production_activation_allowed = true;
    assert_eq!(
        fabric.apply_plasticity(&activated),
        Err(ReferenceFabricError::AuthorityBoundary)
    );
    let mut forget = fabric.propose_forget(EVENT_ID)?;
    forget.next_generation = 4;
    assert_eq!(
        fabric.apply_forget(&forget),
        Err(ReferenceFabricError::Conflict("forget generation mismatch"))
    );
    forget.next_generation = 3;
    forget.artifact_revocation_required = false;
    assert_eq!(
        fabric.apply_forget(&forget),
        Err(ReferenceFabricError::AuthorityBoundary)
    );
    assert_eq!(
        topology(
            /*predecessor_generation*/ 0, /*next_generation*/ 1
        )
        .validate(),
        Err(ReferenceFabricError::AuthorityBoundary)
    );
    let mut activated = topology(
        /*predecessor_generation*/ 2, /*next_generation*/ 3,
    );
    activated.production_activation_allowed = true;
    assert_eq!(
        activated.validate(),
        Err(ReferenceFabricError::AuthorityBoundary)
    );
    assert_eq!(fabric, before);
    Ok(())
}
