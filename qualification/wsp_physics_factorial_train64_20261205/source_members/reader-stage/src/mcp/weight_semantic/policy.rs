// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Source-bound full-network policy comparison on complete internally generated States.
//!
//! Values use the exact interpretation of native raw branch and fee words, with
//! a certified enclosure of stored-table endpoint rewards. No caller graph,
//! hidden features, policy scores or claimed certificate enters this evaluator.
//! Its finite disclosed domain is not an authenticated external environment.

use super::policy_interval::Band;
use super::policy_normalized::NormalizedLaw;
use super::policy_reference::ReferenceLaw;
use super::terminal_permutation::{self as permutation, NonNegativeDeltaBand, PermutationDecision};
use super::*;
use serde_json::{json, Value};

#[path = "policy_reference_replay.rs"]
mod reference_replay;
use reference_replay::reference_graph_sha256;
pub use reference_replay::{compare_reference, replay_reference_network};
#[path = "policy_physics.rs"]
mod physics;
pub use physics::{admit_physics, admit_physics_schedule_pair, compare_physics, replay_physics, PHYSICS_PROFILE};

pub const PROFILE: &str = "hepta.joint-renewal.full-policy-delta-guard.v1";
pub const NORMALIZED_PROFILE: &str = "hepta.joint-renewal.normalized-policy-delta-guard.v1";
pub const NETWORK_WORDS: usize = b49::NETWORK_WORDS;

enum Candidate {
    Network(Box<Checkpoint>),
    Physics(Box<Checkpoint>),
    ConfidenceGauge(Box<[f64; 49]>),
    TerminalPermutation,
}

enum Evaluator {
    Network(Box<Engine>),
    Physics(Box<Engine>),
    ConfidenceGauge(Box<[f64; 49]>),
    TerminalPermutation,
}

#[derive(Clone, Copy)]
enum AuditRetention {
    Omit,
    Retain,
}

pub struct Program {
    model: Checkpoint,
    candidate: Candidate,
    pub before: Vec<f64>,
    pub after: Vec<f64>,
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
            "policy comparison requires the original 85/48/4 finite network"
        );
    }
    let mut frozen = candidate;
    frozen["network"] = original["network"].clone();
    ensure!(
        serde_json::to_vec(&frozen)? == serde_json::to_vec(&original)?,
        "candidate changes data outside the fixed network parameter program"
    );
    let before = b49::parameters(&model.network);
    let after = b49::parameters(&proposed.network);
    ensure!(
        before.len() == NETWORK_WORDS && after.len() == NETWORK_WORDS,
        "network layout"
    );
    Ok(Program {
        model,
        candidate: Candidate::Network(Box::new(proposed)),
        before,
        after,
    })
}

/// Admit a B-only source change as a separate immutable-base, appended-head program.
pub fn admit_confidence_gauge(original: Value, candidate: Value) -> Result<Program> {
    let mut program = admit(original, candidate)?;
    for (i, (old, new)) in program.before.iter().zip(&program.after).enumerate() {
        ensure!(
            b49::is_belief_index(i) || old.to_bits() == new.to_bits(),
            "confidence gauge candidate changes a protected base word"
        );
    }
    let tail: Vec<_> = program
        .after
        .iter()
        .enumerate()
        .filter(|(i, _)| b49::is_belief_index(*i))
        .map(|(_, value)| *value)
        .collect();
    let head: [f64; 49] = tail.try_into().map_err(|_| anyhow::anyhow!("B49 layout"))?;
    let old_tail: Vec<_> = program
        .before
        .iter()
        .enumerate()
        .filter(|(i, _)| b49::is_belief_index(*i))
        .map(|(_, value)| *value)
        .collect();
    program.before.extend(old_tail);
    program.after = program.before[..NETWORK_WORDS].to_vec();
    program.after.extend(head);
    program.candidate = Candidate::ConfidenceGauge(Box::new(head));
    Ok(program)
}

