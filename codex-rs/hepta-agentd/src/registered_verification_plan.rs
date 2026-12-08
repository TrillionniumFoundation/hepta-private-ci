//! An explicit development controller: verify the registered left program.
//! It never consults a learned risk, calibration, private outcome or adoption.

use crate::ObservedGoalErrorModelV1;
use crate::RegisteredSoftwareProcessConfigV1;
use crate::FrozenSoftwareFeatureBasisV1;
use crate::FrozenSoftwareFeaturesV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwareInferenceRequestV1;
use crate::SoftwarePredictionObservationV1;
use crate::cell_semantic_process::read_pinned;
use crate::registered_execution_basis::RegisteredExecutionBasisV1;
use crate::registered_verification_perception::RegisteredPerceptionContractV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;

pub struct RegisteredVerificationIntentV1 {
    pub subject: AgentId,
    pub run_id: String,
    pub episode_id: String,
    pub objective: Digest32,
    pub workload: Digest32,
    pub sources: BTreeMap<PathBuf, Digest32>,
}

pub struct RegisteredVerificationPlanV1 {
    pub(crate) config: RegisteredSoftwareProcessConfigV1,
    pub(crate) intent: RegisteredVerificationIntentV1,
    pub(crate) request: SoftwareInferenceRequestV1,
    pub(crate) bytes: Vec<u8>,
    pub(crate) digest: Digest32,
    perception: RegisteredPerceptionContractV1,
}

pub(crate) fn controller_code_digest() -> Digest32 {
    Digest32::of_parts(&[
        include_bytes!("registered_verification_plan.rs"),
        include_bytes!("registered_verification_controller.rs"),
        include_bytes!("registered_verification_perception.rs"),
        include_bytes!("registered_fixed_decision.rs"),
        include_bytes!("registered_software_stage.rs"),
        include_bytes!("registered_software_process.rs"),
        include_bytes!("registered_software_result.rs"),
        include_bytes!("registered_execution_basis.rs"),
        include_bytes!("registered_outcome_origin.rs"),
        include_bytes!("registered_software_outcome.rs"),
    ])
}

impl RegisteredVerificationPlanV1 {
    /// Freeze the distinct controller objective before any new model forward
    /// or program observation. This intent is descriptive; FinalUse is separate.
    pub fn new(
        config: RegisteredSoftwareProcessConfigV1,
        intent: RegisteredVerificationIntentV1,
        semantic_parent: &ObservedGoalErrorModelV1,
    ) -> SemanticPredictionResultV1<Self> {
        Self::build(config, intent, RegisteredPerceptionContractV1::Legacy {
            checkpoint: semantic_parent.original_checkpoint()?, encoder: semantic_parent.encoder().clone(),
        })
    }

