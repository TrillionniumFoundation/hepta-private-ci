// Copyright 2026 Muvon Un Limited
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

//! Separate fixed-operator research replay against the pinned native02 law.
//! No source adapter, existing candidate menu or production pointer is mutated.
use anyhow::{ensure, Context, Result};
use hepta_weight_neuron::{
	law::{Partition, MARKERS},
	model::{digest, Logits},
	panel::Panel,
	pwl::{Atom, Compiled, Law, Objective, CELLS, K, T},
	replay::{self, Policy},
};
use serde::Deserialize;
use serde_json::json;
use std::{collections::BTreeMap, fs, io::Read, path::PathBuf, time::Instant};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
	packet: PathBuf,
	packet_sha256: String,
	probabilities: PathBuf,
	probabilities_sha256: String,
	result_sha256: String,
	output: PathBuf,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Inputs {
	schema: String,
	result_sha256: String,
	private_outputs_sha256: String,
	ix: Vec<usize>,
	models: BTreeMap<String, Vec<Logits>>,
}
fn median(mut x: Vec<f64>) -> f64 {
	x.sort_by(f64::total_cmp);
	let n = x.len();
	if n.is_multiple_of(2) {
		0.5 * (x[n / 2 - 1] + x[n / 2])
	} else {
		x[n / 2]
	}
}
fn main() -> Result<()> {
	let started = Instant::now();
	let mut text = String::new();
	std::io::stdin().take(16385).read_to_string(&mut text)?;
	ensure!(text.len() <= 16384, "request size");
	let r: Request = serde_json::from_str(&text)?;
	ensure!(!r.output.exists(), "output must be absent");
	let packet = fs::read(&r.packet)?;
	let panel = Panel::parse(&packet, &r.packet_sha256)?;
	let bytes = fs::read(&r.probabilities)?;
	ensure!(
		bytes.len() <= 4 * 1024 * 1024 && digest(&bytes) == r.probabilities_sha256,
		"probability file identity"
	);
	let input: Inputs = serde_json::from_slice(&bytes)?;
	ensure!(
		input.schema == "hepta.wsp.transport-probabilities.private.v1"
			&& input.result_sha256 == r.result_sha256,
		"result identity"
	);
	ensure!(
		panel.meta.settled_sha256
			== "0f24be9610e2a9d1874c5edccb56dfae4341274d631a7d6566885c47d9773f25",
		"label population"
	);
	let slots = panel
		.meta
		.records
		.iter()
		.map(|x| x.slot)
		.collect::<Vec<_>>();
	ensure!(
		slots == input.ix && slots.len() == 935,
		"row identity and order"
	);
	let mut names = vec![
		"B_Laplace1_prior".to_string(),
		"B_Jeffreys05_prior".to_string(),
	];
	for model in ["original", "direct_m4_r128", "CE_r128", "fullprice"] {
		for kind in ["transport", "scalar", "raw"] {
			names.push(format!("{model}_{kind}"));
		}
	}
	names.sort();
	ensure!(
		input.models.keys().cloned().collect::<Vec<_>>() == names,
		"fixed model menu"
	);
	let b = panel
		.meta
		.records
		.iter()
		.enumerate()
		.filter(|(_, x)| panel.meta.hours[x.slot / 4].phase == "B")
		.map(|(i, _)| i)
		.collect::<Vec<_>>();
	ensure!(b.len() == 224, "B input threshold population");

	let mut summaries = Vec::new();
	for (name, prob) in &input.models {
		ensure!(
			prob.len() == 935
				&& prob
					.iter()
					.all(|p| p.iter().all(|v| v.is_finite() && *v >= 0.)
						&& (p.iter().sum::<f64>() - 1.).abs() < 1e-12),
			"probability simplex"
		);
		let logits = prob.iter().map(|p| p.map(f64::ln)).collect::<Vec<_>>();
		let direction = prob
			.iter()
			.map(|p| p.iter().zip(MARKERS).map(|(v, m)| v * m).sum::<f64>())
			.collect::<Vec<_>>();
		let threshold = median(b.iter().map(|i| direction[*i]).collect());
		for objective in [
			Objective::PreclippedCashInstant,
			Objective::RawCashBeforeOuterClip,
		] {
			let mut part = Partition::from_scores(&panel, &logits, "probability_operator")?;
			part.objective = objective;
			part.threshold = threshold;
			for (i, record) in panel.meta.records.iter().enumerate() {
				part.cells[record.slot] = 2 * usize::from(direction[i] > threshold)
					+ usize::from(panel.spread(i) > part.spread);
			}
			let law = part.law(&panel)?;
			let baseline = Compiled::compile_contract(law.clone(), 0.1, objective)?;
			let mut cells = Vec::new();
			for (t, level) in law.iter().enumerate() {
				for (c, row) in level.iter().enumerate() {
					let known = row.iter().filter(|a| !a.gap).map(|a| a.p).sum::<f64>();
					let known_value = [1., -1.].map(|side| {
						row.iter()
							.filter(|a| !a.gap)
							.map(|a| a.p * (side * a.gross - a.cost - 0.1).clamp(-K, K))
							.sum::<f64>()
					});
					cells.push(json!({"t":t,"cell":c,"forced_wait":c==4,"atoms":row.len(),"known_mass":known,"gap_mass":1.-known,
                        "known_instant_contributions_call_put":known_value,"conservative_gap_contribution":-K*(1.-known),
                        "first_q_wait_call_put":baseline.first[t][c],"model_value":baseline.values[t][c],
                        "first_action":baseline.action(t,c,None,false)}));
				}
			}
			let mut complete = law.clone();
			let mut valid = true;
			let mut removed_atoms = 0usize;
			for level in &mut complete {
				for (c, row) in level.iter_mut().enumerate() {
					if c == 4 {
						continue;
					}
					let denominator = row[0].denominator;
					ensure!(
						row.iter().all(|a| a.denominator == denominator),
						"common row denominator"
					);
					let before = row.len();
					row.retain(|a| !a.gap);
					removed_atoms += before - row.len();
					if row.is_empty() {
						valid = false;
						continue;
					}
					let total = row.iter().map(|a| a.numerator).sum::<u64>();
					for a in row {
						a.denominator = total;
						a.p = a.numerator as f64 / total as f64;
					}
				}
			}
			let complete_case = if valid {
				let mut m = Compiled::compile_contract(complete, 0.1, objective)?;
				m.initial_counts = part.initial_counts(&panel);
				let mut evaluations = BTreeMap::new();
				for phase in ["B", "C", "F", "F_later"] {
					let mut value =
						replay::replay(&panel, &part, Policy::Compiled(&m, false), phase)?
							.summary();
					for s in value["scenarios"].as_array_mut().context("scenario list")? {
						s.as_object_mut()
							.context("scenario object")?
							.remove("daily");
					}
					evaluations.insert(phase, value);
				}
				json!({"available":true,"removed_atoms":removed_atoms,"selection_bias":"Conditions on observed future settlement; not an admissible missing-data repair or adopted policy.","first_q":m.first,"evaluations":evaluations})
			} else {
				json!({"available":false,"reason":"Some actionable B cell has no observed settlement."})
			};
			summaries.push(json!({"model":name,"objective":objective,"actual_B_law_cells":cells,"complete_case_diagnostic":complete_case}));
		}
	}
	let logits = input.models["original_raw"]
		.iter()
		.map(|p| p.map(f64::ln))
		.collect::<Vec<_>>();
	let mut control_results = Vec::new();
	for objective in [
		Objective::PreclippedCashInstant,
		Objective::RawCashBeforeOuterClip,
	] {
		let mut part = Partition::from_scores(&panel, &logits, "unconditional")?;
		part.objective = objective;
		for side in [1i8, -1i8] {
			let law: Law = (0..T)
				.map(|_| {
					(0..CELLS)
						.map(|_| {
							vec![Atom {
								p: 1.,
								numerator: 1,
								denominator: 1,
								gross: 2. * f64::from(side),
								cost: 0.1,
								gap: false,
								next: 0,
							}]
						})
						.collect()
				})
				.collect();
			let synthetic = Compiled::compile_contract(law, 0.1, objective)?;
			ensure!(
				synthetic.action(0, 0, None, false) == side,
				"positive synthetic edge must act"
			);
			ensure!(
				synthetic.first[0][0][if side == 1 { 1 } else { 2 }] > synthetic.first[0][0][0],
				"positive model advantage"
			);
			for name in ["fixed_side", "synthetic_known_edge"] {
				let mut phases = BTreeMap::new();
				for phase in ["B", "C", "F", "F_later"] {
					let mut value =
						replay::replay(&panel, &part, policy_for(name, side, &synthetic), phase)?
							.summary();
					let scenarios = value["scenarios"]
						.as_array_mut()
						.context("control scenarios")?;
					ensure!(
						scenarios.iter().all(|s| s["calls"].as_u64().unwrap_or(0)
							+ s["puts"].as_u64().unwrap_or(0)
							> 0),
						"control replay must record nonzero actions"
					);
					for s in scenarios {
						s.as_object_mut()
							.context("scenario object")?
							.remove("daily");
					}
					phases.insert(phase, value);
				}
				control_results.push(json!({"name":name,"side":side,"objective":objective,"synthetic_law_is_actual_market":false,"synthetic_model_first_q":synthetic.first[0][0],"evaluations":phases}));
			}
		}
	}
	let report = json!({"schema":"hepta.wsp.transport-law-diagnostic.v1","complete":true,"production_eligible":false,"new_model_selection":false,
        "predeclared_recipe":"Diagnostic after all-wait result. Separate known contributions, conservative gap penalty; complete-case renormalization and synthetic known-edge/fixed-side controls. All results reported.",
        "source_runtime_commit":"6172ae83979017cc1513d21006acb738bdfd9f52","panel_sha256":r.packet_sha256,"probabilities_sha256":r.probabilities_sha256,
        "source_classification_result_sha256":r.result_sha256,"private_outputs_sha256":input.private_outputs_sha256,"law_reports":summaries,"nonzero_controls":control_results,
        "seconds":started.elapsed().as_secs_f64()});
	fs::write(&r.output, serde_json::to_vec_pretty(&report)?)?;
	println!(
		"{}",
		json!({"sha256":digest(&fs::read(&r.output)?),"output":r.output})
	);
	Ok(())
}
fn policy_for<'a>(name: &str, side: i8, compiled: &'a Compiled) -> Policy<'a> {
	if name == "fixed_side" {
		Policy::Fixed(side)
	} else {
		Policy::Compiled(compiled, false)
	}
}
