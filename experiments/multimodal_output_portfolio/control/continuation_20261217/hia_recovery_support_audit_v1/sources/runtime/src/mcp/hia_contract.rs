// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Frozen HIA tool schemas and bounded validation at both process boundaries.
//!
//! The admitted catalog uses a deliberately small JSON Schema vocabulary. An
//! unknown keyword is a build-time contract error, never an ignored constraint.
//! Input is checked before a job is admitted; output is checked before a worker
//! report can become an MCP result. This is not a HIA semantic verifier.

use anyhow::{bail, Context, Result};
use regex::Regex;
use rmcp::model::{CallToolResult, ContentBlock, JsonObject};
use serde_json::{json, Map, Value};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::sync::{Arc, OnceLock};

#[cfg(not(hia_c703_native_contract))]
pub(super) const CATALOG_BYTES: &[u8] = include_bytes!("hia_tool_catalog.json");
#[cfg(hia_c703_native_contract)]
pub(super) const CATALOG_BYTES: &[u8] = include_bytes!("hia_tool_catalog_c703_native_v1.json");
pub(super) const C703_CONTRACT_SELECTED: bool = cfg!(hia_c703_native_contract);
pub(super) const CONTRACT_VERSION: &str = "hepta.hia.agent-native.v1";
pub(super) const MAX_WORKER_BYTES: usize = 512 * 1024;
const LEGACY_TOOLS: &[&str] = &[
	"hia_describe",
	"hia_artifact",
	"hia_read",
	"hia_context",
	"hia_inspect",
	"hia_candidate",
	"hia_verify",
	"hia_emit",
	"hia_evaluate",
	"hia_adopt",
	"hia_rollback",
];
#[cfg(hia_c703_native_contract)]
pub(super) const TOOLS: &[&str] = LEGACY_TOOLS;
#[cfg(not(hia_c703_native_contract))]
pub(super) const TOOLS: &[&str] = &[
	"hia_describe",
	"hia_artifact",
	"hia_read",
	"hia_context",
	"hia_inspect",
	"hia_candidate",
	"hia_verify",
	"hia_emit",
	"hia_evaluate",
	"hia_adopt",
	"hia_rollback",
	"hia_slot_status",
];

struct ToolSchemas {
	description: String,
	input: Arc<JsonObject>,
	output: Arc<JsonObject>,
}

struct Catalog {
	tools: BTreeMap<String, ToolSchemas>,
	patterns: BTreeMap<String, Regex>,
}

fn parse_catalog(bytes: &[u8]) -> Catalog {
	parse_catalog_with_tools(bytes, TOOLS)
}

fn parse_catalog_with_tools(bytes: &[u8], expected_tools: &[&str]) -> Catalog {
	let source: Value = serde_json::from_slice(bytes).expect("embedded HIA catalog JSON");
	let mut patterns = BTreeMap::new();
	let mut tools = BTreeMap::new();
	for tool in source["tools"].as_array().expect("embedded HIA tool array") {
		let name = tool["name"].as_str().expect("embedded HIA tool name");
		assert!(
			expected_tools.contains(&name),
			"unregistered embedded HIA tool"
		);
		for kind in ["inputSchema", "outputSchema"] {
			validate_vocabulary(&tool[kind], &mut patterns)
				.expect("unsupported embedded HIA schema vocabulary");
		}
		let schemas = ToolSchemas {
			description: tool["description"]
				.as_str()
				.expect("HIA tool description")
				.to_owned(),
			input: Arc::new(
				tool["inputSchema"]
					.as_object()
					.expect("HIA input object")
					.clone(),
			),
			output: Arc::new(
				tool["outputSchema"]
					.as_object()
					.expect("HIA output object")
					.clone(),
			),
		};
		assert!(
			tools.insert(name.to_owned(), schemas).is_none(),
			"duplicate HIA tool"
		);
	}
	assert_eq!(
		tools.len(),
		expected_tools.len(),
		"incomplete embedded HIA catalog"
	);
	Catalog { tools, patterns }
}

fn catalog() -> &'static Catalog {
	static CATALOG: OnceLock<Catalog> = OnceLock::new();
	CATALOG.get_or_init(|| parse_catalog(CATALOG_BYTES))
}

