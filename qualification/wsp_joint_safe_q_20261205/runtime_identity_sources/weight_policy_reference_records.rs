// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Reference-policy records reuse the existing descriptor-pinned private journal.
//! The compact intent commits the entire bounded typed request, including both
//! full checkpoints and the fixed environment packet; only exact RPC re-entry
//! can provide those bytes for recovery, never a journal-supplied executable.

use anyhow::{ensure, Context, Result};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::fs::File;
use std::path::{Path, PathBuf};

use super::super::{implementation_sha256, sha, Params};
use super::SEMANTICS;
use crate::mcp::weight_artifact::policy_reference::Expected;
use crate::mcp::weight_guard_journal::linux::{self as journal, Journal};

const MAX_RECORD: usize = 1024 * 1024;
const MAX_SMALL: usize = 64 * 1024;

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub(super) enum Mode {
	Evaluation,
	InterruptedRecovery,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Completion {
	schema: String,
	journal_id: String,
	intent_sha256: String,
	semantics: String,
	mode: Mode,
	semantic_sha256: String,
	semantic_result: Value,
}

pub(super) struct Entry {
	journal: Journal,
	dir: File,
	intent: Vec<u8>,
	pub(super) id: String,
	pub(super) intent_hash: String,
	pub(super) mode: Mode,
	pub(super) first_failure_sha256: Option<String>,
	prior: Option<Completion>,
	prior_bytes: Option<Vec<u8>>,
}

impl Entry {
	pub(super) async fn open(
		params: &Params,
		roots: &[PathBuf],
		state: &Path,
		expected: &Expected,
	) -> Result<Self> {
		let reference = params
			.environment_reference
			.as_ref()
			.context("missing bound environment")?;
		let intent = serde_json::to_vec(&json!({
			"schema":"hepta.reference-policy.roundtrip-intent.v1", "semantics":SEMANTICS,
			"implementation_sha256":implementation_sha256(), "state_dir":state,"workspace_roots":roots,
			"request_sha256":sha(&serde_json::to_vec(params)?),"profile":params.profile,
			"original_complete_checkpoint_sha256":params.expected_checkpoint_sha256,
			"candidate_complete_checkpoint_sha256":params.expected_candidate_checkpoint_sha256,
			"original_complete_overlay_sha256":params.expected_sha256,
			"environment_reference_sha256":reference.expected_packet_sha256,
			"expected_candidate_id":expected.artifact_id(), "expected_candidate_sha256":expected.candidate_sha256(),
			"prepublication_expectation_is_not_observed_publication":true,
			"recovery_requires_identical_caller_request":true,"complete_execution_closure_claimed":false,
		}))?;
		ensure!(
			intent.len() <= MAX_SMALL,
			"reference intent exceeds its bounded metadata budget"
		);
		let intent_hash = sha(&intent);
		let id = format!("wgj1_{intent_hash}");
		let journal = Journal::open(state).await?;
		let (dir, new) = journal.entry(&id, &intent)?;
		let prior_bytes = journal::read_optional(&dir, "completion.json", MAX_RECORD)?;
		let prior = prior_bytes
			.as_ref()
			.map(|bytes| -> Result<Completion> {
				Ok(serde_json::from_value(journal::parse_record(bytes)?)?)
			})
			.transpose()?;
		if let Some(prior) = &prior {
			ensure!(
				prior.schema == "hepta.reference-policy.roundtrip-completion.v1"
					&& prior.journal_id == id
					&& prior.intent_sha256 == intent_hash
					&& prior.semantics == SEMANTICS
					&& sha(&serde_json::to_vec(&prior.semantic_result)?) == prior.semantic_sha256,
				"reference completion binding or semantics differs"
			);
		}
		let failure = journal::read_optional(&dir, "first_failure.json", MAX_SMALL)?;
		if let Some(bytes) = &failure {
			let v = journal::parse_record(bytes)?;
			ensure!(
				v["schema"] == "hepta.reference-policy.roundtrip-first-failure.v1"
					&& v["journal_id"] == id
					&& v["intent_sha256"] == intent_hash
					&& v["semantics"] == SEMANTICS,
				"reference first failure binding differs"
			);
		}
		let mode = prior.as_ref().map(|v| v.mode).unwrap_or(if new {
			Mode::Evaluation
		} else {
			Mode::InterruptedRecovery
		});
		Ok(Self {
			journal,
			dir,
			intent,
			id,
			intent_hash,
			mode,
			first_failure_sha256: failure.as_deref().map(sha),
			prior,
			prior_bytes,
		})
	}

	pub(super) fn completed(&self) -> bool {
		self.prior.is_some()
	}
	pub(super) fn check(&self) -> Result<()> {
		self.journal.check_entry(&self.id, &self.dir, &self.intent)
	}

	pub(super) fn candidate(&self, receipt: &Value) -> Result<()> {
		self.check()?;
		let record = json!({"schema":"hepta.reference-policy.roundtrip-candidate.v1",
			"journal_id":self.id,"intent_sha256":self.intent_hash,"semantics":SEMANTICS,
			"candidate":receipt,"publication_observed_from_owner_bytes":true});
		if let Some(bytes) = journal::read_optional(&self.dir, "candidate.json", MAX_SMALL)? {
			ensure!(
				journal::parse_record(&bytes)? == record,
				"reference candidate record differs from actual owner bytes"
			);
		} else {
			ensure!(
				!self.completed(),
				"completed reference request is missing its candidate record"
			);
			self.journal
				.write_record(&self.dir, "candidate.json", &record, MAX_SMALL)?;
		}
		self.check()
	}

	pub(super) fn first_failure(&self, report: &Value) -> Result<String> {
		self.check()?;
		if let Some(bytes) = journal::read_optional(&self.dir, "first_failure.json", MAX_SMALL)? {
			let prior = journal::parse_record(&bytes)?;
			ensure!(
				prior["schema"] == "hepta.reference-policy.roundtrip-first-failure.v1"
					&& prior["journal_id"] == self.id
					&& prior["intent_sha256"] == self.intent_hash
					&& prior["semantics"] == SEMANTICS,
				"reference first failure changed"
			);
			return Ok(sha(&bytes));
		}
		let bytes = self.journal.write_record(
			&self.dir,
			"first_failure.json",
			&json!({
				"schema":"hepta.reference-policy.roundtrip-first-failure.v1","semantics":SEMANTICS,
				"journal_id":self.id,"intent_sha256":self.intent_hash,"report":report,
			}),
			MAX_SMALL,
		)?;
		self.check()?;
		Ok(sha(&bytes))
	}

	pub(super) fn complete(&self, semantic: &Value) -> Result<String> {
		self.check()?;
		let hash = sha(&serde_json::to_vec(semantic)?);
		if let Some(prior) = &self.prior {
			ensure!(
				prior.semantic_sha256 == hash && prior.semantic_result == *semantic,
				"completed reference semantics differ from current owner/proof authentication"
			);
			let actual = journal::read_optional(&self.dir, "completion.json", MAX_RECORD)?;
			ensure!(
				actual == self.prior_bytes,
				"reference completion changed during revalidation"
			);
			return Ok(sha(actual
				.as_deref()
				.context("reference completion vanished")?));
		}
		let completion = Completion {
			schema: "hepta.reference-policy.roundtrip-completion.v1".into(),
			journal_id: self.id.clone(),
			intent_sha256: self.intent_hash.clone(),
			semantics: SEMANTICS.into(),
			mode: self.mode,
			semantic_sha256: hash,
			semantic_result: semantic.clone(),
		};
		let bytes = self.journal.write_record(
			&self.dir,
			"completion.json",
			&serde_json::to_value(completion)?,
			MAX_RECORD,
		)?;
		self.check()?;
		Ok(sha(&bytes))
	}
}
