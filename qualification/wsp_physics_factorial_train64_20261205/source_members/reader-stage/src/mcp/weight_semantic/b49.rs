// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Fixed-architecture B49 validation over complete causal states, including charges.
//!
//! No Markov representative is substituted for a network input. This module
//! reuses the original physical and neural kernels, enumerates every positive
//! completion, and protects STOP/continuation decisions. A changed terminal
//! decision must have a strict interval-certified gross improvement. The value
//! recursion uses the exact represented native nonnegative branch weights;
//! they are not normalized or represented as an authenticated market law.

use super::*;
use serde_json::{json, Value};

pub const PROFILE: &str = "hepta.joint-renewal.b49-full-state-guard.v1";
pub const NETWORK_WORDS: usize = 4324;
pub(super) const MAX_WORLD_STATES: usize = 20_000;
pub(super) const MAX_TOTAL_STATES: usize = 131_072;
// Proven for the explicit admission range in docs/weight-runtime/B49_GUARD.md.
// Six 33-state nonnegative matvecs and at most three successful observations.
pub(super) const POSTERIOR_ERROR: f64 = 4.547_473_508_864_641e-13; // 2^-41, rounded exactly.
const ROW_DEVIATION: f64 = 9.313_225_746_154_785e-10; // 2^-30, rounded exactly.

pub struct Program {
    model: Checkpoint,
    belief: Vec<f64>,
    pub before: Vec<f64>,
    pub after: Vec<f64>,
}

pub(super) fn parameters(network: &Network) -> Vec<f64> {
    network
        .w1
        .iter()
        .flatten()
        .chain(&network.b1)
        .chain(network.w2.iter().flatten())
        .chain(&network.b2)
        .copied()
        .collect()
}

pub fn is_belief_index(index: usize) -> bool {
    (4272..4320).contains(&index) || index == 4323
}

pub fn admit(original: Value, candidate: Value) -> Result<Program> {
    let model: Checkpoint =
        serde_json::from_value(original.clone()).context("original checkpoint")?;
    let proposed: Checkpoint =
        serde_json::from_value(candidate.clone()).context("candidate checkpoint")?;
    for network in [&model.network, &proposed.network] {
        ensure!(
            matrix_ok(&network.w1, 48, 85)
                && matrix_ok(&network.w2, 4, 48)
                && network.b1.len() == 48
                && network.b2.len() == 4
                && network
                    .b1
                    .iter()
                    .chain(&network.b2)
                    .all(|x| bounded(*x, -1e6, 1e6)),
            "B49 requires the original 85/48/4 finite network"
        );
    }
    let mut frozen = candidate;
    frozen["network"]["w2"][3] = original["network"]["w2"][3].clone();
    frozen["network"]["b2"][3] = original["network"]["b2"][3].clone();
    // Canonical serialization preserves parsed number encodings, including -0.
    ensure!(
        serde_json::to_vec(&frozen)? == serde_json::to_vec(&original)?,
        "candidate changes data outside the 49 learned Belief coefficients"
    );
    let before = parameters(&model.network);
    let after = parameters(&proposed.network);
    ensure!(
        before.len() == NETWORK_WORDS && after.len() == NETWORK_WORDS,
        "network layout"
    );
    for (index, (a, b)) in before.iter().zip(&after).enumerate() {
        ensure!(
            is_belief_index(index) || a.to_bits() == b.to_bits(),
            "protected parameter bits changed"
        );
    }
    let mut belief = proposed.network.w2[3].clone();
    belief.push(proposed.network.b2[3]);
    Ok(Program {
        model,
        belief,
        before,
        after,
    })
}