#[cfg(any(test, not(hia_c703_native_contract)))]
pub(super) const RETAINED_EF881_SHA256: &str =
	"ef8811bbcdc763c7cd8729a4429c624db92b1c04c045281fbd7955e35f76c55c";
#[cfg(not(hia_c703_native_contract))]
const RETAINED_EF881_BYTES: &[u8] = include_bytes!("hia_tool_catalog_retained_ef881_v1.json");

#[cfg(any(test, not(hia_c703_native_contract)))]
pub(super) const RETAINED_ECBA_SHA256: &str =
	"ecbaecaa9cf622ce7a0c3513a8da9861998176f55c9c45a6bb82b7ff9c22cf29";
#[cfg(not(hia_c703_native_contract))]
const RETAINED_ECBA_BYTES: &[u8] = include_bytes!("hia_tool_catalog_retained_ecba_v1.json");

#[cfg(any(test, not(hia_c703_native_contract)))]
pub(super) const RETAINED_967184_SHA256: &str =
	"96718468897a64b9518bb886ce846f23319c9f446d4f87f97e67d57607abe771";
#[cfg(not(hia_c703_native_contract))]
const RETAINED_967184_BYTES: &[u8] = include_bytes!("hia_tool_catalog_retained_967184_v1.json");

#[cfg(any(test, not(hia_c703_native_contract)))]
pub(super) const RETAINED_4A5_SHA256: &str =
	"4a5af01c70c6b7ff4161b9c359698aa60c591b4f34b0904aaffcd9528c398abf";
#[cfg(not(hia_c703_native_contract))]
const RETAINED_4A5_BYTES: &[u8] = include_bytes!("hia_tool_catalog_retained_4a5_v1.json");

#[cfg(any(test, not(hia_c703_native_contract)))]
pub(super) const RETAINED_EBE_SHA256: &str =
	"ebe67b7bc4c853efd66c2e33a22a927ffd84b0779bc5d80fee450500fd82d106";
#[cfg(not(hia_c703_native_contract))]
const RETAINED_EBE_BYTES: &[u8] = include_bytes!("hia_tool_catalog_retained_ebe_v1.json");

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum ContractKind {
	Current,
	#[cfg(not(hia_c703_native_contract))]
	RetainedEf881,
	#[cfg(not(hia_c703_native_contract))]
	RetainedEcba,
	#[cfg(not(hia_c703_native_contract))]
	Retained967184,
	#[cfg(not(hia_c703_native_contract))]
	Retained4a5,
	#[cfg(not(hia_c703_native_contract))]
	RetainedEbe,
}

/// A closed validation view, never serialized or selected by a public argument.
/// A historical view is used only after reading an existing complete OwnerLock.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) struct ContractView {
	kind: ContractKind,
}

impl ContractView {
	pub(crate) fn current() -> Self {
		Self {
			kind: ContractKind::Current,
		}
	}

	pub(crate) fn for_retained_owner(digest: &str) -> Result<Self> {
		if digest == catalog_sha256() {
			return Ok(Self::current());
		}
		#[cfg(not(hia_c703_native_contract))]
		if digest == RETAINED_EF881_SHA256 {
			return Ok(Self {
				kind: ContractKind::RetainedEf881,
			});
		}
		#[cfg(not(hia_c703_native_contract))]
		if digest == RETAINED_ECBA_SHA256 {
			return Ok(Self {
				kind: ContractKind::RetainedEcba,
			});
		}
		#[cfg(not(hia_c703_native_contract))]
		if digest == RETAINED_967184_SHA256 {
			return Ok(Self {
				kind: ContractKind::Retained967184,
			});
		}
		#[cfg(not(hia_c703_native_contract))]
		if digest == RETAINED_4A5_SHA256 {
			return Ok(Self {
				kind: ContractKind::Retained4a5,
			});
		}
		#[cfg(not(hia_c703_native_contract))]
		if digest == RETAINED_EBE_SHA256 {
			return Ok(Self {
				kind: ContractKind::RetainedEbe,
			});
		}
		bail!("original HIA owner catalogue is not a reviewed observation contract");
	}

	pub(crate) fn is_current(self) -> bool {
		self.kind == ContractKind::Current
	}

