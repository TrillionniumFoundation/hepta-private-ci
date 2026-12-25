//! Data-only format fixtures: no model, Cell owner, admission or Circuit runs.
//! Exercise the real encoders and the exact result Entry JSON field layout.

use std::sync::Arc;

use codex_hepta_automation::CircuitCompletionV2;
use codex_hepta_automation::CircuitDispatchV2;
use codex_hepta_automation::CircuitExitV2;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_neuron::CellCandidateKindV1;
use codex_hepta_neuron::CellCandidateMaskV1;
use codex_hepta_neuron::CellCandidateV1;
use codex_hepta_neuron::CellDecisionReceiptV1;
use codex_hepta_neuron::CellExecutionCostV1;
use codex_hepta_neuron::CellPolicyEntryV1;
use codex_hepta_neuron::CellRepresentationV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde_json::json;

use super::result_body_bytes;
use crate::circuit_cell::tests::support::checked;
use crate::circuit_cell::tests::support::definition;
use crate::circuit_cell::tests::support::id;
use crate::circuit_cell::tests::support::input;
use crate::circuit_cell_output::encode_output;
use crate::circuit_cell_output::encode_receipt;
use crate::circuit_cell_ports::encode_ports;

fn check_encoded_bounds(count: usize, width: usize, id_bytes: usize, edges: usize) -> usize {
    // These helpers only construct data. Keep the native definition consistent.
    let mut cell = definition();
    cell.cell_id = id(&"c".repeat(id_bytes));
    cell.native.width = width;
    cell.native.top_k = width.div_ceil(/*rhs*/ 100);
    cell.runtime.state_width = width;
    cell.runtime.native_config_digest = checked(cell.native.digest());
    cell.candidates = (0..count)
        .map(|index| CellCandidateV1 {
            candidate_id: id(&format!("c{index:03}{}", "x".repeat(id_bytes - 4))),
            activation_index: index,
            kind: if index + 1 == count {
                CellCandidateKindV1::Abstain
            } else {
                CellCandidateKindV1::Action
            },
        })
        .collect();
    checked(cell.semantic_digest());
    let mut input = input(&"r".repeat(id_bytes));
    input.scope.agent_id = id(&"a".repeat(id_bytes));
    input.scope.cell_id = cell.cell_id.clone();
    input.candidates = cell
        .candidates
        .iter()
        .map(|candidate| CellCandidateMaskV1 {
            candidate_id: candidate.candidate_id.clone(),
            allowed: true,
        })
        .collect();
    let hash = || Sha256Digest::for_bytes(b"data-only capacity fixture");
    let dispatch = CircuitDispatchV2 {
        run_id: input.scope.run_id.to_string(),
        activation_id: u64::MAX,
        program_id: "p".repeat(id_bytes),
        node_id: "n".repeat(id_bytes),
        round: u32::MAX,
        input_digest: Sha256Digest::for_bytes(&input.observation),
        input_schema: hash(),
        output_schema: crate::circuit_cell_output_schema_v2(),
        scope_digest: checked(crate::circuit_cell_scope_digest_v1(&input.scope)),
        parameter_bundle_digest: checked(Sha256Digest::parse(cell.bundle_digest.to_string())),
        route_policy_digest: hash(),
        max_work: u64::MAX,
        candidate_edges: (0..edges)
            .map(|index| format!("e{index:03}{}", "\"\\".repeat((id_bytes - 4) / 2)))
            .collect(),
        invocation_digest: hash(),
    };
    assert!(
        dispatch
            .candidate_edges
            .iter()
            .all(|edge| edge.len() == id_bytes)
    );
    input.operation_id = checked(crate::circuit_cell_operation_id_v1(&dispatch));
    assert_eq!(input.operation_id.as_str().len(), 77);
    let digest = Digest32::from_array([255; 32]);
    let receipt = CellDecisionReceiptV1 {
        operation_id: input.operation_id.clone(),
        operation_digest: digest,
        semantic_request_digest: digest,
        scope: input.scope.clone(),
        bundle_digest: cell.bundle_digest,
        source_frontier: input.source_frontier,
        checkpoint_before: digest,
        checkpoint_after: digest,
        model_output_digest: digest,
        representation: Arc::new(CellRepresentationV1 {
            drive_q24: vec![-8 * (1 << 24); width],
            prediction_q24: vec![8 * (1 << 24); width],
        }),
        policy: cell
            .candidates
            .iter()
            .enumerate()
            .map(|(index, candidate)| CellPolicyEntryV1 {
                candidate_id: candidate.candidate_id.clone(),
                allowed: true,
                probability_ppm: if index == 0 { 1_000_000 } else { 0 },
            })
            .collect(),
        selected_candidate: cell.candidates[0].candidate_id.clone(),
        confidence_ppm: 1_000_000,
        ood_ppm: 1_000_000,
        deadline_exceeded: false,
        cost: CellExecutionCostV1 {
            model_latency_micros: u64::MAX,
            queue_age_micros: u64::MAX,
            resident_bytes: u64::MAX,
            transient_allocation_bytes: u64::MAX,
            checkpoint_bytes: u64::MAX,
            consumed_input_bytes: usize::MAX,
            truncated_input_bytes: usize::MAX,
        },
        authority: AuthorityPosture::DENY_ALL,
    };
    let budget = checked(result_body_bytes(&cell, &input, &dispatch));
    assert!(budget <= 1_048_576);
    let decision_bytes = checked(encode_receipt(&receipt));
    let outputs = [
        checked(encode_output(&receipt)),
        checked(encode_ports(&receipt, cell.state_schema_digest)),
    ];
    for (version, output) in outputs.iter().enumerate() {
        let completion = CircuitCompletionV2 {
            activation_id: dispatch.activation_id,
            invocation_digest: dispatch.invocation_digest.clone(),
            output_digest: Sha256Digest::for_bytes(output),
            receipt_digest: Sha256Digest::for_bytes(&decision_bytes),
            actual_work: u64::MAX,
            outcome: CircuitExitV2::Succeeded,
            selected_edges: dispatch.candidate_edges.clone(),
        };
        for computation_times in [
            None,
            Some((None, None)),
            Some((Some(0), Some(u64::MAX))),
            Some((Some(u64::MAX), Some(u64::MAX))),
        ] {
            // Same fields as observations.rs plus the journal Entry wrapper.
            let entry = json!({
                "key": format!("result:{}:{}", dispatch.run_id, dispatch.activation_id),
                "value": {
                    "completion": completion, "decision_bytes": decision_bytes,
                    "output": output, "drive_q24": receipt.representation.drive_q24,
                    "prediction_q24": receipt.representation.prediction_q24,
                    "computation_times": computation_times,
                },
                "future": {},
            });
            let actual = checked(serde_json::to_vec(&entry)).len();
            assert!(
                actual <= budget,
                "V{}: count={count}, width={width}, id={id_bytes}, edges={edges}: {actual} > {budget}",
                version + 1
            );
        }
    }
    budget
}

#[test]
fn maximum_format_fits_its_reserved_result_body_for_both_encoders() {
    check_encoded_bounds(
        /*count*/ 256, /*width*/ 256, /*id_bytes*/ 128, /*edges*/ 256,
    );
}

#[test]
fn smaller_formats_receive_smaller_sufficient_allowances() {
    let budgets = [
        check_encoded_bounds(
            /*count*/ 2, /*width*/ 5, /*id_bytes*/ 8, /*edges*/ 0,
        ),
        check_encoded_bounds(
            /*count*/ 3, /*width*/ 8, /*id_bytes*/ 16, /*edges*/ 3,
        ),
        check_encoded_bounds(
            /*count*/ 16, /*width*/ 32, /*id_bytes*/ 32, /*edges*/ 16,
        ),
        check_encoded_bounds(
            /*count*/ 256, /*width*/ 256, /*id_bytes*/ 128, /*edges*/ 256,
        ),
    ];
    assert!(budgets.windows(2).all(|pair| pair[0] < pair[1]));
    assert!(budgets[0] < budgets[3] / 8);
}
