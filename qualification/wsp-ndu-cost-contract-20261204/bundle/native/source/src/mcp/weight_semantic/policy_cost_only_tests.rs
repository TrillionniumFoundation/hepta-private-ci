// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Conversion boundaries, complete closure, cancellation and fail-closed checks.

use super::*;
use std::time::Duration;

fn node(tick: usize, old: usize, new: usize, p: f64) -> Node {
	let state: State = serde_json::from_value(json!({"tick":tick,"budget":0,"pending":null,
		"broken":false,"last_symbol":0,"last_reliability":0.5,"history":[],"elapsed":0.,
		"charges":0.,"terminal":false,"submitted":null}))
	.unwrap();
	Node {
		state,
		edges: std::array::from_fn(|_| Vec::new()),
		before_scores: [0.; 6],
		after_scores: [0.; 6],
		before_action: old,
		after_action: new,
		endpoint: p,
		endpoint_band: Band::point(p),
		positive_reward: Band::point(2. * p - 1.),
		audit: None,
		permutation: None,
		permutation_audit: None,
	}
}

#[test]
fn q32_halfway_neighbors_and_endpoints() {
	let unit = 1. / SCALE as f64;
	for (x, expected) in [
		(0., 0),
		(1., SCALE),
		(0.5 * unit, 0),
		(1.5 * unit, 2),
		(2.5 * unit, 2),
	] {
		assert_eq!(fee_q32(x).unwrap(), expected);
	}
	let half = 0.5 * unit;
	assert_eq!(fee_q32(half.next_down()).unwrap(), 0);
	assert_eq!(fee_q32(half.next_up()).unwrap(), 1);
	assert_eq!(fee_q32(f64::from_bits(1)).unwrap(), 0);
	for invalid in [-1., f64::NAN, f64::INFINITY, 1.000000000000001] {
		assert!(fee_q32(invalid).is_err());
	}
}

#[test]
fn complete_closure_includes_unselected_action_and_off_root_state() {
	let mut nodes = vec![
		node(0, 5, 5, 0.75),
		node(1, 5, 5, 0.75),
		node(1, 4, 4, 0.25),
		node(2, 5, 5, 0.75),
	];
	nodes[0].edges[0].push(Edge {
		next: 1,
		fee: 0.25,
		mass: Band::point(1.),
	});
	nodes[2].edges[1].push(Edge {
		next: 3,
		fee: 0.5,
		mass: Band::point(1.),
	});
	let result = evaluate(&nodes, 20, Instant::now() + Duration::from_secs(1)).unwrap();
	assert_eq!(result.total, 6);
	assert!(result.contexts[1].contains_key(&(SCALE / 4)));
	assert!(result.contexts[3].contains_key(&(SCALE / 2)));
	assert!(result
		.contexts
		.iter()
		.flat_map(BTreeMap::values)
		.all(|x| x.delta.lo == 0. && x.delta.hi == 0.));
	assert!(evaluate(&nodes, 5, Instant::now() + Duration::from_secs(1)).is_err());
}

#[test]
fn shared_uncertain_policy_suffix_cancels_without_interval_clamping() {
	let mut nodes = vec![node(0, 1, 1, 0.5), node(1, 5, 5, 0.8), node(1, 4, 4, 0.2)];
	for next in [1, 2] {
		nodes[0].edges[0].push(Edge {
			next,
			fee: 0.125,
			mass: Band::checked(0.49, 0.51).unwrap(),
		});
	}
	nodes[1].endpoint_band = Band::checked(0.79, 0.81).unwrap();
	let result = evaluate(&nodes, 20, Instant::now() + Duration::from_secs(1)).unwrap();
	assert!(result
		.contexts
		.iter()
		.flat_map(BTreeMap::values)
		.all(|x| x.delta.lo == 0. && x.delta.hi == 0.));
	assert!(result.contexts[0][&0].candidate.lo < result.contexts[0][&0].candidate.hi);
}

#[test]
fn clipping_changes_advantage_and_retains_strict_negative_control() {
	let n = node(6, 4, 5, 0.75);
	let old = terminal_at(&n, 4, SCALE).unwrap();
	let new = terminal_at(&n, 5, SCALE).unwrap();
	assert!(old.lo <= -0.75 && old.hi >= -0.75);
	assert!(new.lo <= -0.25 && new.hi >= -0.25);
	let reverse = node(6, 5, 4, 0.75);
	let result = evaluate(&[reverse], 1, Instant::now() + Duration::from_secs(1)).unwrap();
	assert!(result.contexts[0][&0].delta.hi < 0.);
	for action in [0, 4, 5] {
		assert_eq!(
			terminal_coefficients(action, 2 * SCALE).unwrap(),
			(-(SCALE as i64), 0)
		);
	}
}

#[test]
fn malformed_graph_fee_and_deadline_fail_closed() {
	let mut nodes = vec![node(0, 1, 1, 0.5), node(0, 5, 5, 0.5)];
	nodes[0].edges[0].push(Edge {
		next: 1,
		fee: 0.1,
		mass: Band::point(1.),
	});
	assert!(evaluate(&nodes, 10, Instant::now() + Duration::from_secs(1)).is_err());
	nodes[1].state.tick = 1;
	nodes[0].edges[0][0].fee = -0.1;
	assert!(evaluate(&nodes, 10, Instant::now() + Duration::from_secs(1)).is_err());
	nodes[0].edges[0][0].fee = 0.1;
	assert!(evaluate(&nodes, 10, Instant::now()).is_err());
}

#[test]
fn accumulated_cost_at_least_two_saturates_even_before_continuing() {
	let mut nodes = vec![
		node(0, 1, 1, 0.75),
		node(1, 1, 1, 0.75),
		node(2, 1, 5, 0.75),
		node(3, 1, 1, 0.75),
		node(4, 5, 5, 0.75),
	];
	for (i, current) in nodes.iter_mut().enumerate().take(4) {
		current.edges[0].push(Edge {
			next: i + 1,
			fee: 1.,
			mass: Band::point(1.),
		});
	}
	let result = evaluate(&nodes, 32, Instant::now() + Duration::from_secs(1)).unwrap();
	for (index, cost) in [(2, 2 * SCALE), (3, 3 * SCALE), (4, 4 * SCALE)] {
		let values = result.contexts[index][&cost];
		assert_eq!(
			(
				values.baseline.lo,
				values.baseline.hi,
				values.candidate.lo,
				values.candidate.hi,
				values.delta.lo,
				values.delta.hi
			),
			(-1., -1., -1., -1., 0., 0.)
		);
	}
}