pub(super) fn numerical_admission(model: &Checkpoint) -> Result<()> {
    // The fixed error theorem assumes nearest-even operations and gradual
    // underflow. Probe the worker thread without compiler-constant operands.
    let one = std::hint::black_box(1.0_f64);
    let half_ulp = std::hint::black_box(2.0_f64.powi(-53));
    let three_quarter_ulp = std::hint::black_box(3.0 * 2.0_f64.powi(-54));
    let tiny = std::hint::black_box(f64::from_bits(1));
    ensure!(
        (one + half_ulp).to_bits() == one.to_bits()
            && (one + three_quarter_ulp).to_bits() == one.next_up().to_bits()
            && (tiny * one).to_bits() == 1,
        "unsupported floating-point rounding or underflow environment"
    );
    ensure!(
        model
            .confusion
            .iter()
            .flatten()
            .all(|x| bounded(*x, 1. / 128., 1.)),
        "decoder is outside the fixed posterior-error certificate"
    );
    for row in model.core.tables.iter().flat_map(|table| &table.matrix) {
        let (mut lo, mut hi) = (0.0_f64, 0.0_f64);
        for value in row {
            lo = (lo + value).next_down().max(0.);
            hi = (hi + value).next_up();
        }
        ensure!(
            lo >= 1. - ROW_DEVIATION && hi <= 1. + ROW_DEVIATION,
            "exact transition row mass is outside the posterior-error certificate"
        );
    }
    Ok(())
}

pub(super) fn chosen(scores: &[f64; 6], mask: &[bool; 6]) -> usize {
    let mut best = 0;
    for i in 1..6 {
        if mask[i] && scores[i] > scores[best] {
            best = i;
        }
    }
    best
}

pub(super) fn full_key(state: &State) -> Result<Vec<u8>> {
    // All fields participate, notably charges, elapsed and the ordered history.
    // serde_json round-trips binary64, so distinct finite charge words stay distinct.
    Ok(serde_json::to_vec(state)?)
}

pub(super) fn outcomes(
    engine: &mut Engine,
    state: &State,
    action: usize,
) -> Result<Vec<(f64, Option<Completion>)>> {
    let Some(tick) = due_request(&engine.public, state, action)? else {
        return Ok(vec![(1., None)]);
    };
    let mass = engine.mass(state)?;
    let next = engine.transition(state.tick, &mass);
    let predictive = row_times_matrix(&next, &engine.emissions[tick - 1]);
    let f = engine.public.failure_probability;
    let result = vec![
        (
            f,
            Some(Completion {
                observation_tick: tick,
                failure: true,
                observation: None,
            }),
        ),
        (
            (1. - f) * predictive[0],
            Some(Completion {
                observation_tick: tick,
                failure: false,
                observation: Some(0),
            }),
        ),
        (
            (1. - f) * predictive[1],
            Some(Completion {
                observation_tick: tick,
                failure: false,
                observation: Some(1),
            }),
        ),
    ];
    ensure!(
        result.iter().all(|(p, _)| p.is_finite() && *p >= 0.),
        "invalid native branch weight"
    );
    let total: f64 = result.iter().map(|(p, _)| p).sum();
    ensure!(
        total > 0. && (total - 1.).abs() <= 2e-11,
        "invalid native branch total"
    );
    Ok(result)
}

struct Prediction {
    scores: [f64; 6],
    candidate_scores: [f64; 6],
    posterior: f64,
}

fn prediction(engine: &mut Engine, state: &State, belief: &[f64]) -> Result<Prediction> {
    // The exact same predictor is used by ordinary semantic replay. In particular,
    // the candidate does not receive a caller-provided hidden vector or posterior.
    let encoded = engine.encode_prediction(state)?;
    let mut hidden = encoded.hidden;
    let out = encoded.out;
    let posterior = encoded.bank[7];
    let old = sigmoid(out[3]);
    hidden.push(1.);
    let proposed = sigmoid(dot(belief, &hidden));
    let scores = [0., out[0], out[1], out[2], 1. - 2. * old, 2. * old - 1.];
    let candidate_scores = [
        0.,
        out[0],
        out[1],
        out[2],
        1. - 2. * proposed,
        2. * proposed - 1.,
    ];
    ensure!(
        scores
            .iter()
            .chain(&candidate_scores)
            .all(|x| x.is_finite()),
        "nonfinite policy score"
    );
    Ok(Prediction {
        scores,
        candidate_scores,
        posterior,
    })
}

