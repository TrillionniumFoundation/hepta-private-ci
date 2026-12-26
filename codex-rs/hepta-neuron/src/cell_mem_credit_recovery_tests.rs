use super::ports::Ports;
use super::support::*;
use super::*;
use crate::cell_mem_credit_records::NativeKind;
use crate::cell_mem_credit_records::RawReturn;
use crate::cell_test_support::checked;
use std::io::Write;

#[test]
fn credit_missing_reply_stays_pending_and_failed_apply_never_publishes_prefix() {
    let f = Fixture::new();
    let mut owner = f.open();
    let mut ports = Ports::new(&f.clock);
    let mut p = Parameters::new(0, "parent");
    let operation = f.operation("write", 1);
    ports.forward.effect.fail_at = Some(1);
    assert!(matches!(
        ports.write(&mut owner, operation.clone(), &mut p),
        Err(CellExecutionError::OwnerUnavailable)
    ));
    let before = observed(&owner);
    assert!(matches!(
        owner.record(Record::Returned {
            kind: NativeKind::Credit,
            elapsed_nanos: 0,
            raw: RawReturn::Guarded {
                status: 0,
                buffers: std::array::from_fn(|_| Vec::new())
            }
        }),
        Err(CellExecutionError::OperationConflict)
    ));
    assert_eq!(observed(&owner), before);
    let usage = checked(owner.usage());
    assert_eq!(
        (
            usage.native_call_lower_bound(),
            usage.native_call_upper_bound()
        ),
        (0, 1)
    );
    drop(owner);
    let mut cold = f.open();
    assert!(checked(cold.has_pending()));
    assert!(matches!(
        ports.write(&mut cold, operation, &mut p),
        Err(CellExecutionError::InferencePending)
    ));
    assert_eq!(ports.count(), 1);
    assert_eq!(checked(cold.snapshot()).revision, 0);
}

#[test]
fn credit_invalid_actual_returns_are_retained_before_validation_without_binding() {
    for kind in 0..3 {
        let f = Fixture::new();
        let mut owner = f.open();
        let mut ports = Ports::new(&f.clock);
        match kind {
            0 => ports.forward.effect.corrupt_at = Some(24),
            1 => {
                ports.trace.effect.corrupt_at = Some(296);
                ports.trace.effect.corrupt_call = Some(2);
            }
            2 => ports.memory.literal.corrupt_byte = Some(84),
            _ => unreachable!(),
        }
        let mut p = Parameters::new(0, "parent");
        assert!(matches!(
            ports.write(&mut owner, f.operation("write", 1), &mut p),
            Err(CellExecutionError::StateTransitionRejected)
        ));
        let expected = [1, 3, 4][kind];
        assert_eq!(ports.count(), expected);
        assert_eq!(owner.state.returned, expected as u64);
        assert_eq!(owner.state.origins.len(), 0);
        let actual = owner
            .state
            .pending
            .as_ref()
            .expect("pending")
            .calls
            .last()
            .expect("attempt")
            .returned
            .clone();
        assert!(actual.is_some());
        drop(owner);
        let cold = f.open();
        assert_eq!(
            cold.state
                .pending
                .as_ref()
                .expect("pending")
                .calls
                .last()
                .expect("attempt")
                .returned,
            actual
        );
        assert_eq!(checked(cold.snapshot()).revision, 0);
        assert_eq!(ports.count(), expected);
    }
}

#[test]
fn credit_returned_mem_prefix_without_complete_envelope_never_redispatches() {
    for complete_returns in [false, true] {
        let f = Fixture::new();
        let mut owner = f.open();
        let mut ports = Ports::new(&f.clock);
        if complete_returns {
            f.fail_credit.set(Some(20));
        } else {
            ports.memory.literal.fail_at = Some(3);
        }
        let mut p = Parameters::new(0, "parent");
        let op = f.operation("write", 1);
        assert!(ports.write(&mut owner, op.clone(), &mut p).is_err());
        let count = ports.count();
        drop(owner);
        f.fail_credit.set(None);
        let mut cold = f.open();
        let pending = cold.state.pending.as_ref().expect("full envelope absent");
        assert!(pending.material.is_none());
        assert!(pending.mem_planned);
        assert_eq!(
            pending
                .calls
                .iter()
                .filter(|c| c.returned.is_some())
                .count(),
            if complete_returns { 8 } else { 5 }
        );
        assert!(matches!(
            ports.write(&mut cold, op, &mut p),
            Err(CellExecutionError::InferencePending)
        ));
        assert_eq!(ports.count(), count);
        assert_eq!(checked(cold.snapshot()).revision, 0);
        let usage = checked(cold.usage());
        assert_eq!(
            usage.native_call_lower_bound(),
            if complete_returns { 8 } else { 5 }
        );
        assert_eq!(
            usage.native_call_upper_bound(),
            if complete_returns { 8 } else { 6 }
        );
    }
}

