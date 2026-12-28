//! Native resident-model admission into the unique policy selection owner.

use std::sync::Arc;

use codex_hepta_bellman_operator::TabularPayloadError;
use codex_hepta_types::StableId;
use tokio_util::sync::CancellationToken;

use super::ResidentValue;
use super::SharedTerminalRuntimeErrorV1;
use super::SharedTerminalRuntimeModelV1;
use super::SharedTerminalRuntimeOwnerV1;
use super::SharedTerminalRuntimeReplyV1;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyRevisionV1;
use crate::AgentdState;
use crate::PreparedAgentdIntuitionDecisionV3;
use crate::SharedTerminalCellError;
use crate::shared_terminal_clock::SharedTerminalClockV1;
use crate::shared_terminal_publication::SharedTerminalPublicationErrorV1;

impl SharedTerminalRuntimeOwnerV1 {
    #[allow(clippy::too_many_arguments)]
    pub(super) async fn adopt_policy(
        &mut self,
        expected: AgentdIntuitionPolicyRevisionV1,
        host: Arc<AgentdIntuitionPolicyHostV1>,
        prepared: PreparedAgentdIntuitionDecisionV3,
        model: SharedTerminalRuntimeModelV1,
        sensor: StableId,
        action: StableId,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
        let owner =
            state
                .intuition_policy_owner
                .get()
                .ok_or(SharedTerminalRuntimeErrorV1::Binding(
                    "policy selection owner absent",
                ))?;
        owner.require_learning_sink(&self.learning)?;
        let mut resident = self.take_model(&model)?;
        let ResidentValue::Terminal(terminal) = &mut resident.model else {
            return Err(SharedTerminalRuntimeErrorV1::Binding("policy model family"));
        };
        let learning = Arc::clone(&self.learning);
        let clock = SharedTerminalClockV1::NativeMilliseconds;
        // Revalidate original source permissions, the dataset and the real
        // artifact registry/payload before admitting a resident model.
        let prediction = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(SharedTerminalRuntimeErrorV1::NotReady),
            prediction = self.replay.predict_with_ledger_check(
                terminal,
                &self.artifacts,
                &sensor,
                &action,
                clock,
                |candidate, _| {
                    learning.with_writer(|writer| {
                        Self::require_admission(state, cancellation)
                            .map_err(|_| SharedTerminalCellError::Binding("native owner admission"))?;
                        candidate.revalidate_ledger(writer, clock.now()?)
                    }).map_err(|_| SharedTerminalCellError::Binding("learning owner unavailable"))?
                },
            ) => prediction,
        };
        if matches!(
            &prediction,
            Err(SharedTerminalCellError::Publication(
                SharedTerminalPublicationErrorV1::Payload(TabularPayloadError::UnsupportedCell)
            ))
        ) {
            // The original source and registry checks succeeded, and the inner
            // payload cache retained this valid model. Restore its outer handle
            // too; lack of a requested cell must not revoke other learned cells.
            self.models.push(resident);
            return Err(SharedTerminalRuntimeErrorV1::UncoveredCell { sensor, action });
        }
        // Source, registry and admission failures still discard the resident.
        prediction?;
        let adoption = owner.adopt(
            expected,
            host,
            prepared,
            model,
            terminal.candidate(),
            || {
                Self::require_admission(state, cancellation)?;
                Ok(clock.now()?)
            },
        );
        // A stale CAS does not revoke an otherwise current resident model.
        self.models.push(resident);
        Ok(SharedTerminalRuntimeReplyV1::PolicyAdopted(Box::new(
            adoption?,
        )))
    }
}
