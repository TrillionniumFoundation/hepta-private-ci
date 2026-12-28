//! Lossless numeric evidence for the existing Native control journal.
//! Signed Q32 values use decimal raw integers, never rounded JSON floats.

use codex_hepta_infer_core::durable_control::native::MAX_NATIVE_NDU_EVIDENCE_BYTES_V1;
use codex_hepta_infer_core::durable_control::native::native_ndu_record_digest_v1;
use codex_hepta_ndu::AxisAggregationRule;
use codex_hepta_ndu::AxisLimit;
use codex_hepta_ndu::AxisValue;
use codex_hepta_ndu::CandidateUtility;
use serde_json::Value;
use serde_json::json;

use super::NativeGenerationStepInputsV1;
use super::NativeGenerationStepQueryV1;
use super::NativeGenerationUseV1;
use super::Result;

fn axes(rows: &[AxisValue]) -> Value {
    Value::Array(
        rows.iter()
            .map(|row| {
                json!({
                    "axis": row.axis.as_str(), "raw_q32": row.value.raw().to_string(),
                })
            })
            .collect(),
    )
}

fn limits(rows: &[AxisLimit]) -> Value {
    Value::Array(
        rows.iter()
            .map(|row| {
                json!({
                    "axis": row.axis.as_str(), "maximum_raw_q32": row.maximum.raw().to_string(),
                })
            })
            .collect(),
    )
}

fn rules(rows: &[AxisAggregationRule]) -> Value {
    Value::Array(
        rows.iter()
            .map(|row| {
                json!({
                    "axis": row.axis.as_str(), "operator": format!("{:?}", row.operator),
                })
            })
            .collect(),
    )
}

fn candidate(row: &CandidateUtility) -> Value {
    json!({
        "candidate_id": row.candidate_id.as_str(),
        "utility": axes(&row.utility), "risk": axes(&row.risk),
        "resource": axes(&row.resource), "uncertainty": axes(&row.uncertainty),
        "support_digest": row.support_digest.to_string(),
        "scalar_score_raw_q32": row.scalar_score.map(|value| value.raw().to_string()),
    })
}

fn hex(bytes: &[u8]) -> String {
    const DIGITS: &[u8; 16] = b"0123456789abcdef";
    let mut value = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        value.push(DIGITS[(byte >> 4) as usize] as char);
        value.push(DIGITS[(byte & 15) as usize] as char);
    }
    value
}