/// A structural decoder program over exactly the unchanged original network.
pub fn admit_terminal_permutation(original: Value) -> Result<Program> {
    let mut program = admit(original.clone(), original)?;
    ensure!(
        same_words(&program.before, &program.after),
        "structural program changes network words"
    );
    program.candidate = Candidate::TerminalPermutation;
    Ok(program)
}

struct Edge {
    mass: Band,
    next: usize,
    fee: f64,
}

struct Node {
    state: State,
    edges: [Vec<Edge>; 3],
    before_scores: [f64; 6],
    after_scores: [f64; 6],
    before_action: usize,
    after_action: usize,
    endpoint: f64,
    endpoint_band: Band,
    positive_reward: Band,
    audit: Option<super::confidence_gauge::AuditRow>,
    permutation: Option<PermutationDecision>,
    permutation_audit: Option<Value>,
}

fn scores(encoded: &EncodedPrediction) -> [f64; 6] {
    let belief = sigmoid(encoded.out[3]);
    [
        0.,
        encoded.out[0],
        encoded.out[1],
        encoded.out[2],
        1. - 2. * belief,
        2. * belief - 1.,
    ]
}

fn same_words(a: &[f64], b: &[f64]) -> bool {
    a.len() == b.len() && a.iter().zip(b).all(|(a, b)| a.to_bits() == b.to_bits())
}

