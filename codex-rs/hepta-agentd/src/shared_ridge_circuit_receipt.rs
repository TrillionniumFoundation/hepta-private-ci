//! Historical owner receipts are readable without granting a new computation.

use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::CircuitActivationCompletionV2;
use codex_hepta_automation::CircuitActivationStateV2;
use codex_hepta_automation::CircuitActivationV2;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;

use crate::SharedRidgeCircuitErrorV1;

/// Metadata of a native computation actually prepared by this host. It is not
/// a usable head, current grant, lease renewal, or replacement dispatch owner.
/// Retain it when using the existing Automation reconciliation API.
#[derive(Clone, Debug)]
pub struct SharedRidgeCircuitDecisionAttemptV1 {
    pub(crate) owner_agent: AgentId,
    pub(crate) definition_digest: Sha256Digest,
    pub(crate) activation: CircuitActivationV2,
    pub(crate) completion: CircuitActivationCompletionV2,
}

impl SharedRidgeCircuitDecisionAttemptV1 {
    pub fn run_id(&self) -> &str {
        &self.activation.run_id
    }

    pub fn activation_id(&self) -> u32 {
        self.activation.activation_id
    }

    pub fn input_digest(&self) -> &Sha256Digest {
        &self.activation.input_digest
    }

    pub fn completion(&self) -> &CircuitActivationCompletionV2 {
        &self.completion
    }

    /// None means that this exact original activation has no durable completion.
    /// Errors remain errors; neither None nor an error authorizes redispatch.
    pub async fn read_acknowledgement(
        &self,
        store: &AutomationStore,
    ) -> Result<Option<CircuitActivationV2>, SharedRidgeCircuitErrorV1> {
        read_acknowledgement(
            store,
            &self.owner_agent,
            &self.definition_digest,
            &self.activation,
            &self.completion,
        )
        .await
    }
}

pub(crate) async fn read_acknowledgement(
    store: &AutomationStore,
    owner_agent: &AgentId,
    definition_digest: &Sha256Digest,
    expected: &CircuitActivationV2,
    completion: &CircuitActivationCompletionV2,
) -> Result<Option<CircuitActivationV2>, SharedRidgeCircuitErrorV1> {
    if store.owner_agent_id() != owner_agent {
        return Err(SharedRidgeCircuitErrorV1::Binding("acknowledgement owner"));
    }
    let run = store
        .circuit_run_v2(&expected.run_id)
        .await?
        .ok_or(SharedRidgeCircuitErrorV1::Binding("missing original run"))?;
    let definition = store
        .circuit_definition_v2(&run.circuit_id, run.circuit_version)
        .await?
        .ok_or(SharedRidgeCircuitErrorV1::Binding(
            "missing original definition",
        ))?;
    if &run.definition_digest != definition_digest
        || definition.definition_digest != *definition_digest
    {
        return Err(SharedRidgeCircuitErrorV1::Binding(
            "acknowledgement definition",
        ));
    }
    let actual = store
        .circuit_activation_v2(&expected.run_id, expected.activation_id)
        .await?
        .ok_or(SharedRidgeCircuitErrorV1::Binding(
            "missing original activation",
        ))?;
    if !same_activation(&actual, expected) {
        return Err(SharedRidgeCircuitErrorV1::Binding(
            "acknowledgement input/activation",
        ));
    }
    match actual.state {
        CircuitActivationStateV2::Completed if actual.completion.as_ref() == Some(completion) => {
            Ok(Some(actual))
        }
        CircuitActivationStateV2::Completed => Err(SharedRidgeCircuitErrorV1::Binding(
            "different durable completion",
        )),
        CircuitActivationStateV2::Claimed | CircuitActivationStateV2::Ready => {
            if actual.completion.is_some() {
                return Err(SharedRidgeCircuitErrorV1::Binding(
                    "completion on unfinished activation",
                ));
            }
            Ok(None)
        }
    }
}

pub(crate) fn same_activation(left: &CircuitActivationV2, right: &CircuitActivationV2) -> bool {
    left.run_id == right.run_id
        && left.activation_id == right.activation_id
        && left.round == right.round
        && left.node_id == right.node_id
        && left.input_digest == right.input_digest
        && left.predecessor_activation_id == right.predecessor_activation_id
        && left.created_at_ms == right.created_at_ms
}
