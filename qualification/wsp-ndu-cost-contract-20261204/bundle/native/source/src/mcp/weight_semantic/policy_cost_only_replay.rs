// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Source-bound cohort aggregation and optional complete cost-context evidence.

use super::*;

/// Whether to retain complete context rows after the same acceptance calculation.
#[derive(Clone, Copy)]
pub enum NduOutput {
	Summary,
	Audit,
}

struct Budget {
	states: usize,
	contexts: usize,
}

fn counts<'a>(values: impl Iterator<Item = &'a Values>) -> Value {
	let mut total = 0;
	let mut positive = 0;
	let mut zero = 0;
	let mut negative = 0;
	let mut unresolved = 0;
	let mut nonnegative = 0;
	for value in values {
		total += 1;
		let band = value.delta;
		nonnegative += usize::from(band.lo >= 0.);
		if band.lo > 0. {
			positive += 1;
		} else if band.lo == 0. && band.hi == 0. {
			zero += 1;
		} else if band.hi < 0. {
			negative += 1;
		} else if band.lo < 0. {
			unresolved += 1;
		}
	}
	json!({"total":total,"strict_positive":positive,"exact_zero":zero,
		"strict_negative":negative,"indeterminate":unresolved,"nonnegative":nonnegative,
		"all_nonnegative":nonnegative==total})
}

fn world(
	program: &Program,
	reference: Option<&ReferenceLaw>,
	public_json: &str,
	pin: &str,
	budget: Budget,
	deadline: Instant,
	output: NduOutput,
) -> Result<Value> {
	ensure!(
		public_json.len() <= 16 * 1024 && sha(public_json.as_bytes()) == pin,
		"cost-only public schedule identity or length"
	);
	let public: Public = serde_json::from_str(public_json).context("cost-only public schema")?;
	let id = public.id.clone();
	let (nodes, law) = nodes(
		program,
		public.clone(),
		deadline,
		budget.states,
		true,
		reference,
		AuditRetention::Omit,
	)?;
	let evaluated = evaluate(&nodes, budget.contexts.min(MAX_WORLD_CONTEXTS), deadline)?;
	let root = evaluated.contexts[0]
		.get(&0)
		.context("missing cost-zero root")?;
	let all = counts(evaluated.contexts.iter().flat_map(BTreeMap::values));
	let zero = counts(evaluated.contexts.iter().filter_map(|row| row.get(&0)));
	let mut result = json!({"world_id":id,"public_sha256":pin,
		"native_states":nodes.len(),"augmented_contexts":evaluated.total,
		"complete_legal_cost_closure":true,"root_gain":root.delta,
		"baseline_root_value":root.baseline,"candidate_root_value":root.candidate,
		"all_contexts":all,"zero_cost_states":zero,"evaluated_law":law,
		"accepted":all["all_nonnegative"],
		"environment_graph_sha256":reference_graph_sha256(&nodes)?});
	if matches!(output, NduOutput::Audit) {
		let mut rows = Vec::with_capacity(nodes.len());
		for (index, node) in nodes.iter().enumerate() {
			let key = b49::full_key(&node.state)?;
			let mut branches = Vec::new();
			for (action, (raw_edges, cost_edges)) in
				node.edges.iter().zip(&evaluated.edges[index]).enumerate()
			{
				for (edge, cost_edge) in raw_edges.iter().zip(cost_edges) {
					branches.push(
						json!({"action":action+1,"next_native_state_index":edge.next,
						"probability_f64_le_hex":words(&[edge.mass.lo,edge.mass.hi]),
						"fee_f64_le_hex":words(&[edge.fee]),"fee_q32":cost_edge.fee}),
					);
				}
			}
			let context_rows: Vec<_> = evaluated.contexts[index]
				.iter()
				.map(|(cost, value)| {
					json!({"cost_q32":cost,"baseline":value.baseline,
					"candidate":value.candidate,"delta":value.delta})
				})
				.collect();
			rows.push(json!({"native_state_index":index,"state":node.state,
				"state_key_hex":hex(&key),"state_sha256":sha(&key),"legal":legal(&public,&node.state),
				"baseline_action":node.before_action,"candidate_action":node.after_action,
				"baseline_scores_f64_le_hex":words(&node.before_scores),
				"candidate_scores_f64_le_hex":words(&node.after_scores),
				"endpoint_f64_le_hex":words(&[node.endpoint_band.lo,node.endpoint_band.hi]),
				"branches":branches,"contexts":context_rows}));
		}
		result["rows"] = json!(rows);
	}
	Ok(result)
}