fn nodes(
    program: &Program,
    public: Public,
    deadline: Instant,
    remaining: usize,
    normalized_requested: bool,
    reference: Option<&ReferenceLaw>,
    retention: AuditRetention,
) -> Result<(Vec<Node>, Option<Value>)> {
    ensure!(!matches!(program.candidate, Candidate::Physics(_)) || reference.is_some(),
        "physical research program requires separately fixed environment");
    let mut engine = Engine::new(program.model.clone(), public.clone(), deadline)?;
    ensure!(
        reference.is_none()
            || (normalized_requested && matches!(program.candidate, Candidate::Network(_) | Candidate::Physics(_))),
        "fixed reference admits network policies only, without a same-law permutation proof"
    );
    let mut environment = reference
        .map(|law| law.environment(public.clone(), deadline))
        .transpose()?;
    let mut proposed = match &program.candidate {
        Candidate::Network(candidate) => Evaluator::Network(Box::new(Engine::new(
            (**candidate).clone(),
            public,
            deadline,
        )?)),
        Candidate::Physics(candidate) => Evaluator::Physics(Box::new(Engine::new(
            (**candidate).clone(), public, deadline,
        )?)),
        Candidate::ConfidenceGauge(head) => Evaluator::ConfidenceGauge(head.clone()),
        Candidate::TerminalPermutation => {
            ensure!(
                normalized_requested,
                "terminal permutation requires its normalized law"
            );
            Evaluator::TerminalPermutation
        }
    };
    b49::numerical_admission(&engine.model)?;
    let normalized = if let Some(environment) = &environment {
        Some(environment.normalized())
    } else if normalized_requested {
        Some(NormalizedLaw::new(&engine.model)?)
    } else {
        None
    };
    let limit = remaining.min(b49::MAX_WORLD_STATES);
    let mut states = vec![initial()];
    let mut index = HashMap::from([(b49::full_key(&states[0])?, 0_usize)]);
    let mut edges = Vec::new();
    let mut cursor = 0;
    while cursor < states.len() {
        engine.check_deadline()?;
        ensure!(
            states.len() <= limit,
            "full causal state coverage exceeds the fixed budget"
        );
        let state = states[cursor].clone();
        let mask = legal(&engine.public, &state);
        let mut rows: [Vec<Edge>; 3] = std::array::from_fn(|_| Vec::new());
        for action in 1..4 {
            if !mask[action] {
                continue;
            }
            let outcomes = match &mut environment {
                Some(environment) => environment.outcomes(&state, action)?,
                None => b49::outcomes(&mut engine, &state, action)?,
            };
            let probabilities = match normalized {
                Some(law) => law.branches(&engine.public, &state, action, &outcomes)?,
                None => outcomes
                    .iter()
                    .map(|(mass, _)| Band::point(*mass))
                    .collect(),
            };
            for ((mass, completion), probability) in outcomes.into_iter().zip(probabilities) {
                if mass == 0. {
                    continue;
                }
                let next = successor(&engine.public, &state, action, &completion)?;
                ensure!(
                    next.tick > state.tick && next.tick <= 6 && !next.terminal,
                    "full-state DAG transition"
                );
                // This represented subtraction is the declared fee word, retained inside
                // each raw-mass branch. Sunk charges remain part of the encoder State.
                let fee = next.charges - state.charges;
                ensure!(fee.is_finite() && fee >= 0., "invalid native fee word");
                let key = b49::full_key(&next)?;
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
                rows[action - 1].push(Edge {
                    mass: probability,
                    next: target,
                    fee,
                });
            }
            ensure!(
                !rows[action - 1].is_empty(),
                "legal continuation has no positive support"
            );
        }
        edges.push(rows);
        cursor += 1;
    }
    let mut result = Vec::with_capacity(states.len());
    for (state, edges) in states.into_iter().zip(edges) {
        engine.check_deadline()?;
        let before = engine.encode_prediction(&state)?;
        let before_scores = scores(&before);
        let mask = legal(&engine.public, &state);
        let mut permutation_decision = None;
        let (after_scores, gauge_scores) = match &mut proposed {
            Evaluator::Network(engine) => {
                let after = engine.encode_prediction(&state)?;
                ensure!(
                    same_words(&before.public_features, &after.public_features)
                        && same_words(&before.mass, &after.mass)
                        && same_words(&before.bank, &after.bank),
                    "candidate changes the internally reconstructed physical input"
                );
                (scores(&after), None)
            }
            Evaluator::Physics(engine) => {
                let after = engine.encode_prediction(&state)?;
                ensure!(same_words(&before.public_features, &after.public_features),
                    "physical program changes public input words");
                (scores(&after), None)
            }
            Evaluator::ConfidenceGauge(head) => {
                let details = super::confidence_gauge::scores(&before, head)?;
                (details.scores, Some(details))
            }
            Evaluator::TerminalPermutation => {
                let law = normalized
                    .as_ref()
                    .context("terminal permutation normalized law absent")?;
                let decision = permutation::permute_terminal_scores(before_scores, mask, || {
                    law.endpoint(&engine.public, &state, before.bank[7])
                })?;
                permutation_decision = Some(decision);
                (decision.scores(), None)
            }
        };
        ensure!(
            before_scores
                .iter()
                .chain(&after_scores)
                .all(|x| x.is_finite()),
            "nonfinite policy score"
        );
        let (before_action, after_action) = match permutation_decision {
            Some(decision) => (decision.baseline_action(), decision.candidate_action()),
            None => (
                b49::chosen(&before_scores, &mask),
                b49::chosen(&after_scores, &mask),
            ),
        };
        let endpoint = before.bank[7];
        let evaluated_endpoint = match &mut environment {
            Some(environment) => environment.endpoint(&state)?,
            None => endpoint,
        };
        let endpoint_band = match normalized {
            Some(law) => law.endpoint(&engine.public, &state, evaluated_endpoint)?,
            None => Band::checked(
                (endpoint - b49::POSTERIOR_ERROR).next_down(),
                (endpoint + b49::POSTERIOR_ERROR).next_up(),
            )?,
        };
        let positive_reward = endpoint_band.scale(2.)?.sub(Band::point(1.))?;
        let audit = match (retention, gauge_scores) {
            (AuditRetention::Retain, Some(details)) => Some(super::confidence_gauge::audit_row(
                &state,
                &before,
                before_scores,
                &details,
                mask,
                [before_action, after_action],
            )?),
            (AuditRetention::Retain, None) if permutation_decision.is_some() => None,
            (AuditRetention::Retain, None) => {
                bail!("audit requires a registered structural program")
            }
            (AuditRetention::Omit, _) => None,
        };
        let permutation_audit = match (retention, permutation_decision) {
            (AuditRetention::Retain, Some(decision)) => Some(permutation_audit_row(
                &state,
                &before,
                before_scores,
                mask,
                decision,
                endpoint_band,
            )?),
            _ => None,
        };
        result.push(Node {
            state,
            edges,
            before_scores,
            after_scores,
            before_action,
            after_action,
            endpoint,
            endpoint_band,
            positive_reward,
            audit,
            permutation: permutation_decision,
            permutation_audit,
        });
    }
    let law_report = match environment {
        Some(environment) => Some(environment.report()),
        None => normalized.map(NormalizedLaw::report),
    };
    Ok((result, law_report))
}

