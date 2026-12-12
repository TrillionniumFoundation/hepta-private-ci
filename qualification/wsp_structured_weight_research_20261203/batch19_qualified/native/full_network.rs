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

//! Complete-model 244-word family. The previous fixed-hidden family is unchanged.
//!
//! The legacy Model admission is reused only as the complete HeptaNeuron JSON
//! format/schema admission. This module owns a different editing family:
//! exactly W1[:,3] and all 196 readout words, with separate exact budgets.
//! No feature construction, persistent publication or live activation happens here.

use crate::{
	admission::{Family, Model, MAX_CHECKPOINT_BYTES},
	exact, json as encoding,
	request::Instruction,
};
use anyhow::{ensure, Context, Result};
use hepta_wisa_typed_qualification::{rounding, Parameter, Program, Runtime, Storage};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

#[path = "full_network_diagnostic.rs"]
pub mod diagnostic;

#[path = "full_network_batch.rs"]
pub mod batch;

#[path = "full_network_bump_floor.rs"]
pub mod bump_floor;

#[path = "full_network_gpi.rs"]
pub mod gpi;

#[path = "full_network_composed.rs"]
pub mod composed;
#[path = "full_network_gate.rs"]
mod gate;
#[path = "full_network_hidden.rs"]
mod hidden;
#[path = "full_network_planner.rs"]
pub mod planner;
#[path = "full_network_strict.rs"]
pub mod strict;
#[path = "full_network_views.rs"]
mod views;

