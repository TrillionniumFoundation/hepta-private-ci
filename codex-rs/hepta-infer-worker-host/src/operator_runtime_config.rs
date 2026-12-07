//! Explicit operator input. Nothing decoded here is observed provenance.

use std::path::PathBuf;
use std::time::Duration;

use codex_hepta_agentd::CalibratedCellProfileSpecV1;
use codex_hepta_agentd::descriptive_calibrated_request_from_bytes_v1;
use codex_hepta_infer_worker_host::native_app_server::NativeActionOptionV1;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use codex_hepta_infer_worker_host::native_app_server::native_action_interpretation_digest_v1;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::operator_action_sample::OperatorResult;
use super::operator_action_sample::OperatorSampleUseV1;
use super::operator_action_sample::PreparedCalibratedTaskV1;
use super::operator_action_sample::operator_score_semantics_digest_v1;

pub(crate) const CONFIG_SCHEMA: &str = "hepta.operator.self-imitation.local.v1";

/// Input origins and OS/custody assumptions are explicit and deliberately
/// narrow. These strings are declarations by this operator, not attestations.
#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct OperatorConfigV1 {
    pub schema: String,
    pub trust_profile: String,
    pub input_origin: String,
    pub control_id: String,
    pub run_id: String,
    pub agent_id: String,
    pub generation: u64,
    pub agentd_socket: PathBuf,
    pub expected_runtime_home: PathBuf,
    pub workspace: PathBuf,
    pub model: String,
    pub model_provider: String,
    pub timeout_seconds: u64,
    /// Explicit initial source window; default preserves the original 300 s.
    /// This can shorten new grants only and never changes a retained grant.
    #[serde(default = "default_source_lifetime_seconds")]
    pub source_lifetime_seconds: u64,
    pub run_root: PathBuf,
    pub custody_root: PathBuf,
    pub cell_id: String,
    pub ordered_candidates: [OperatorCandidateV1; 2],
    pub instruction: String,
    pub score_semantics: String,
    pub profile: OperatorProfileV1,
    pub tasks: Vec<OperatorTaskV1>,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct OperatorCandidateV1 {
    pub id: String,
    pub meaning: String,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct OperatorProfileV1 {
    pub policy_digest: String,
    pub policy_generation: u64,
    pub objective_class_digest: String,
    pub maximum_in_domain_ood_score_raw: u64,
    pub utility_lower_raw: i64,
    pub utility_upper_raw: i64,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub(crate) enum OperatorSplitV1 {
    Training,
    Retention,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct OperatorTaskV1 {
    pub split: OperatorSplitV1,
    /// Complete operator-supplied task material, actually sent to the teacher.
    pub task_context: String,
    /// The exact existing structured-predecision-request.v1 JSON, as a string.
    /// It has no Agentd RunStart, objective observation, or source authority.
    pub request_canonical_json: String,
}

fn default_source_lifetime_seconds() -> u64 {
    300
}

impl OperatorConfigV1 {
    pub(crate) fn native(&self) -> OperatorResult<NativeWorkerConfig> {
        if self.schema != CONFIG_SCHEMA
            || self.trust_profile != "single-user-host-os-and-retained-custody-v1"
            || self.input_origin != "operator-authored-structured-input-v1"
            || !(2..=16).contains(&self.tasks.len())
            || !(1..=180).contains(&self.timeout_seconds)
            || !(15..=300).contains(&self.source_lifetime_seconds)
            || self.generation == 0
            || !self.agentd_socket.is_absolute()
            || self.model.is_empty()
            || self.model.len() > 256
            || self.control_id.is_empty()
            || self.control_id.len() > 128
            || self.model_provider.is_empty()
            || self.model_provider.len() > 256
            || !self.expected_runtime_home.is_absolute()
            || !self.workspace.is_absolute()
            || !self.run_root.is_absolute()
            || !self.custody_root.is_absolute()
            || self.run_root.starts_with(&self.custody_root)
            || self.custody_root.starts_with(&self.run_root)
        {
            return Err("invalid explicit single-user operator configuration".into());
        }
        StableId::new(&self.run_id)?;
        StableId::new(&self.cell_id)?;
        StableId::new(&self.control_id)?;
        Ok(NativeWorkerConfig {
            agentd_socket: self.agentd_socket.clone(),
            agent_id: codex_hepta_contracts::AgentId::parse(&self.agent_id)?,
            generation: self.generation,
            model: self.model.clone(),
            timeout: Duration::from_secs(self.timeout_seconds),
        })
    }

    pub(crate) fn options(&self) -> OperatorResult<[NativeActionOptionV1; 2]> {
        let [a, b] = &self.ordered_candidates;
        Ok([
            NativeActionOptionV1 {
                candidate_id: StableId::new(&a.id)?,
                meaning: a.meaning.clone(),
            },
            NativeActionOptionV1 {
                candidate_id: StableId::new(&b.id)?,
                meaning: b.meaning.clone(),
            },
        ])
    }

    pub(crate) fn profile(&self) -> OperatorResult<CalibratedCellProfileSpecV1> {
        let options = self.options()?;
        Ok(CalibratedCellProfileSpecV1 {
            candidate_ids: options.each_ref().map(|option| option.candidate_id.clone()),
            action_semantics_digest: native_action_interpretation_digest_v1(
                &options,
                &self.instruction,
            )?,
            score_semantics_digest: operator_score_semantics_digest_v1(&self.score_semantics)?,
            policy_digest: self.profile.policy_digest.parse()?,
            policy_generation: self.profile.policy_generation,
            objective_class_digest: self.profile.objective_class_digest.parse()?,
            maximum_in_domain_ood_score: ProbabilityQ32::from_raw(
                self.profile.maximum_in_domain_ood_score_raw,
            )?,
            utility_lower: FixedQ32::from_raw(self.profile.utility_lower_raw),
            utility_upper: FixedQ32::from_raw(self.profile.utility_upper_raw),
        })
    }

    pub(crate) fn prepare(
        &self,
        native: &NativeWorkerConfig,
    ) -> OperatorResult<Vec<PreparedCalibratedTaskV1>> {
        let profile = self.profile()?;
        let mut ids = std::collections::BTreeSet::new();
        let mut inputs = std::collections::BTreeSet::new();
        let mut splits = [0, 0];
        let mut tasks = Vec::new();
        for task in &self.tasks {
            if task.task_context.is_empty() {
                return Err("operator task_context must contain the original task material".into());
            }
            let request = descriptive_calibrated_request_from_bytes_v1(
                task.request_canonical_json.as_bytes(),
            )?;
            if !ids.insert(request.decision_id.clone()) {
                return Err("duplicate original request ID".into());
            }
            let (usage, slot) = match task.split {
                OperatorSplitV1::Training => (OperatorSampleUseV1::Training, 0),
                OperatorSplitV1::Retention => (OperatorSampleUseV1::Retention, 1),
            };
            splits[slot] += 1;
            let prepared = PreparedCalibratedTaskV1::new_with_operator_context(
                native,
                &request,
                profile.clone(),
                self.options()?,
                self.instruction.clone(),
                &self.score_semantics,
                usage,
                &task.task_context,
            )?;
            if !inputs.insert(prepared.input_digest()) {
                return Err("duplicate frozen Q24 input before teacher dispatch".into());
            }
            tasks.push(prepared);
        }
        if splits.contains(&0) {
            return Err("both frozen training and retention splits are required".into());
        }
        Ok(tasks)
    }
}