fn words(values: &[f64]) -> String {
    hex(&values
        .iter()
        .flat_map(|value| value.to_le_bytes())
        .collect::<Vec<_>>())
}

fn permutation_audit_row(
    state: &State,
    encoded: &EncodedPrediction,
    before: [f64; 6],
    legal: [bool; 6],
    decision: PermutationDecision,
    verifier_endpoint: Band,
) -> Result<Value> {
    let key = b49::full_key(state)?;
    let mut hidden = encoded.hidden.clone();
    hidden.push(1.);
    let gate_endpoint = decision.endpoint_band().map(|band| [band.lo, band.hi]);
    Ok(json!({
        "state":state,"state_key_hex":hex(&key),"state_sha256":sha(&key),
        "hidden_f64_le_hex":words(&hidden),"base_head_f64_le_hex":words(&encoded.out),
        "bank_f64_le_hex":words(&encoded.bank),
        "baseline_scores_f64_le_hex":words(&before),"candidate_scores_f64_le_hex":words(&decision.scores()),
        "native_endpoint_f64_le_hex":words(&[encoded.bank[7]]),
        "policy_endpoint":gate_endpoint,"verifier_endpoint":[verifier_endpoint.lo,verifier_endpoint.hi],
        "policy_endpoint_f64_le_hex":gate_endpoint.map(|values|words(&values)),
        "verifier_endpoint_f64_le_hex":words(&[verifier_endpoint.lo,verifier_endpoint.hi]),
        "legal":legal,"baseline_action":decision.baseline_action(),"candidate_action":decision.candidate_action(),
        "swapped":decision.swapped(),"keep_reason":decision.keep_reason(),
        "native_body_call_indicator":1,"native_additional_head_call_indicator":0,
        "policy_gate_eligible":decision.policy_gate_calls(),"actual_policy_endpoint_calls":decision.policy_gate_calls(),
        "actual_verifier_endpoint_calls":1,"shared_endpoint_reuse_count":0
    }))
}

fn terminal(action: usize) -> bool {
    matches!(action, 0 | 4 | 5)
}

fn terminal_value(node: &Node, action: usize) -> Band {
    match action {
        4 => node.positive_reward.neg(),
        5 => node.positive_reward,
        _ => Band::point(0.),
    }
}

fn terminal_difference(node: &Node, old: usize, new: usize) -> Result<Band> {
    let sign = |action| match action {
        4 => -1_i8,
        5 => 1,
        _ => 0,
    };
    let coefficient = sign(new) - sign(old);
    let magnitude = node.positive_reward.scale(f64::from(coefficient.abs()))?;
    Ok(if coefficient < 0 {
        magnitude.neg()
    } else {
        magnitude
    })
}

fn q_value(node: &Node, action: usize, values: &[Band]) -> Result<Band> {
    if terminal(action) {
        return Ok(terminal_value(node, action));
    }
    let mut result = Band::point(0.);
    for edge in &node.edges[action - 1] {
        result = result.add(
            values[edge.next]
                .sub(Band::point(edge.fee))?
                .multiply(edge.mass)?,
        )?;
    }
    Ok(result)
}

fn weighted_delta(node: &Node, action: usize, deltas: &[Band]) -> Result<Band> {
    let mut result = Band::point(0.);
    for edge in &node.edges[action - 1] {
        result = result.add(deltas[edge.next].multiply(edge.mass)?)?;
    }
    Ok(result)
}

