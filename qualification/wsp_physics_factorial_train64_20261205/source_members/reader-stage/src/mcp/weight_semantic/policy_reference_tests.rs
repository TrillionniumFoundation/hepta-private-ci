// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Separation, law identity and complete-state rejection regressions.

use super::super::policy;
use super::*;

const PACKET: &str = include_str!(
	"../../../qualification/fit53-fixed-reference-20261204/ENVIRONMENT_REFERENCE.json"
);

fn deadline() -> Instant {
	Instant::now() + Duration::from_secs(30)
}

fn reference() -> ReferenceLaw {
	ReferenceLaw::admit(PACKET, PACKET_SHA256).unwrap()
}

fn public(id: &str) -> Value {
	json!({"schema":TASK,"id":id,"deadline":6,"target_tick":6,"initial_budget":3,
		"duration":vec![0.25;6],"drive":vec![1;6],"reliability":vec![0.65;6],
		"read_price":vec![0.03;6],"read_delay":[1,2,1,2,1,2],
		"latency_price":0.025,"repair_price":0.03,"failure_probability":0.08,
		"prior_distance":0.375,"packets":vec!["unused";6],"packet_sha256":vec!["0".repeat(64);6]})
}

fn worlds() -> Vec<(String, String)> {
	["fixture-a", "fixture-b"]
		.into_iter()
		.map(|id| {
			let raw = serde_json::to_string(&public(id)).unwrap();
			let pin = sha(raw.as_bytes());
			(raw, pin)
		})
		.collect()
}

fn model() -> Value {
	let packet: Value = serde_json::from_str(PACKET).unwrap();
	let mut model = json!({"schema":"joint-policy-v1","family":"renewal","fit":53,
		"public_dimensions":43,"head_dimensions":[85,48,4],"n_grid":31,
		"coordinates":packet["coordinates"],"confusion":packet["confusion"],
		"network":{"w1":vec![vec![0.;85];48],"b1":vec![0.;48],
			"w2":vec![vec![0.;48];4],"b2":vec![0.;4]},
		"core":{"kind":"full_distribution_ctmc","tables":packet["tables"],
			"generators":null,"raw":null,"physical":null,"optimizer_constraint":null},
		"target":TARGET,"bank_semantics":BANK,"nominal_raw":null,"parameter_count":0});
	model["network"]["w1"][0][83] = json!(1.);
	model["network"]["w2"][3][0] = json!(1.);
	model
}

#[test]
fn fixed_packet_requires_actual_bytes_and_exact_decoded_words() {
	let law = reference();
	assert_eq!(law.kernel_template.core.tables.len(), 12);
	assert_eq!(word_sha(&law.kernel_template.confusion), CONFUSION_SHA256);
	assert!(ReferenceLaw::admit(PACKET, &"0".repeat(64)).is_err());
	let changed = format!("{PACKET} ");
	assert!(ReferenceLaw::admit(&changed, &sha(changed.as_bytes())).is_err());
	let mut changed: Value = serde_json::from_str(PACKET).unwrap();
	changed["confusion"][0][0] = json!(0.75);
	let changed = serde_json::to_string(&changed).unwrap();
	assert!(ReferenceLaw::admit(&changed, &sha(changed.as_bytes())).is_err());
}

#[test]
fn environment_reuses_the_exact_native_distribution_kernel() {
	let law = reference();
	let public: Public = serde_json::from_value(public("native-kernel-parity")).unwrap();
	let mut environment = law.environment(public.clone(), deadline()).unwrap();
	let mut original = Engine::new(
		serde_json::from_value(model()).unwrap(),
		public.clone(),
		deadline(),
	)
	.unwrap();
	let start = initial();
	let read = Completion {
		observation_tick: 1,
		failure: false,
		observation: Some(1),
	};
	let observed = successor(&public, &start, 2, &Some(read)).unwrap();
	for state in [start, observed] {
		let expected = original.encode_prediction(&state).unwrap();
		assert_eq!(
			environment.endpoint(&state).unwrap().to_bits(),
			expected.bank[7].to_bits()
		);
		for action in 1..4 {
			if legal(&public, &state)[action] {
				let a = environment.outcomes(&state, action).unwrap();
				let b = b49::outcomes(&mut original, &state, action).unwrap();
				assert_eq!(
					serde_json::to_vec(&a).unwrap(),
					serde_json::to_vec(&b).unwrap()
				);
			}
		}
	}
}

