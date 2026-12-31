use crate::bank::*;
use codex_hepta_neuron::*;
use serde_json::{Value, json};

type Plan = CellStateSplitPlanV1;
type Mixed = CellMixedKernelV1;
type Snap = CellMixedCheckpointV1;

fn plans(b: &Bank) -> Plan {
    Plan::shared_partition(
        id("mixed-sparse"),
        vec![id("lane-a"), id("lane-b")],
        vec![tag("a"), tag("b")],
        generation(1),
        generation(2),
        vec![b.mapping("short"), b.mapping("long")],
    )
    .unwrap()
}
fn dual(b: &Bank, name: &str) -> Spec<Mixed> {
    let base = b.spec(name, 1);
    let mut out = Spec {
        scope: base.scope,
        definition: base.definition.into_mixed(),
        source_frontier: base.source_frontier,
        writer_epoch: 1,
    };
    if name == "mixed-sparse" {
        let cfg = SparseConfig {
            model_digest: b.head,
            normalization_digest: b.scale,
            generation: generation(1),
            width: 36,
            top_k: 3,
            temporal_decay_q24: Q / 2,
            inhibition_gain_q24: 0,
            inhibition: vec![],
            activity_decay_q24: Q / 2,
            target_activity_q24: Q / 4,
            threshold_rate_q24: Q / 32,
            threshold_min_q24: 0,
            threshold_max_q24: Q,
            eligibility_decay_q24: Q / 2,
        };
        out.definition.runtime.native_config_digest = cfg.digest().unwrap();
        out.definition.state_schema_digest = tag("sparse.q24");
        out.definition.native = cfg.into();
    }
    out.definition.semantic_digest().unwrap();
    out
}
fn verify(children: &[CellStateSplitChildV1], plan: &Plan, e: &[i64], t: &[i64]) {
    for (i, c) in children.iter().enumerate() {
        assert!(c.verify_digest());
        assert_eq!(c.threshold_q24.len(), c.activation_q24.len());
        assert_eq!(c.activity_q24.len(), c.activation_q24.len());
        for (k, &j) in plan.activation_partitions[i].iter().enumerate() {
            assert_eq!(c.eligibility_q24[k], e[j]);
            assert_eq!(c.threshold_q24[k], t[j]);
        }
    }
}
fn sparse(b: &Bank, cp: &SparseCheckpoint) -> Value {
    let plan = plans(b);
    let digest = cp.digest();
    let mut children = cp.split_state_v1(&plan).unwrap();
    verify(&children, &plan, cp.eligibility_q24(), cp.thresholds_q24());
    assert_eq!(children.len(), 2);
    let mask = &plan.temporal_partitions;
    assert_ne!(
        canonical_partition_digest_v1(b"temporal", mask),
        canonical_partition_digest_v1(b"activation", mask)
    );
    for c in &children {
        assert_eq!((c.temporal_q24.len(), c.activation_q24.len()), (18, 18));
        assert_eq!(c.parent_checkpoint_digest, digest);
        assert_eq!(c.sequence, 4);
    }
    // A second disjoint partition gives a coordinate-wise check on otherwise private source planes.
    let mut alternative = plan.clone();
    let parts: Vec<Vec<usize>> = (0..2)
        .map(|i| (0..36).filter(|&a| a % 2 == i).collect())
        .collect();
    alternative.temporal_partitions = parts.clone();
    alternative.activation_partitions = parts;
    let alt = cp.split_state_v1(&alternative).unwrap();
    for (i, c) in children.iter().enumerate() {
        for (j, &g) in mask[i].iter().enumerate() {
            let v = &alt[g % 2];
            let k = g / 2;
            assert_eq!(c.temporal_q24[j], v.temporal_q24[k]);
            assert_eq!(c.activation_q24[j], v.activation_q24[k]);
            assert_eq!(c.activity_q24[j], v.activity_q24[k]);
        }
    }
    let sibling = children[1].clone();
    children[0].eligibility_q24[0] ^= 1;
    assert!(!children[0].verify_digest());
    assert_eq!(children[1], sibling);
    assert_eq!(cp.digest(), digest);
    assert!(cp.split_state_v1(&plan).unwrap()[0].verify_digest());
    for index in 0..8 {
        let mut p = plan.clone();
        match index {
            0 => p.temporal_partitions[0][1] = p.temporal_partitions[1][1],
            1 => p.activation_partitions[0][1] = 36,
            2 => {
                p.temporal_partitions[0].pop();
            }
            3 => p.activation_partitions[0].clear(),
            4 => {
                p.activation_partitions.pop();
            }
            5 => p.child_cell_ids[1] = p.child_cell_ids[0].clone(),
            6 => p.child_scopes[0] = p.child_scopes[1],
            7 => p.candidate_generation = generation(3),
            _ => unreachable!(),
        }
        assert!(cp.split_state_v1(&p).is_err());
    }
    let mut drift = plan.clone();
    drift.parent_cell_id = id("wrong-parent");
    let mut altered = plan.clone();
    altered.parent_generation = generation(2);
    altered.candidate_generation = generation(3);
    for wrong in [&drift, &altered] {
        let relabeled = cp.split_state_v1(wrong).unwrap();
        assert!(relabeled.iter().all(|x| x.verify_digest()));
        assert_ne!(relabeled[1].digest(), sibling.digest());
        assert_ne!(*wrong, plans(b));
    }
    json!({"shape":[36,36],"child_shape":[18,18],"planes_checked":5,"invalid":8,
 "two_projections_consistent":true,"tamper_refused":true,"sibling_preserved":true,
 "accepted_by_raw_projection":["different_parent_cell_label","different_consecutive_generations"]})
}
fn population(b: &Bank) -> Value {
    let cfg = PopulationSparseConfigV2 {
        model_digest: b.head,
        normalization_digest: b.scale,
        generation: generation(1),
        temporal_width: 32,
        activation_width: 16,
        global_top_k: 3,
        temporal_decay_q24: Q / 2,
        projection: (0..32)
            .map(|i| TemporalProjectionEdgeV2 {
                source_temporal: i,
                target_activation: i % 16,
                weight_q24: Q / 2,
            })
            .collect(),
        inhibition_gain_q24: 0,
        inhibition: vec![],
        populations: [0, 8]
            .into_iter()
            .map(|start| ActivationPopulationV2 {
                start,
                len: 8,
                top_k: 2,
            })
            .collect(),
        activity_decay_q24: Q / 2,
        target_activity_q24: Q / 4,
        threshold_rate_q24: Q / 32,
        threshold_min_q24: 0,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let tick = PopulationSparseTickV2 {
        scope_digest: tag("population"),
        objective_digest: tag("deadline-readout"),
        ndu_digest: tag("frozen"),
        body_digest: cfg.digest().unwrap(),
        input_digest: hash(&pulse(0).to_le_bytes()),
        sequence: 1,
        monotonic_micros: TAU,
        temporal_drive_q24: b.drive(&(0..32).collect::<Vec<_>>(), pulse(0)),
        prediction_q24: vec![0; 16],
    };
    let (cp, _) = population_sparse_tick_v2(&cfg, &tick, None).unwrap();
    let before = cp.clone();
    let all = plans(b);
    let tm = all
        .temporal_partitions
        .iter()
        .map(|p| p.iter().filter(|&&i| i < 32).copied().collect())
        .collect::<Vec<Vec<usize>>>();
    let ac = (0..2)
        .map(|i| (0..16).filter(|&a| a % 2 == i).collect())
        .collect();
    let parent = id("population");
    let same = Plan::shared_partition(
        parent.clone(),
        all.child_cell_ids.clone(),
        all.child_scopes.clone(),
        generation(1),
        generation(2),
        tm.clone(),
    )
    .unwrap();
    assert!(cp.split_state_v1(&same).is_err());
    let plan = Plan::new(
        parent,
        all.child_cell_ids,
        all.child_scopes,
        generation(1),
        generation(2),
        tm,
        ac,
    )
    .unwrap();
    let children = cp.split_state_v1(&plan).unwrap();
    verify(&children, &plan, cp.eligibility_q24(), cp.thresholds_q24());
    let mut cross = 0;
    for (i, c) in children.iter().enumerate() {
        assert_eq!((c.temporal_q24.len(), c.activation_q24.len()), (16, 8));
        assert_eq!(c.parent_checkpoint_digest, cp.digest());
        for (j, &g) in plan.temporal_partitions[i].iter().enumerate() {
            assert_eq!(c.temporal_q24[j], cp.temporal_q24()[g]);
            cross += usize::from(!plan.activation_partitions[i].contains(&(g % 16)));
        }
        for (j, &g) in plan.activation_partitions[i].iter().enumerate() {
            assert_eq!(c.activation_q24[j], cp.activation_q24()[g]);
        }
    }
    assert_eq!(cross, 16);
    let mut pruned = cfg.clone();
    pruned
        .projection
        .retain(|e| plan.temporal_partitions[e.target_activation % 2].contains(&e.source_temporal));
    let missing = (0..16)
        .filter(|&j| pruned.projection.iter().all(|e| e.target_activation != j))
        .count();
    let loss = if missing > 0 {
        assert!(pruned.digest().is_err());
        json!({"uncovered":missing,"config_rejected":true})
    } else {
        let mut next = tick.clone();
        next.body_digest = pruned.digest().unwrap();
        let (reduced, _) = population_sparse_tick_v2(&pruned, &next, None).unwrap();
        let changed = cp
            .activation_q24()
            .iter()
            .zip(reduced.activation_q24())
            .filter(|&(a, b)| a != b)
            .count();
        json!({"uncovered":0,"changed_activation":changed,"config_rejected":false})
    };
    assert_eq!(cp, before);
    json!({"shape":[32,16],"child_shape":[16,8],"shared_partition_refused":true,
    "projection_edges":32,"cross_child_edges":cross,"drop_cross_edges":loss,"publishes_checkpoint":false,"topology_control":crate::closure::closure(b,&cfg)})
}
pub fn mixed(b: &Bank, cold: bool) -> Value {
    let time = dual(b, "mixed-time");
    let sparse_spec = dual(b, "mixed-sparse");
    let mut m = Journal::<Mixed>::open(
        file("mixed", !cold),
        witness("mixed", 1, !cold),
        vec![time.clone(), sparse_spec.clone()],
        MAX,
    )
    .unwrap();
    let mut distinct = 0;
    let mut chosen = vec![];
    if !cold {
        for age in 0..4 {
            let before = m.snapshot(&sparse_spec.scope).unwrap().checkpoint;
            let u = commit(b, &mut m, &time, age);
            assert_eq!(before, m.snapshot(&sparse_spec.scope).unwrap().checkpoint);
            let v = commit(b, &mut m, &sparse_spec, age);
            distinct += usize::from(u.selected_candidate != v.selected_candidate);
            chosen.push([
                u.selected_candidate.as_str().to_string(),
                v.selected_candidate.as_str().to_string(),
            ]);
        }
    }
    let a = m.snapshot(&time.scope).unwrap().checkpoint.unwrap();
    let z = m.snapshot(&sparse_spec.scope).unwrap().checkpoint.unwrap();
    assert_eq!((a.sequence(), z.sequence()), (4, 4));
    assert_ne!(a.digest(), z.digest());
    let wrong = SparseTick {
        scope_digest: tag("mixed-sparse"),
        objective_digest: tag("deadline-readout"),
        ndu_digest: tag("frozen"),
        body_digest: sparse_spec.definition.bundle_digest,
        input_digest: tag("unused"),
        sequence: 5,
        monotonic_micros: 5 * TAU,
        drive_q24: b.drive(&b.mapping("root"), pulse(4)),
        prediction_q24: vec![0; 36],
    };
    assert!(matches!(
        sparse_spec.definition.native.step(&wrong, Some(&a)),
        Err(CellExecutionError::StateTransitionRejected)
    ));
    assert!(matches!(
        time.definition.native.step(&wrong, Some(&z)),
        Err(CellExecutionError::StateTransitionRejected)
    ));
    let Snap::TemporalV2(t) = &a else { panic!() };
    for i in 0..36 {
        assert_eq!(t.trace_q61()[i], b.expect(i, 3));
    }
    let Snap::Sparse(s) = &z else { panic!() };
    let bindings = [a.digest().to_string(), z.digest().to_string()];
    if cold {
        return json!({"live_bindings":bindings,"mixed_readback":2});
    }
    json!({"live_bindings":bindings,"decisions":chosen,"different_decisions":distinct,"mixed_steps":8,"wrong_type_refused":2,
 "shared":sparse(b,s),"separate":population(b)})
}
