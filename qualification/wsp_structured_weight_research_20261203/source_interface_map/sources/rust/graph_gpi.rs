// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

//! Exact sufficient GPI action sets from two internally evaluated policies.
//! No caller values, shared-head realizability, or candidate acceptance.
use super::{ExactValue, Graph, TERMINAL_ACTIONS};
use crate::{Error, Result};
use std::cmp::Ordering;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct GpiWork {
	pub policy_evaluations: usize,
	pub policy_selected_action_rows: usize,
	pub policy_selected_edge_terms: usize,
	pub safe_action_rows: usize,
	pub safe_edge_terms: usize,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum GpiPolicySource {
	Baseline,
	Component,
}
#[derive(Clone, Debug)]
pub struct GpiCompilation {
	pub baseline_values: Vec<ExactValue>,
	pub component_values: Vec<ExactValue>,
	pub floor_values: Vec<ExactValue>,
	pub action_values: Vec<[Option<ExactValue>; 6]>,
	pub safe_masks: Vec<u8>,
	pub teacher_actions: Vec<u8>,
	pub teacher_sources: Vec<GpiPolicySource>,
	pub work: GpiWork,
}
impl Graph {
	/// The common floor is max(V_baseline,V_component). Safe means Q_floor>=floor.
	/// Value ties choose the component witness; neural score ties are a separate
	/// source-bound adapter obligation. All graph states remain in the result.
	pub fn compile_gpi(
		&self,
		baseline_policy: &[u8],
		component_policy: &[u8],
	) -> Result<GpiCompilation> {
		self.validate_actions(baseline_policy)?;
		self.validate_actions(component_policy)?;
		let baseline_values = self.evaluate(baseline_policy)?;
		let component_values = self.evaluate(component_policy)?;
		let n = self.nodes.len();
		let mut floor_values = Vec::with_capacity(n);
		let mut teacher_actions = Vec::with_capacity(n);
		let mut teacher_sources = Vec::with_capacity(n);
		for index in 0..n {
			if baseline_values[index].scale != component_values[index].scale {
				return Err(Error::Invalid("GPI same-state exact scale"));
			}
			match component_values[index]
				.integer
				.cmp(&baseline_values[index].integer)
			{
				Ordering::Less => {
					floor_values.push(baseline_values[index].clone());
					teacher_actions.push(baseline_policy[index]);
					teacher_sources.push(GpiPolicySource::Baseline);
				}
				Ordering::Equal | Ordering::Greater => {
					floor_values.push(component_values[index].clone());
					teacher_actions.push(component_policy[index]);
					teacher_sources.push(GpiPolicySource::Component);
				}
			}
		}
		let mut work = GpiWork {
			policy_evaluations: 2,
			policy_selected_action_rows: 2 * n,
			policy_selected_edge_terms: 0,
			safe_action_rows: 0,
			safe_edge_terms: 0,
		};
		for policy in [baseline_policy, component_policy] {
			for (index, &action) in policy.iter().enumerate() {
				if !TERMINAL_ACTIONS.contains(&usize::from(action)) {
					work.policy_selected_edge_terms +=
						self.nodes[index].edges[usize::from(action) - 1].len();
				}
			}
		}
		let mut action_values = Vec::with_capacity(n);
		let mut safe_masks = Vec::with_capacity(n);
		for index in 0..n {
			let mut row = std::array::from_fn(|_| None);
			let mut mask = 0u8;
			for (action, slot) in row.iter_mut().enumerate() {
				if self.nodes[index].mask & (1 << action) == 0 {
					continue;
				}
				let value = self.action_integer(index, action, &floor_values)?;
				work.safe_action_rows += 1;
				if !TERMINAL_ACTIONS.contains(&action) {
					work.safe_edge_terms += self.nodes[index].edges[action - 1].len();
				}
				if value >= floor_values[index].integer {
					mask |= 1 << action;
				}
				*slot = Some(ExactValue {
					integer: value,
					scale: floor_values[index].scale,
				});
			}
			if mask == 0 || mask & (1 << teacher_actions[index]) == 0 {
				// Nonnegative edges guarantee this witness. Failure is an
				// arithmetic invariant error, not neural-family infeasibility.
				return Err(Error::Invalid("GPI winning-policy witness missing"));
			}
			action_values.push(row);
			safe_masks.push(mask);
		}
		Ok(GpiCompilation {
			baseline_values,
			component_values,
			floor_values,
			action_values,
			safe_masks,
			teacher_actions,
			teacher_sources,
			work,
		})
	}
}

#[cfg(test)]
#[path = "graph_gpi_tests.rs"]
mod graph_gpi_tests;
