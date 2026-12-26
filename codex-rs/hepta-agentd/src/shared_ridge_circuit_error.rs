//! Preserve acknowledged Decide and Exit records while discarding unusable output.

use codex_hepta_automation::CircuitActivationCompletionV2;
use codex_hepta_automation::CircuitActivationV2;
use codex_hepta_automation::TaskFlowError;
use codex_hepta_intelligence::CellCircuitRouteErrorV1;

use crate::SharedRidgeCellErrorV1;
use crate::SharedRidgeCircuitDecisionAttemptV1;

#[derive(Debug, thiserror::Error)]
pub enum SharedRidgeCircuitErrorV1 {
    #[error("ridge Circuit binding: {0}")]
    Binding(&'static str),
    #[error("current source/model: {0}")]
    Source(#[from] SharedRidgeCellErrorV1),
    #[error("native Circuit: {0}")]
    Route(#[from] CellCircuitRouteErrorV1),
    #[error("Automation owner: {0}")]
    Automation(#[from] TaskFlowError),
    #[error("Decide submission failed or is indeterminate: {source}")]
    DecideCommit {
        attempt: Box<SharedRidgeCircuitDecisionAttemptV1>,
        source: TaskFlowError,
        acknowledged: Option<Box<CircuitActivationV2>>,
        readback_error: Option<Box<SharedRidgeCircuitErrorV1>>,
    },
    #[error("Decide was already acknowledged; historical replay creates no new child frame")]
    HistoricalDecide {
        attempt: Box<SharedRidgeCircuitDecisionAttemptV1>,
        acknowledged: Box<CircuitActivationV2>,
    },
    #[error("Decide acknowledged, but the current numerical path failed: {source}")]
    AfterDecide {
        attempt: Box<SharedRidgeCircuitDecisionAttemptV1>,
        acknowledged: Box<CircuitActivationV2>,
        exit_acknowledged: Option<Box<CircuitActivationV2>>,
        source: Box<SharedRidgeCircuitErrorV1>,
    },
    #[error("read-only Exit submission failed or is indeterminate: {source}")]
    ExitCommit {
        completion: Box<CircuitActivationCompletionV2>,
        source: TaskFlowError,
        acknowledged: Option<Box<CircuitActivationV2>>,
        readback_error: Option<Box<SharedRidgeCircuitErrorV1>>,
    },
}

impl SharedRidgeCircuitErrorV1 {
    pub fn acknowledged_decision(&self) -> Option<&CircuitActivationV2> {
        match self {
            Self::DecideCommit { acknowledged, .. } => acknowledged.as_deref(),
            Self::HistoricalDecide { acknowledged, .. }
            | Self::AfterDecide { acknowledged, .. } => Some(acknowledged),
            _ => None,
        }
    }

    pub fn decision_attempt(&self) -> Option<&SharedRidgeCircuitDecisionAttemptV1> {
        match self {
            Self::DecideCommit { attempt, .. }
            | Self::HistoricalDecide { attempt, .. }
            | Self::AfterDecide { attempt, .. } => Some(attempt),
            _ => None,
        }
    }

    pub fn acknowledged_exit(&self) -> Option<&CircuitActivationV2> {
        match self {
            Self::ExitCommit { acknowledged, .. } => acknowledged.as_deref(),
            Self::AfterDecide {
                exit_acknowledged,
                source,
                ..
            } => exit_acknowledged
                .as_deref()
                .or_else(|| source.acknowledged_exit()),
            _ => None,
        }
    }
}
