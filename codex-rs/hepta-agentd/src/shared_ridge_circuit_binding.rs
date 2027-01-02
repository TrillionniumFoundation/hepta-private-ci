//! Canonical bindings and a capability-free graph for the numerical host.

use codex_hepta_automation::CircuitActivationCompletionV2;
use codex_hepta_automation::CircuitDecisionReceiptV2;
use codex_hepta_automation::CircuitDefinitionV2;
use codex_hepta_automation::CircuitEdgeV2;
use codex_hepta_automation::CircuitNodeRoleV2;
use codex_hepta_automation::CircuitNodeV2;
use codex_hepta_automation::CircuitPortV2;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence::CellCircuitDecisionV1;
use codex_hepta_intelligence::CellCircuitRoutePolicyV1;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::Digest32;

use crate::SharedRidgeCircuitConfigV1;
use crate::SharedRidgeCircuitErrorV1;
use crate::shared_ridge_circuit::SharedRidgeCircuitMemberStateV1;

pub(crate) fn bridge(value: Digest32) -> Sha256Digest {
    Sha256Digest::for_bytes(value.as_array())
}

fn append(bytes: &mut Vec<u8>, value: &[u8]) {
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}

pub(crate) fn definition(
    config: SharedRidgeCircuitConfigV1,
    members: &[SharedRidgeCircuitMemberStateV1],
    policy: &CellCircuitRoutePolicyV1,
    consumer: &FederationConsumerAccess,
) -> Result<CircuitDefinitionV2, SharedRidgeCircuitErrorV1> {
    let schema = bridge(members[0].source.profile.feature_schema_digest());
    let port = || CircuitPortV2::new("features", schema.clone());
    let router = members[0].source.profile.cell_id().as_str();
    let mut nodes = vec![
        CircuitNodeV2::new(router, CircuitNodeRoleV2::Decide)
            .with_ports(vec![port()?], vec![port()?]),
    ];
    let mut edges = Vec::new();
    let mut bundle = b"hepta.shared-ridge.circuit.source-bundle.v1\0".to_vec();
    append(&mut bundle, consumer.agent_id().as_str().as_bytes());
    append(&mut bundle, consumer.workspace_sha256().as_str().as_bytes());
    for member in members {
        append(
            &mut bundle,
            member.source.profile.cell_id().as_str().as_bytes(),
        );
        append(
            &mut bundle,
            member.source.profile.parameter_scope()?.as_bytes(),
        );
        bundle.extend_from_slice(member.artifact_binding.as_array());
        bundle.extend_from_slice(member.head_digest.as_array());
        bundle.extend_from_slice(member.source.row_sources.digest().as_array());
    }
    let routed_actions = members[0]
        .source
        .profile
        .action_ids()
        .iter()
        .filter(|action| action.as_str() != "abstain");
    for (action, member) in routed_actions.zip(&members[1..]) {
        let child = member.source.profile.cell_id().as_str();
        nodes.push(
            CircuitNodeV2::new(child, CircuitNodeRoleV2::ExitSuccess)
                .with_ports(vec![port()?], vec![]),
        );
        edges.push(CircuitEdgeV2::new(
            action.as_str(),
            router,
            "features",
            child,
            "features",
        ));
    }
    nodes.push(
        CircuitNodeV2::new(config.abstain_node.as_str(), CircuitNodeRoleV2::ExitAbstain)
            .with_ports(vec![port()?], vec![]),
    );
    edges.push(CircuitEdgeV2::new(
        config.abstain_edge.as_str(),
        router,
        "features",
        config.abstain_node.as_str(),
        "features",
    ));
    Ok(CircuitDefinitionV2::new(
        config.circuit_id,
        config.version,
        /*predecessor_digest*/ None,
        /*compatibility_source_digest*/ None,
        router,
        nodes,
        edges,
        vec![],
        bridge(policy.policy_digest()),
        Sha256Digest::for_bytes(&bundle),
        config.resource_profile_digest,
        /*max_rounds*/ 1,
        /*max_activations*/ 2,
    )?)
}

pub(crate) fn circuit_binding(
    definition: &CircuitDefinitionV2,
    consumer: &FederationConsumerAccess,
) -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.shared-ridge.circuit.binding.v1\0",
        definition.definition_digest.as_str().as_bytes(),
        consumer.agent_id().as_str().as_bytes(),
        consumer.workspace_sha256().as_str().as_bytes(),
    ])
}

pub(crate) fn input_digest(binding: Digest32, batch: &SharedFeatureBatchV1) -> Sha256Digest {
    let mut bytes = b"hepta.shared-ridge.circuit.input.v1\0".to_vec();
    bytes.extend_from_slice(binding.as_array());
    append(&mut bytes, batch.request_id().as_str().as_bytes());
    bytes.extend_from_slice(batch.input_digest().as_array());
    bytes.extend_from_slice(batch.feature_digest().as_array());
    bytes.extend_from_slice(batch.encoder_digest().as_array());
    bytes.extend_from_slice(&batch.generation().get().to_be_bytes());
    for cell in batch.cell_ids() {
        append(&mut bytes, cell.as_str().as_bytes());
    }
    Sha256Digest::for_bytes(&bytes)
}

pub(crate) fn decide_completion(
    run_id: &str,
    activation_id: u32,
    binding: Digest32,
    input: &Sha256Digest,
    policy: &CellCircuitRoutePolicyV1,
    decision: &CellCircuitDecisionV1,
) -> CircuitActivationCompletionV2 {
    let mut bytes = b"hepta.shared-ridge.circuit.decide.v1\0".to_vec();
    append(&mut bytes, run_id.as_bytes());
    bytes.extend_from_slice(&activation_id.to_be_bytes());
    bytes.extend_from_slice(binding.as_array());
    append(&mut bytes, input.as_str().as_bytes());
    bytes.extend_from_slice(decision.decision_digest().as_array());
    let receipt = Sha256Digest::for_bytes(&bytes);
    CircuitActivationCompletionV2 {
        completion_id: format!("hepta.ridge.decide.v1:{}", receipt.as_str()),
        output_digest: input.clone(),
        receipt_digest: receipt,
        selected_edge_id: Some(decision.selected_edge().as_str().to_string()),
        decision_receipt: Some(CircuitDecisionReceiptV2 {
            candidate_set_digest: bridge(policy.candidate_set_digest()),
            policy_digest: bridge(policy.policy_digest()),
            model_receipt_digest: bridge(decision.decision_digest()),
            selected_edge_id: decision.selected_edge().as_str().to_string(),
            propensity_micros: None,
        }),
        join_receipts: vec![],
        child_run_id: None,
        effect_step_id: None,
    }
}

pub(crate) fn child_completion(
    decide: &CircuitActivationCompletionV2,
    output: Option<&CellHeadOutputV1>,
) -> CircuitActivationCompletionV2 {
    let output_digest = output.map_or_else(
        || decide.receipt_digest.clone(),
        |output| bridge(output.action_digest),
    );
    let mut bytes = b"hepta.shared-ridge.circuit.readout.v1\0".to_vec();
    append(&mut bytes, decide.receipt_digest.as_str().as_bytes());
    append(&mut bytes, output_digest.as_str().as_bytes());
    let receipt = Sha256Digest::for_bytes(&bytes);
    CircuitActivationCompletionV2 {
        completion_id: format!("hepta.ridge.readout.v1:{}", receipt.as_str()),
        output_digest,
        receipt_digest: receipt,
        selected_edge_id: None,
        decision_receipt: None,
        join_receipts: vec![],
        child_run_id: None,
        effect_step_id: None,
    }
}