fn compare_world(
    program: &Program,
    public_json: &str,
    pin: &str,
    deadline: Instant,
    remaining: usize,
    normalized_requested: bool,
    reference: Option<&ReferenceLaw>,
) -> Result<Value> {
    ensure!(
        public_json.len() <= 16 * 1024 && sha(public_json.as_bytes()) == pin,
        "public schedule digest or length"
    );
    let public: Public = serde_json::from_str(public_json).context("public task schema")?;
    let id = public.id.clone();
    let (nodes, normalized) = nodes(
        program,
        public,
        deadline,
        remaining,
        normalized_requested,
        reference,
        AuditRetention::Omit,
    )?;
    let n = nodes.len();
    let mut order: Vec<_> = (0..n).collect();
    order.sort_by_key(|i| std::cmp::Reverse((nodes[*i].state.tick, *i)));
    let mut baseline = vec![Band::point(0.); n];
    let mut candidate = baseline.clone();
    let mut advantage = baseline.clone();
    let mut independent = baseline.clone();
    let mut coupled = baseline.clone();
    let mut joint = baseline.clone();
    let mut nonnegative = matches!(program.candidate, Candidate::TerminalPermutation)
        .then(|| vec![NonNegativeDeltaBand::zero(); n]);
    let mut proof_edges = 0_usize;
    for &i in &order {
        ensure!(
            Instant::now() < deadline,
            "policy comparison exceeded its cooperative deadline"
        );
        baseline[i] = q_value(&nodes[i], nodes[i].before_action, &baseline)?;
    }
    for &i in &order {
        ensure!(
            Instant::now() < deadline,
            "policy comparison exceeded its cooperative deadline"
        );
        let node = &nodes[i];
        let (old, new) = (node.before_action, node.after_action);
        candidate[i] = q_value(node, new, &candidate)?;
        independent[i] = candidate[i].sub(baseline[i])?;
        if let Some(proofs) = nonnegative.as_mut() {
            let decision = node
                .permutation
                .context("missing closed permutation decision")?;
            ensure!(
                decision.baseline_action() == old && decision.candidate_action() == new,
                "permutation action witness differs"
            );
            let witness = if terminal(old) {
                let immediate = NonNegativeDeltaBand::from_decision(&decision)?;
                advantage[i] = immediate.band();
                immediate
            } else {
                ensure!(
                    old == new && (1..4).contains(&old),
                    "terminal permutation changed a continuation or STOP winner"
                );
                let mut total = NonNegativeDeltaBand::zero();
                for edge in &node.edges[old - 1] {
                    ensure!(
                        nodes[edge.next].state.tick > node.state.tick,
                        "nonnegative Delta requires an already evaluated DAG child"
                    );
                    // The single edge and fee word belongs to both policies; its
                    // fee cancels. Only the child Delta is multiplied by this law.
                    total = total.add(proofs[edge.next].weighted(edge.mass)?)?;
                    proof_edges += 1;
                }
                total
            };
            coupled[i] = witness.band();
            proofs[i] = witness.intersect_independent(independent[i])?;
            joint[i] = proofs[i].band();
            continue;
        }
        coupled[i] = if old == new {
            if terminal(new) {
                Band::point(0.)
            } else {
                weighted_delta(node, new, &joint)?
            }
        } else if terminal(old) && terminal(new) {
            advantage[i] = terminal_difference(node, old, new)?;
            advantage[i]
        } else {
            advantage[i] = q_value(node, new, &baseline)?.sub(baseline[i])?;
            if terminal(new) {
                advantage[i]
            } else {
                advantage[i].add(weighted_delta(node, new, &joint)?)?
            }
        };
        // Both enclosures contain the same exact declared-law Delta. No sign clamp
        // substitutes for a proof, even when the true value may be exactly zero.
        joint[i] = coupled[i].intersect(independent[i])?;
    }
    let negatives = joint.iter().filter(|x| x.hi < 0.).count();
    let unresolved = joint.iter().filter(|x| x.lo < 0. && x.hi >= 0.).count();
    let changed = nodes
        .iter()
        .filter(|x| x.before_action != x.after_action)
        .count();
    let changed_continuation = nodes
        .iter()
        .filter(|x| {
            x.before_action != x.after_action
                && (!terminal(x.before_action) || !terminal(x.after_action))
        })
        .count();
    let compensated = advantage
        .iter()
        .zip(&joint)
        .filter(|(a, d)| a.hi < 0. && d.lo >= 0.)
        .count();
    let failure = joint
        .iter()
        .position(|x| x.hi < 0.)
        .or_else(|| joint.iter().position(|x| x.lo < 0.));
    let mut result = json!({"accepted":failure.is_none(),"world_id":id,"public_sha256":pin,
		"negative_one_step_advantage_is_a_rejection_rule":false,
		"states_enumerated":n,"states_checked":n,"complete_state_graph_enumerated":true,
		"all_state_gross_noninferiority":failure.is_none(),"certified_negative_states":negatives,
		"unresolved_states":unresolved,"changed_actions":changed,"changed_stop_or_continuation_actions":changed_continuation,
		"certified_negative_one_step_advantage_compensated_states":compensated,
		"root_gross_gain":joint[0],"root_gross_gain_lower_f64_bits":format!("{:016x}",joint[0].lo.to_bits()),
		"root_one_step_advantage":advantage[0]});
    if nonnegative.is_some() {
        let gates: usize = nodes
            .iter()
            .filter_map(|node| node.permutation)
            .map(|decision| decision.policy_gate_calls())
            .sum();
        result["closed_nonnegative_delta_proof"] = json!(true);
        result["policy_gate_eligible"] = json!(gates);
        result["actual_policy_endpoint_calls"] = json!(gates);
        result["actual_verifier_endpoint_calls"] = json!(n);
        result["shared_endpoint_reuse_count"] = json!(0);
        result["nonnegative_delta_branch_products"] = json!(proof_edges);
        result["native_additional_head_calls"] = json!(0);
        result["changed_network_words"] = json!(0);
        result["normalized_control_arithmetic_profile"] = json!(permutation::ARITHMETIC);
    }
    if let Some(i) = failure {
        let node = &nodes[i];
        result["qualification_failure_stage"] = json!("complete_policy_value_difference");
        result["reason"] = json!(if negatives > 0 {
            "CERTIFIED_NEGATIVE_POLICY_VALUE"
        } else {
            "UNRESOLVED_POLICY_VALUE"
        });
        result["counterexample_or_unresolved_state"] = json!({"state":node.state,"native_state_index":i,
			"state_sha256":sha(&b49::full_key(&node.state)?),"baseline_action":node.before_action,
			"candidate_action":node.after_action,"baseline_scores":node.before_scores,"candidate_scores":node.after_scores,
			"native_endpoint_belief":node.endpoint,"baseline_value":baseline[i],"candidate_value":candidate[i],
			"one_step_advantage":advantage[i],"independent_delta":independent[i],"coupled_delta":coupled[i],"joint_delta":joint[i]});
        if normalized.is_some() {
            result["counterexample_or_unresolved_state"]["normalized_endpoint_belief"] =
                json!(node.endpoint_band);
        }
    }
    if let Some(law) = normalized {
        result["evaluated_law"] = law;
    }
    if reference.is_some() {
        ReferenceLaw::label(&mut result);
        result["environment_graph_sha256"] = json!(reference_graph_sha256(&nodes)?);
        result["same_law_permutation_proof_used"] = json!(false);
    }
    Ok(result)
}

