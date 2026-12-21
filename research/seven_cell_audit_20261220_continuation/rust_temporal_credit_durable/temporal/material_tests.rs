use super::*;
use crate::source_fixture::*;
use codex_hepta_head_candidate_research::ScalarCreditUpdatePortV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_neuron::CellUpdateBudgetV1;
use pretty_assertions::assert_eq;

fn budget() -> CellUpdateBudgetV1 {
    CellUpdateBudgetV1 {
        maximum_dataset_bytes: 1_048_576,
        maximum_steps: 64,
        maximum_elapsed_micros: 10_000_000,
        maximum_working_bytes: 1_048_576,
    }
}
fn material(f: &Fixture) -> FrozenScalarCreditMaterialV1 {
    let mut loaded = f.load();
    FrozenScalarCreditMaterialV1::from_current(
        f.owners(),
        &mut loaded,
        f.operation(),
        id("controlled.typed-attempt"),
        budget(),
        NOW,
    )
    .unwrap()
}

#[test]
fn real_admitted_material_round_trips_without_a_credit_attempt() {
    let fixture = Fixture::new(None);
    let frozen = material(&fixture);
    let identity = ScalarCreditUpdatePortV1::inspect_inputs(&frozen.borrowed_inputs()).unwrap();
    assert_eq!(identity.dataset_digest, frozen.request().dataset_digest);
    let bytes = frozen.to_bytes().unwrap();
    let restored = FrozenScalarCreditMaterialV1::from_bytes(&bytes).unwrap();
    assert_eq!(restored, frozen);
    assert_eq!(restored.to_bytes().unwrap(), bytes);
    assert_eq!(restored.borrowed_inputs().source_payload, fixture.payload);
    println!(
        "TYPED_MATERIAL_ROUND_TRIP bytes={} payload={} phase=material-only",
        bytes.len(),
        frozen.source_receipt().source_payload_digest
    );
}

#[test]
fn actual_request_gate_mismatch_is_rejected_before_credit() {
    let fixture = Fixture::new(None);
    let frozen = material(&fixture);
    let mut changed = frozen.clone();
    changed.request.budget.maximum_steps = 0;
    assert_eq!(
        changed.to_bytes(),
        Err(CellHeadTrainingErrorV1::ContextMismatch)
    );
    changed = frozen.clone();
    changed.request.dataset_digest = d("another.dataset");
    assert_eq!(
        changed.to_bytes(),
        Err(CellHeadTrainingErrorV1::ContextMismatch)
    );
    assert_eq!(
        FrozenScalarCreditMaterialV1::from_bytes(&frozen.to_bytes().unwrap()).unwrap(),
        frozen
    );
}

#[test]
fn pure_inspection_retains_the_existing_request_independent_row_identity() {
    let fixture = Fixture::new(None);
    let frozen = material(&fixture);
    let mut changed = frozen.clone();
    changed.rows[0].available_sequence += 1;
    let identity = ScalarCreditUpdatePortV1::inspect_inputs(&changed.borrowed_inputs()).unwrap();
    assert_ne!(identity.dataset_digest, frozen.request().dataset_digest);
    assert_eq!(
        changed.to_bytes(),
        Err(CellHeadTrainingErrorV1::ContextMismatch)
    );
}