	/// The reviewed ecba and later views already admitted Typed workspaces. Retaining an
	/// owner changes its catalogue identity, not its original capability set.
	pub(crate) fn permits_typed_workspace_profiles(self) -> bool {
		match self.kind {
			ContractKind::Current => true,
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::RetainedEcba => true,
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::Retained967184 => true,
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::Retained4a5 => true,
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::RetainedEbe => true,
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::RetainedEf881 => false,
		}
	}

	/// Keep capabilities that already belonged to a retained owner's exact schema.
	/// This view cannot admit a new owner or authorize another process execution.
	pub(crate) fn permits_complete_pipeline_profiles(self) -> bool {
		match self.kind {
			ContractKind::Current => !C703_CONTRACT_SELECTED,
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::Retained4a5 | ContractKind::RetainedEbe => true,
			#[cfg(not(hia_c703_native_contract))]
			_ => false,
		}
	}

	pub(crate) fn permits_scalar_call_profiles(self) -> bool {
		match self.kind {
			ContractKind::Current => !C703_CONTRACT_SELECTED,
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::RetainedEbe => true,
			#[cfg(not(hia_c703_native_contract))]
			_ => false,
		}
	}

	pub(crate) fn sha256(self) -> String {
		match self.kind {
			ContractKind::Current => catalog_sha256(),
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::RetainedEf881 => RETAINED_EF881_SHA256.to_owned(),
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::RetainedEcba => RETAINED_ECBA_SHA256.to_owned(),
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::Retained967184 => RETAINED_967184_SHA256.to_owned(),
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::Retained4a5 => RETAINED_4A5_SHA256.to_owned(),
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::RetainedEbe => RETAINED_EBE_SHA256.to_owned(),
		}
	}

	fn catalog(self) -> &'static Catalog {
		match self.kind {
			ContractKind::Current => catalog(),
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::RetainedEf881 => {
				static RETAINED: OnceLock<Catalog> = OnceLock::new();
				RETAINED.get_or_init(|| {
					assert_eq!(RETAINED_EF881_BYTES.len(), 254082);
					assert_eq!(sha256(RETAINED_EF881_BYTES), RETAINED_EF881_SHA256);
					parse_catalog_with_tools(RETAINED_EF881_BYTES, LEGACY_TOOLS)
				})
			}
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::RetainedEcba => {
				static RETAINED: OnceLock<Catalog> = OnceLock::new();
				RETAINED.get_or_init(|| {
					assert_eq!(RETAINED_ECBA_BYTES.len(), 330970);
					assert_eq!(sha256(RETAINED_ECBA_BYTES), RETAINED_ECBA_SHA256);
					parse_catalog_with_tools(RETAINED_ECBA_BYTES, LEGACY_TOOLS)
				})
			}
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::Retained967184 => {
				static RETAINED: OnceLock<Catalog> = OnceLock::new();
				RETAINED.get_or_init(|| {
					assert_eq!(RETAINED_967184_BYTES.len(), 349477);
					assert_eq!(sha256(RETAINED_967184_BYTES), RETAINED_967184_SHA256);
					parse_catalog_with_tools(RETAINED_967184_BYTES, TOOLS)
				})
			}
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::Retained4a5 => {
				static RETAINED: OnceLock<Catalog> = OnceLock::new();
				RETAINED.get_or_init(|| {
					assert_eq!(RETAINED_4A5_BYTES.len(), 439593);
					assert_eq!(sha256(RETAINED_4A5_BYTES), RETAINED_4A5_SHA256);
					parse_catalog_with_tools(RETAINED_4A5_BYTES, TOOLS)
				})
			}
			#[cfg(not(hia_c703_native_contract))]
			ContractKind::RetainedEbe => {
				static RETAINED: OnceLock<Catalog> = OnceLock::new();
				RETAINED.get_or_init(|| {
					assert_eq!(RETAINED_EBE_BYTES.len(), 440719);
					assert_eq!(sha256(RETAINED_EBE_BYTES), RETAINED_EBE_SHA256);
					parse_catalog_with_tools(RETAINED_EBE_BYTES, TOOLS)
				})
			}
		}
	}

	pub(crate) fn validate_input(self, tool: &str, arguments: &Value) -> Result<()> {
		validate_input_with_catalog(self.catalog(), tool, arguments)
	}

	pub(crate) fn validate_output(self, tool: &str, result: &Value) -> Result<()> {
		validate_output_with_catalog(self.catalog(), tool, result)
	}
}

