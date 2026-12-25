//! Registered public prediction at the existing qualified invocation boundary.
//! Prediction supplies observations, never owner signatures or execution authority.

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdContextualPhysicalInvocationV1;
use crate::AgentdContextualQualifiedInvocationV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationContextV1;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdPhysicalProductQualifiedInvocationV1;
use crate::AgentdProductQualifiedInvocationV1;
use crate::RetainedSoftwarePredictionProcessV1;
use crate::SoftwareInferenceRequestV1;
use crate::SoftwarePredictionObservationV1;
use crate::cell_semantic_process::retained::Directory;

/// A host registers this public task before objective admission. Model paths,
/// private outcomes and owner credentials are never supplied on the daemon wire.
pub struct RegisteredSoftwareInvocationTaskV1 {
    pub run_id: StableId,
    pub objective_digest: Digest32,
    pub public_request: SoftwareInferenceRequestV1,
}

/// The configured owner composes current published product qualification and
/// independent policy signatures for the actual prediction. Implementations use
/// the supplied original context and must not turn estimates into observed labels.
pub type SoftwareQualifiedOwnerComposerV1 = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
        &SoftwarePredictionObservationV1,
        &AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdProductQualifiedInvocationV1, AgentdError>
    + Send
    + Sync;

/// An explicitly installed physical host additionally supplies its authenticated
/// prompt bytes. This interface cannot fabricate or select a fallback prompt.
pub type SoftwarePhysicalQualifiedOwnerComposerV1 = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
        &SoftwarePredictionObservationV1,
        &AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdPhysicalProductQualifiedInvocationV1, AgentdError>
    + Send
    + Sync;

enum OwnerComposer {
    Qualified(Arc<SoftwareQualifiedOwnerComposerV1>),
    Physical(Arc<SoftwarePhysicalQualifiedOwnerComposerV1>),
}

/// Context-only provider for the registered runtime. The original RunStart and
/// retained writer File are provided by the canonical runner, not by this owner.
pub struct RegisteredSoftwareInvocationProviderV1 {
    predictor: RetainedSoftwarePredictionProcessV1,
    tasks: BTreeMap<StableId, RegisteredSoftwareInvocationTaskV1>,
    attempts: Directory,
    compose: OwnerComposer,
}

impl RegisteredSoftwareInvocationProviderV1 {
    pub fn new(
        predictor: RetainedSoftwarePredictionProcessV1,
        tasks: Vec<RegisteredSoftwareInvocationTaskV1>,
        attempts: PathBuf,
        compose: Arc<SoftwareQualifiedOwnerComposerV1>,
    ) -> Result<Self, AgentdError> {
        Self::with_composer(
            predictor,
            tasks,
            attempts,
            OwnerComposer::Qualified(compose),
        )
    }

    pub fn new_physical(
        predictor: RetainedSoftwarePredictionProcessV1,
        tasks: Vec<RegisteredSoftwareInvocationTaskV1>,
        attempts: PathBuf,
        compose: Arc<SoftwarePhysicalQualifiedOwnerComposerV1>,
    ) -> Result<Self, AgentdError> {
        Self::with_composer(predictor, tasks, attempts, OwnerComposer::Physical(compose))
    }

    fn with_composer(
        predictor: RetainedSoftwarePredictionProcessV1,
        tasks: Vec<RegisteredSoftwareInvocationTaskV1>,
        attempts: PathBuf,
        compose: OwnerComposer,
    ) -> Result<Self, AgentdError> {
        if !(1..=64).contains(&tasks.len()) {
            return Err(invalid("bounded registered tasks required"));
        }
        let attempts = Directory::open(&attempts).map_err(invalid)?;
        attempts.require_private().map_err(invalid)?;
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

    fn prediction(
        &self,
        record: &RunStartRecordV1,
        context: &AgentdIntelligenceInvocationContextV1,
    ) -> Result<SoftwarePredictionObservationV1, AgentdError> {
        context.require_record(record)?;
        context.require_writer()?;
        let task = self
            .tasks
            .get(&record.snapshot.run_id)
            .ok_or_else(|| invalid("objective is outside the registered software support"))?;
        if task.objective_digest != record.snapshot.objective_digest {
            return Err(invalid("registered objective changed"));
        }
        let prediction = self
            .predictor
            .predict(context, task.public_request.clone(), &self.attempts)
            .map_err(invalid)?;
        context.require_record(record)?;
        Ok(prediction)
    }
}

impl AgentdIntelligenceInvocationProviderV1 for RegisteredSoftwareInvocationProviderV1 {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        Err(invalid(
            "original contextual product qualification is required",
        ))
    }

    fn build_product_qualified_in_context(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        context: &AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdContextualQualifiedInvocationV1, AgentdError> {
        let OwnerComposer::Qualified(compose) = &self.compose else {
            return Err(invalid(
                "registered physical composition requires the physical entry",
            ));
        };
        let prediction = self.prediction(record, context)?;
        let qualified = compose(identity, record, &prediction, context)?;
        require_qualified(&qualified, &prediction, identity, record, context)?;
        Ok(AgentdContextualQualifiedInvocationV1::with_prediction(
            qualified, prediction,
        ))
    }

    fn build_physical_product_qualified_in_context(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        context: &AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdContextualPhysicalInvocationV1, AgentdError> {
        let OwnerComposer::Physical(compose) = &self.compose else {
            return Err(invalid(
                "registered provider has no physical prompt composer",
            ));
        };
        let prediction = self.prediction(record, context)?;
        let value = compose(identity, record, &prediction, context)?;
        require_qualified(&value.qualified, &prediction, identity, record, context)?;
        value
            .prompt
            .require_request(&value.qualified.invocation.request)
            .map_err(invalid)?;
        Ok(AgentdContextualPhysicalInvocationV1 {
            qualified: AgentdContextualQualifiedInvocationV1::with_prediction(
                value.qualified,
                prediction,
            ),
            prompt: value.prompt,
        })
    }
}

fn require_qualified(
    qualified: &AgentdProductQualifiedInvocationV1,
    prediction: &SoftwarePredictionObservationV1,
    identity: &AgentdIdentity,
    record: &RunStartRecordV1,
    context: &AgentdIntelligenceInvocationContextV1,
) -> Result<(), AgentdError> {
    context.require_record(record)?;
    context.require_writer()?;
    if qualified.invocation.intuition_product.is_none()
        || qualified.invocation.inputs.signed_evaluation.is_some()
    {
        return Err(invalid(
            "current qualified product and independent policy material required",
        ));
    }
    prediction
        .require_policy_input(&qualified.invocation.inputs.intuition_request)
        .map_err(invalid)?;
    qualified.invocation.validate(identity, record)?;
    Ok(())
}

fn invalid(error: impl std::fmt::Display) -> AgentdError {
    AgentdError::Invalid(format!("registered software invocation: {error}"))
}

#[cfg(test)]
#[path = "registered_software_provider_tests.rs"]
mod tests;
