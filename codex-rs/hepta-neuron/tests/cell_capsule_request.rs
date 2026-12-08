use std::error::Error;
use std::sync::Arc;

use codex_hepta_neuron::CellCapsuleOperationV1;
use codex_hepta_neuron::CellCapsuleRequestBindingV1;
use codex_hepta_neuron::CellCapsuleRequestSpecV1;
use codex_hepta_neuron::CellCapsuleRequestV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

#[path = "support/cell_capsule_fixture.rs"]
mod fixture;

fn spec(operation: CellCapsuleOperationV1) -> Result<CellCapsuleRequestSpecV1, Box<dyn Error>> {
    Ok(CellCapsuleRequestSpecV1 {
        binding: CellCapsuleRequestBindingV1 {
            scope: CellScopeV1 {
                agent_id: StableId::new("capsule-agent")?,
                cell_id: StableId::new("hcsn-cell")?,
                run_id: StableId::new("unanchored-test")?,
                principal_digest: Digest32::of_bytes(b"fixture-principal"),
            },
            definition_digest: Digest32::of_bytes(b"fixture-definition"),
            source_frontier: Digest32::of_bytes(b"fixture-frontier"),
            writer_epoch: 1,
            revision: 0,
        },
        operation_id: StableId::new("step-1")?,
        operation,
        target_time_ns: match operation {
            CellCapsuleOperationV1::Read => 1_000_000_000,
            CellCapsuleOperationV1::Advance => 1_025_000_000,
        },
        admitted_at_micros: 100,
        deadline_micros: 200,
    })
}

#[test]
fn request_retains_exact_input_and_separates_semantics_from_snapshot() -> Result<(), Box<dyn Error>>
{
    let state = Arc::new(fixture::complete(None)?);
    let input = include_bytes!("../fixtures/population-capsule-v1/EVENTS.npz").to_vec();
    let original = spec(CellCapsuleOperationV1::Advance)?;
    let request = CellCapsuleRequestV1::new(original.clone(), state.clone(), input.clone())?;
    assert_eq!(request.input(), input);
    assert_eq!(request.target_ticks(), &[41]);
    assert_eq!(request.expected_steps(), 1);
    let mut later_snapshot = original.clone();
    later_snapshot.binding.revision += 1;
    let later = CellCapsuleRequestV1::new(later_snapshot, state.clone(), input.clone())?;
    assert_eq!(request.semantic_digest(), later.semantic_digest());
    assert_ne!(request.request_digest(), later.request_digest());
    let mut later_frontier = original;
    later_frontier.binding.source_frontier = Digest32::of_bytes(b"revoked");
    let changed = CellCapsuleRequestV1::new(later_frontier, state, input)?;
    assert_ne!(request.semantic_digest(), changed.semantic_digest());
    Ok(())
}

#[test]
fn changed_events_clocks_and_read_coordinates_reject_before_dispatch() -> Result<(), Box<dyn Error>>
{
    let state = Arc::new(fixture::complete(None)?);
    assert_eq!(
        CellCapsuleRequestV1::new(
            spec(CellCapsuleOperationV1::Advance)?,
            state.clone(),
            vec![1]
        ),
        Err(CellExecutionError::ModelBindingMismatch)
    );
    let mut unaligned = spec(CellCapsuleOperationV1::Read)?;
    unaligned.target_time_ns += 1;
    assert_eq!(
        CellCapsuleRequestV1::new(unaligned, state.clone(), Vec::new()),
        Err(CellExecutionError::InvalidInput)
    );
    let read = CellCapsuleRequestV1::new(
        spec(CellCapsuleOperationV1::Read)?,
        state.clone(),
        Vec::new(),
    )?;
    read.validate_successor(&state)?;
    let changed = fixture::complete(Some((
        "coordinates",
        Digest32::of_bytes(b"different-coordinates"),
    )))?;
    assert_eq!(changed.physical_time_ns(), state.physical_time_ns());
    assert_eq!(
        changed.components().get("clock"),
        state.components().get("clock")
    );
    assert_eq!(
        read.validate_successor(&changed),
        Err(CellExecutionError::ModelBindingMismatch)
    );
    let changed = fixture::complete(Some(("state", Digest32::of_bytes(b"different-state"))))?;
    assert_eq!(
        read.validate_successor(&changed),
        Err(CellExecutionError::StateTransitionRejected)
    );
    Ok(())
}
