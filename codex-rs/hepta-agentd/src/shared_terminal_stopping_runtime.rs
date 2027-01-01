//! Two real registered parameter artifacts, queried in one owner transaction.
//! Exact expected-value comparison remains separate from signed evaluation,
//! independent selection and future task use.

use codex_hepta_types::AuthorityPosture;
use tokio_util::sync::CancellationToken;

use super::MAX_TERMINAL_RESIDENT_MODELS;
use super::ResidentValue;
use super::SharedTerminalRuntimeOwnerV1;
use crate::AgentdState;
use crate::HcsnStoppingComparisonV1;
use crate::PublishedHcsnThreeStepModelV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeModelV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::shared_terminal_clock::SharedTerminalClockV1;

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) fn load_three_step(
        &mut self,
        manifest: codex_hepta_learning_artifacts::LearningArtifactManifestV2,
        snapshot: std::fs::File,
        payload: std::fs::File,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        Self::require_admission(state, cancellation)?;
        self.prune_models();
        if self.models.len() >= MAX_TERMINAL_RESIDENT_MODELS {
            return Err(Error::ModelCapacity);
        }
        let model = PublishedHcsnThreeStepModelV1::load(
            &self.artifacts,
            manifest,
            snapshot,
            payload,
            SharedTerminalClockV1::NativeMilliseconds.now()?,
        )?;
        Self::require_admission(state, cancellation)?;
        Ok(Reply::Loaded(
            self.store_model(ResidentValue::ThreeStep(Box::new(model)))?,
        ))
    }

    pub(super) fn predict_three_step(
        &mut self,
        model: &SharedTerminalRuntimeModelV1,
        clocked_state: u8,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        let mut resident = self.take_model(model)?;
        Self::require_admission(state, cancellation)?;
        let ResidentValue::ThreeStep(head) = &mut resident.model else {
            return Err(Error::Binding("model family"));
        };
        let output = head.predict(
            &self.artifacts,
            clocked_state,
            SharedTerminalClockV1::NativeMilliseconds.now()?,
        )?;
        Self::require_admission(state, cancellation)?;
        self.models.push(resident);
        Ok(Reply::ThreeStepPrediction(output))
    }

    pub(super) fn compare_stopping(
        &mut self,
        candidate: &SharedTerminalRuntimeModelV1,
        baseline: &SharedTerminalRuntimeModelV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        // Removing both before admission means a failed comparison revives neither.
        let mut c = self.take_model(candidate)?;
        let mut b = self.take_model(baseline)?;
        Self::require_admission(state, cancellation)?;
        let ResidentValue::Lattice(candidate_head) = &mut c.model else {
            return Err(Error::Binding("candidate family"));
        };
        let ResidentValue::ThreeStep(baseline_head) = &mut b.model else {
            return Err(Error::Binding("baseline family"));
        };
        let objective = candidate_head.objective_digest()?;
        if objective != baseline_head.objective_digest()? {
            return Err(Error::Binding("comparison objective differs"));
        }
        let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
        let candidate = candidate_head.predict(&self.artifacts, 3, now)?;
        let baseline = baseline_head.predict(&self.artifacts, 0, now)?;
        if candidate.prediction.belief != [1, 2] || baseline.prediction.belief != [1, 2] {
            return Err(Error::Binding("comparison initial belief"));
        }
        let [cn, cd] = candidate.prediction.value.map(i128::from);
        let [bn, bd] = baseline.prediction.value.map(i128::from);
        let numerator = cn * bd - bn * cd;
        let denominator = cd * bd;
        let (mut x, mut y) = (numerator.unsigned_abs(), denominator as u128);
        while y != 0 {
            (x, y) = (y, x % y);
        }
        let factor = i128::try_from(x).map_err(|_| Error::Binding("comparison fraction"))?;
        let difference = [
            i64::try_from(numerator / factor)
                .map_err(|_| Error::Binding("comparison numerator"))?,
            i64::try_from(denominator / factor)
                .map_err(|_| Error::Binding("comparison denominator"))?,
        ];
        Self::require_admission(state, cancellation)?;
        self.models.extend([c, b]);
        Ok(Reply::StoppingComparison(Box::new(
            HcsnStoppingComparisonV1 {
                candidate,
                baseline,
                objective_digest: objective,
                difference,
                authority: AuthorityPosture::DENY_ALL,
            },
        )))
    }
}
