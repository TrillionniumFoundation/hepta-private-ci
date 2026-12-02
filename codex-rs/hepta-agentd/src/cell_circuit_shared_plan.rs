//! Prepare shared numerical input only from each member's real Observe chain.

use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::CircuitActivationStateV2;
use codex_hepta_automation::CircuitDefinitionV2;
use codex_hepta_automation::CircuitSharedComputationMemberV2;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_neuron::CELL_ACTION_HEAD_INPUT_RECIPE_V1;
use codex_hepta_neuron::CellActionHeadBatchBindingV1;
use codex_hepta_neuron::CellActionHeadBatchRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellCircuitAdvanceRequestV1;
use crate::CellCircuitErrorV1;
use crate::CellCircuitRoutePlanV1;
use crate::cell_circuit_observation::load_frozen_observation;

pub const CELL_CIRCUIT_SHARED_PROFILE_V1: &str = "agentd-witnessed-cell-shared-circuit-v1";

pub(super) struct PreparedShared {
    pub numerical: CellActionHeadBatchRequestV1,
    pub numerical_digest: Digest32,
    pub work_digest: Digest32,
    pub bytes: Vec<u8>,
    pub members: Vec<CircuitSharedComputationMemberV2>,
    pub definitions: Vec<CircuitDefinitionV2>,
}

pub(super) fn plans_digest(
    binding: &CellActionHeadBatchBindingV1,
    plans: &[CellCircuitRoutePlanV1],
) -> Result<Digest32, CellCircuitErrorV1> {
    if !(1..=32).contains(&plans.len())
        || plans.len() != binding.heads.len()
        || binding.source.projection_recipe_digest
            != Digest32::of_bytes(CELL_ACTION_HEAD_INPUT_RECIPE_V1.as_bytes())
    {
        return Err(CellCircuitErrorV1::Invalid(
            "shared Circuit source recipe or member count",
        ));
    }
    let mut policies = Vec::with_capacity(plans.len());
    for (plan, head) in plans.iter().zip(&binding.heads) {
        if plan.source_scope != binding.source.scope
            || head.head_generation != head.feature_generation
        {
            return Err(CellCircuitErrorV1::Invalid(
                "shared Circuit exact source or generation",
            ));
        }
        policies.push(plan.policy_digest(head)?);
    }
    let bytes = serde_json::to_vec(&(
        CELL_CIRCUIT_SHARED_PROFILE_V1,
        binding.binding_digest.into_array(),
        policies,
    ))
    .map_err(|_| CellCircuitErrorV1::Invalid("shared Circuit plan encoding"))?;
    Ok(Digest32::of_bytes(&bytes))
}

pub(super) fn validate_queued(
    request: &CellCircuitAdvanceRequestV1,
) -> Result<(), CellCircuitErrorV1> {
    if request.activation_id == 0
        || request.activation_id > 65_536
        || request.fence.generation == 0
        || [
            &request.run_id,
            &request.fence.owner_id,
            &request.fence.fencing_token,
        ]
        .into_iter()
        .any(|s| s.is_empty() || s.len() > 256 || s.chars().any(char::is_control))
    {
        return Err(CellCircuitErrorV1::Invalid(
            "shared Circuit queued request bounds",
        ));
    }
    if let Some(lookup) = &request.observation {
        lookup.to_bytes()?;
    }
    Ok(())
}