fn terminal_gain(posterior: f64, action: usize) -> Result<f64> {
    let lo = (posterior - POSTERIOR_ERROR).next_down();
    let hi = (posterior + POSTERIOR_ERROR).next_up();
    let gain = if action == 5 {
        ((4. * lo).next_down() - 2.).next_down()
    } else {
        (2. - (4. * hi).next_up()).next_down()
    };
    ensure!(
        gain.is_finite() && gain > 0.,
        "terminal sign is unresolved or inferior"
    );
    Ok(gain)
}

fn row_gain(row: &[(f64, usize)], gains: &[f64]) -> f64 {
    row.iter().fold(0.0, |sum, (p, next)| {
        let product = (p * gains[*next]).next_down().max(0.);
        (sum + product).next_down().max(0.)
    })
}

fn compare_world(
    program: &Program,
    public_json: &str,
    public_sha: &str,
    deadline: Instant,
    remaining: usize,
) -> Result<Value> {
    ensure!(
        public_json.len() <= 16 * 1024 && sha(public_json.as_bytes()) == public_sha,
        "public schedule digest or length"
    );
    let public: Public = serde_json::from_str(public_json).context("public task schema")?;
    let mut engine = Engine::new(program.model.clone(), public, deadline)?;
    numerical_admission(&engine.model)?;
    let mut states = vec![initial()];
    let mut index = HashMap::from([(full_key(&states[0])?, 0_usize)]);
    let mut edges: Vec<[Vec<(f64, usize)>; 3]> = Vec::new();
    let limit = remaining.min(MAX_WORLD_STATES);
    let mut cursor = 0;
    while cursor < states.len() {
        engine.check_deadline()?;
        ensure!(
            states.len() <= limit,
            "full causal state coverage exceeds the fixed budget"
        );
        let state = states[cursor].clone();
        let mask = legal(&engine.public, &state);
        let mut rows: [Vec<(f64, usize)>; 3] = std::array::from_fn(|_| Vec::new());
        for action in 1..4 {
            if !mask[action] {
                continue;
            }
            for (p, completion) in outcomes(&mut engine, &state, action)? {
                if p == 0. {
                    continue;
                }
                let next = successor(&engine.public, &state, action, &completion)?;
                ensure!(
                    next.tick > state.tick && next.tick <= 6 && !next.terminal,
                    "full-state DAG transition"
                );
                let key = full_key(&next)?;
                let target = if let Some(existing) = index.get(&key) {
                    *existing
                } else {
                    ensure!(
                        states.len() < limit,
                        "full causal state coverage exceeds the fixed budget"
                    );
                    let target = states.len();
                    index.insert(key, target);
                    states.push(next);
                    target
                };
                rows[action - 1].push((p, target));
            }
            ensure!(
                !rows[action - 1].is_empty(),
                "legal continuation has no positive support"
            );
        }
        edges.push(rows);
        cursor += 1;
    }
    let mut actions = Vec::with_capacity(states.len());
    let mut gains = vec![0.; states.len()];
    let mut changed = 0;
    for (i, state) in states.iter().enumerate() {
        engine.check_deadline()?;
        let predicted = prediction(&mut engine, state, &program.belief)?;
        let mask = legal(&engine.public, state);
        let old = chosen(&predicted.scores, &mask);
        let new = chosen(&predicted.candidate_scores, &mask);
        actions.push(old);
        if old == new {
            continue;
        }
        let rejection = if old < 4 || new < 4 {
            Some("STOP_OR_CONTINUATION_ACTION_CHANGED".to_string())
        } else {
            match terminal_gain(predicted.posterior, new) {
                Ok(gain) => {
                    gains[i] = gain;
                    changed += 1;
                    None
                }
                Err(error) => Some(error.to_string()),
            }
        };
        if let Some(reason) = rejection {
            return Ok(
                json!({"accepted":false,"reason":reason,"public_sha256":public_sha,
				"world_id":engine.public.id,"states_enumerated":states.len(),"states_checked":i+1,
				"complete_state_graph_enumerated":true,"all_state_gross_noninferiority":false,
				"counterexample":{"state":state,"state_sha256":sha(&full_key(state)?),
					"baseline_action":old,"candidate_action":new,"baseline_scores":predicted.scores,
					"candidate_scores":predicted.candidate_scores,"native_endpoint_belief":predicted.posterior}}),
            );
        }
    }
    let mut order: Vec<_> = (0..states.len()).collect();
    order.sort_by_key(|i| std::cmp::Reverse((states[*i].tick, *i)));
    for i in order {
        engine.check_deadline()?;
        if (1..=3).contains(&actions[i]) {
            gains[i] = row_gain(&edges[i][actions[i] - 1], &gains);
        }
        ensure!(
            gains[i].is_finite() && gains[i] >= 0.,
            "nonfinite coupled-gain lower bound"
        );
    }
    Ok(
        json!({"accepted":true,"public_sha256":public_sha,"world_id":engine.public.id,
		"states_enumerated":states.len(),"states_checked":states.len(),"changed_terminal_actions":changed,
		"complete_state_graph_enumerated":true,"all_state_gross_noninferiority":true,
		"root_gross_gain_lower":gains[0],"root_gross_gain_lower_f64_bits":format!("{:016x}",gains[0].to_bits())}),
    )
}

