// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Complete (native State, exact cumulative Q32 cost) closure and policy DP.

use super::exact::{expectation, Exact, Interval};
use super::{Node, Result, State};
use anyhow::{ensure, Context};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::HashMap;
use std::time::Instant;

pub(super) const S: u64 = 1 << 32;
pub(super) const MAX_WORLD_AUGMENTED: usize = 65_536;

/// Each actual F64 fee is rounded separately. Summing floating charges first is
/// a different objective and is never used to derive cumulative cost.
pub(super) fn fee_q32(fee: f64) -> Result<u64> {
	ensure!(
		fee.is_finite() && (0.0..=1.0).contains(&fee),
		"cost-only NDU requires each fee in [0,1]"
	);
	let bits = fee.to_bits();
	let exponent = ((bits >> 52) & 0x7ff) as i32;
	let fraction = bits & ((1_u64 << 52) - 1);
	let (word, shift) = if exponent == 0 {
		(fraction, 1042)
	} else {
		(fraction | (1_u64 << 52), 1043 - exponent)
	};
	ensure!(shift >= 20, "cost-only fee conversion domain");
	if shift >= 64 {
		return Ok(0);
	}
	let divisor = 1_u64 << shift;
	let q = word >> shift;
	let remainder = word & (divisor - 1);
	let up = remainder > divisor / 2 || (remainder == divisor / 2 && q & 1 == 1);
	let result = q + u64::from(up);
	ensure!(result <= S, "cost-only instant exceeds native Q32 bounds");
	Ok(result)
}

#[derive(Clone)]
struct CostEdge {
	next: usize,
	fee: u64,
	mass: Interval,
}

#[derive(Debug)]
pub(super) struct Evaluated {
	pub root: Interval,
	pub accepted: bool,
	pub native_states: usize,
	pub augmented_states: usize,
	pub report: Value,
}

fn terminal(action: usize) -> bool {
	matches!(action, 0 | 4 | 5)
}

fn coefficients(action: usize, cost: u64) -> Result<(Exact, Exact)> {
	ensure!(
		cost <= 6 * S && terminal(action),
		"cost-only terminal domain"
	);
	let lower = -(S as i64);
	let high = lower.max(S as i64 - cost as i64);
	Ok(match action {
		0 => (Exact::q32(lower.max(-(cost as i64)))?, Exact::integer(0)),
		4 => (Exact::q32(high)?, Exact::q32(lower - high)?),
		5 => (Exact::integer(-1), Exact::q32(high - lower)?),
		_ => anyhow::bail!("cost-only action is not terminal"),
	})
}

pub(super) fn terminal_value(endpoint: &Interval, action: usize, cost: u64) -> Result<Interval> {
	let (intercept, slope) = coefficients(action, cost)?;
	endpoint.affine(&intercept, &slope)
}

fn terminal_delta(endpoint: &Interval, old: usize, new: usize, cost: u64) -> Result<Interval> {
	let (a, b) = coefficients(old, cost)?;
	let (c, d) = coefficients(new, cost)?;
	endpoint.affine(&c.sub(&a)?, &d.sub(&b)?)
}

fn selected_value(
	index: &HashMap<(usize, u64), usize>,
	edges: &[CostEdge],
	cost: u64,
	values: &[Interval],
) -> Result<Interval> {
	let masses: Vec<_> = edges.iter().map(|e| e.mass.clone()).collect();
	let children = edges
		.iter()
		.map(|e| {
			let c = cost.checked_add(e.fee).context("NDU cost overflow")?;
			let i = index
				.get(&(e.next, c))
				.context("NDU closure omitted a legal child")?;
			Ok(values[*i].clone())
		})
		.collect::<Result<Vec<_>>>()?;
	expectation(&masses, &children)
}

#[derive(Default)]
struct Counts {
	total: usize,
	nonnegative: usize,
	positive: usize,
	zero: usize,
	negative: usize,
	unresolved: usize,
	boundary: usize,
}