pub(super) fn sha256(bytes: &[u8]) -> String {
	Sha256::digest(bytes)
		.iter()
		.map(|byte| format!("{byte:02x}"))
		.collect()
}

pub(super) fn catalog_sha256() -> String {
	sha256(CATALOG_BYTES)
}

/// The real router uses the same build-selected contract as its schema validators.
pub(super) fn description(name: &str) -> String {
	catalog()
		.tools
		.get(name)
		.map(|tool| tool.description.clone())
		.unwrap_or_default()
}

pub(super) fn input_schema(name: &str) -> Arc<JsonObject> {
	catalog()
		.tools
		.get(name)
		.map(|t| Arc::clone(&t.input))
		.unwrap_or_else(|| Arc::new(Map::from_iter([("not".into(), json!({}))])))
}

pub(super) fn output_schema(name: &str) -> Arc<JsonObject> {
	catalog()
		.tools
		.get(name)
		.map(|t| Arc::clone(&t.output))
		.unwrap_or_else(|| Arc::new(Map::from_iter([("not".into(), json!({}))])))
}

fn validate_vocabulary(schema: &Value, patterns: &mut BTreeMap<String, Regex>) -> Result<()> {
	if schema.is_boolean() {
		return Ok(());
	}
	let fields = schema
		.as_object()
		.context("schema must be object or boolean")?;
	for (key, value) in fields {
		match key.as_str() {
			"$schema" | "description" | "type" | "const" | "enum" | "required" | "minimum"
			| "maximum" | "minLength" | "maxLength" | "minItems" | "maxItems" | "uniqueItems" => {}
			"pattern" => {
				let pattern = value.as_str().context("schema pattern must be text")?;
				patterns.insert(pattern.into(), Regex::new(pattern)?);
			}
			"properties" => {
				for subschema in value
					.as_object()
					.context("properties must be object")?
					.values()
				{
					validate_vocabulary(subschema, patterns)?;
				}
			}
			"additionalProperties" | "items" | "contains" | "not" | "if" | "then" | "else" => {
				validate_vocabulary(value, patterns)?;
			}
			"oneOf" | "anyOf" | "allOf" => {
				for subschema in value
					.as_array()
					.context("schema alternatives must be array")?
				{
					validate_vocabulary(subschema, patterns)?;
				}
			}
			_ => bail!("unimplemented HIA schema keyword: {key}"),
		}
	}
	Ok(())
}

fn matches_type(value: &Value, kind: &str) -> bool {
	match kind {
		"object" => value.is_object(),
		"array" => value.is_array(),
		"string" => value.is_string(),
		"boolean" => value.is_boolean(),
		"null" => value.is_null(),
		"integer" => {
			value.as_i64().is_some()
				|| value.as_u64().is_some()
				|| value
					.as_f64()
					.is_some_and(|number| number.is_finite() && number.fract() == 0.0)
		}
		"number" => value.is_number(),
		_ => false,
	}
}

#[cfg(test)]
fn check(schema: &Value, value: &Value, path: &str, depth: usize) -> Result<()> {
	check_with_catalog(catalog(), schema, value, path, depth)
}

