//! Durable native Decide precedes the one selected read-only Cell evaluation.
//! No TaskFlow Effect, external callback, parameter installation, or FinalUse
//! occurs here. The caller supplies explicit fixed times and borrowed owners.

use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::CircuitActivationStateV2;
use codex_hepta_automation::CircuitActivationV2;
use codex_hepta_automation::CircuitRunStateV2;
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_intelligence::CellCircuitDecisionV1;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::LoadedSharedRidgeCircuitV1;
use crate::SharedRidgeCircuitDecisionAttemptV1;
use crate::SharedRidgeCircuitErrorV1;
use crate::SharedRidgeCircuitInputV1;
use crate::SharedRidgeCircuitOwnersV1;
use crate::SharedRidgeCircuitTimeV1;
use crate::shared_ridge_circuit_binding as binding;
use crate::shared_ridge_circuit_receipt::read_acknowledgement;
use crate::shared_ridge_circuit_receipt::same_activation;

/// Constructed only after a first durable Decide completion. This frame keeps
/// the exact native decision and batch private and grants no current model use.
/// It is not Clone; historical receipt readback cannot create another frame.
pub struct CommittedSharedRidgeCircuitV1 {
    binding: Digest32,
    input: SharedRidgeCircuitInputV1,
    decision: CellCircuitDecisionV1,
    attempt: SharedRidgeCircuitDecisionAttemptV1,
    acknowledged: CircuitActivationV2,
    child: CircuitActivationV2,
    fence: TaskFlowFence,
}

impl CommittedSharedRidgeCircuitV1 {
    pub fn decision_attempt(&self) -> &SharedRidgeCircuitDecisionAttemptV1 {
        &self.attempt
    }

    pub fn acknowledged_decision(&self) -> &CircuitActivationV2 {
        &self.acknowledged
    }
}

/// Current, read-only numerical output. The auxiliary value/uncertainty of
/// first-hop heads remains uncalibrated. These numbers authorize no effect.
pub struct SharedRidgeCircuitAdvisoryV1 {
    pub decision_attempt: SharedRidgeCircuitDecisionAttemptV1,
    pub acknowledged_decision: CircuitActivationV2,
    pub acknowledged_exit: CircuitActivationV2,
    pub selected_edge: StableId,
    pub decision_digest: Digest32,
    pub router_output: CellHeadOutputV1,
    pub child_output: Option<CellHeadOutputV1>,
    pub output_action_ids: Vec<StableId>,
}

