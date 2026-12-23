// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Complete accumulated-cost closure for the finite unit-discount Q32 contract.
//! This module receives only the parent module's internally reconstructed graph.

use super::*;
use std::collections::{BTreeMap, BTreeSet};

#[path = "policy_cost_only_replay.rs"]
mod replay;
pub use replay::{compare_cost_only_normalized, compare_cost_only_reference, NduOutput};

pub const COST_ONLY_NDU_PROFILE: &str = "hepta.joint-renewal.cost-only-q32-policy-delta.v1";
const SCALE: u64 = 1_u64 << 32;
const MAX_COST: u64 = 6 * SCALE;
const MAX_WORLD_CONTEXTS: usize = 65_536;
const MAX_TOTAL_CONTEXTS: usize = 262_144;

#[derive(Clone, Copy, Debug)]
struct Values {
	baseline: Band,
	candidate: Band,
	delta: Band,
}

struct CostEdge {
	next: usize,
	fee: u64,
	mass: Band,
}

struct Evaluated {
	contexts: Vec<BTreeMap<u64, Values>>,
	edges: Vec<[Vec<CostEdge>; 3]>,
	total: usize,
}

/// Exact conversion of a finite represented fee to nearest Q32, ties to even.
fn fee_q32(value: f64) -> Result<u64> {
	ensure!(
		value.is_finite() && (0.0..=1.0).contains(&value),
		"Q32 fee outside [0,1]"
	);
	if value == 0. {
		return Ok(0);
	}
	let bits = value.to_bits();
	let exponent = ((bits >> 52) & 0x7ff) as u32;
	if exponent == 0 {
		return Ok(0);
	}
	let mantissa = (bits & ((1_u64 << 52) - 1)) | (1_u64 << 52);
	let shift = 1043 - exponent;
	if shift > 53 {
		return Ok(0);
	}
	let integer = mantissa >> shift;
	let remainder = mantissa & ((1_u64 << shift) - 1);
	let half = 1_u64 << (shift - 1);
	let round_up = remainder > half || (remainder == half && integer & 1 == 1);
	let result = integer + u64::from(round_up);
	ensure!(result <= SCALE, "Q32 conversion overflow");
	Ok(result)
}

/// Affine terminal utility coefficients in signed Q32, before probability use.
fn terminal_coefficients(action: usize, cost: u64) -> Result<(i64, i64)> {
	ensure!(
		cost <= MAX_COST && terminal(action),
		"cost-only terminal domain"
	);
	let scale = SCALE as i64;
	if cost >= 2 * SCALE {
		return Ok((-scale, 0));
	}
	let cost = cost as i64;
	Ok(match action {
		0 => (-cost.min(scale), 0),
		4 => (scale - cost, cost - 2 * scale),
		5 => (-scale, 2 * scale - cost),
		_ => bail!("cost-only terminal action domain"),
	})
}

fn affine(endpoint: Band, intercept: i64, slope: i64) -> Result<Band> {
	// These integers have magnitude <= 4*2^32, hence conversion and division
	// by 2^32 are exact binary64 operations, including coefficient differences.
	let linear = endpoint.scale(slope.unsigned_abs() as f64 / SCALE as f64)?;
	let linear = if slope < 0 { linear.neg() } else { linear };
	Band::point(intercept as f64 / SCALE as f64).add(linear)
}

fn terminal_at(node: &Node, action: usize, cost: u64) -> Result<Band> {
	let (intercept, slope) = terminal_coefficients(action, cost)?;
	affine(node.endpoint_band, intercept, slope)
}

fn convert_edges(nodes: &[Node]) -> Result<Vec<[Vec<CostEdge>; 3]>> {
	let mut result = Vec::with_capacity(nodes.len());
	for node in nodes {
		ensure!(node.state.tick <= 6, "cost-only deadline domain");
		let mut groups: [Vec<CostEdge>; 3] = std::array::from_fn(|_| Vec::new());
		for (group, source) in groups.iter_mut().zip(&node.edges) {
			let mut mass = Band::point(0.);
			for edge in source {
				ensure!(
					edge.next < nodes.len() && nodes[edge.next].state.tick > node.state.tick,
					"cost graph must strictly advance native tick"
				);
				ensure!(
					edge.mass.lo >= 0. && edge.mass.hi <= 1.,
					"cost edge probability domain"
				);
				mass = mass.add(edge.mass)?;
				group.push(CostEdge {
					next: edge.next,
					fee: fee_q32(edge.fee)?,
					mass: edge.mass,
				});
			}
			ensure!(
				source.is_empty() || (mass.lo <= 1. && mass.hi >= 1.),
				"normalized cost edge law excludes total mass one"
			);
		}
		ensure!(
			node.endpoint_band.lo >= 0. && node.endpoint_band.hi <= 1.,
			"cost endpoint domain"
		);
		result.push(groups);
	}
	Ok(result)
}