fn check_with_catalog(
	catalog: &Catalog,
	schema: &Value,
	value: &Value,
	path: &str,
	depth: usize,
) -> Result<()> {
	if depth > 64 {
		bail!("HIA schema validation depth exceeded");
	}
	if let Some(allow) = schema.as_bool() {
		if !allow {
			bail!("{path}: value is forbidden");
		}
		return Ok(());
	}
	let rule = schema.as_object().context("invalid embedded HIA schema")?;
	if let Some(kind) = rule.get("type") {
		let valid = kind.as_str().is_some_and(|kind| matches_type(value, kind))
			|| kind.as_array().is_some_and(|kinds| {
				kinds
					.iter()
					.any(|kind| kind.as_str().is_some_and(|kind| matches_type(value, kind)))
			});
		if !valid {
			bail!("{path}: unexpected JSON type");
		}
	}
	if rule.get("const").is_some_and(|expected| expected != value) {
		bail!("{path}: value differs from the required constant");
	}
	if let Some(choices) = rule.get("enum").and_then(Value::as_array) {
		if !choices.contains(value) {
			bail!("{path}: unsupported value");
		}
	}
	for kind in ["oneOf", "anyOf", "allOf"] {
		if let Some(choices) = rule.get(kind).and_then(Value::as_array) {
			let matched = choices
				.iter()
				.filter(|choice| {
					check_with_catalog(catalog, choice, value, path, depth + 1).is_ok()
				})
				.count();
			if (kind == "oneOf" && matched != 1)
				|| (kind == "anyOf" && matched == 0)
				|| (kind == "allOf" && matched != choices.len())
			{
				bail!("{path}: {kind} constraints are not satisfied");
			}
		}
	}
	if let Some(forbidden) = rule.get("not") {
		if check_with_catalog(catalog, forbidden, value, path, depth + 1).is_ok() {
			bail!("{path}: forbidden field combination");
		}
	}
	if let Some(condition) = rule.get("if") {
		let selected = if check_with_catalog(catalog, condition, value, path, depth + 1).is_ok() {
			"then"
		} else {
			"else"
		};
		if let Some(consequence) = rule.get(selected) {
			check_with_catalog(catalog, consequence, value, path, depth + 1)?;
		}
	}
	if let Some(object) = value.as_object() {
		if let Some(required) = rule.get("required").and_then(Value::as_array) {
			for key in required {
				let key = key.as_str().context("invalid embedded required key")?;
				if !object.contains_key(key) {
					bail!("{path}.{key}: required field is absent");
				}
			}
		}
		let properties = rule.get("properties").and_then(Value::as_object);
		for (key, item) in object {
			if let Some(subschema) = properties.and_then(|props| props.get(key)) {
				check_with_catalog(
					catalog,
					subschema,
					item,
					&format!("{path}.{key}"),
					depth + 1,
				)?;
			} else if let Some(other) = rule.get("additionalProperties") {
				check_with_catalog(catalog, other, item, &format!("{path}.{key}"), depth + 1)?;
			}
		}
	}
	if let Some(items) = value.as_array() {
		for (key, lower) in [("minItems", true), ("maxItems", false)] {
			if let Some(bound) = rule.get(key).and_then(Value::as_u64) {
				if (lower && (items.len() as u64) < bound)
					|| (!lower && (items.len() as u64) > bound)
				{
					bail!("{path}: array length is outside its bound");
				}
			}
		}
		if rule.get("uniqueItems") == Some(&Value::Bool(true)) {
			for (index, item) in items.iter().enumerate() {
				if items[..index].contains(item) {
					bail!("{path}: repeated array item");
				}
			}
		}
		if let Some(item_schema) = rule.get("items") {
			for (index, item) in items.iter().enumerate() {
				check_with_catalog(
					catalog,
					item_schema,
					item,
					&format!("{path}[{index}]"),
					depth + 1,
				)?;
			}
		}
		if let Some(contains) = rule.get("contains") {
			if !items
				.iter()
				.any(|item| check_with_catalog(catalog, contains, item, path, depth + 1).is_ok())
			{
				bail!("{path}: required array member is absent");
			}
		}
	}
	if let Some(text) = value.as_str() {
		for (key, lower) in [("minLength", true), ("maxLength", false)] {
			if let Some(bound) = rule.get(key).and_then(Value::as_u64) {
				let count = text.chars().count() as u64;
				if (lower && count < bound) || (!lower && count > bound) {
					bail!("{path}: string length is outside its bound");
				}
			}
		}
		if let Some(pattern) = rule.get("pattern").and_then(Value::as_str) {
			if !catalog
				.patterns
				.get(pattern)
				.is_some_and(|pattern| pattern.is_match(text))
			{
				bail!("{path}: string does not match its declared pattern");
			}
			// JSON numbers cannot losslessly represent every generation. The
			// protocol uses decimal strings and still rejects values above u64.
			if pattern == "^(0|[1-9][0-9]{0,19})$" && text.parse::<u64>().is_err() {
				bail!("{path}: unsigned decimal exceeds u64");
			}
		}
	}
	if let Some(number) = value.as_f64() {
		if rule
			.get("minimum")
			.and_then(Value::as_f64)
			.is_some_and(|min| number < min)
			|| rule
				.get("maximum")
				.and_then(Value::as_f64)
				.is_some_and(|max| number > max)
		{
			bail!("{path}: number is outside its bound");
		}
	}
	Ok(())
}