pub(super) async fn prepare_shared(
    store: &AutomationStore,
    binding: &CellActionHeadBatchBindingV1,
    plans: &[CellCircuitRoutePlanV1],
    policy_digest: Digest32,
    requests: &[CellCircuitAdvanceRequestV1],
) -> Result<PreparedShared, CellCircuitErrorV1> {
    if requests.len() != plans.len() {
        return Err(CellCircuitErrorV1::Invalid("shared Circuit member count"));
    }
    let mut first = None;
    let mut definitions = Vec::with_capacity(requests.len());
    let mut members = Vec::with_capacity(requests.len());
    let mut commitments = Vec::with_capacity(requests.len());
    for (index, ((request, plan), head)) in
        requests.iter().zip(plans).zip(&binding.heads).enumerate()
    {
        validate_queued(request)?;
        if request.observation.is_some()
            || requests[..index].iter().any(|p| p.run_id == request.run_id)
        {
            return Err(CellCircuitErrorV1::Invalid(
                "shared Decide requires distinct Circuit runs",
            ));
        }
        let run = store
            .circuit_run_v2(&request.run_id)
            .await?
            .ok_or(CellCircuitErrorV1::Invalid("shared Circuit run missing"))?;
        let definition = store
            .circuit_definition_v2(&run.circuit_id, run.circuit_version)
            .await?
            .ok_or(CellCircuitErrorV1::Invalid(
                "shared Circuit definition missing",
            ))?;
        plan.validate_definition(head, &definition)?;
        let activation = store
            .circuit_activation_v2(&request.run_id, request.activation_id)
            .await?
            .ok_or(CellCircuitErrorV1::Invalid(
                "shared Circuit activation missing",
            ))?;
        if run.definition_digest != definition.definition_digest
            || activation.node_id != plan.decide_node_id
            || activation.state == CircuitActivationStateV2::Ready
        {
            return Err(CellCircuitErrorV1::Invalid(
                "shared Circuit definition or Decide claim",
            ));
        }
        let observation =
            load_frozen_observation(store, &request.run_id, &activation, head, plan).await?;
        if observation.source_frontier != binding.source.source_frontier.into_array()
            || first.as_ref().is_some_and(|prior| prior != &observation)
        {
            return Err(CellCircuitErrorV1::Invalid(
                "shared Circuit observations are not identical",
            ));
        }
        commitments.push((
            request.run_id.as_str(),
            request.activation_id,
            activation.input_digest.clone(),
            definition.definition_digest.clone(),
            activation.predecessor_activation_id,
        ));
        members.push(CircuitSharedComputationMemberV2 {
            run_id: request.run_id.clone(),
            activation_id: request.activation_id,
            input_digest: activation.input_digest,
            fence: request.fence.clone(),
        });
        definitions.push(definition);
        first = Some(observation);
    }
    let observation = first.ok_or(CellCircuitErrorV1::Invalid(
        "shared Circuit observation missing",
    ))?;
    // Fences do not enter numerical identity: readback can use a later legitimate
    // member fence for adoption. The store separately binds original claim/fences.
    let key = serde_json::to_vec(&(
        CELL_CIRCUIT_SHARED_PROFILE_V1,
        policy_digest.into_array(),
        &commitments,
        observation.digest().into_array(),
    ))
    .map_err(|_| CellCircuitErrorV1::Invalid("shared Circuit request identity encoding"))?;
    let numerical = CellActionHeadBatchRequestV1 {
        request_id: StableId::new(format!("shared-circuit:{}", Digest32::of_bytes(&key)))
            .map_err(|_| CellCircuitErrorV1::Invalid("shared Circuit request identity"))?,
        binding_digest: binding.binding_digest,
        source: binding.source.clone(),
        source_evidence_digest: observation.digest(),
        input_digest: Digest32::from_array(observation.input_digest),
        input_q24: observation.activation_q24.clone(),
    };
    let numerical_digest = numerical
        .digest_for(binding)
        .map_err(|_| CellCircuitErrorV1::Invalid("shared Circuit numerical preflight"))?;
    let bytes = serde_json::to_vec(&(
        CELL_CIRCUIT_SHARED_PROFILE_V1,
        policy_digest.into_array(),
        &commitments,
        observation,
        numerical_digest.into_array(),
    ))
    .map_err(|_| CellCircuitErrorV1::Invalid("shared Circuit request encoding"))?;
    if bytes.len() > codex_hepta_automation::MAX_CIRCUIT_SHARED_BYTES_V2 {
        return Err(CellCircuitErrorV1::Invalid(
            "shared Circuit request byte limit",
        ));
    }
    Ok(PreparedShared {
        numerical,
        numerical_digest,
        work_digest: Digest32::of_bytes(&bytes),
        bytes,
        members,
        definitions,
    })
}

pub(super) fn sha(digest: Digest32) -> Result<Sha256Digest, CellCircuitErrorV1> {
    Sha256Digest::parse(digest.to_string())
        .map_err(|_| CellCircuitErrorV1::Invalid("shared Circuit digest"))
}
