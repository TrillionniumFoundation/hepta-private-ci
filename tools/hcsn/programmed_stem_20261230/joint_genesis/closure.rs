//! Re-run two independent native sparse populations on the same inputs from the first event.
//! A split payload itself is not accepted as a live checkpoint by this test.
use crate::bank::*;
use codex_hepta_neuron::*;
use serde_json::{Value, json};

type Plan = CellStateSplitPlanV1;
type Config = PopulationSparseConfigV2;
type State = PopulationSparseCheckpointV2;

fn grouped(name: &str, width: usize) -> Plan {
    let half = width / 2;
    let tm = (0..2)
        .map(|lane| {
            (0..2 * width)
                .filter(|i| (i % width) / half == lane)
                .collect()
        })
        .collect();
    let ac = (0..2)
        .map(|lane| (lane * half..lane * half + half).collect())
        .collect();
    Plan::new(
        id(name),
        vec![id("left"), id("right")],
        vec![tag("left.ctx"), tag("right.ctx")],
        generation(1),
        generation(2),
        tm,
        ac,
    )
    .unwrap()
}
fn step(cfg: &Config, state: &mut Option<State>, tick: usize, name: &str, drive: Vec<i64>) {
    let bytes = drive
        .iter()
        .flat_map(|d| d.to_le_bytes())
        .collect::<Vec<_>>();
    let event = PopulationSparseTickV2 {
        scope_digest: tag(name),
        objective_digest: tag("closure"),
        ndu_digest: tag("frozen"),
        body_digest: cfg.digest().unwrap(),
        input_digest: hash(&bytes),
        sequence: tick as u64 + 1,
        monotonic_micros: (tick as u64 + 1) * TAU,
        temporal_drive_q24: drive,
        prediction_q24: vec![0; cfg.activation_width],
    };
    *state = Some(
        population_sparse_tick_v2(cfg, &event, state.as_ref())
            .unwrap()
            .0,
    );
}

fn case(b: &Bank, base: &Config, limited: bool, period: usize) -> Value {
    let mut parent = base.clone();
    if limited {
        parent.global_top_k = 2;
        for p in &mut parent.populations {
            p.top_k = 1;
        }
    }
    let plan = grouped("population", 16);
    for edge in &parent.projection {
        let lane = edge.target_activation / 8;
        assert!(plan.temporal_partitions[lane].contains(&edge.source_temporal));
    }
    let mut local = parent.clone();
    local.temporal_width = 16;
    local.activation_width = 8;
    local.global_top_k = 1;
    local.populations = vec![ActivationPopulationV2 {
        start: 0,
        len: 8,
        top_k: 1,
    }];
    local.projection = (0..16)
        .map(|i| TemporalProjectionEdgeV2 {
            source_temporal: i,
            target_activation: i % 8,
            weight_q24: Q / 2,
        })
        .collect();
    for lane in 0..2 {
        for edge in &local.projection {
            let global = TemporalProjectionEdgeV2 {
                source_temporal: plan.temporal_partitions[lane][edge.source_temporal],
                target_activation: plan.activation_partitions[lane][edge.target_activation],
                weight_q24: edge.weight_q24,
            };
            assert!(parent.projection.contains(&global))
        }
    }
    let mut original = None;
    let mut lanes = [None, None];
    let mut changes = [0usize; 5];
    let mut mismatched_steps = 0;
    let mut first = None;
    let mut peak_l1 = 0;
    let sub = grouped("local", 8);
    for t in 0..17 {
        let pay = pulse(t % period);
        step(
            &parent,
            &mut original,
            t,
            "population",
            b.drive(&(0..32).collect::<Vec<_>>(), pay),
        );
        let current = original.as_ref().unwrap();
        let split = current.split_state_v1(&plan).unwrap();
        let prior = changes;
        let mut l1 = 0;
        for (i, (c, s)) in split.iter().zip(lanes.iter_mut()).enumerate() {
            let label = if i == 0 {
                "first.block"
            } else {
                "second.block"
            };
            step(
                &local,
                s,
                t,
                label,
                b.drive(&plan.temporal_partitions[i], pay),
            );
            let x = s.as_ref().unwrap();
            // One further read-only split exposes otherwise private activity values.
            let activity = x
                .split_state_v1(&sub)
                .unwrap()
                .into_iter()
                .flat_map(|p| p.activity_q24)
                .collect::<Vec<_>>();
            let pairs = [
                (c.temporal_q24.as_slice(), x.temporal_q24()),
                (c.activation_q24.as_slice(), x.activation_q24()),
                (c.activity_q24.as_slice(), activity.as_slice()),
                (c.threshold_q24.as_slice(), x.thresholds_q24()),
                (c.eligibility_q24.as_slice(), x.eligibility_q24()),
            ];
            for ((a, z), v) in pairs.into_iter().zip(changes.iter_mut()) {
                assert_eq!(a.len(), z.len());
                *v += a.iter().zip(z).filter(|&(r, s)| r != s).count()
            }
            l1 += x.eligibility_q24().iter().map(|v| v.abs()).sum::<i64>();
        }
        peak_l1 = peak_l1.max(l1);
        if prior != changes {
            first.get_or_insert(t);
            mismatched_steps += 1;
        }
    }
    assert_eq!(changes[0], 0);
    if !limited {
        assert!(changes[1] > 0);
    } else if period == 1 {
        assert!(peak_l1 > 4 * Q && changes[4] > 0);
        assert_eq!(&changes[..4], &[0; 4]);
    } else {
        assert!(peak_l1 < 4 * Q);
        assert_eq!(changes, [0; 5]);
    }
    json!({"global_top_k":parent.global_top_k,"local_budget":parent.populations[0].top_k,"pulse_period":period,
 "differences":changes,"first_divergence":first,"divergent_steps":mismatched_steps,
 "peak_aggregate_local_eligibility_q24":peak_l1})
}

pub fn closure(b: &Bank, cfg: &Config) -> Value {
    json!({"coordinates_per_arm":17*(32+16*4),"cross_edges":0,"sequence_length":17,
   "planes":["temporal","activation","activity","threshold","eligibility"],
   "global_competition":case(b,cfg,false,4),"decoupled":case(b,cfg,true,4),"global_l1":case(b,cfg,true,1)})
}