fn compare_law(
    program: &Program,
    worlds: &[(String, String)],
    edit_cost: f64,
    minimum_gain: f64,
    deadline: Instant,
    normalized_requested: bool,
    reference: Option<&ReferenceLaw>,
) -> Result<Value> {
    ensure!(
        !worlds.is_empty() && worlds.len() <= 128,
        "cohort must contain 1..128 public schedules"
    );
    ensure!(
        edit_cost.is_finite() && edit_cost >= 0. && minimum_gain.is_finite() && minimum_gain >= 0.,
        "invalid value thresholds"
    );
    let mut rows = Vec::new();
    let mut seen = HashSet::new();
    let mut checked = 0;
    let mut sum = Band::point(0.);
    for (public, pin) in worlds {
        ensure!(
            seen.insert(pin),
            "duplicate public schedule in the uniform cohort"
        );
        let result = compare_world(
            program,
            public,
            pin,
            deadline,
            b49::MAX_TOTAL_STATES - checked,
            normalized_requested,
            reference,
        )?;
        checked += result["states_enumerated"]
            .as_u64()
            .context("internal state count")? as usize;
        let accepted = result["accepted"] == true;
        if accepted || reference.is_some() {
            sum = sum.add(Band::checked(
                result["root_gross_gain"]["lo"]
                    .as_f64()
                    .context("internal lower gain")?,
                result["root_gross_gain"]["hi"]
                    .as_f64()
                    .context("internal upper gain")?,
            )?)?;
        }
        rows.push(result);
        if !accepted && reference.is_none() {
            let mut result = json!({"accepted":false,"verdict":"POLICY_VALUE_NOT_QUALIFIED",
                "worlds_requested":worlds.len(),"worlds_checked":rows.len(),"states_enumerated":checked,
                "complete_requested_cohort_evaluated":rows.len()==worlds.len(),
                "full_requested_cohort_qualified":false,"all_state_gross_noninferiority":false,"worlds":rows});
            label_law(&mut result, normalized_requested);
            return Ok(result);
        }
    }
    let mean = sum.divide(worlds.len() as f64)?;
    let net = mean.sub(Band::point(edit_cost))?;
    let all_state = rows.iter().all(|row| row["accepted"] == true);
    let accepted = all_state && net.lo > minimum_gain;
    let mut result = json!({"accepted":accepted,"verdict":if !all_state {"POLICY_VALUE_NOT_QUALIFIED"} else if accepted {"FIXED_COHORT_POLICY_VALUE_GAIN_QUALIFIED"} else {"NO_STRICT_VALUE_GAIN"},
		"worlds_requested":worlds.len(),"worlds_checked":rows.len(),"states_enumerated":checked,
		"complete_requested_cohort_evaluated":true,"full_requested_cohort_qualified":accepted,
		"all_state_gross_noninferiority":all_state,"uniform_cohort_mean_gross_gain":mean,
		"declared_edit_cost":edit_cost,"uniform_cohort_mean_net_gain":net,"minimum_net_gain":minimum_gain,
		"cost_independently_calibrated":false,"posterior_absolute_error_bound":b49::POSTERIOR_ERROR,
		"branch_law":"exact represented native raw nonnegative branch weights; no renormalization",
		"fee_law":"exact represented successor.charges minus state.charges word; fee retained inside each weighted branch",
		"terminal_law":"exact arithmetic of stored raw tables; normalization only at completed observations; shared posterior enclosure",
		"coverage":"all positive-support complete causal States for supplied schedules, including exact charge words",
		"proof":"coupled full-policy Delta intersected with independent candidate-minus-baseline value bands",
		"external_environment_authenticated":false,"market_noninferiority":false,"worlds":rows});
    label_law(&mut result, normalized_requested);
    if reference.is_some() {
        ReferenceLaw::label(&mut result);
        result["same_law_permutation_proof_used"] = json!(false);
    }
    if matches!(program.candidate, Candidate::TerminalPermutation) {
        result["proof"] = json!("closed nonnegative terminal-word permutation Delta intersected with independent normalized candidate-minus-baseline bands");
        result["policy_feature_law"] = json!("one unchanged native raw-table encoder; exact terminal score-word permutation using same-state normalized endpoint enclosure");
        result["control_arithmetic_profile"] = json!(permutation::ARITHMETIC);
        result["all_state_net_noninferiority_claimed"] = json!(false);
        result["inference_cost_independently_calibrated"] = json!(false);
    }
    Ok(result)
}

