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
	law::{probabilities, Partition, MARKERS},
	model::{digest, Logits},
	panel::Panel,
	pwl::{Compiled, Objective},
	replay::{self, Policy},
};
use serde::Deserialize;
use serde_json::{json, Value};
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
		let mut roundtrip_max = 0f64;
		for (p, z) in prob.iter().zip(&logits) {
			for (a, b) in p.iter().zip(probabilities(*z)) {
				roundtrip_max = roundtrip_max.max((a - b).abs());
			}
		}
		for objective in [
			Objective::PreclippedCashInstant,
			Objective::RawCashBeforeOuterClip,
		] {
			let mut part = Partition::from_scores(&panel, &logits, "probability_operator")?;
			let mut direct = vec![4; part.cells.len()];
			for (i, record) in panel.meta.records.iter().enumerate() {
				direct[record.slot] = 2 * usize::from(direction[i] > threshold)
					+ usize::from(panel.spread(i) > part.spread);
			}
			let differences = direct
				.iter()
				.zip(&part.cells)
				.filter(|(a, b)| a != b)
				.count();
			// The actual operator supplies q, so use its direct marker arithmetic.
			// Record numerical log-softmax routing differences separately.
			part.cells = direct;
			part.threshold = threshold;
			part.objective = objective;
			let law = part.law(&panel)?;
			let law_sha = digest(&serde_json::to_vec(&law)?);
			let mut compiled = Compiled::compile_contract(law, 0.1, objective)?;
			compiled.initial_counts = part.initial_counts(&panel);
			let weights_sha = digest(&serde_json::to_vec(&compiled.model_json())?);
			let mut phases = BTreeMap::new();
			for phase in ["B", "C", "F", "F_later"] {
				let replay =
					replay::replay(&panel, &part, Policy::Compiled(&compiled, false), phase)?;
				phases.insert(phase, replay.summary());
			}
			let residual = replay::counterfactual(&panel, &part, &compiled, "F")?;
			let groups = residual["daily_state_action"]
				.as_array()
				.context("counterfactual groups")?;
			let mut known = 0u64;
			let mut total = 0u64;
			let mut lower = 0.;
			let mut upper = 0.;
			let mut known_residual = 0.;
			for g in groups {
				known += g["known"].as_u64().context("known count")?;
				total += g["n"].as_u64().context("total count")?;
				lower += g["residual_low_sum"].as_f64().context("lower")?;
				upper += g["residual_high_sum"].as_f64().context("upper")?;
				known_residual += g["known_residual_sum"].as_f64().context("known residual")?;
			}
			summaries.push(json!({"model":name,"objective":objective,"partition":part.summary(),"probability_log_softmax_max_abs":roundtrip_max,"log_softmax_partition_differences":differences,
                "actual_partition":"direct supplied q marker arithmetic, B median; no conversion required in deployed operator",
                "law_sha256":law_sha,"compiled_weights_sha256":weights_sha,"evaluations":phases,
                "F_counterfactual":{"groups":groups.len(),"known":known,"total":total,"residual_low_sum":lower,"residual_high_sum":upper,"known_residual_sum":known_residual,"selection_used":false}}));
		}
	}
	// Fixed drift/unconditional controls retain the original native implementation.
	let original = &input.models["original_raw"];
	let logits = original.iter().map(|p| p.map(f64::ln)).collect::<Vec<_>>();
	for kind in ["drift", "unconditional"] {
		for objective in [
			Objective::PreclippedCashInstant,
			Objective::RawCashBeforeOuterClip,
		] {
			let mut part = Partition::from_scores(&panel, &logits, kind)?;
			part.objective = objective;
			let mut compiled = Compiled::compile_contract(part.law(&panel)?, 0.1, objective)?;
			compiled.initial_counts = part.initial_counts(&panel);
			let mut phases = BTreeMap::new();
			for phase in ["B", "C", "F", "F_later"] {
				phases.insert(
					phase,
					replay::replay(&panel, &part, Policy::Compiled(&compiled, false), phase)?
						.summary(),
				);
			}
			summaries.push(
				json!({"model":kind,"objective":objective,"partition":part.summary(),"evaluations":phases}),
			);
		}
	}
	let result: Value = json!({"schema":"hepta.wsp.transport-native-replay.v1","complete":true,
        "implementation_sha256":hepta_weight_neuron::implementation_sha256(),"panel_sha256":r.packet_sha256,
        "probabilities_sha256":r.probabilities_sha256,"private_outputs_sha256":input.private_outputs_sha256,
        "source_classification_result_sha256":r.result_sha256,"source_runtime_commit":"6172ae83979017cc1513d21006acb738bdfd9f52",
        "source_adapter_mutation":false,"existing_31_plus_2_menu_modified":false,"production_eligible":false,
        "new_selection_performed":false,"fixed_operators":14,"fixed_controls":2,"objectives":2,
        "B_law_fit_only":true,"C_F_is_reused_history":true,"results":summaries,"seconds":started.elapsed().as_secs_f64()});
	fs::write(&r.output, serde_json::to_vec_pretty(&result)?)?;
	println!(
		"{}",
		json!({"output":r.output,"sha256":digest(&fs::read(&r.output)?),"seconds":started.elapsed().as_secs_f64()})
	);
	Ok(())
}
