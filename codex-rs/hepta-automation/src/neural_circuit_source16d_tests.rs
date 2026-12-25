//! Original source constructor cases; current cases remain registered.
use super::*;

fn digest(label: &str) -> Sha256Digest {
    Sha256Digest::for_bytes(label.as_bytes())
}

fn v1() -> NeuralCircuitCandidateV1 {
    NeuralCircuitCandidateV1::from_input(NeuralCircuitCandidateInputV1 {
        circuit_id: "retrieval-control".to_string(),
        version: 1,
        predecessor_digest: None,
        entry_node: "observe".to_string(),
        nodes: vec![
            CircuitNodeV1::new("observe", CircuitNodeRoleV1::Observe),
            CircuitNodeV1::new("decide", CircuitNodeRoleV1::Decide),
            CircuitNodeV1::new("success", CircuitNodeRoleV1::ExitSuccess),
            CircuitNodeV1::new("failure", CircuitNodeRoleV1::ExitFailure),
        ],
        edges: vec![
            CircuitEdgeV1::new("observe", "decide"),
            CircuitEdgeV1::new("decide", "success"),
            CircuitEdgeV1::new("decide", "failure"),
        ],
        capability_set: vec![],
        route_policy_digest: digest("route-v1"),
        parameter_bundle_digest: digest("parameters-v1"),
        resource_profile_digest: digest("resources-v1"),
    })
    .expect("v1 circuit")
}

#[test]
fn circuit_compiles_to_existing_taskflow_without_authority() {
    let circuit = v1();
    let (taskflow, receipt) = circuit.compile_taskflow().expect("compile");
    assert_eq!(taskflow.workflow_id, "circuit:retrieval-control");
    assert_eq!(taskflow.version, 1);
    assert_eq!(receipt.circuit_digest, circuit.circuit_digest);
    assert_eq!(
        receipt.taskflow_definition_digest,
        *taskflow.definition_digest()
    );
    assert!(!receipt.authority_granted);
}

#[test]
fn successor_binds_exact_predecessor_and_can_change_route_and_parameters() {
    let current = v1();
    let successor = NeuralCircuitCandidateV1::new_with_program(
        current.circuit_id.clone(),
        /*version*/ 2,
        Some(current.circuit_digest.clone()),
        CircuitProgramV1 {
            entry_node: "observe".to_string(),
            nodes: vec![
                CircuitNodeV1::new("observe", CircuitNodeRoleV1::Observe),
                CircuitNodeV1::new("guard", CircuitNodeRoleV1::TransformGuard),
                CircuitNodeV1::new("decide", CircuitNodeRoleV1::Decide),
                CircuitNodeV1::new("success", CircuitNodeRoleV1::ExitSuccess),
                CircuitNodeV1::new("failure", CircuitNodeRoleV1::ExitFailure),
            ],
            edges: vec![
                CircuitEdgeV1::new("observe", "guard"),
                CircuitEdgeV1::new("guard", "decide"),
                CircuitEdgeV1::new("guard", "failure"),
                CircuitEdgeV1::new("decide", "success"),
                CircuitEdgeV1::new("decide", "failure"),
            ],
            capability_set: vec![],
        },
        digest("route-v2"),
        digest("parameters-v2"),
        digest("resources-v1"),
    )
    .expect("successor");
    validate_circuit_successor_v1(&current, &successor).expect("admitted successor");
    assert_ne!(current.circuit_digest, successor.circuit_digest);
}

#[test]
fn structural_successor_cannot_rebind_predecessor_or_widen_capabilities() {
    let current = v1();
    let wrong = NeuralCircuitCandidateV1::new_with_program(
        current.circuit_id.clone(),
        /*version*/ 2,
        Some(digest("wrong-predecessor")),
        CircuitProgramV1 {
            entry_node: "observe".to_string(),
            nodes: current.nodes.clone(),
            edges: current.edges.clone(),
            capability_set: vec![],
        },
        digest("route-v2"),
        digest("parameters-v2"),
        digest("resources-v1"),
    )
    .expect("wrong successor shape");
    assert!(validate_circuit_successor_v1(&current, &wrong).is_err());

    let widened = NeuralCircuitCandidateV1::new_with_program(
        current.circuit_id.clone(),
        /*version*/ 2,
        Some(current.circuit_digest.clone()),
        CircuitProgramV1 {
            entry_node: "observe".to_string(),
            nodes: vec![
                CircuitNodeV1::new("observe", CircuitNodeRoleV1::Observe),
                CircuitNodeV1::effect("effect", "network.http", "circuit/{run}/effect"),
                CircuitNodeV1::new("success", CircuitNodeRoleV1::ExitSuccess),
                CircuitNodeV1::new("failure", CircuitNodeRoleV1::ExitFailure),
            ],
            edges: vec![
                CircuitEdgeV1::new("observe", "effect"),
                CircuitEdgeV1::new("observe", "failure"),
                CircuitEdgeV1::new("effect", "success"),
                CircuitEdgeV1::new("effect", "failure"),
            ],
            capability_set: vec!["network.http".to_string()],
        },
        digest("route-v2"),
        digest("parameters-v2"),
        digest("resources-v1"),
    )
    .expect("widened successor shape");
    assert!(validate_circuit_successor_v1(&current, &widened).is_err());
}

#[test]
fn circuit_reuses_taskflow_cycle_and_terminal_rejection() {
    let result = NeuralCircuitCandidateV1::new_with_program(
        "loop",
        /*version*/ 1,
        /*predecessor_digest*/ None,
        CircuitProgramV1 {
            entry_node: "a".to_string(),
            nodes: vec![
                CircuitNodeV1::new("a", CircuitNodeRoleV1::Decide),
                CircuitNodeV1::new("b", CircuitNodeRoleV1::TransformGuard),
                CircuitNodeV1::new("success", CircuitNodeRoleV1::ExitSuccess),
                CircuitNodeV1::new("failure", CircuitNodeRoleV1::ExitFailure),
            ],
            edges: vec![
                CircuitEdgeV1::new("a", "b"),
                CircuitEdgeV1::new("b", "a"),
                CircuitEdgeV1::new("a", "success"),
                CircuitEdgeV1::new("b", "failure"),
            ],
            capability_set: vec![],
        },
        digest("route"),
        digest("params"),
        digest("resources"),
    );
    assert!(result.is_err());
}

#[test]
fn successor_rejects_version_exhaustion_but_accepts_last_increment() {
    let initial = v1();
    let make_at_version = |version, predecessor| {
        NeuralCircuitCandidateV1::new_with_program(
            initial.circuit_id.clone(),
            version,
            Some(predecessor),
            CircuitProgramV1 {
                entry_node: initial.entry_node.clone(),
                nodes: initial.nodes.clone(),
                edges: initial.edges.clone(),
                capability_set: initial.capability_set.clone(),
            },
            initial.route_policy_digest.clone(),
            initial.parameter_bundle_digest.clone(),
            initial.resource_profile_digest.clone(),
        )
        .expect("valid candidate shape")
    };
    let penultimate = make_at_version(u32::MAX - 1, digest("prior-circuit"));
    let last = make_at_version(u32::MAX, penultimate.circuit_digest.clone());
    validate_circuit_successor_v1(&penultimate, &last)
        .expect("last representable version remains admissible");

    let same_version = make_at_version(u32::MAX, last.circuit_digest.clone());
    assert!(matches!(
        validate_circuit_successor_v1(&last, &same_version),
        Err(TaskFlowError::Invalid(message))
            if message == "circuit version is exhausted; no successor can be admitted"
    ));
}