fn label_law(result: &mut Value, normalized: bool) {
    if normalized {
        result["branch_law"] = json!("exact row-normalized stored T/C, exact complements of stored failure/reliability, interval enclosure; fixed native positive support");
        result["terminal_law"] = json!("exact normalized-law endpoint conditional on complete successful history; shared posterior enclosure");
        result["policy_feature_law"] = json!(
            "unchanged native raw-table physical encoder and actual baseline/candidate networks"
        );
        result["fee_law"] = json!("exact represented successor.charges minus state.charges word; inside each weighted branch");
        result["branch_absolute_error_bound"] = json!(super::policy_normalized::BRANCH_ERROR);
        result["external_environment_authenticated"] = json!(false);
        result["market_noninferiority"] = json!(false);
        result["zero_support_extended"] = json!(false);
    }
}

pub fn compare(
    program: &Program,
    worlds: &[(String, String)],
    edit_cost: f64,
    minimum_gain: f64,
    deadline: Instant,
) -> Result<Value> {
    compare_law(
        program,
        worlds,
        edit_cost,
        minimum_gain,
        deadline,
        false,
        None,
    )
}

pub fn compare_normalized(
    program: &Program,
    worlds: &[(String, String)],
    edit_cost: f64,
    minimum_gain: f64,
    deadline: Instant,
) -> Result<Value> {
    compare_law(
        program,
        worlds,
        edit_cost,
        minimum_gain,
        deadline,
        true,
        None,
    )
}