    /// A new constant-head research epoch uses only the separately pinned full
    /// frozen encoder. No old trained statistics, risk or calibration is read.
    pub fn for_frozen_features(
        config: RegisteredSoftwareProcessConfigV1,
        intent: RegisteredVerificationIntentV1,
        basis: &FrozenSoftwareFeatureBasisV1,
    ) -> SemanticPredictionResultV1<Self> {
        if !intent.sources.contains_key(Path::new("experiments/verification_cell_verify1/software_feature_service.py")) {
            return Err("predeclared feature-only implementation source required".into());
        }
        let implementation = crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(
            intent.sources.iter().map(|(path,digest)|(path.to_string_lossy().into_owned(),digest.to_string())).collect::<BTreeMap<_,_>>()
        )?)?;
        Self::build(config, intent, RegisteredPerceptionContractV1::Frozen { basis: basis.clone(), implementation })
    }

    fn build(config: RegisteredSoftwareProcessConfigV1, intent: RegisteredVerificationIntentV1,
        perception: RegisteredPerceptionContractV1) -> SemanticPredictionResultV1<Self> {
        if [
            &config.python,
            &config.project_root,
            &config.workload,
            &config.attempts_root,
        ]
        .iter()
        .any(|p| !p.is_absolute())
            || !(Duration::from_secs(1)..=Duration::from_secs(30)).contains(&config.maximum_elapsed)
            || !std::fs::symlink_metadata(&config.attempts_root)?.is_dir()
            || !crate::cell_semantic_wire::identifier(&intent.run_id)
            || !crate::cell_semantic_wire::identifier(&intent.episode_id)
            || intent.objective.is_zero()
            || !(10..=64).contains(&intent.sources.len())
        {
            return Err("bounded explicit independent-verification host required".into());
        }
        let package = Path::new("experiments/verification_cell_verify1");
        for name in [
            "__init__.py",
            "software_action.py",
            "software_tasks.py",
            "software_service.py",
            "software_backend.py",
            "torch_backend.py",
            "software_readouts.py",
            "model_heads.py",
            "model_protocol.py",
            "model_backend.py",
        ] {
            if !intent.sources.contains_key(&package.join(name)) {
                return Err("complete original registered actor sources required".into());
            }
        }
        for (name, digest) in &intent.sources {
            if name.to_str().is_none()
                || name.is_absolute()
                || name
                    .components()
                    .any(|v| !matches!(v, Component::Normal(_)))
            {
                return Err("independent actor source path escapes its explicit project".into());
            }
            read_pinned(&config.project_root.join(name), *digest, 512 * 1024)?;
        }
        let workload: serde_json::Value = serde_json::from_slice(&read_pinned(
            &config.workload,
            intent.workload,
            1024 * 1024,
        )?)?;
        if workload["schema"] != "hepta.registered-software-workload.v1" {
            return Err("original registered workload required".into());
        }
        let episodes = workload["episodes"]
            .as_array()
            .ok_or("registered episodes absent")?;
        if !(1..=64).contains(&episodes.len()) {
            return Err("registered episode bound".into());
        }
        let matching = episodes
            .iter()
            .filter(|e| e["episode_id"] == intent.episode_id)
            .collect::<Vec<_>>();
        if matching.len() != 1 {
            return Err("exact registered episode required".into());
        }
        let mut request: SoftwareInferenceRequestV1 =
            serde_json::from_value(matching[0]["public_request"].clone())?;
        request.request_id = intent.run_id.clone();
        request.canonical_bytes()?;
        let ids = request
            .candidates
            .iter()
            .map(|c| c.candidate_id.as_str())
            .collect::<Vec<_>>();
        if ids.len() != 2 || !ids.contains(&"program.left") || !ids.contains(&"program.right") {
            return Err("fixed registered left/right development task required".into());
        }
        for name in ["software_action.py", "software_tasks.py"] {
            if workload["source_sha256"][name] != intent.sources[&package.join(name)].to_string() {
                return Err(
                    "registered workload implementation differs from original source pins".into(),
                );
            }
        }
        let mut value = serde_json::json!({
            "schema":"hepta.explicit-independent-registered-verification-plan.v1",
            "objective":"execute and independently verify exactly the predeclared registered program.left",
            "controller":"fixed public candidate identity; no learned ordering or confidence",
            "controller_code_sha256":controller_code_digest().to_string(),
            "subject":intent.subject.to_string(), "run_id":intent.run_id, "episode_id":intent.episode_id,
            "objective_sha256":intent.objective.to_string(), "workload_sha256":intent.workload.to_string(),
            "public_request":request, "selected_candidate_id":"program.left",
            "implementation":intent.sources.iter().map(|(path,digest)|(path.to_string_lossy().into_owned(),digest.to_string())).collect::<BTreeMap<_,_>>(),
            "maximum_execution_millis":config.maximum_elapsed.as_millis(),
            "qualification":"NONE_REQUIRED_OR_CLAIMED_FOR_FIXED_INDEPENDENT_VERIFICATION",
            "effect_permission":"separate exact current FinalUse grant required", "candidate_authority":"NO_ADOPTION",
        });
        match &perception {
            RegisteredPerceptionContractV1::Legacy { checkpoint, encoder } => {
                value["semantic_checkpoint_sha256"] = serde_json::json!(checkpoint.to_string());
                value["encoder_identity"] = serde_json::to_value(encoder)?;
            }
            RegisteredPerceptionContractV1::Frozen { basis, implementation } => {
                value["schema"] = serde_json::json!("hepta.explicit-frozen-feature-registered-verification-plan.v1");
                value["feature_basis_sha256"] = serde_json::json!(basis.digest().to_string());
                value["encoder_identity"] = serde_json::to_value(basis.encoder())?;
                value["feature_implementation_sha256"] = serde_json::json!(Digest32::of_bytes(implementation).to_string());
                value["input_profile"] = serde_json::json!("full-1024-frozen-features; no legacy head or calibration");
                value["feedback_profile"] = serde_json::json!("native original reception only; separate Dataset and ModelUpdate required");
            }
        }
        let bytes = serde_json::to_vec(&value)?;
        Ok(Self {
            config,
            intent,
            request,
            digest: Digest32::of_bytes(&bytes),
            bytes,
            perception,
        })
    }
    pub fn request(&self) -> &SoftwareInferenceRequestV1 {
        &self.request
    }
    pub fn source_bytes(&self) -> &[u8] {
        &self.bytes
    }
    pub fn source_digest(&self) -> Digest32 {
        self.digest
    }
    pub(crate) fn basis(&self) -> RegisteredExecutionBasisV1 {
        RegisteredExecutionBasisV1::IndependentVerification {
            plan: self.digest,
            workload: self.intent.workload,
        }
    }
    pub(crate) fn require_prediction(
        &self,
        prediction: &SoftwarePredictionObservationV1,
    ) -> SemanticPredictionResultV1<()> {
        self.perception.require_prediction(&self.request, prediction)
    }
    pub(crate) fn require_features(&self, features: &FrozenSoftwareFeaturesV1) -> SemanticPredictionResultV1<()> {
        self.perception.require_features(&self.request, features)
    }
}
