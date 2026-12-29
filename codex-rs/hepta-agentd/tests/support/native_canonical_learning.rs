//! Test-only bridge from the actual selected native model into canonical inputs.
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_agentd::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::TestResult;
use crate::owners::id;

#[derive(Clone, Debug)]
pub(crate) struct PredictionTrace {
    pub generation: u64,
    pub model: Digest32,
    pub action: StableId,
    pub value: FixedQ32,
    pub learned: bool,
    pub synthetic: Option<bool>,
    pub authority: Option<codex_hepta_types::AuthorityPosture>,
}

pub(crate) struct LearningProvider {
    pub owner: Arc<AgentdIntuitionPolicyOwnerV1>,
    pub handle: SharedTerminalRuntimeHandleV1,
    trace: Mutex<Vec<PredictionTrace>>,
}

pub(super) struct InvocationSelection {
    pub selected: AgentdIntuitionPolicySelectionV1,
    pub value: FixedQ32,
    pub predecessor: Digest32,
}

impl LearningProvider {
    pub fn new(
        owner: Arc<AgentdIntuitionPolicyOwnerV1>,
        handle: SharedTerminalRuntimeHandleV1,
    ) -> Self {
        Self {
            owner,
            handle,
            trace: Mutex::new(Vec::new()),
        }
    }

    pub fn trace(&self) -> TestResult<Vec<PredictionTrace>> {
        Ok(self
            .trace
            .lock()
            .map_err(|_| "prediction trace lock")?
            .clone())
    }

    pub(super) async fn prepare(&self) -> TestResult<InvocationSelection> {
        let selected = self.owner.snapshot()?;
        let (value, learned, synthetic, authority) = if let Some(model) = selected.model() {
            let SharedTerminalRuntimeReplyV1::Prediction(prediction) = self
                .handle
                .call(SharedTerminalRuntimeRequestV1::Predict {
                    model: model.clone(),
                    sensor: id("canonical.trained-state")?,
                    action: id("read")?,
                })
                .await?
            else {
                return Err("selected model did not produce a prediction".into());
            };
            if !prediction.learned {
                return Err("selected cell did not learn this action".into());
            }
            (
                prediction.value,
                prediction.learned,
                Some(prediction.synthetic),
                Some(prediction.authority),
            )
        } else {
            // An explicit configured baseline, never labelled a learned model.
            (FixedQ32::from_raw(/*raw*/ 17), false, None, None)
        };
        let SharedTerminalRuntimeReplyV1::Snapshot(snapshot) = self
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await?
        else {
            return Err("current canonical predecessor unavailable".into());
        };
        self.trace
            .lock()
            .map_err(|_| "prediction trace lock")?
            .push(PredictionTrace {
                generation: selected.revision().generation().get(),
                model: selected.revision().model_artifact_digest(),
                action: id("read")?,
                value,
                learned,
                synthetic,
                authority,
            });
        Ok(InvocationSelection {
            selected,
            value,
            predecessor: snapshot.head_digest,
        })
    }
}