/// Qualification reader. Inputs remain source checkpoints and public schedules;
/// no external State graph, hidden vector or verdict is accepted.
pub fn replay_gauge(
    program: &Program,
    public_json: &str,
    expected_public_sha256: &str,
    deadline: Instant,
) -> Result<Vec<super::confidence_gauge::AuditRow>> {
    ensure!(
        matches!(program.candidate, Candidate::ConfidenceGauge(_)),
        "gauge audit requires its admitted program"
    );
    ensure!(
        public_json.len() <= 16 * 1024 && sha(public_json.as_bytes()) == expected_public_sha256,
        "gauge audit public schedule identity"
    );
    let public = serde_json::from_str(public_json).context("public task schema")?;
    let (nodes, _) = nodes(
        program,
        public,
        deadline,
        b49::MAX_WORLD_STATES,
        true,
        None,
        AuditRetention::Retain,
    )?;
    nodes
        .into_iter()
        .map(|node| node.audit.context("missing native gauge audit"))
        .collect()
}

/// One authenticated schedule, one encoder per complete internal State.
pub fn replay_terminal_permutation(
    program: &Program,
    public_json: &str,
    expected_public_sha256: &str,
    deadline: Instant,
) -> Result<Vec<Value>> {
    ensure!(
        matches!(program.candidate, Candidate::TerminalPermutation),
        "terminal audit requires its separately admitted structural program"
    );
    ensure!(
        public_json.len() <= 16 * 1024 && sha(public_json.as_bytes()) == expected_public_sha256,
        "terminal audit public schedule identity"
    );
    let public = serde_json::from_str(public_json).context("public task schema")?;
    let (nodes, _) = nodes(
        program,
        public,
        deadline,
        b49::MAX_WORLD_STATES,
        true,
        None,
        AuditRetention::Retain,
    )?;
    nodes
        .into_iter()
        .enumerate()
        .map(|(index, node)| {
            let mut row = node
                .permutation_audit
                .context("missing terminal permutation audit")?;
            row["native_state_index"] = json!(index);
            let mut branches = Vec::new();
            for (action, edges) in node.edges.iter().enumerate() {
                for edge in edges {
                    branches.push(json!({
                        "action":action+1,"next_native_state_index":edge.next,
                        "normalized_probability":[edge.mass.lo,edge.mass.hi],
                        "normalized_probability_f64_le_hex":words(&[edge.mass.lo,edge.mass.hi]),
                        "fee_f64_le_hex":words(&[edge.fee])
                    }));
                }
            }
            row["branches"] = json!(branches);
            Ok(row)
        })
        .collect()
}
