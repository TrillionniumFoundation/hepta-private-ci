//! Live public software perception at the ordinary invocation-provider seam.
//! The configured owner composer still supplies all seven owners' current
//! inputs and independent signatures. A prediction grants no authority.

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::SoftwareInferenceRequestV1;
use crate::SoftwarePredictionObservationV1;
use crate::SoftwarePredictionProcessV1;

/// Host registration before the objective is admitted or any outcome observed.
/// Only the public view is sent to the actual model subprocess.
pub struct RegisteredSoftwareInvocationTaskV1 {
    pub run_id: StableId,
    pub objective_digest: Digest32,
    pub public_request: SoftwareInferenceRequestV1,
}

/// Existing owner composition supplied by the host, after live model work.
/// Its signatures must describe the actual prediction and frozen qualification;
/// it must not reclassify the predictor's estimates as observed task outcomes.
pub type SoftwareOwnerComposerV1 = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
        &SoftwarePredictionObservationV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError>
    + Send
    + Sync;

/// Host composition after the live prediction, with later predecessor-bound inputs.
pub type SoftwareStagedOwnerComposerV1 = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
        &SoftwarePredictionObservationV1,
    ) -> Result<crate::AgentdStagedIntelligenceInvocationV1, AgentdError>
    + Send
    + Sync;

enum OwnerComposer {
    Prepared(Arc<SoftwareOwnerComposerV1>),
    Staged(Arc<SoftwareStagedOwnerComposerV1>),
}

/// Concrete ordinary Agentd provider. It never accepts model paths, weights,
/// trust keys, labels, hidden tests or execution permissions from daemon wire.
pub struct RegisteredSoftwareInvocationProviderV1 {
    predictor: SoftwarePredictionProcessV1,
    tasks: BTreeMap<StableId, RegisteredSoftwareInvocationTaskV1>,
    attempts: PathBuf,
    compose: OwnerComposer,
}

impl RegisteredSoftwareInvocationProviderV1 {
    pub fn new(
        predictor: SoftwarePredictionProcessV1,
        tasks: Vec<RegisteredSoftwareInvocationTaskV1>,
        attempts: PathBuf,
        compose: Arc<SoftwareOwnerComposerV1>,
    ) -> Result<Self, AgentdError> {
        Self::with_composer(predictor, tasks, attempts, OwnerComposer::Prepared(compose))
    }

    /// The actual public prediction is produced/recovered first; later NDU and
    /// selected-context inputs are constructed inside the canonical owner worker.
    /// This installs no evaluator key and grants no new execution purpose.
    pub fn new_staged(
        predictor: SoftwarePredictionProcessV1,
        tasks: Vec<RegisteredSoftwareInvocationTaskV1>,
        attempts: PathBuf,
        compose: Arc<SoftwareStagedOwnerComposerV1>,
    ) -> Result<Self, AgentdError> {
        Self::with_composer(predictor, tasks, attempts, OwnerComposer::Staged(compose))
    }

    fn with_composer(
        predictor: SoftwarePredictionProcessV1,
        tasks: Vec<RegisteredSoftwareInvocationTaskV1>,
        attempts: PathBuf,
        compose: OwnerComposer,
    ) -> Result<Self, AgentdError> {
        if !(1..=64).contains(&tasks.len()) || !attempts.is_absolute() || !attempts.is_dir() {
            return Err(invalid(
                "bounded registered tasks and existing host attempt root required",
            ));
        }
        let mut registered = BTreeMap::new();
        for task in tasks {
            task.public_request.canonical_bytes().map_err(invalid)?;
            if task.objective_digest.is_zero()
                || task.public_request.request_id != task.run_id.as_str()
                || registered.insert(task.run_id.clone(), task).is_some()
            {
                return Err(invalid("unique run-bound public task required"));
            }
        }
        Ok(Self {
            predictor,
            tasks: registered,
            attempts,
            compose,
        })
    }
}

impl AgentdIntelligenceInvocationProviderV1 for RegisteredSoftwareInvocationProviderV1 {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        if matches!(&self.compose, OwnerComposer::Staged(_)) {
            return Err(invalid("staged invocation requires the build_plan entry"));
        }
        match self.build_plan(identity, record)? {
            crate::AgentdIntelligenceInvocationPlanV1::Prepared(value) => Ok(value),
            crate::AgentdIntelligenceInvocationPlanV1::Staged(_) => {
                Err(invalid("prepared composer returned a staged invocation"))
            }
        }
    }

    fn build_plan(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<crate::AgentdIntelligenceInvocationPlanV1, AgentdError> {
        let task = self
            .tasks
            .get(&record.snapshot.run_id)
            .ok_or_else(|| invalid("objective is outside the registered software support"))?;
        if task.objective_digest != record.snapshot.objective_digest {
            return Err(invalid("registered objective changed"));
        }
        let request = task.public_request.clone();
        let request_digest = Digest32::of_bytes(&request.canonical_bytes().map_err(invalid)?);
        let attempt = self.attempts.join(request_digest.to_string());
        // An earlier interrupted attempt is never repeated. Recovery requires
        // its exact terminal receipt; missing/failed terminals remain refused.
        let prediction = if attempt.exists() {
            self.predictor.recover_completed(request, &attempt)
        } else {
            self.predictor.predict_in_new_directory(request, &attempt)
        }
        .map_err(invalid)?;
        match &self.compose {
            OwnerComposer::Prepared(compose) => {
                let mut invocation = compose(identity, record, &prediction)?;
                if invocation.semantic_prediction.is_some()
                    || invocation.intuition_product.is_none()
                    || (invocation.inputs.signed_evaluation.is_some()
                        == invocation.inputs.bounded_execution_readiness.is_some())
                {
                    return Err(invalid(
                        "actual current owner signatures and sole live prediction required",
                    ));
                }
                prediction
                    .require_policy_input(&invocation.inputs.intuition_request)
                    .map_err(invalid)?;
                invocation.semantic_prediction = Some(prediction);
                invocation.validate(identity, record)?;
                Ok(crate::AgentdIntelligenceInvocationPlanV1::Prepared(
                    invocation,
                ))
            }
            OwnerComposer::Staged(compose) => {
                let mut invocation = compose(identity, record, &prediction)?;
                if invocation.semantic_prediction.is_some()
                    || invocation.intuition_product.is_none()
                {
                    return Err(invalid(
                        "actual policy material and sole live prediction required",
                    ));
                }
                prediction
                    .require_policy_input(&invocation.inputs.intuition_request)
                    .map_err(invalid)?;
                invocation.semantic_prediction = Some(prediction);
                let plan = crate::AgentdIntelligenceInvocationPlanV1::Staged(invocation);
                plan.validate(identity, record)?;
                Ok(plan)
            }
        }
    }
}

fn invalid(error: impl std::fmt::Display) -> AgentdError {
    AgentdError::Invalid(format!("registered software invocation: {error}"))
}
