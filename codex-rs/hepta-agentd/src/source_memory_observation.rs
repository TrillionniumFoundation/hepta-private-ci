//! A completed ordinary-memory query and its exact source journal.
//! These observations are descriptive until admitted by current real owners.
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::value::RawValue;

use crate::ProspectiveBehaviorPolicyV1;
use crate::SourceMemoryArtifactV1;
use crate::cell_semantic_wire::SemanticPredictionResultV1 as Result;
use crate::cell_semantic_wire::SoftwareInferenceRequestV1;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::source_memory_raw::RawObject;

pub(super) struct MemoryOriginalQueryV1<'a> {
    pub request: &'a [u8],
    pub plan: &'a [u8],
    pub response: &'a [u8],
    pub attempt: &'a [u8],
    pub evaluation_attempts: [&'a [u8]; 4],
    pub evaluation_results: [&'a [u8]; 4],
    pub process_elapsed_nanos: u128,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct SourceMemoryInferenceCostV1 {
    pub count_memory_attempts: u64,
    pub count_memory_returns: u64,
    pub complete_policy_queries: u64,
    pub actual_model_forwards: u64,
    pub actual_program_executions: u64,
    pub actual_new_training: u64,
    pub wall_ns: u64,
    pub cpu_ns: u64,
    pub timing_boundary: String,
}

pub struct SourceMemoryObservationV1 {
    request: SoftwareInferenceRequestV1,
    artifacts: [SourceMemoryArtifactV1; 2],
    policies: [ProspectiveBehaviorPolicyV1; 2],
    development_risks: [Option<f64>; 2],
    cost: SourceMemoryInferenceCostV1,
    source_parts: Vec<Vec<u8>>,
    source_digest: Digest32,
    process_elapsed_nanos: u128,
}

impl SourceMemoryObservationV1 {
    pub(super) fn from_completed(
        request: SoftwareInferenceRequestV1,
        artifacts: [SourceMemoryArtifactV1; 2],
        original: MemoryOriginalQueryV1<'_>,
    ) -> Result<Self> {
        let canonical = request.canonical_bytes()?;
        let request_sha = Digest32::of_bytes(&canonical);
        let mut file_bytes = canonical;
        file_bytes.push(b'\n');
        if original.request != file_bytes || original.process_elapsed_nanos == 0 {
            return Err("exact original public request and measured process cost required".into());
        }
        let plan = RawObject::parse(original.plan)?;
        let response = RawObject::parse(original.response)?;
        let attempt = RawObject::parse(original.attempt)?;
        plan.fields("actual_model_forwards actual_new_training actual_program_executions adoption_status artifact_sha256 checkpoint_sha256 domain_sidecar_sha256 effect_authority maximum_requests mode_order native_qualification parameter_state_sha256 pid restore_cost runtime schema score_semantics source_sha256")?;
        response.fields("adoption_status artifact_sha256 domain_sidecar_sha256 effect_authority error evaluation_policies evaluation_records inference_cost native_qualification observation_sha256 parameter_state_sha256 partial_policies plan_sha256 predictions request_id request_sha256 runtime_sha256 schema status")?;
        attempt.fields("domain_sidecar_sha256 plan_sha256 request_file_sha256 request_sha256")?;
        if response.text("schema")? != "hepta.source-memory-policy-response.recovery-v2"
            || response.text("status")? != "COMPLETED"
            || response.text("request_id")? != request.request_id
            || response.digest("request_sha256")? != request_sha
            || response.digest("observation_sha256")?
                != response.hash_without("observation_sha256")?
            || response.digest("plan_sha256")? != Digest32::of_bytes(original.plan)
            || attempt.digest("plan_sha256")? != Digest32::of_bytes(original.plan)
            || attempt.digest("request_sha256")? != request_sha
            || attempt.digest("request_file_sha256")? != Digest32::of_bytes(original.request)
            || plan.text("schema")? != "hepta.source-memory-service-plan.recovery-v2"
            || plan.count("pid")? == 0
            || plan.count("maximum_requests")? != 64
        {
            return Err("original completed plan, attempt and response differ".into());
        }
        plan.require_literal("mode_order", "[\"identity\",\"alpha\"]")?;
        for field in [
            "actual_model_forwards",
            "actual_program_executions",
            "actual_new_training",
        ] {
            if plan.count(field)? != 0 {
                return Err("ordinary restored count-memory plan required".into());
            }
        }
        response.require_literal("partial_policies", "{}")?;
        response.require_literal("error", "null")?;
        for value in [&plan, &response] {
            value.require_literal("native_qualification", "false")?;
            value.require_literal("effect_authority", "false")?;
            if value.text("adoption_status")? != "NO_ADOPTION" {
                return Err("descriptive query only".into());
            }
        }
        for name in [
            "artifact_sha256",
            "domain_sidecar_sha256",
            "parameter_state_sha256",
        ] {
            if response.raw(name)? != plan.raw(name)? {
                return Err("frozen service state differs".into());
            }
            plan.object(name)?.fields("identity alpha")?;
        }
        if attempt.raw("domain_sidecar_sha256")? != plan.raw("domain_sidecar_sha256")? {
            return Err("attempt domain sidecars differ".into());
        }
        let cost: SourceMemoryInferenceCostV1 =
            serde_json::from_str(response.raw("inference_cost")?)?;
        if (
            cost.count_memory_attempts,
            cost.count_memory_returns,
            cost.complete_policy_queries,
        ) != (4, 4, 4)
            || (
                cost.actual_model_forwards,
                cost.actual_program_executions,
                cost.actual_new_training,
            ) != (0, 0, 0)
            || cost.wall_ns == 0
            || u128::from(cost.wall_ns) > original.process_elapsed_nanos
            || cost.timing_boundary != "before_terminal_serialization_and_write"
        {
            return Err("four actual count forecasts and bounded service timing required".into());
        }
        let records: [Box<RawValue>; 4] =
            serde_json::from_str(response.raw("evaluation_records")?)?;
        let predictions = response.object("predictions")?;
        let policies = response.object("evaluation_policies")?;
        predictions.fields("identity alpha")?;
        policies.fields("identity alpha")?;
        let public_shas = request
            .candidates
            .each_ref()
            .map(|candidate| {
                public_canonical_bytes(&serde_json::to_value(&candidate.view)?)
                    .map(|b| Digest32::of_bytes(&b).to_string())
            })
            .into_iter()
            .collect::<Result<Vec<_>>>()?;
        let fallback = usize::from(public_shas[1] < public_shas[0]);
        let mut measured_policies = Vec::new();
        let mut measured_risks = Vec::new();
        for (mode_index, mode) in ["identity", "alpha"].into_iter().enumerate() {
            let artifact = &artifacts[mode_index];
            let pins = artifact.pins();
            let payload = RawObject::parse(artifact.policy_bytes())?;
            if artifact.mode() != mode
                || plan.object("artifact_sha256")?.digest(mode)? != pins.policy
                || plan.object("domain_sidecar_sha256")?.digest(mode)? != pins.domain
                || plan.digest("checkpoint_sha256")? != pins.checkpoint
                || plan.hash("source_sha256")? != artifact.source_digest()
                || plan.hash("runtime")? != artifact.runtime_digest()
                || response.digest("runtime_sha256")? != artifact.runtime_digest()
                || plan.object("parameter_state_sha256")?.digest(mode)? != payload.hash("memory")?
            {
                return Err("query is not bound to the complete original artifact".into());
            }
            let prediction = predictions.object(mode)?;
            prediction.fields(
                "actual_policy_selected_index domain_assessment qualified_risk selection",
            )?;
            prediction.require_literal("qualified_risk", "null")?;
            if prediction.raw("domain_assessment")? != payload.raw("domain_assessment")? {
                return Err("query domain assessment changed".into());
            }
            let selection = prediction.object("selection")?;
            selection.fields("authority decision eligible forecasts mode parameter_sha256 selected_index selected_risk task_ids")?;
            let forecasts: [Box<RawValue>; 2] = serde_json::from_str(selection.raw("forecasts")?)?;
            let task_ids: [String; 2] = serde_json::from_str(selection.raw("task_ids")?)?;
            if task_ids.as_slice() != public_shas
                || selection.text("mode")? != mode
                || selection.digest("parameter_sha256")?
                    != payload.object("memory")?.hash("counts")?
            {
                return Err("selection public views or parameters differ".into());
            }
            selection.require_literal("authority", "false")?;
            let mut scores = [0.0; 2];
            for action in 0..2 {
                let ordinal = mode_index * 2 + action;
                let record = RawObject::parse(records[ordinal].get().as_bytes())?;
                let intent = RawObject::parse(original.evaluation_attempts[ordinal])?;
                record.fields("cpu_ns domain_sidecar_sha256 forecast mode ordinal policy_artifact_sha256 public_sha256 status wall_ns")?;
                intent.fields(
                    "domain_sidecar_sha256 mode ordinal policy_artifact_sha256 public_sha256",
                )?;
                let original_record: Box<RawValue> =
                    serde_json::from_slice(original.evaluation_results[ordinal])?;
                if original_record.get() != records[ordinal].get()
                    || record.raw("forecast")? != forecasts[action].get()
                    || record.text("status")? != "RETURNED"
                {
                    return Err(
                        "each forecast must have its original completed query receipt".into(),
                    );
                }
                for row in [&record, &intent] {
                    if row.count("ordinal")? != (ordinal + 1) as u64
                        || row.text("mode")? != mode
                        || row.text("public_sha256")? != public_shas[action]
                        || row.digest("policy_artifact_sha256")? != pins.policy
                        || row.digest("domain_sidecar_sha256")? != pins.domain
                    {
                        return Err("query order, source or artifact mismatch".into());
                    }
                }
                let forecast = record.object("forecast")?;
                forecast.require_literal("authority", "false")?;
                forecast.require_literal("calibrated_risk", "false")?;
                if forecast.text("original_credit_public_sha256")? != public_shas[action] {
                    return Err("forecast belongs to a different original public input".into());
                }
                scores[action] = finite_probability(forecast.raw("score")?)?;
            }
            let winner = if scores[0] < scores[1] {
                0
            } else if scores[1] < scores[0] {
                1
            } else {
                fallback
            };
            let chosen = RawObject::parse(forecasts[winner].get().as_bytes())?;
            let known: bool = serde_json::from_str(chosen.raw("known")?)?;
            let mixture: bool = serde_json::from_str(chosen.raw("conflicts")?)?;
            let eligible = known && !mixture;
            let risk = match selection.raw("selected_risk")? {
                "null" => None,
                value => Some(finite_probability(value)?),
            };
            let decision = if !eligible {
                "unqualified_defer"
            } else if risk.ok_or("eligible original mapping missing")? <= 0.1 {
                "propose_candidate"
            } else {
                "risk_defer"
            };
            let actual = if decision == "propose_candidate" {
                winner
            } else {
                fallback
            };
            let policy: ProspectiveBehaviorPolicyV1 = serde_json::from_str(policies.raw(mode)?)?;
            if serde_json::from_str::<bool>(selection.raw("eligible")?)? != eligible
                || (!eligible && risk.is_some())
                || selection.count("selected_index")? != winner as u64
                || selection.text("decision")? != decision
                || prediction.count("actual_policy_selected_index")? != actual as u64
                || policy.policy_id != format!("ordinary-source-memory-{mode}")
                || policy.public_request_sha256 != request_sha.to_string()
                || policy.source_sha256 != artifact.source_digest().to_string()
                || policy.artifact_sha256 != pins.policy.to_string()
                || policy.candidate_ids
                    != request
                        .candidates
                        .each_ref()
                        .map(|c| c.candidate_id.clone())
                || policy.action_probabilities
                    != [
                        if actual == 0 { 1.0 } else { 0.0 },
                        if actual == 1 { 1.0 } else { 0.0 },
                    ]
            {
                return Err("reported policy differs from actual complete-memory selection".into());
            }
            measured_policies.push(policy);
            measured_risks.push(risk);
        }
        let mut source_parts = vec![
            b"hepta.source-memory-original-query.v1".to_vec(),
            original.request.to_vec(),
            original.plan.to_vec(),
            original.response.to_vec(),
            original.attempt.to_vec(),
        ];
        source_parts.extend(
            original
                .evaluation_attempts
                .iter()
                .chain(original.evaluation_results.iter())
                .map(|x| x.to_vec()),
        );
        for artifact in &artifacts {
            source_parts.extend([
                artifact.policy_bytes().to_vec(),
                artifact.domain_bytes().to_vec(),
            ]);
        }
        let lengths: Vec<_> = source_parts
            .iter()
            .map(|part| (part.len() as u64).to_le_bytes())
            .collect();
        let framed: Vec<_> = source_parts
            .iter()
            .zip(&lengths)
            .flat_map(|(part, length)| [length.as_slice(), part.as_slice()])
            .collect();
        let source_digest = Digest32::of_parts(&framed);
        Ok(Self {
            request,
            artifacts,
            policies: measured_policies
                .try_into()
                .map_err(|_| "two policies required")?,
            development_risks: measured_risks
                .try_into()
                .map_err(|_| "two diagnostic risks required")?,
            cost,
            source_parts,
            source_digest,
            process_elapsed_nanos: original.process_elapsed_nanos,
        })
    }
    pub fn request(&self) -> &SoftwareInferenceRequestV1 {
        &self.request
    }
    pub fn artifacts(&self) -> &[SourceMemoryArtifactV1; 2] {
        &self.artifacts
    }
    pub fn policies(&self) -> &[ProspectiveBehaviorPolicyV1; 2] {
        &self.policies
    }
    /// Nullable old DEV mapping diagnostics. None never means zero risk.
    pub fn development_risks(&self) -> [Option<f64>; 2] {
        self.development_risks
    }
    pub fn cost(&self) -> &SourceMemoryInferenceCostV1 {
        &self.cost
    }
    pub fn source_digest(&self) -> Digest32 {
        self.source_digest
    }
    pub fn source_parts(&self) -> &[Vec<u8>] {
        &self.source_parts
    }
    pub fn process_elapsed_nanos(&self) -> u128 {
        self.process_elapsed_nanos
    }
}

fn finite_probability(raw: &str) -> Result<f64> {
    let value: f64 = raw.parse()?;
    if !value.is_finite() || !(0.0..=1.0).contains(&value) {
        return Err("finite original probability number required".into());
    }
    Ok(value)
}

#[cfg(test)]
#[path = "source_memory_observation_tests.rs"]
mod tests;
