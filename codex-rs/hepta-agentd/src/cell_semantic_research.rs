//! Blocking-provider bridge to the same host runtime and original owners.
//! The ordinary bounded owner worker already hosts software prediction. No
//! competing executor, model backend or source queue is created here.

use crate::AgentdIdentity;
use crate::ObservedGoalErrorShadowV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use std::path::Path;
use std::sync::Mutex;

pub struct SoftwareGoalErrorResearchSidecarV1 {
    host: tokio::runtime::Handle,
    shadow: Mutex<ObservedGoalErrorShadowV1>,
}

impl SoftwareGoalErrorResearchSidecarV1 {
    /// Install only in the ordinary provider, which runs in its existing
    /// spawn_blocking owner pool. The handle is the hosting daemon's runtime.
    pub fn new(host: tokio::runtime::Handle, shadow: ObservedGoalErrorShadowV1) -> Self {
        Self {
            host,
            shadow: Mutex::new(shadow),
        }
    }

    pub(crate) fn preflight(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> SemanticPredictionResultV1<()> {
        self.host.block_on(
            self.shadow
                .lock()
                .map_err(|_| "research host poisoned")?
                .preflight(identity, record.snapshot.objective_digest),
        )
    }

    pub(crate) fn observe(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        prediction: &SoftwarePredictionObservationV1,
        attempt: &Path,
    ) -> SemanticPredictionResultV1<()> {
        self.host.block_on(
            self.shadow
                .lock()
                .map_err(|_| "research host poisoned")?
                .score_original(
                    identity,
                    record.snapshot.objective_digest,
                    prediction,
                    &attempt.join("goal-error-research"),
                ),
        )?;
        // No score is returned to the composer. Only the original PRED values
        // enter its canonical input contract and qualified policy checks.
        Ok(())
    }
}