impl LoadedSharedRidgeCircuitV1 {
    /// Consume an activation already claimed by the existing Automation owner.
    /// A failed/unknown commit closes this consumer and only reads the original
    /// owner for acknowledgement; it never changes unknown outcome to dispatch.
    #[allow(
        clippy::too_many_arguments,
        reason = "retain original run, fence, input and owner handles"
    )]
    pub async fn commit_decision(
        &mut self,
        store: &AutomationStore,
        owners: &[SharedRidgeCircuitOwnersV1<'_>],
        run_id: &str,
        activation_id: u32,
        fence: &TaskFlowFence,
        input: SharedRidgeCircuitInputV1,
        time: SharedRidgeCircuitTimeV1,
    ) -> Result<CommittedSharedRidgeCircuitV1, SharedRidgeCircuitErrorV1> {
        let mut state = self
            .state
            .take()
            .ok_or(SharedRidgeCircuitErrorV1::Binding("consumer closed"))?;
        let result = async {
            if input.circuit_binding != self.binding
                || input.digest != binding::input_digest(self.binding, &input.batch)
                || input.batch.cell_ids() != state.roster.as_slice()
                || store.owner_agent_id() != self.consumer.agent_id()
                || &fence.owner_agent_id != self.consumer.agent_id()
            {
                return Err(SharedRidgeCircuitErrorV1::Binding(
                    "input/roster/Automation consumer",
                ));
            }
            let run = store
                .circuit_run_v2(run_id)
                .await?
                .ok_or(SharedRidgeCircuitErrorV1::Binding("missing Circuit run"))?;
            let definition = store
                .circuit_definition_v2(&run.circuit_id, run.circuit_version)
                .await?
                .ok_or(SharedRidgeCircuitErrorV1::Binding(
                    "missing Circuit definition",
                ))?;
            let activation = store
                .circuit_activation_v2(run_id, activation_id)
                .await?
                .ok_or(SharedRidgeCircuitErrorV1::Binding(
                    "missing Decide activation",
                ))?;
            if definition != self.definition
                || run.definition_digest != self.definition.definition_digest
                || activation.node_id != self.definition.entry_node
                || activation.input_digest != input.digest
                || activation.state != CircuitActivationStateV2::Claimed
                || activation.completion.is_some()
            {
                return Err(SharedRidgeCircuitErrorV1::Binding("frozen claimed Decide"));
            }
            state.revalidate(owners, time.model_now).await?;
            let decision = state.policy.evaluate_route(&input.batch)?;
            state.revalidate(owners, time.model_now).await?;
            let completion = binding::decide_completion(
                run_id,
                activation_id,
                self.binding,
                &input.digest,
                &state.policy,
                &decision,
            );
            let attempt = SharedRidgeCircuitDecisionAttemptV1 {
                owner_agent: self.consumer.agent_id().clone(),
                definition_digest: self.definition.definition_digest.clone(),
                activation,
                completion,
            };
            let advance = match store
                .complete_circuit_activation_v2(
                    run_id,
                    activation_id,
                    fence,
                    &attempt.completion,
                    time.automation_now_ms,
                )
                .await
            {
                Ok(advance) => advance,
                Err(source) => {
                    let (acknowledged, readback_error) =
                        match attempt.read_acknowledgement(store).await {
                            Ok(receipt) => (receipt.map(Box::new), None),
                            Err(error) => (None, Some(Box::new(error))),
                        };
                    return Err(SharedRidgeCircuitErrorV1::DecideCommit {
                        attempt: Box::new(attempt),
                        source,
                        acknowledged,
                        readback_error,
                    });
                }
            };
            let acknowledged = advance.completed;
            let post = async {
                if !same_activation(&acknowledged, &attempt.activation)
                    || acknowledged.state != CircuitActivationStateV2::Completed
                    || acknowledged.completion.as_ref() != Some(&attempt.completion)
                {
                    return Err(SharedRidgeCircuitErrorV1::Binding("Decide owner receipt"));
                }
                let child = advance.next_activation.ok_or_else(|| {
                    SharedRidgeCircuitErrorV1::HistoricalDecide {
                        attempt: Box::new(attempt.clone()),
                        acknowledged: Box::new(acknowledged.clone()),
                    }
                })?;
                let edge = self
                    .definition
                    .edges
                    .iter()
                    .find(|edge| edge.edge_id == decision.selected_edge().as_str())
                    .ok_or(SharedRidgeCircuitErrorV1::Binding("selected edge"))?;
                if advance.run_state != CircuitRunStateV2::Running
                    || child.state != CircuitActivationStateV2::Ready
                    || child.completion.is_some()
                    || child.run_id != run_id
                    || child.round != attempt.activation.round
                    || child.node_id != edge.to_node
                    || child.input_digest != input.digest
                    || child.predecessor_activation_id != Some(activation_id)
                {
                    return Err(SharedRidgeCircuitErrorV1::Binding(
                        "selected child activation",
                    ));
                }
                state.revalidate(owners, time.model_now).await?;
                Ok(child)
            }
            .await;
            let child = match post {
                Ok(child) => child,
                Err(error @ SharedRidgeCircuitErrorV1::HistoricalDecide { .. }) => {
                    return Err(error);
                }
                Err(source) => {
                    return Err(SharedRidgeCircuitErrorV1::AfterDecide {
                        attempt: Box::new(attempt),
                        acknowledged: Box::new(acknowledged),
                        exit_acknowledged: None,
                        source: Box::new(source),
                    });
                }
            };
            Ok(CommittedSharedRidgeCircuitV1 {
                binding: self.binding,
                input,
                decision,
                attempt,
                acknowledged,
                child,
                fence: fence.clone(),
            })
        }
        .await;
        if result.is_ok() {
            self.state = Some(state);
        }
        result
    }

    /// Refresh sources and the exact durable Decide, claim only its selected
    /// read-only Exit through Automation, evaluate one native child, and commit
    /// its numerical completion. No generic executable callback is accepted.
    /// The original fence must still have a live lease. The existing owner does
    /// not extend a matching live lease; its required nonzero duration argument
    /// is one millisecond here. An expired original fence cannot be renewed by
    /// this method and must use the existing reconciliation path instead.
    pub async fn evaluate_selected(
        &mut self,
        store: &AutomationStore,
        owners: &[SharedRidgeCircuitOwnersV1<'_>],
        committed: CommittedSharedRidgeCircuitV1,
        time: SharedRidgeCircuitTimeV1,
    ) -> Result<SharedRidgeCircuitAdvisoryV1, SharedRidgeCircuitErrorV1> {
        let mut exit_acknowledged = None;
        let Some(mut state) = self.state.take() else {
            return Err(SharedRidgeCircuitErrorV1::AfterDecide {
                attempt: Box::new(committed.attempt),
                acknowledged: Box::new(committed.acknowledged),
                exit_acknowledged: None,
                source: Box::new(SharedRidgeCircuitErrorV1::Binding("consumer closed")),
            });
        };
        let result = async {
            if committed.binding != self.binding
                || committed.input.circuit_binding != self.binding
                || committed.attempt.definition_digest != self.definition.definition_digest
                || committed.input.digest
                    != binding::input_digest(self.binding, &committed.input.batch)
                || committed.input.batch.cell_ids() != state.roster.as_slice()
            {
                return Err(SharedRidgeCircuitErrorV1::Binding("committed native frame"));
            }
            state.revalidate(owners, time.model_now).await?;
            let acknowledged = committed.attempt.read_acknowledgement(store).await?.ok_or(
                SharedRidgeCircuitErrorV1::Binding("Decide acknowledgement missing"),
            )?;
            if acknowledged != committed.acknowledged {
                return Err(SharedRidgeCircuitErrorV1::Binding(
                    "Decide acknowledgement changed",
                ));
            }
            let child = store
                .claim_next_circuit_activation_v2(
                    committed.attempt.run_id(),
                    &committed.fence,
                    time.automation_now_ms,
                    /*lease_duration_ms*/ 1,
                )
                .await?
                .ok_or(SharedRidgeCircuitErrorV1::Binding(
                    "selected child requires reconciliation",
                ))?;
            if !same_activation(&child, &committed.child)
                || child.state != CircuitActivationStateV2::Claimed
                || child.completion.is_some()
            {
                return Err(SharedRidgeCircuitErrorV1::Binding(
                    "exact selected child claim",
                ));
            }
            state.revalidate(owners, time.model_now).await?;
            let output = state
                .policy
                .evaluate_selected(&committed.decision, &committed.input.batch)?;
            if output
                .as_ref()
                .is_some_and(|output| output.cell_id.as_str() != child.node_id || output.abstain)
            {
                return Err(SharedRidgeCircuitErrorV1::Binding(
                    "selected child identity/abstention",
                ));
            }
            state.revalidate(owners, time.model_now).await?;
            let completion =
                binding::child_completion(&committed.attempt.completion, output.as_ref());
            let advance = match store
                .complete_circuit_activation_v2(
                    committed.attempt.run_id(),
                    child.activation_id,
                    &committed.fence,
                    &completion,
                    time.automation_now_ms,
                )
                .await
            {
                Ok(advance) => advance,
                Err(source) => {
                    let (acknowledged, readback_error) = match read_acknowledgement(
                        store,
                        &committed.attempt.owner_agent,
                        &committed.attempt.definition_digest,
                        &child,
                        &completion,
                    )
                    .await
                    {
                        Ok(receipt) => (receipt.map(Box::new), None),
                        Err(error) => (None, Some(Box::new(error))),
                    };
                    return Err(SharedRidgeCircuitErrorV1::ExitCommit {
                        completion: Box::new(completion),
                        source,
                        acknowledged,
                        readback_error,
                    });
                }
            };
            exit_acknowledged = Some(advance.completed.clone());
            let expected_state = if output.is_some() {
                CircuitRunStateV2::Succeeded
            } else {
                CircuitRunStateV2::Abstained
            };
            if !same_activation(&advance.completed, &child)
                || advance.completed.state != CircuitActivationStateV2::Completed
                || advance.completed.completion.as_ref() != Some(&completion)
                || advance.next_activation.is_some()
                || advance.run_state != expected_state
            {
                return Err(SharedRidgeCircuitErrorV1::Binding(
                    "read-only Exit owner receipt",
                ));
            }
            state.revalidate(owners, time.model_now).await?;
            Ok(SharedRidgeCircuitAdvisoryV1 {
                decision_attempt: committed.attempt.clone(),
                acknowledged_decision: committed.acknowledged.clone(),
                acknowledged_exit: advance.completed,
                selected_edge: committed.decision.selected_edge().clone(),
                decision_digest: committed.decision.decision_digest(),
                router_output: committed.decision.router_output().clone(),
                child_output: output,
                output_action_ids: state.output_actions.clone(),
            })
        }
        .await;
        match result {
            Ok(advisory) => {
                self.state = Some(state);
                Ok(advisory)
            }
            Err(source) => Err(SharedRidgeCircuitErrorV1::AfterDecide {
                attempt: Box::new(committed.attempt),
                acknowledged: Box::new(committed.acknowledged),
                exit_acknowledged: exit_acknowledged.map(Box::new),
                source: Box::new(source),
            }),
        }
    }
}