fn compare(
	program: &Program,
	reference: Option<&ReferenceLaw>,
	worlds: &[(String, String)],
	edit_cost: f64,
	minimum_gain: f64,
	deadline: Instant,
	output: NduOutput,
) -> Result<Value> {
	ensure!(
		matches!(program.candidate, Candidate::Network(_)),
		"cost-only network program required"
	);
	ensure!(
		!worlds.is_empty() && worlds.len() <= 128,
		"cost-only cohort size"
	);
	ensure!(
		edit_cost.is_finite() && edit_cost >= 0. && minimum_gain.is_finite() && minimum_gain >= 0.,
		"cost-only nonnegative value thresholds"
	);
	let mut seen = HashSet::new();
	let mut states = 0;
	let mut contexts = 0;
	let mut root_sum = Band::point(0.);
	let mut rows = Vec::new();
	for (public, pin) in worlds {
		ensure!(seen.insert(pin), "duplicate cost-only public schedule");
		let budget = Budget {
			states: b49::MAX_TOTAL_STATES - states,
			contexts: MAX_TOTAL_CONTEXTS - contexts,
		};
		let row = world(program, reference, public, pin, budget, deadline, output)?;
		states += row["native_states"]
			.as_u64()
			.context("native state count")? as usize;
		contexts += row["augmented_contexts"]
			.as_u64()
			.context("native context count")? as usize;
		root_sum = root_sum.add(Band::checked(
			row["root_gain"]["lo"].as_f64().context("root lower")?,
			row["root_gain"]["hi"].as_f64().context("root upper")?,
		)?)?;
		rows.push(row);
	}
	let gross = root_sum.divide(worlds.len() as f64)?;
	let net = gross.sub(Band::point(edit_cost))?;
	let retention = rows.iter().all(|row| row["accepted"] == true);
	let accepted = retention && net.lo > minimum_gain;
	let mut result = json!({"schema":"hepta.cost-only-q32-complete-policy-quality.v1",
		"profile":COST_ONLY_NDU_PROFILE,"accepted":accepted,
		"verdict":if !retention {"NDU_RETENTION_NOT_QUALIFIED"} else if accepted {"FINITE_NDU_VALUE_GAIN_QUALIFIED"} else {"NO_STRICT_NDU_VALUE_GAIN"},
		"complete_requested_cohort_evaluated":true,"worlds_requested":worlds.len(),"worlds_checked":rows.len(),
		"native_states":states,"augmented_contexts":contexts,"all_context_noninferiority":retention,
		"uniform_cohort_mean_gross_gain":gross,"declared_edit_cost":edit_cost,
		"uniform_cohort_mean_net_gain":net,"minimum_net_gain":minimum_gain,
		"fee_law":"each nonnegative represented F64 fee independently rounded to unsigned Q32, ties to even",
		"utility_law":"max(-1, terminal_reward - cumulative_Q32_cost / 2^32); terminal_reward in {-1,0,1}",
		"discount":1,"domain":"closure of every complete native state at cost zero under every legal continuation",
		"general_ndu_claimed":false,"external_environment_authenticated":false,"market_noninferiority":false,
		"compute_cost_independently_calibrated":false,"worlds":rows});
	if reference.is_some() {
		ReferenceLaw::label(&mut result);
		result["profile"] = json!(COST_ONLY_NDU_PROFILE);
		result["environment_law"] = json!("fixed_reference");
	} else {
		result["environment_law"] = json!("stored_normalized");
	}
	Ok(result)
}

/// Compare the complete Q32 domain under the unchanged learned normalized law.
pub fn compare_cost_only_normalized(
	program: &Program,
	worlds: &[(String, String)],
	edit_cost: f64,
	minimum_gain: f64,
	deadline: Instant,
	output: NduOutput,
) -> Result<Value> {
	compare(
		program,
		None,
		worlds,
		edit_cost,
		minimum_gain,
		deadline,
		output,
	)
}

/// Compare the complete Q32 domain under the independently pinned reference law.
pub fn compare_cost_only_reference(
	program: &Program,
	reference: &ReferenceLaw,
	worlds: &[(String, String)],
	edit_cost: f64,
	minimum_gain: f64,
	deadline: Instant,
	output: NduOutput,
) -> Result<Value> {
	compare(
		program,
		Some(reference),
		worlds,
		edit_cost,
		minimum_gain,
		deadline,
		output,
	)
}