impl NativeGenerationStepInputsV1 {
    pub(crate) fn final_use_evidence(
        &self,
        query: &NativeGenerationStepQueryV1,
        use_at: &NativeGenerationUseV1,
    ) -> Result<String> {
        let NativeGenerationUseV1::FinalUse(final_use) = use_at else {
            return Err("only the original dispatched FinalUse has numerical evidence".into());
        };
        self.require(&self.policy, query, use_at)?;
        let utility = self.policy.utility();
        let policy = self.policy.evaluation();
        let scalarization = self.policy.scalarization().map(|p| {
            json!({
                "profile_id": p.profile_id.as_str(), "weights": axes(&p.weights),
            })
        });
        let utility_profile = json!({
            "profile_id": utility.profile_id.as_str(),
            "axis_registry_digest": utility.axis_registry_digest.to_string(),
            "normalization_manifest_digest": utility.normalization_manifest_digest.to_string(),
            "dimensions": utility.dimensions.iter().map(|(id, direction)|
                json!([id.as_str(), format!("{direction:?}")])).collect::<Vec<_>>(),
            "risk_ceilings": limits(&utility.risk_ceilings),
            "resource_ceilings": limits(&utility.resource_ceilings),
            "required_organs": utility.required_organs.organ_ids.iter()
                .map(|id| id.as_str()).collect::<Vec<_>>(),
        });
        let evaluation_policy = json!({
            "policy_id": policy.policy_id.as_str(),
            "utility_rules": rules(&policy.utility_rules),
            "risk_rules": rules(&policy.risk_rules),
            "resource_rules": rules(&policy.resource_rules),
            "uncertainty_rules": rules(&policy.uncertainty_rules),
            "pareto_absolute_tolerances": axes(&policy.pareto_absolute_tolerances),
        });
        let contributions: Vec<_> = self
            .contributions
            .contributions
            .iter()
            .map(|row| {
                json!({
                    "candidate_id": row.candidate_id.as_str(), "organ_id": row.organ_id.as_str(),
                    "objective_digest": row.objective_digest.to_string(),
                    "generation": row.generation.get().to_string(),
                    "feasibility": format!("{:?}", row.feasibility),
                    "utility": axes(&row.utility), "risk": axes(&row.risk),
                    "resource": axes(&row.resource), "uncertainty": axes(&row.uncertainty),
                    "support_digest": row.support_digest.to_string(),
                })
            })
            .collect();
        let base = &self.evaluation.base;
        let evaluation = json!({
            "objective_digest": base.objective_digest.to_string(),
            "generation": base.generation.get().to_string(),
            "disposition": format!("{:?}", base.disposition),
            "utility_profile_digest": base.utility_profile_digest.to_string(),
            "scalarization_profile_digest": base.scalarization_profile_digest
                .map(|digest| digest.to_string()),
            "evaluated_candidates": base.evaluated_candidates.iter()
                .map(candidate).collect::<Vec<_>>(),
            "rejected_candidates": base.rejected_candidates.iter().map(|row| json!({
                "candidate_id": row.candidate_id.as_str(),
                "reasons": row.reasons.iter().map(|reason| format!("{reason:?}"))
                    .collect::<Vec<_>>(),
            })).collect::<Vec<_>>(),
            "pareto_frontier": base.pareto_frontier.iter().map(candidate).collect::<Vec<_>>(),
        });
        let receipt = self.cell.cell_receipt();
        let state = self.cell.state();
        let cell_numbers = json!({
            "drive_q24": receipt.representation.drive_q24.iter()
                .map(ToString::to_string).collect::<Vec<_>>(),
            "prediction_q24": receipt.representation.prediction_q24.iter()
                .map(ToString::to_string).collect::<Vec<_>>(),
            "policy": receipt.policy.iter().map(|row|
                json!([row.candidate_id.as_str(), row.allowed, row.probability_ppm]))
                .collect::<Vec<_>>(),
            "confidence_ppm": receipt.confidence_ppm, "ood_ppm": receipt.ood_ppm,
            "deadline_exceeded": receipt.deadline_exceeded,
            "selected_candidate_is_not_native_action": receipt.selected_candidate.as_str(),
        });
        let cost = &receipt.cost;
        let cell_cost = json!({
            "model_latency_micros": cost.model_latency_micros.to_string(),
            "queue_age_micros": cost.queue_age_micros.to_string(),
            "resident_bytes": cost.resident_bytes.to_string(),
            "transient_allocation_bytes": cost.transient_allocation_bytes.to_string(),
            "checkpoint_bytes": cost.checkpoint_bytes.to_string(),
            "consumed_input_bytes": cost.consumed_input_bytes.to_string(),
            "truncated_input_bytes": cost.truncated_input_bytes.to_string(),
        });
        let source = json!({
            "query_json_utf8": std::str::from_utf8(query.encoder_input_bytes())?,
            "query_digest": query.encoder_input_digest().to_string(),
            "sequence_identity_digest": self.cell.source_identity().digest()?.to_string(),
            "sequence_source_digest": self.cell.source_identity().base.input_digest.to_string(),
            "hcsq_input_hex": hex(self.cell.input_bytes()),
            "hcsq_input_digest": self.cell.input_digest().to_string(),
            "cell_observation_digest": self.cell.observation_digest().to_string(),
            "cell_source_expires_at_ms": self.cell.source_expires_at_ms().to_string(),
        });
        let cell_owner = json!({
            "scope_digest": state.scope.digest().to_string(),
            "definition_digest": state.definition_digest.to_string(),
            "writer_epoch": state.writer_epoch.to_string(), "revision": state.revision.to_string(),
            "source_frontier": state.source_frontier.to_string(),
            "semantic_request_digest": receipt.semantic_request_digest.to_string(),
            "model_output_digest": receipt.model_output_digest.to_string(),
            "checkpoint_after": receipt.checkpoint_after.to_string(),
        });
        let mut document = json!({
            "schema": "hepta.native-generation.ndu-final-use.v1",
            "native_request_id": query.request_id(),
            "owner_record_digest": native_ndu_record_digest_v1(final_use.native_record())?
                .to_string(),
            "native_record": final_use.native_record(),
            "binding_digest": self.binding_digest.to_string(),
            "source": source, "cell_owner": cell_owner,
            "cell_numbers": cell_numbers, "cell_observed_cost": cell_cost,
        });
        let object = document.as_object_mut().expect("literal object");
        let binding = final_use.binding();
        object.insert("final_use".into(), json!({
            "subject_id": binding.subject_id, "destination_id": binding.destination_id,
            "request_digest": codex_hepta_types::Digest32::from_array(binding.request_sha256).to_string(),
            "scope_digest": codex_hepta_types::Digest32::from_array(binding.scope_sha256).to_string(),
            "payload_digest": codex_hepta_types::Digest32::from_array(binding.payload_sha256).to_string(),
            "observed_now_ms": final_use.now_ms().to_string(),
            "current_use_digest": use_at.digest()?.to_string(),
        }));
        object.insert(
            "fixed_numeric_model_digest".into(),
            self.policy
                .consequence_model_digest()
                .map(|d| json!(d.to_string()))
                .unwrap_or(Value::Null),
        );
        object.insert(
            "source_identity".into(),
            identity(self.cell.source_identity()),
        );
        object.insert(
            "source_template".into(),
            identity(self.policy.source_template()),
        );
        object.insert("utility_profile".into(), utility_profile);
        object.insert("evaluation_policy".into(), evaluation_policy);
        object.insert("scalarization".into(), scalarization.unwrap_or(Value::Null));
        object.insert(
            "contribution_set".into(),
            json!({
                "objective_digest": self.contributions.objective_digest.to_string(),
                "generation": self.contributions.generation.get().to_string(),
                "contributions": contributions,
            }),
        );
        object.insert("evaluation".into(), evaluation);
        object.insert(
            "evaluation_digests".into(),
            json!({
                "v1": base.evaluation_digest.to_string(),
                "policy": self.evaluation.evaluation_policy_digest.to_string(),
                "v2": self.evaluation.evaluation_digest_v2.to_string(),
                "advisory_recommendation": base.advisory_recommendation.as_ref()
                    .map(|id| id.as_str()),
            }),
        );
        object.insert(
            "numeric_producer".into(),
            self.numeric_evidence.clone().unwrap_or(Value::Null),
        );
        object.insert("physical_generation_cost".into(), Value::Null);
        let encoded = serde_json::to_string(&document)?;
        if encoded.len() > MAX_NATIVE_NDU_EVIDENCE_BYTES_V1 {
            return Err("complete native numeric evidence exceeds journal cap".into());
        }
        Ok(encoded)
    }
}

fn identity(id: &codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3) -> Value {
    let base = &id.base;
    let owner = json!({
        "principal_id": base.principal_id.as_str(), "purpose_id": base.purpose_id.as_str(),
        "scope_id": base.scope_id.as_str(), "generation": base.generation.get().to_string(),
        "authority_epoch": base.authority_epoch.to_string(),
        "source_frontier_digest": base.source_frontier_digest.to_string(),
        "input_digest": base.input_digest.to_string(),
    });
    let models = json!({
        "encoder_digest": base.encoder_digest.to_string(), "tokenizer_digest": base.tokenizer_digest.to_string(),
        "preprocessor_digest": base.preprocessor_digest.to_string(),
        "normalizer_digest": base.normalizer_digest.to_string(),
        "quantization_digest": base.quantization_digest.to_string(),
        "preprocessing_digest": id.preprocessing_digest.to_string(), "adapter_digest": id.adapter_digest.to_string(),
    });
    json!({ "owner": owner, "models": models, "modality": format!("{:?}", id.modality) })
}
