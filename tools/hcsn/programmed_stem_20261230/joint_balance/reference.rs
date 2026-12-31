use crate::bank::{Q, TAU, generation, hash, id, tag};
use codex_hepta_neuron::*;

pub const H: i64 = 8 * Q;
pub const B: i64 = 4 * Q;
pub type Config = PopulationSparseConfigV2;
pub type Checkpoint = PopulationSparseCheckpointV2;
pub type Input = [i64; 32];
pub type Counts = [usize; 5];

#[derive(Default, Clone, Debug, PartialEq, Eq)]
pub struct Block {
    pub time: [i64; 16],
    pub fire: [i64; 8],
    pub activity: [i64; 8],
    pub threshold: [i64; 8],
    pub eligibility: [i64; 8],
}
fn plan(width: usize) -> CellStateSplitPlanV1 {
    let half = width / 2;
    let tm = (0..2)
        .map(|b| (0..2 * width).filter(|j| j % width / half == b).collect())
        .collect();
    let ac = (0..2)
        .map(|b| (b * half..b * half + half).collect())
        .collect();
    CellStateSplitPlanV1::new(
        id("population"),
        vec![id("a"), id("b")],
        vec![tag("a"), tag("b")],
        generation(1),
        generation(2),
        tm,
        ac,
    )
    .unwrap()
}
pub fn parts(cp: &Checkpoint) -> [Block; 2] {
    let children = cp.split_state_v1(&plan(16)).unwrap();
    std::array::from_fn(|i| {
        let c = &children[i];
        assert!(c.verify_digest());
        assert_eq!(c.parent_checkpoint_digest, cp.digest());
        Block {
            time: c.temporal_q24.as_slice().try_into().unwrap(),
            fire: c.activation_q24.as_slice().try_into().unwrap(),
            activity: c.activity_q24.as_slice().try_into().unwrap(),
            threshold: c.threshold_q24.as_slice().try_into().unwrap(),
            eligibility: c.eligibility_q24.as_slice().try_into().unwrap(),
        }
    })
}
pub fn local(cp: &Checkpoint) -> Block {
    let activity: Vec<i64> = cp
        .split_state_v1(&plan(8))
        .unwrap()
        .into_iter()
        .flat_map(|p| p.activity_q24)
        .collect();
    Block {
        time: cp.temporal_q24().try_into().unwrap(),
        fire: cp.activation_q24().try_into().unwrap(),
        activity: activity.try_into().unwrap(),
        threshold: cp.thresholds_q24().try_into().unwrap(),
        eligibility: cp.eligibility_q24().try_into().unwrap(),
    }
}
pub fn cut(v: &Input, lane: usize) -> [i64; 16] {
    std::array::from_fn(|j| v[16 * (j / 8) + 8 * lane + j % 8])
}
pub fn changes(a: &[Block; 2], b: &[Block; 2]) -> Counts {
    let mut out = [0; 5];
    for (x, y) in a.iter().zip(b) {
        for (n, (u, v)) in out.iter_mut().zip([
            (&x.time[..], &y.time[..]),
            (&x.fire[..], &y.fire[..]),
            (&x.activity[..], &y.activity[..]),
            (&x.threshold[..], &y.threshold[..]),
            (&x.eligibility[..], &y.eligibility[..]),
        ]) {
            *n += u.iter().zip(v).filter(|&(s, t)| s != t).count();
        }
    }
    out
}
pub fn config(cross: bool) -> Config {
    Config {
        model_digest: tag("direct-deadline-pulse"),
        normalization_digest: tag("Q24"),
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
        inhibition_gain_q24: if cross { Q } else { 0 },
        inhibition: if cross {
            (0..16)
                .map(|i| InhibitoryEdge {
                    source: i,
                    target: i ^ 8,
                    weight_q24: Q,
                })
                .collect()
        } else {
            vec![]
        },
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
    }
}
pub fn restricted(src: &Config) -> Config {
    let mut c = src.clone();
    c.temporal_width = 16;
    c.activation_width = 8;
    c.global_top_k = 1;
    c.projection = (0..16)
        .map(|i| TemporalProjectionEdgeV2 {
            source_temporal: i,
            target_activation: i % 8,
            weight_q24: Q / 2,
        })
        .collect();
    c.populations = vec![ActivationPopulationV2 {
        start: 0,
        len: 8,
        top_k: 1,
    }];
    c.inhibition.clear();
    c
}
pub fn native(c: &Config, previous: Option<&Checkpoint>, v: &[i64], age: usize) -> Checkpoint {
    let bytes = v.iter().flat_map(|d| d.to_le_bytes()).collect::<Vec<_>>();
    let event = PopulationSparseTickV2 {
        scope_digest: tag("population"),
        objective_digest: tag("balance"),
        ndu_digest: tag("frozen"),
        body_digest: c.digest().unwrap(),
        input_digest: hash(&bytes),
        sequence: age as u64 + 1,
        monotonic_micros: (age as u64 + 1) * TAU,
        temporal_drive_q24: v.to_vec(),
        prediction_q24: vec![0; c.activation_width],
    };
    let (cp, r) = population_sparse_tick_v2(c, &event, previous).unwrap();
    assert_eq!(cp.digest(), r.checkpoint_after);
    assert_eq!(cp.activation_q24(), r.activation_q24.as_slice());
    assert!(!r.authority.grants_any());
    cp
}