pub const FAMILY: &str = "hepta_neuron_f64_charge_column_and_head";
const STRUCTURE_NAME: &str = "charge_column";
const HEAD_NAME: &str = "readout";

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct FullCheckpoint {
	pub sha256: String,
	pub bytes_hex: String,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FullGate {
	pub graph_wire_hex: String,
	pub graph_sha256: String,
	pub feature_f64_le_hex: String,
	pub feature_sha256: String,
	pub state_ids: Vec<String>,
	pub state_order_sha256: String,
	pub feature_binding_sha256: String,
	pub minimum_gain_word: String,
	pub require_all_states_nondecreasing: bool,
}

struct FullImage {
	model: Model,
	value: Value,
	parameters: Vec<Parameter>,
	fixed_identity: String,
	numeric_leaves: usize,
}

impl FullImage {
	fn from_bytes(bytes: Vec<u8>, expected_sha: &str) -> Result<Self> {
		// This supplies the existing complete schema/family/dimension parser.
		// It does not authorize a frozen-hidden edit or use an external H cache.
		let model = Model::admit(Family::HeptaNeuronF64FrozenHidden, bytes, expected_sha)?;
		let value = encoding::parse(model.bytes())?;
		let parsed = views::views(&value)?;
		ensure!(
			model.parameters().len() == 1
				&& model.parameters()[0].storage() == Storage::F64
				&& model.parameters()[0].shape() == (4, 49)
				&& model.parameters()[0].words() == parsed.head_words,
			"complete JSON admission and restricted readout mapping disagree"
		);
		let parameters = vec![
			Parameter::new(
				STRUCTURE_NAME.into(),
				Storage::F64,
				48,
				1,
				parsed.charge_words,
			)?,
			Parameter::new(HEAD_NAME.into(), Storage::F64, 4, 49, parsed.head_words)?,
		];
		let protected = serde_json::to_vec(&views::protected_semantics(&value)?)?;
		let fixed_identity = encoding::framed_sha(
			"hepta.weight.complete-model.protected-except-charge244.v1",
			&[&protected],
		);
		let numeric_leaves = views::numeric_leaf_count(&value)?;
		ensure!(
			numeric_leaves >= views::NETWORK_WORDS,
			"complete numeric model required"
		);
		Ok(Self {
			model,
			value,
			parameters,
			fixed_identity,
			numeric_leaves,
		})
	}

	fn admit(checkpoint: &FullCheckpoint) -> Result<Self> {
		Self::from_bytes(
			encoding::unhex(&checkpoint.bytes_hex, MAX_CHECKPOINT_BYTES)?,
			&checkpoint.sha256,
		)
	}

	fn same_family(&self, other: &Self) -> Result<()> {
		views::same_protected_family(&self.value, &other.value)?;
		ensure!(
			self.fixed_identity == other.fixed_identity
				&& self.numeric_leaves == other.numeric_leaves,
			"complete protected family identity mismatch"
		);
		Ok(())
	}

	fn candidate(&self, parameters: &[Parameter]) -> Result<Self> {
		ensure!(
			parameters.len() == 2
				&& parameters[0].name() == STRUCTURE_NAME
				&& parameters[0].storage() == Storage::F64
				&& parameters[0].shape() == (48, 1)
				&& parameters[1].name() == HEAD_NAME
				&& parameters[1].storage() == Storage::F64
				&& parameters[1].shape() == (4, 49),
			"exactly the two restricted complete-model views are required"
		);
		let bytes = views::materialize(&self.value, parameters[0].words(), parameters[1].words())?;
		let sha = encoding::sha(&bytes);
		let result = Self::from_bytes(bytes, &sha)?;
		self.same_family(&result)?;
		ensure!(
			result.parameters == parameters,
			"stored 244 words differ from executed words"
		);
		Ok(result)
	}
}

/// All sums are exact dyadics at scale 2^-2148. Division by four occurs only
/// in the reported exponent; the acceptance comparison shifts the cost by two.
fn budget(parameters: &[Parameter], anchor: &[Parameter]) -> Result<(Value, bool)> {
	ensure!(
		parameters.len() == 2 && anchor.len() == 2,
		"two budget views required"
	);
	let head = exact::squared_distance(&parameters[1..], &anchor[1..])?;
	let structure = exact::squared_distance(&parameters[..1], &anchor[..1])?;
	let zero_head = Parameter::new(
		HEAD_NAME.into(),
		Storage::F64,
		4,
		49,
		vec![0; views::HEAD_WORDS],
	)?;
	let zero_structure = Parameter::new(
		STRUCTURE_NAME.into(),
		Storage::F64,
		48,
		1,
		vec![0; views::CHARGE_WORDS],
	)?;
	let mut q_words = anchor[1].words().to_vec();
	ensure!(
		q_words.len() == views::HEAD_WORDS,
		"complete anchor readout required"
	);
	q_words[147..].fill(0);
	let anchor_q = Parameter::new(HEAD_NAME.into(), Storage::F64, 4, 49, q_words)?;
	let q_squared = exact::squared_distance(&[anchor_q], &[zero_head])?;
	let structure_squared = exact::squared_distance(&anchor[..1], &[zero_structure])?;
	let head_pass = head.checked_shl(2)? <= q_squared;
	let structure_pass = structure <= structure_squared;
	let combined = head.checked_add(&structure)?;
	Ok((
		json!({
			"head_mode":"anchor_q147_half_norm",
			"structure_mode":"anchor_charge_column_norm",
			"head_anchor_squared_distance":exact::scalar(&head,2148)?,
			"structure_anchor_squared_distance":exact::scalar(&structure,2148)?,
			"combined_anchor_squared_distance":exact::scalar(&combined,2148)?,
			"head_budget_squared":exact::scalar(&q_squared,2150)?,
			"structure_budget_squared":exact::scalar(&structure_squared,2148)?,
			"head_budget_pass":head_pass,
			"structure_budget_pass":structure_pass,
			"head_budget_compared_without_sqrt":true,
			"structural_cost_is_separately_accounted":true
		}),
		head_pass && structure_pass,
	))
}

fn base_report(parent: &FullImage, anchor: &FullImage, parent_budget: Value) -> Value {
	json!({
		"schema":"hepta.weight.native-transaction.v1",
		"family":FAMILY,
		"session_parent_sha256":parent.model.sha(),
		"anchor_checkpoint_sha256":anchor.model.sha(),
		"fixed_noneditable_model_semantics_sha256":parent.fixed_identity,
		"fixed_nonhead_semantics_sha256":Value::Null,
		"fixed_trunk_sha256":Value::Null,
		"network_storage_words":views::NETWORK_WORDS,
		"editable_structure_words":views::CHARGE_WORDS,
		"editable_head_words":views::HEAD_WORDS,
		"protected_network_words":4080,
		"complete_model_numeric_leaves":parent.numeric_leaves,
		"protected_model_numeric_leaves":parent.numeric_leaves-244,
		"parent_budget":parent_budget,
		"budget_scope":"196 B/Q words jointly in the exact original anchor Q147 half-norm ball; 48 structural words in a separate exact anchor-column ball, with both costs reported",
		"source_modified":false,
		"durable_receipt":false,
		"interruption_recovery_verified":false,
		"live_pointer_changed":false,
		"production_eligible":false,
		"gradient_steps":0,
		"optimizer_steps":0,
		"scope":"complete-model private transaction on bound supplied X85; native hidden/readout/actions/exact DAG; feature provenance and persistent publication are outside this kernel"
	})
}

fn reject(
	mut report: Value,
	parent: &FullImage,
	runtime: &mut Runtime,
	error: Option<String>,
	gate: Value,
	candidate_sha: Option<String>,
) -> Result<Value> {
	let undo_applied = runtime.undo();
	ensure!(
		runtime.parameters() == parent.parameters,
		"244-word rollback equality failed"
	);
	report["accepted"] = json!(false);
	report["outcome"] = json!("rejected_and_restored");
	report["rollback_words_verified"] = json!(true);
	report["rollback_complete_source_bytes_verified"] = json!(true);
	report["undo_successful_transaction_applied"] = json!(undo_applied);
	report["error"] = json!(error);
	report["gate"] = gate;
	report["candidate_sha256"] = json!(candidate_sha);
	report["final_sha256"] = json!(parent.model.sha());
	report["final_checkpoint_hex"] = json!(encoding::hex(parent.model.bytes()));
	Ok(report)
}

pub fn inspect(checkpoint: FullCheckpoint) -> Result<Value> {
	let parent = FullImage::admit(&checkpoint)?;
	let reloaded = parent.candidate(&parent.parameters)?;
	Ok(json!({
		"schema":"hepta.weight.native-inspection.v1",
		"family":FAMILY,
		"complete_source_sha256":parent.model.sha(),
		"parameters":[
			{"name":STRUCTURE_NAME,"storage":"F64","shape":[48,1],"words":48,
			 "mapping":"network.w1[row][3]"},
			{"name":HEAD_NAME,"storage":"F64","shape":[4,49],"words":196,
			 "mapping":"network.w2[row][0..48] followed by network.b2[row]"}
		],
		"fixed_noneditable_model_semantics_sha256":parent.fixed_identity,
		"fixed_nonhead_semantics_sha256":Value::Null,
		"trunk_sha256":Value::Null,
		"network_storage_words":views::NETWORK_WORDS,
		"complete_model_numeric_leaves":parent.numeric_leaves,
		"protected_model_numeric_leaves":parent.numeric_leaves-244,
		"serialize_readmit_parameters_identical":reloaded.parameters==parent.parameters,
		"serialize_readmit_noneditable_semantics_identical":true,
		"serialized_checkpoint_sha256":reloaded.model.sha(),
		"serialized_checkpoint_hex":encoding::hex(reloaded.model.bytes()),
		"hidden_forward_verified_here":false,
		"source_modified":false,
		"production_eligible":false
	}))
}

pub fn transact(
	parent: FullCheckpoint,
	anchor: FullCheckpoint,
	program: Vec<Instruction>,
	gate: FullGate,
) -> Result<Value> {
	transact_internal(parent, anchor, program, gate, None)
}

fn transact_prepared(
	parent: FullCheckpoint,
	anchor: FullCheckpoint,
	program: Vec<Instruction>,
	gate: FullGate,
	prepared: gate::PreparedParent,
) -> Result<Value> {
	transact_internal(parent, anchor, program, gate, Some(prepared))
}

fn transact_internal(
	parent: FullCheckpoint,
	anchor: FullCheckpoint,
	program: Vec<Instruction>,
	gate: FullGate,
	prepared: Option<gate::PreparedParent>,
) -> Result<Value> {
	let parent = FullImage::admit(&parent)?;
	let anchor = FullImage::admit(&anchor)?;
	parent.same_family(&anchor)?;
	let (parent_budget, parent_pass) = budget(&parent.parameters, &anchor.parameters)?;
	ensure!(
		parent_pass,
		"session parent exceeds an exact full-family anchor budget"
	);
	ensure!(
		!program.is_empty(),
		"a new full-family transaction must have an instruction"
	);
	let mut runtime = Runtime::new(parent.parameters.clone())?;
	let specs = program
		.into_iter()
		.map(Instruction::compile)
		.collect::<Result<Vec<_>>>()?;
	let program = Program::compile(&runtime, specs)?;
	let mut report = base_report(&parent, &anchor, parent_budget);
	let executed = match runtime.execute(&program) {
		Ok(executed) => executed,
		Err(failure) => {
			ensure!(
				failure.restored && runtime.parameters() == parent.parameters,
				"failed ISA execution did not restore restricted words"
			);
			report["failed_instruction"] = json!(failure.failed_index);
			report["completed_instructions_before_failure"] = json!(failure.completed_steps.len());
			return reject(
				report,
				&parent,
				&mut runtime,
				Some(failure.error.to_string()),
				Value::Null,
				None,
			);
		}
	};
	report["instructions"] = json!(executed
		.steps
		.iter()
		.map(|step| json!({
			"index":step.index,"opcode":step.opcode,"target":step.target,
			"changed_words":step.changed_words,"changed_numeric":step.changed_numeric,
		}))
		.collect::<Vec<_>>());
	let mut candidate_sha = None;
	let checked = (|| -> Result<(FullImage, Value)> {
		let candidate = parent.candidate(runtime.parameters())?;
		candidate_sha = Some(candidate.model.sha().to_owned());
		report["noneditable_complete_model_semantics_preserved"] = json!(true);
		let (candidate_budget, pass) = budget(&candidate.parameters, &anchor.parameters)?;
		let step_norm = exact::squared_distance(&candidate.parameters, &parent.parameters)?;
		report["candidate_anchor_squared_distance"] =
			candidate_budget["combined_anchor_squared_distance"].clone();
		report["candidate_parent_squared_distance"] = exact::scalar(&step_norm, 2148)?;
		report["head_budget_pass"] = candidate_budget["head_budget_pass"].clone();
		report["structure_budget_pass"] = candidate_budget["structure_budget_pass"].clone();
		report["anchor_budget_pass"] = json!(pass);
		report["candidate_budget"] = candidate_budget;
		ensure!(pass, "candidate exceeds an exact full-family anchor budget");
		let result = match prepared {
			Some(prepared) => gate::verify_prepared(&parent, &anchor, &candidate, &gate, prepared)?,
			None => gate::verify(&parent, &anchor, &candidate, &gate)?,
		};
		let after = rounding::check_numeric_profile()?;
		ensure!(
			after.mxcsr_control == executed.profile.mxcsr_control,
			"full-family numerical control drift"
		);
		report["numeric_profile"] = json!({
			"mxcsr_control":after.mxcsr_control,
			"separated_word":format!("{:016x}",after.separated_word),
			"fused_word":format!("{:016x}",after.fused_word),
			"underflow_word":format!("{:016x}",after.underflow_word),
			"tiny_add_word":format!("{:016x}",after.tiny_add_word)
		});
		Ok((candidate, result))
	})();
	match checked {
		Err(error) => reject(
			report,
			&parent,
			&mut runtime,
			Some(error.to_string()),
			Value::Null,
			candidate_sha,
		),
		Ok((candidate, gate)) => {
			if !gate["accepted"]
				.as_bool()
				.context("full-family gate acceptance missing")?
			{
				return reject(report, &parent, &mut runtime, None, gate, candidate_sha);
			}
			report["accepted"] = json!(true);
			report["outcome"] = json!("accepted_on_supplied_evidence");
			report["rollback_words_verified"] = Value::Null;
			report["rollback_complete_source_bytes_verified"] = Value::Null;
			report["gate"] = gate;
			report["error"] = Value::Null;
			report["candidate_sha256"] = json!(candidate.model.sha());
			report["final_sha256"] = json!(candidate.model.sha());
			report["final_checkpoint_hex"] = json!(encoding::hex(candidate.model.bytes()));
			Ok(report)
		}
	}
}

#[cfg(test)]
#[path = "full_network_tests.rs"]
mod full_network_tests;