pub(super) fn validate_input(tool: &str, arguments: &Value) -> Result<()> {
	ContractView::current().validate_input(tool, arguments)
}

fn validate_input_with_catalog(catalog: &Catalog, tool: &str, arguments: &Value) -> Result<()> {
	if tool == "hia_resource_read" {
		let fields = arguments
			.as_object()
			.context("resource arguments must be an object")?;
		if fields
			.keys()
			.any(|key| !matches!(key.as_str(), "uri" | "max_bytes"))
		{
			bail!("unknown HIA resource argument");
		}
		let uri = fields
			.get("uri")
			.and_then(Value::as_str)
			.context("HIA resource URI absent")?;
		if !valid_uri(uri) {
			bail!("invalid HIA artifact URI");
		}
		if fields.get("max_bytes").is_some_and(|size| {
			!size
				.as_u64()
				.is_some_and(|size| (512..=65536).contains(&size))
		}) {
			bail!("HIA resource page bound must be 512..65536");
		}
		return Ok(());
	}
	let schema = catalog.tools.get(tool).context("unregistered HIA tool")?;
	check_with_catalog(
		catalog,
		&Value::Object(schema.input.as_ref().clone()),
		arguments,
		"arguments",
		0,
	)?;
	// JSON escaping can expand a legal 65,536-character capture beyond 256 KiB.
	// The provider separately bounds the complete bound worker envelope.
	if serde_json::to_vec(arguments)?.len() > MAX_WORKER_BYTES {
		bail!("HIA arguments exceed the admitted serialized bound");
	}
	Ok(())
}

pub(super) fn validate_output(tool: &str, result: &Value) -> Result<()> {
	ContractView::current().validate_output(tool, result)
}

fn validate_output_with_catalog(catalog: &Catalog, tool: &str, result: &Value) -> Result<()> {
	let name = if tool == "hia_resource_read" {
		"hia_read"
	} else {
		tool
	};
	let schema = catalog.tools.get(name).context("unregistered HIA result")?;
	check_with_catalog(
		catalog,
		&Value::Object(schema.output.as_ref().clone()),
		result,
		"response",
		0,
	)?;
	if name == "hia_slot_status" && result["status"] == "completed" {
		// JSON Schema numeric comparisons use f64, which rounds the u64 upper
		// edge. The snapshot count must still be one exact unsigned integer.
		result["result"]["in_flight_leases"]
			.as_u64()
			.context("HIA slot lease count is not an exact u64")?;
	}
	Ok(())
}

pub(super) fn valid_uri(uri: &str) -> bool {
	uri.strip_prefix("hia://artifacts/").is_some_and(|suffix| {
		!suffix.is_empty()
			&& suffix.len() <= 192
			&& suffix.as_bytes()[0].is_ascii_alphanumeric()
			&& suffix
				.bytes()
				.all(|byte| byte.is_ascii_alphanumeric() || b"._~-".contains(&byte))
	})
}

pub(super) fn wire(response: Value) -> Result<CallToolResult> {
	let text = serde_json::to_string(&response)?;
	let mut result = CallToolResult::success(vec![ContentBlock::text(text)]);
	result.is_error = Some(matches!(
		response["status"].as_str(),
		Some("rejected" | "unknown")
	));
	result.structured_content = Some(response);
	if serde_json::to_vec(&result)?.len() > crate::utils::truncation::MAX_RESULT_BYTES {
		bail!("HIA serialized MCP response exceeds the runtime limit");
	}
	Ok(result)
}

#[cfg(test)]
#[path = "hia_contract_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "hia_contract_retained_tests.rs"]
mod retained_tests;

#[cfg(test)]
#[path = "hia_slot_status_contract_tests.rs"]
mod slot_status_tests;

#[cfg(all(test, not(hia_c703_native_contract)))]
#[path = "hia_complete_pipeline_contract_tests.rs"]
mod complete_pipeline_contract_tests;

#[cfg(all(test, not(hia_c703_native_contract)))]
#[path = "hia_scalar_equivalence_contract_tests.rs"]
mod scalar_equivalence_contract_tests;