fn closure(
	nodes: &[Node],
	edges: &[[Vec<CostEdge>; 3]],
	order: &[usize],
	cap: usize,
	deadline: Instant,
) -> Result<(Vec<BTreeSet<u64>>, usize)> {
	ensure!(
		!nodes.is_empty() && nodes.len() <= cap,
		"initial cost-context cap"
	);
	let mut domain: Vec<BTreeSet<u64>> = nodes.iter().map(|_| BTreeSet::from([0])).collect();
	let mut total = nodes.len();
	for &index in order {
		let costs: Vec<_> = domain[index].iter().copied().collect();
		for cost in costs {
			ensure!(Instant::now() < deadline, "cost closure deadline");
			for edge in edges[index].iter().flatten() {
				let next_cost = cost
					.checked_add(edge.fee)
					.context("Q32 path addition overflow")?;
				ensure!(next_cost <= MAX_COST, "cost path exceeds six unit fees");
				if domain[edge.next].insert(next_cost) {
					total = total
						.checked_add(1)
						.context("cost-context count overflow")?;
					ensure!(total <= cap, "complete cost-context cap exceeded");
				}
			}
		}
	}
	Ok((domain, total))
}

fn continuation(
	edges: &[CostEdge],
	cost: u64,
	values: &[BTreeMap<u64, Values>],
	field: fn(&Values) -> Band,
) -> Result<Band> {
	ensure!(
		!edges.is_empty(),
		"selected continuation has no native edges"
	);
	let mut result = Band::point(0.);
	for edge in edges {
		let next_cost = cost
			.checked_add(edge.fee)
			.context("Q32 continuation overflow")?;
		let child = values[edge.next]
			.get(&next_cost)
			.context("incomplete cost closure or order")?;
		result = result.add(field(child).multiply(edge.mass)?)?;
	}
	Ok(result)
}

fn policy_value(
	node: &Node,
	edges: &[Vec<CostEdge>; 3],
	action: usize,
	cost: u64,
	values: &[BTreeMap<u64, Values>],
	field: fn(&Values) -> Band,
) -> Result<Band> {
	let result = if cost >= 2 * SCALE {
		Band::point(-1.)
	} else if terminal(action) {
		terminal_at(node, action, cost)?
	} else {
		ensure!((1..=3).contains(&action), "cost continuation action domain");
		continuation(&edges[action - 1], cost, values, field)?
	};
	// Exact normalized probabilities and bounded terminal utility justify this
	// value-range intersection; no nonnegative clamp is applied to differences.
	result.intersect(Band::checked(-1., 1.)?)
}

fn baseline(values: &Values) -> Band {
	values.baseline
}
fn candidate(values: &Values) -> Band {
	values.candidate
}
fn difference(values: &Values) -> Band {
	values.delta
}

fn evaluate(nodes: &[Node], cap: usize, deadline: Instant) -> Result<Evaluated> {
	let edges = convert_edges(nodes)?;
	let mut order: Vec<_> = (0..nodes.len()).collect();
	order.sort_by_key(|index| (nodes[*index].state.tick, *index));
	let (domain, total) = closure(nodes, &edges, &order, cap, deadline)?;
	let mut values = vec![BTreeMap::new(); nodes.len()];
	for &index in order.iter().rev() {
		let node = &nodes[index];
		let (old, new) = (node.before_action, node.after_action);
		for &cost in &domain[index] {
			ensure!(Instant::now() < deadline, "cost policy evaluation deadline");
			let baseline = policy_value(node, &edges[index], old, cost, &values, baseline)?;
			let candidate = policy_value(node, &edges[index], new, cost, &values, candidate)?;
			let independent = candidate.sub(baseline)?;
			let coupled = if cost >= 2 * SCALE || (old == new && terminal(old)) {
				Band::point(0.)
			} else if terminal(old) && terminal(new) {
				let (old_b, old_s) = terminal_coefficients(old, cost)?;
				let (new_b, new_s) = terminal_coefficients(new, cost)?;
				affine(node.endpoint_band, new_b - old_b, new_s - old_s)?
			} else if old == new {
				continuation(&edges[index][old - 1], cost, &values, difference)?
			} else {
				independent
			};
			let delta = independent.intersect(coupled)?;
			values[index].insert(
				cost,
				Values {
					baseline,
					candidate,
					delta,
				},
			);
		}
	}
	Ok(Evaluated {
		contexts: values,
		edges,
		total,
	})
}

#[cfg(test)]
#[path = "policy_cost_only_tests.rs"]
mod tests;