#[test]
fn credit_complete_envelope_and_committed_lost_ack_cold_finish_without_native() {
    for failed_witness_sequence in [21, 22] {
        let f = Fixture::new();
        let mut owner = f.open();
        let mut ports = Ports::new(&f.clock);
        let mut p = Parameters::new(0, "parent");
        let op = f.operation("write", 1);
        f.fail_credit.set(Some(failed_witness_sequence));
        assert!(matches!(
            ports.write(&mut owner, op.clone(), &mut p),
            Err(CellExecutionError::CommitUncertain)
        ));
        assert_eq!(
            owner.state.snapshot.revision, 0,
            "failed append never publishes prospective state"
        );
        assert_eq!(
            checked(owner.inner.mem_snapshot(&f.profile().scope)).revision,
            u64::from(failed_witness_sequence == 22)
        );
        let count = ports.count();
        assert_eq!(count, 8);
        drop(owner);
        f.fail_credit.set(None);
        let mut cold = f.open();
        assert!(!checked(cold.has_pending()));
        let result = checked(ports.write(&mut cold, op, &mut p));
        assert_eq!(result.receipt().after.revision, 1);
        assert_eq!(result.origin().parameters(), &p.value);
        assert_eq!(ports.count(), count);
    }
}

#[test]
fn credit_corrupt_material_rejects_before_tail_repair_or_witness_publication() {
    let f = Fixture::new();
    let mut owner = f.open();
    let mut ports = Ports::new(&f.clock);
    let mut p = Parameters::new(0, "parent");
    ports.forward.effect.fail_at = Some(1);
    assert!(
        ports
            .write(&mut owner, f.operation("write", 1), &mut p)
            .is_err()
    );
    let Record::Write { parameters, .. } = &owner.state.pending.as_ref().expect("pending").intent
    else {
        panic!("write");
    };
    let parameters = *parameters;
    drop(owner);
    // All original writer handles are dropped before opening the paths.
    let path = f
        .dir
        .path()
        .join("materials")
        .join(format!("{}.bin", Digest32::from_array(parameters.digest)));
    let mut bytes = checked(std::fs::read(&path));
    *bytes.last_mut().expect("parameter bytes") ^= 1;
    checked(std::fs::write(path, bytes));
    let mut tail = checked(
        std::fs::OpenOptions::new()
            .append(true)
            .open(f.dir.path().join("credit")),
    );
    checked(tail.write_all(&[0, 0]));
    checked(tail.sync_all());
    drop(tail);
    let before = checked(std::fs::read(f.dir.path().join("credit")));
    let witness = checked(std::fs::read(f.dir.path().join("credit-witness")));
    assert!(matches!(
        f.open_result(),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(std::fs::read(f.dir.path().join("credit"))), before);
    assert_eq!(
        checked(std::fs::read(f.dir.path().join("credit-witness"))),
        witness
    );
    assert_eq!(ports.count(), 1);
}

#[test]
fn credit_unrecorded_old_owner_progress_is_rejected_instead_of_guessing_origin() {
    let f = Fixture::new();
    let owner = f.open();
    drop(owner);
    let mut old = f.inner();
    let input = crate::CellMemStepInputV1 {
        operation_id: crate::cell_test_support::id("bypass"),
        snapshot: checked(old.mem_snapshot(&f.profile().scope)),
        macro_sequence: 1,
        action: crate::CellMemActionV1::Write(0),
    };
    let crate::CellMemStepEntryV1::Ready(prepared) = checked(old.prepare_mem(input)) else {
        panic!("new operation");
    };
    let admitted = checked(old.admit_mem(*prepared));
    let proposed = checked(crate::run_cell_mem(
        admitted,
        &mut crate::cell_mem_tests::LiteralPort::default(),
    ));
    checked(old.commit_mem(proposed));
    drop(old);
    let before = checked(std::fs::read(f.dir.path().join("credit")));
    assert!(matches!(
        f.open_result(),
        Err(CellExecutionError::CommitConflict)
    ));
    assert_eq!(checked(std::fs::read(f.dir.path().join("credit"))), before);
}