pub fn compare(
    program: &Program,
    worlds: &[(String, String)],
    edit_cost: f64,
    minimum_gain: f64,
    deadline: Instant,
) -> Result<Value> {
    ensure!(
        !worlds.is_empty() && worlds.len() <= 128,
        "cohort must contain 1..128 public schedules"
    );
    ensure!(
        edit_cost.is_finite() && edit_cost >= 0. && minimum_gain.is_finite() && minimum_gain >= 0.,
        "value thresholds must be finite and nonnegative"
    );
    let mut rows = Vec::new();
    let mut seen = HashSet::new();
    let mut checked = 0;
    let mut sum = 0.0_f64;
    for (public, pin) in worlds {
        ensure!(
            seen.insert(pin),
            "duplicate public schedule in the uniform cohort"
        );
        let result = compare_world(program, public, pin, deadline, MAX_TOTAL_STATES - checked)?;
        checked += result["states_enumerated"]
            .as_u64()
            .context("internal state count")? as usize;
        let accepted = result["accepted"] == true;
        if accepted {
            sum = (sum
                + result["root_gross_gain_lower"]
                    .as_f64()
                    .context("internal gain")?)
            .next_down()
            .max(0.);
        }
        rows.push(result);
        if !accepted {
            return Ok(json!({"accepted":false,"verdict":"COUNTEREXAMPLE_REFUSED",
				"worlds_requested":worlds.len(),"worlds_checked":rows.len(),"states_enumerated":checked,
				"full_requested_cohort_qualified":false,"worlds":rows}));
        }
    }
    let mean = (sum / worlds.len() as f64).next_down().max(0.);
    let net = (mean - edit_cost).next_down();
    ensure!(net.is_finite(), "net-value lower bound overflow");
    let accepted = net > minimum_gain;
    Ok(
        json!({"accepted":accepted,"verdict":if accepted {"FIXED_COHORT_VALUE_GAIN_QUALIFIED"} else {"NO_STRICT_VALUE_GAIN"},
		"worlds_requested":worlds.len(),"worlds_checked":rows.len(),"states_enumerated":checked,
		"full_requested_cohort_qualified":accepted,"all_state_gross_noninferiority":true,
		"uniform_cohort_mean_gross_gain_lower":mean,"declared_edit_cost":edit_cost,
		"uniform_cohort_mean_net_gain_lower":net,"minimum_net_gain":minimum_gain,
		"cost_independently_calibrated":false,"posterior_absolute_error_bound":POSTERIOR_ERROR,
		"branch_law":"exact represented native raw nonnegative branch weights; no renormalization",
		"terminal_law":"exact arithmetic of stored raw tables, with normalization only at completed observations",
		"coverage":"all positive-support complete causal states for supplied public schedules, including exact charge words",
		"external_environment_authenticated":false,"market_noninferiority":false,"worlds":rows}),
    )
}