impl Counts {
	fn add(&mut self, interval: &Interval) {
		self.total += 1;
		if !interval.lo.is_negative() {
			self.nonnegative += 1;
		}
		if interval.lo > Exact::integer(0) {
			self.positive += 1;
		} else if interval.lo.is_zero() && interval.hi.is_zero() {
			self.zero += 1;
		} else if interval.hi.is_negative() {
			self.negative += 1;
		} else if interval.lo.is_negative() {
			self.unresolved += 1;
		} else {
			self.boundary += 1;
		}
	}
	fn report(&self) -> Value {
		json!({"total":self.total,"nonnegative":self.nonnegative,"strict_positive":self.positive,
		"exact_zero":self.zero,"strict_negative":self.negative,"unresolved":self.unresolved,"nonnegative_boundary":self.boundary,
		"all_nonnegative":self.nonnegative==self.total})
	}
}

pub(super) fn evaluate(nodes: &[Node], limit: usize, deadline: Instant) -> Result<Evaluated> {
	let limit = limit.min(MAX_WORLD_AUGMENTED);
	ensure!(
		!nodes.is_empty() && nodes.len() <= limit,
		"NDU augmented-state budget cannot cover all native states"
	);
	let mut edges = Vec::with_capacity(nodes.len());
	let mut endpoints = Vec::with_capacity(nodes.len());
	let mut conversion = Sha256::new();
	conversion.update(b"hepta.ndu-cost-only.actual-fee-words.v1\0");
	let mut execution = Sha256::new();
	execution.update(b"hepta.ndu-cost-only.policy-score-action-words.v1\0");
	let mut max_error = Exact::integer(0);
	for (i, node) in nodes.iter().enumerate() {
		ensure!(
			Instant::now() < deadline,
			"NDU graph conversion deadline exceeded"
		);
		execution.update((i as u64).to_le_bytes());
		for word in node.before_scores.iter().chain(&node.after_scores) {
			execution.update(word.to_le_bytes());
		}
		execution.update((node.before_action as u64).to_le_bytes());
		execution.update((node.after_action as u64).to_le_bytes());
		endpoints.push(Interval::probability(
			node.endpoint_band.lo,
			node.endpoint_band.hi,
		)?);
		let mut row: [Vec<CostEdge>; 3] = std::array::from_fn(|_| Vec::new());
		for (a, group) in node.edges.iter().enumerate() {
			for edge in group {
				ensure!(
					edge.next < nodes.len()
						&& nodes[edge.next].state.tick > node.state.tick
						&& nodes[edge.next].state.tick <= 6,
					"NDU requires the complete strict tick DAG"
				);
				let fee = fee_q32(edge.fee)?;
				let error = Exact::from_f64(edge.fee)?.sub(&Exact::q32(fee as i64)?)?;
				max_error = max_error.max(if error.is_negative() {
					error.neg()
				} else {
					error
				});
				conversion.update((i as u64).to_le_bytes());
				conversion.update((a as u64 + 1).to_le_bytes());
				conversion.update((edge.next as u64).to_le_bytes());
				conversion.update(edge.fee.to_le_bytes());
				conversion.update(fee.to_le_bytes());
				row[a].push(CostEdge {
					next: edge.next,
					fee,
					mass: Interval::probability(edge.mass.lo, edge.mass.hi)?,
				});
			}
			if !row[a].is_empty() {
				expectation(
					&row[a].iter().map(|e| e.mass.clone()).collect::<Vec<_>>(),
					&vec![Interval::zero(); row[a].len()],
				)?;
			}
		}
		edges.push(row);
	}
	ensure!(
		max_error <= Exact::from_f64(2_f64.powi(-33))?,
		"NDU fee conversion error exceeds half one Q32 unit"
	);
	let mut domain: Vec<_> = (0..nodes.len()).map(|i| (i, 0_u64)).collect();
	let mut index: HashMap<_, _> = domain
		.iter()
		.copied()
		.enumerate()
		.map(|(j, k)| (k, j))
		.collect();
	let mut cursor = 0;
	while cursor < domain.len() {
		ensure!(
			Instant::now() < deadline,
			"NDU complete cost closure deadline exceeded"
		);
		let (i, c) = domain[cursor];
		for edge in edges[i].iter().flatten() {
			let cost = c
				.checked_add(edge.fee)
				.context("NDU cumulative cost overflow")?;
			ensure!(
				cost <= 6 * S,
				"NDU cumulative cost exceeds the six-edge domain"
			);
			let key = (edge.next, cost);
			if let std::collections::hash_map::Entry::Vacant(entry) = index.entry(key) {
				ensure!(
					domain.len() < limit,
					"NDU complete augmented-state coverage exceeds fixed budget"
				);
				entry.insert(domain.len());
				domain.push(key);
			}
		}
		cursor += 1;
	}
	let mut order: Vec<_> = (0..domain.len()).collect();
	order.sort_by_key(|j| std::cmp::Reverse((nodes[domain[*j].0].state.tick, *j)));
	let mut baseline = vec![Interval::zero(); domain.len()];
	let mut candidate = baseline.clone();
	let mut joint = baseline.clone();
	for j in order {
		ensure!(
			Instant::now() < deadline,
			"NDU exact policy DP deadline exceeded"
		);
		let (i, c) = domain[j];
		let node = &nodes[i];
		let (old, new) = (node.before_action, node.after_action);
		ensure!(
			old <= 5 && new <= 5,
			"NDU native policy action outside domain"
		);
		if c >= 2 * S {
			// Retain the state and its closure. Only its proved constant utility
			// is evaluated directly; distinct costs have not been merged.
			baseline[j] = Interval::point(Exact::integer(-1));
			candidate[j] = baseline[j].clone();
			continue;
		}
		baseline[j] = if terminal(old) {
			terminal_value(&endpoints[i], old, c)?
		} else {
			selected_value(&index, &edges[i][old - 1], c, &baseline)?
		};
		candidate[j] = if terminal(new) {
			terminal_value(&endpoints[i], new, c)?
		} else {
			selected_value(&index, &edges[i][new - 1], c, &candidate)?
		};
		let independent = candidate[j].sub(&baseline[j])?;
		let coupled = if terminal(old) && terminal(new) {
			terminal_delta(&endpoints[i], old, new, c)?
		} else if old == new {
			selected_value(&index, &edges[i][new - 1], c, &joint)?
		} else {
			independent.clone()
		};
		joint[j] = independent.intersect(&coupled)?;
	}
	let mut canonical: Vec<_> = (0..domain.len()).collect();
	canonical.sort_by_key(|j| domain[*j]);
	let mut all = Counts::default();
	let mut zero = Counts::default();
	let mut witness = None;
	let mut hash = Sha256::new();
	hash.update(b"hepta.ndu-cost-only.augmented-values.v1\0");
	for j in canonical {
		ensure!(
			Instant::now() < deadline,
			"NDU complete value digest deadline exceeded"
		);
		let (i, c) = domain[j];
		all.add(&joint[j]);
		if c == 0 {
			zero.add(&joint[j]);
		}
		hash.update((i as u64).to_le_bytes());
		hash.update(c.to_le_bytes());
		baseline[j].hash(&mut hash);
		candidate[j].hash(&mut hash);
		joint[j].hash(&mut hash);
		if witness.is_none() && joint[j].lo.is_negative() {
			let state: &State = &nodes[i].state;
			witness = Some(
				json!({"native_state_index":i,"cumulative_cost_raw":c,"state":state,
				"state_sha256":super::super::b49::full_key(state).map(|v|super::super::sha(&v))?,
				"baseline_action":nodes[i].before_action,"candidate_action":nodes[i].after_action,
				"baseline_value":baseline[j].report(1),"candidate_value":candidate[j].report(1),
				"joint_delta":joint[j].report(1),"certified_negative":joint[j].hi.is_negative()}),
			);
		}
	}
	let accepted = all.nonnegative == all.total;
	let report = json!({"accepted":accepted,"native_states":nodes.len(),"augmented_states":domain.len(),
		"complete_native_state_cost_closure":true,"zero_cost_states":zero.report(),"all_augmented_states":all.report(),
		"root_cost_only_ndu_gain":joint[0].report(1),"root_baseline_value":baseline[0].report(1),"root_candidate_value":candidate[0].report(1),
		"first_counterexample_or_unresolved":witness,"canonical_augmented_values_sha256":super::super::hex(&hash.finalize()),
		"policy_score_action_words_sha256":super::super::hex(&execution.finalize()),
		"fee_conversion_sha256":super::super::hex(&conversion.finalize()),"maximum_individual_fee_conversion_error":max_error.report(1),
		"all_legal_states_seeded_at_cost_zero":true,"root_only_coverage":false,"different_costs_merged":false,
		"maximum_cumulative_cost_raw":domain.iter().map(|x|x.1).max(),"maximum_augmented_states":limit});
	Ok(Evaluated {
		root: joint[0].clone(),
		accepted,
		native_states: nodes.len(),
		augmented_states: domain.len(),
		report,
	})
}
