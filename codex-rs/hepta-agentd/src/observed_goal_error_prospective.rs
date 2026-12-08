//! Predecision evaluation-policy distributions derived from the actual current
//! research head and its parent. These do not change the behavior controller,
//! calibrate either head, or authorize an effect.

use super::ObservedGoalErrorShadowV1;
use crate::AgentdIdentity;
use crate::ProspectiveBehaviorPolicyV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwareInferenceRequestV1;
use crate::SoftwarePredictionObservationV1;
use crate::cell_semantic_wire::public_canonical_bytes;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::path::Path;
use std::sync::Arc;

pub struct ProspectiveGoalErrorPoliciesV1 {
    pub(crate) identity: AgentdIdentity,
    pub(crate) objective: Digest32,
    pub(crate) prediction: Arc<SoftwarePredictionObservationV1>,
    pub(crate) public: SoftwareInferenceRequestV1,
    pub(crate) policies: BTreeMap<String, ProspectiveBehaviorPolicyV1>,
    pub(crate) source: Vec<u8>,
    selection: Digest32,
    candidate: Digest32,
}

impl ProspectiveGoalErrorPoliciesV1 {
    pub fn source_bytes(&self) -> &[u8] {
        &self.source
    }
    pub fn source_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.source)
    }
}

impl ObservedGoalErrorShadowV1 {
    /// Derive both fixed research argmin policies from this exact already-paid
    /// perception. The public-SHA tie break is frozen before behavior sampling.
    pub async fn freeze_prospective_policies(
        &mut self,
        identity: &AgentdIdentity,
        objective: Digest32,
        prediction: Arc<SoftwarePredictionObservationV1>,
        public: SoftwareInferenceRequestV1,
        directory: &Path,
    ) -> SemanticPredictionResultV1<ProspectiveGoalErrorPoliciesV1> {
        if public.candidates != prediction.request().candidates {
            return Err("original registry views differ from actual perception".into());
        }
        let public_digest = Digest32::of_bytes(&public.canonical_bytes()?);
        let scores = self
            .score_original(identity, objective, &prediction, directory)
            .await?;
        let parent = self
            .publication
            .pins
            .predecessor_closure
            .iter()
            .find(|m| m.manifest.artifact_id == self.publication.pins.parent_artifact_id)
            .ok_or("original parent manifest missing")?
            .manifest
            .bytes_digest;
        let candidate = self.manifest.manifest.bytes_digest;
        let mut distribution = BTreeMap::new();
        for (role, field, artifact) in [
            ("baseline", "parent_f64_bits", parent),
            ("candidate", "candidate_f64_bits", candidate),
        ] {
            let rows = scores["predictions"]
                .as_array()
                .ok_or("original research scores missing")?;
            let mut ranked = Vec::new();
            for (index, c) in public.candidates.iter().enumerate() {
                let row = rows
                    .iter()
                    .find(|r| r["candidate_id"] == c.candidate_id)
                    .ok_or("original candidate score missing")?;
                let risk = f64::from_bits(u64::from_str_radix(
                    row[field].as_str().ok_or("original score bits missing")?,
                    16,
                )?);
                if !risk.is_finite() || !(0.0..=1.0).contains(&risk) {
                    return Err("original uncalibrated score out of range".into());
                }
                let view =
                    Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(&c.view)?)?);
                ranked.push((risk, view, index));
            }
            ranked.sort_by(|a, b| a.0.total_cmp(&b.0).then(a.1.as_array().cmp(b.1.as_array())));
            let mut probabilities = [0.0, 0.0];
            probabilities[ranked[0].2] = 1.0;
            distribution.insert(role.to_owned(), (artifact, probabilities));
        }
        let source = serde_json::to_vec(
            &serde_json::json!({"schema":"hepta.current-goal-error-prospective-policy-pair.v1",
            "authority":"DENY_ALL","candidate_adopted":false,"canonical_policy_modified":false,
            "rule":"argmin own uncalibrated GoalError; exact public-view SHA256 tie break",
            "rule_code_sha256":Digest32::of_bytes(include_bytes!("observed_goal_error_prospective.rs")).to_string(),
            "behavior":"separate original OS-random Bernoulli(1/2) producer; no learned behavior execution",
            "registered_public_request":public,"registered_public_request_sha256":public_digest.to_string(),
            "actual_perception_request_sha256":Digest32::of_bytes(&prediction.request().canonical_bytes()?).to_string(),
            "semantic_source_sha256":prediction.source_digest().to_string(),"original_shadow":scores,
            "baseline_artifact_sha256":parent.to_string(),"candidate_artifact_sha256":candidate.to_string(),
            "baseline_probabilities":distribution["baseline"].1,"candidate_probabilities":distribution["candidate"].1,
            "future_window_or_principal_independence_certified":false}),
        )?;
        let source_digest = Digest32::of_bytes(&source);
        let policies = distribution
            .into_iter()
            .map(|(role, (artifact, probabilities))| {
                let policy = ProspectiveBehaviorPolicyV1 {
                    policy_id: format!("goal-error-{role}:{artifact}"),
                    source_sha256: source_digest.to_string(),
                    artifact_sha256: artifact.to_string(),
                    public_request_sha256: public_digest.to_string(),
                    candidate_ids: public.candidates.clone().map(|c| c.candidate_id),
                    action_probabilities: probabilities,
                };
                (role, policy)
            })
            .collect();
        self.preflight(identity, objective).await?;
        crate::cell_semantic_process::write_new(
            &directory.join("prospective-policies.json"),
            &source,
        )?;
        std::fs::File::open(directory)?.sync_all()?;
        Ok(ProspectiveGoalErrorPoliciesV1 {
            identity: identity.clone(),
            objective,
            prediction,
            public,
            policies,
            source,
            selection: self.selection_digest,
            candidate,
        })
    }

    pub(crate) async fn require_prospective_current(
        &mut self,
        policies: &ProspectiveGoalErrorPoliciesV1,
    ) -> SemanticPredictionResultV1<()> {
        if policies.selection != self.selection_digest
            || policies.candidate != self.manifest.manifest.bytes_digest
        {
            return Err(
                "prospective research policies belong to another original selection".into(),
            );
        }
        self.preflight(&policies.identity, policies.objective).await
    }

    pub(crate) async fn require_historical_prospective_current(
        &self,
        policies: &ProspectiveGoalErrorPoliciesV1,
    ) -> SemanticPredictionResultV1<()> {
        if policies.selection != self.selection_digest
            || policies.candidate != self.manifest.manifest.bytes_digest
        {
            return Err("recorded policies belong to another original selection".into());
        }
        self.require_recorded_source_current(&policies.identity, policies.objective)
            .await
    }
}
