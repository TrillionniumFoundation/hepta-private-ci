//! Private codec consistency checks; these bytes do not supply an owner witness.
use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use pretty_assertions::assert_eq;

const SELECTOR: &[u8] = include_bytes!("../fixtures/phase_pair_program_selector_v1.json");

fn config(generation: u64) -> ProgramCellConfigV1 {
    checked(ProgramCellConfigV1::parse_numeric(
        SELECTOR,
        d("normalization"),
        checked(Generation::new(generation)),
    ))
}

fn tick(sequence: u64, event: usize) -> CellKernelTickV1 {
    let mut drive = vec![0; 3];
    drive[event] = Q;
    CellKernelTickV1 {
        scope_digest: d("parent-scope"),
        objective_digest: d("objective"),
        body_digest: d("parent-body"),
        ndu_digest: d("ndu"),
        input_digest: d("input"),
        sequence,
        monotonic_micros: (1 << 63) + sequence,
        drive_q24: drive,
        prediction_q24: vec![0; 3],
    }
}

fn decode(
    bytes: &[u8],
    config: &ProgramCellConfigV1,
) -> Result<ProgramCellCheckpointV1, CellExecutionError> {
    let mut read = Reader(bytes);
    let state = ProgramCellCheckpointV1::decode_clone_source(&mut read, config)?;
    read.finish()?;
    Ok(state)
}

#[test]
fn program_clone_preserves_executed_state_and_rebinds_next_tick() {
    let source = config(/*generation*/ 1);
    let target = config(/*generation*/ 2);
    let (parent, _) = checked(source.step(&tick(/*sequence*/ 1, /*event*/ 2), None));
    assert_eq!(parent.state_bits(), &[1]);
    let saved = parent.clone();
    let mut bytes = Vec::new();
    parent.encode_clone_source(&mut bytes);
    assert_eq!(bytes.len(), parent.bounded_encoded_bytes());
    assert_eq!(checked(decode(&bytes, &source)), parent);
    let next = CellKernelFrontierV1 {
        scope: d("child-scope"),
        objective: d("objective"),
        body: d("child-body"),
        sequence: 2,
        monotonic_micros: (1 << 63) + 2,
    };
    let child = checked(parent.rebind_exact_clone(&source, &target, &next, d("genesis")));
    assert_eq!(
        (
            child.state_bits(),
            child.sequence(),
            child.monotonic_micros()
        ),
        (
            parent.state_bits(),
            parent.sequence(),
            parent.monotonic_micros()
        )
    );
    assert_ne!(child.digest(), parent.digest());
    let parent_tick = tick(/*sequence*/ 2, /*event*/ 0);
    let mut child_tick = parent_tick.clone();
    child_tick.scope_digest = next.scope;
    child_tick.body_digest = next.body;
    let (parent_next, parent_signal) = checked(source.step(&parent_tick, Some(&parent)));
    let (child_next, child_signal) = checked(target.step(&child_tick, Some(&child)));
    assert_eq!(child_signal, parent_signal);
    assert_eq!(child_next.state_bits(), parent_next.state_bits());
    assert_eq!(parent, saved);
}

#[test]
fn program_clone_rejects_unexecuted_overflowed_and_malformed_source() {
    let source = config(/*generation*/ 1);
    let (parent, _) = checked(source.step(&tick(/*sequence*/ 1, /*event*/ 2), None));
    for kind in [
        "zero-sequence",
        "zero-time",
        "max-sequence",
        "max-time",
        "bad-bit",
        "bad-width",
    ] {
        let mut bad = parent.clone();
        match kind {
            "zero-sequence" => bad.sequence = 0,
            "zero-time" => bad.monotonic_micros = 0,
            "max-sequence" => bad.sequence = u64::MAX,
            "max-time" => bad.monotonic_micros = u64::MAX,
            "bad-bit" => bad.state[0] = 2,
            "bad-width" => bad.state.clear(),
            _ => unreachable!(),
        }
        // A self-consistent digest does not make an unreachable state admissible.
        bad.digest = bad.calculate_digest();
        let mut bytes = Vec::new();
        bad.encode_clone_source(&mut bytes);
        assert!(decode(&bytes, &source).is_err(), "{kind}");
    }
    let mut bytes = Vec::new();
    parent.encode_clone_source(&mut bytes);
    assert!(decode(&bytes[..bytes.len() - 1], &source).is_err());
    let mut oversized = bytes.clone();
    oversized[6 * 32 + 16..6 * 32 + 24].copy_from_slice(&33_u64.to_be_bytes());
    assert!(decode(&oversized, &source).is_err());
    bytes.push(0);
    assert!(decode(&bytes, &source).is_err());
}

#[test]
fn program_clone_rejects_changed_model_generation_and_frontier() {
    let source = config(/*generation*/ 1);
    let target = config(/*generation*/ 2);
    let (parent, _) = checked(source.step(&tick(/*sequence*/ 1, /*event*/ 2), None));
    let next = CellKernelFrontierV1 {
        scope: d("child-scope"),
        objective: d("objective"),
        body: d("child-body"),
        sequence: 2,
        monotonic_micros: (1 << 63) + 2,
    };
    let mut changed_bytes = SELECTOR.to_vec();
    changed_bytes.push(b' ');
    let changed_model = checked(ProgramCellConfigV1::parse_numeric(
        &changed_bytes,
        d("normalization"),
        checked(Generation::new(/*value*/ 2)),
    ));
    let changed_norm = checked(ProgramCellConfigV1::parse_numeric(
        SELECTOR,
        d("other-normalization"),
        checked(Generation::new(/*value*/ 2)),
    ));
    for bad in [
        source.clone(),
        config(/*generation*/ 3),
        changed_model,
        changed_norm,
    ] {
        assert!(
            parent
                .rebind_exact_clone(&source, &bad, &next, d("genesis"))
                .is_err()
        );
    }
    for kind in ["scope", "body", "objective", "sequence", "time", "genesis"] {
        let mut bad = next;
        let mut genesis = d("genesis");
        match kind {
            "scope" => bad.scope = parent.scope,
            "body" => bad.body = parent.body,
            "objective" => bad.objective = d("other-objective"),
            "sequence" => bad.sequence += 1,
            "time" => bad.monotonic_micros += 1,
            "genesis" => genesis = Digest32::ZERO,
            _ => unreachable!(),
        }
        assert!(
            parent
                .rebind_exact_clone(&source, &target, &bad, genesis)
                .is_err(),
            "{kind}"
        );
    }
}