#[test]
fn policy_physics_changes_features_but_cannot_change_environment_graph() {
	let law = reference();
	let original = model();
	let mut different = original.clone();
	let identity: Vec<Vec<f64>> = (0..N)
		.map(|i| (0..N).map(|j| if i == j { 1. } else { 0. }).collect())
		.collect();
	for table in different["core"]["tables"].as_array_mut().unwrap() {
		table["matrix"] = json!(identity);
	}
	different["confusion"] = json!([[0.75, 0.25], [0.25, 0.75]]);
	let a = policy::admit(original.clone(), original).unwrap();
	let b = policy::admit(different.clone(), different).unwrap();
	let (raw, pin) = &worlds()[0];
	let a = policy::replay_reference_network(&a, &law, raw, pin, deadline()).unwrap();
	let b = policy::replay_reference_network(&b, &law, raw, pin, deadline()).unwrap();
	assert_eq!(a["environment_graph_sha256"], b["environment_graph_sha256"]);
	let a = a["rows"].as_array().unwrap();
	let b = b["rows"].as_array().unwrap();
	assert_eq!(a.len(), b.len());
	assert!(a
		.iter()
		.zip(b)
		.any(|(a, b)| a["baseline_scores_f64_le_hex"] != b["baseline_scores_f64_le_hex"]));
	for (a, b) in a.iter().zip(b) {
		assert_eq!(a["state_key_hex"], b["state_key_hex"]);
		assert_eq!(a["branches"], b["branches"]);
		assert_eq!(
			a["reference_endpoint_f64_le_hex"],
			b["reference_endpoint_f64_le_hex"]
		);
	}
}

#[test]
fn same_law_matches_old_generic_delta_without_claiming_strict_gain_for_noop() {
	let original = model();
	let program = policy::admit(original.clone(), original).unwrap();
	let schedules = worlds();
	let law = reference();
	let own = policy::compare_normalized(&program, &schedules, 0., 0., deadline()).unwrap();
	let fixed = policy::compare_reference(&program, &law, &schedules, 0., 0., deadline()).unwrap();
	assert_eq!(fixed["accepted"], false);
	assert_eq!(fixed["all_state_gross_noninferiority"], true);
	assert_eq!(
		fixed["uniform_cohort_mean_gross_gain"],
		own["uniform_cohort_mean_gross_gain"]
	);
	assert_eq!(fixed["states_enumerated"], own["states_enumerated"]);
	assert_eq!(fixed["same_law_permutation_proof_used"], false);
	assert!(own.get("environment_reference_sha256").is_none());
}

#[test]
fn reference_checks_second_world_even_when_first_has_a_negative_state() {
	let original = model();
	let mut candidate = original.clone();
	candidate["network"]["w2"][3][0] = json!(-1.);
	let program = policy::admit(original, candidate).unwrap();
	let law = reference();
	let schedules = worlds();
	let own = policy::compare_normalized(&program, &schedules, 0., 0., deadline()).unwrap();
	let fixed = policy::compare_reference(&program, &law, &schedules, 0., 0., deadline()).unwrap();
	assert_eq!(fixed["accepted"], false);
	assert_eq!(fixed["all_state_gross_noninferiority"], false);
	assert_eq!(own["worlds_checked"], 1);
	assert_eq!(fixed["worlds_checked"], 2);
	assert_eq!(fixed["complete_requested_cohort_evaluated"], true);
	assert_eq!(
		fixed["worlds"][0]["root_gross_gain"],
		own["worlds"][0]["root_gross_gain"]
	);
	assert!(fixed["worlds"][1]["states_checked"].as_u64().unwrap() > 0);
}

#[test]
fn physical_candidate_edits_and_structural_same_law_shortcuts_remain_rejected() {
	let original = model();
	let mut candidate = original.clone();
	candidate["confusion"][0][0] = json!(0.75);
	assert!(policy::admit(original.clone(), candidate).is_err());
	let structural = policy::admit_terminal_permutation(original).unwrap();
	assert!(
		policy::compare_reference(&structural, &reference(), &worlds(), 0., 0., deadline())
			.is_err()
	);
}

#[test]
fn reference_deadline_and_absent_schedule_table_fail_closed() {
	let original = model();
	let program = policy::admit(original.clone(), original).unwrap();
	assert!(
		policy::compare_reference(&program, &reference(), &worlds(), 0., 0., Instant::now())
			.is_err()
	);
	let mut value = public("missing-table");
	value["duration"][0] = json!(1.);
	let public: Public = serde_json::from_value(value).unwrap();
	assert!(reference().environment(public, deadline()).is_err());
}
