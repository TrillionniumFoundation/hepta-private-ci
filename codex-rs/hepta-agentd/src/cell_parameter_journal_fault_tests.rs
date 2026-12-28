use super::*;
use codex_hepta_neuron::FileAnchorWitnessStore;
use std::sync::Arc;
use std::sync::atomic::AtomicU8;
use std::sync::atomic::Ordering;

enum Fault {
    Clear,
    BeforeWitness,
    AfterWitness,
}
struct FaultWitness {
    original: FileAnchorWitnessStore,
    fault: Arc<AtomicU8>,
}
impl AnchorWitnessStore for FaultWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.original.current()
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        if self.fault.load(Ordering::SeqCst) == Fault::BeforeWitness as u8 {
            return Err(WitnessStoreError::Indeterminate);
        }
        self.original.compare_and_swap(expected, next)?;
        if self.fault.load(Ordering::SeqCst) == Fault::AfterWitness as u8 {
            return Err(WitnessStoreError::Indeterminate);
        }
        Ok(())
    }
}

#[test]
fn a_first_commit_without_an_actual_witness_is_not_bootstrapped_during_recovery() {
    let f = Fixture::new();
    let fault = Arc::new(AtomicU8::new(Fault::BeforeWitness as u8));
    let witness = FaultWitness {
        original: f.witness(),
        fault,
    };
    let mut owner =
        AgentdCellParameterJournalV1::bootstrap(f.file("journal"), witness, f.config.clone())
            .expect("new owner");
    let first = request(owner.owner().expect("core"), "uncertain-first-operation");
    assert!(matches!(owner.publish(first), Err(Error::CommitUncertain)));
    assert!(matches!(owner.current_anchor(), Err(Error::Poisoned)));
    drop(owner);
    let actual = f.witness();
    assert_eq!(actual.current().expect("actual independent store"), None);
    drop(actual);
    let before = f.bytes();
    let unacknowledged = JournalAnchor {
        sequence: 1,
        checkpoint_digest: digest("a supplied pin cannot replace the missing witness"),
    };
    assert!(matches!(
        f.recover(unacknowledged),
        Err(Error::WitnessMismatch)
    ));
    assert!(matches!(f.bootstrap(), Err(Error::BootstrapRequiresEmpty)));
    assert_eq!(f.bytes(), before);
}

#[test]
fn complete_unwitnessed_successor_is_not_promoted_and_failure_poisons_the_handle() {
    assert_eq!(
        uncertain_bytes(UncertainStep::Fault),
        uncertain_bytes(UncertainStep::RejectedRetry)
    );
}

enum UncertainStep {
    Fault,
    RejectedRetry,
}

fn uncertain_bytes(step: UncertainStep) -> [Vec<u8>; 2] {
    let f = Fixture::new();
    let fault = Arc::new(AtomicU8::new(Fault::Clear as u8));
    let witness = FaultWitness {
        original: f.witness(),
        fault: Arc::clone(&fault),
    };
    let mut owner =
        AgentdCellParameterJournalV1::bootstrap(f.file("journal"), witness, f.config.clone())
            .expect("new owner");
    let first = request(owner.owner().expect("core"), "first-operation");
    owner.publish(first).expect("first acknowledged");
    let original = owner.current_anchor().expect("current").expect("published");
    let second = request(owner.owner().expect("same core"), "pending-operation");
    fault.store(Fault::BeforeWitness as u8, Ordering::SeqCst);
    assert!(matches!(
        owner.publish(second.clone()),
        Err(Error::CommitUncertain)
    ));
    if matches!(step, UncertainStep::Fault) {
        return f.closed_bytes(owner);
    }
    fault.store(Fault::Clear as u8, Ordering::SeqCst);
    assert!(matches!(owner.publish(second), Err(Error::Poisoned)));
    assert!(matches!(owner.owner(), Err(Error::Poisoned)));
    assert!(matches!(owner.current_anchor(), Err(Error::Poisoned)));
    let uncertain = f.closed_bytes(owner);
    assert!(matches!(f.recover(original), Err(Error::UnwitnessedTail)));
    assert_eq!(f.bytes(), uncertain);
    uncertain
}

#[test]
fn an_acknowledgement_error_after_actual_witness_commit_reopens_only_that_witness() {
    let f = Fixture::new();
    let fault = Arc::new(AtomicU8::new(Fault::Clear as u8));
    let witness = FaultWitness {
        original: f.witness(),
        fault: Arc::clone(&fault),
    };
    let mut owner =
        AgentdCellParameterJournalV1::bootstrap(f.file("journal"), witness, f.config.clone())
            .expect("new owner");
    let first = request(owner.owner().expect("core"), "first-operation");
    owner.publish(first.clone()).expect("first acknowledged");
    let second = request(owner.owner().expect("same core"), "second-operation");
    fault.store(Fault::AfterWitness as u8, Ordering::SeqCst);
    assert!(matches!(
        owner.publish(second.clone()),
        Err(Error::CommitUncertain)
    ));
    assert!(matches!(owner.owner(), Err(Error::Poisoned)));
    let before = f.closed_bytes(owner);
    let actual_witness = f.witness();
    let independently_retained = actual_witness
        .current()
        .expect("actual witness")
        .expect("acknowledged");
    drop(actual_witness);
    let mut reopened = f
        .recover(independently_retained)
        .expect("witness already committed");
    assert_eq!(
        reopened.owner().expect("same original history").records(),
        &[first.bundle, second.bundle.clone()]
    );
    let replay = reopened
        .publish(second)
        .expect("original operation receipt");
    assert_eq!(
        replay.disposition,
        CellParameterBundleAppendDispositionV1::IdempotentReplay
    );
    assert_eq!(
        reopened.current_anchor().expect("same anchor"),
        Some(independently_retained)
    );
    assert_eq!(f.closed_bytes(reopened), before);
}

#[test]
fn witness_ahead_of_the_retained_journal_refuses_without_repair() {
    let f = Fixture::new();
    let mut owner = f.bootstrap().expect("new owner");
    let first = request(owner.owner().expect("core"), "first-operation");
    owner.publish(first).expect("first");
    let first_length = owner.file.0.metadata().expect("locked journal size").len();
    let second = request(owner.owner().expect("same core"), "second-operation");
    owner.publish(second).expect("second");
    let anchor = owner.current_anchor().expect("current").expect("published");
    drop(owner);
    let file = f.file("journal");
    file.set_len(first_length)
        .expect("simulate journal rollback");
    file.sync_all().expect("rollback durable");
    drop(file);
    let before = f.bytes();
    assert!(matches!(
        f.recover(anchor),
        Err(Error::AcknowledgedHistoryMissing)
    ));
    assert_eq!(f.bytes(), before);
}

#[test]
fn replacing_operation_ids_cannot_hide_behind_an_unchanged_parameter_head() {
    let f = Fixture::new();
    let mut owner = f.bootstrap().expect("new owner");
    let mut changed = request(owner.owner().expect("core"), "original-operation");
    let receipt = owner
        .publish(changed.clone())
        .expect("original publication");
    let expected = owner.current_anchor().expect("current").expect("published");
    drop(owner);
    changed.operation_id = id("substituted-operation");
    // This isolated pure-core calculation demonstrates why its existing head
    // cannot authenticate operation IDs. It is never treated as owner recovery.
    let mut unrelated =
        CellParameterBundleOwnerV1::new(f.config.scope.digest()).expect("pure comparison");
    let changed_receipt = unrelated
        .publish(changed.clone())
        .expect("locally valid replacement");
    assert_eq!(changed_receipt.head_digest, receipt.head_digest);
    let payload = codec::encode(&changed, &changed_receipt).expect("canonical replacement");
    let mut bytes = codec::header(&f.config).expect("same original header");
    let prior = Digest32::of_bytes(&bytes);
    let replacement_anchor = Digest32::of_parts(&[
        b"hepta.agentd.cell-parameter-journal.frame.v1\0",
        prior.as_array(),
        &1_u64.to_be_bytes(),
        &(payload.len() as u64).to_be_bytes(),
        &payload,
    ]);
    assert_ne!(replacement_anchor, expected.checkpoint_digest);
    bytes.extend_from_slice(&(payload.len() as u32).to_be_bytes());
    bytes.extend_from_slice(&payload);
    bytes.extend_from_slice(replacement_anchor.as_array());
    let mut file = f.file("journal");
    file.set_len(/*size*/ 0).expect("replace journal only");
    file.write_all(&bytes)
        .expect("recomputed valid frame checksum");
    file.sync_all().expect("changed bytes durable");
    drop(file);
    let before = f.bytes();
    assert!(matches!(
        f.recover(expected),
        Err(Error::AcknowledgedHistoryMissing)
    ));
    assert_eq!(f.bytes(), before);
}

#[test]
fn missing_original_journal_or_witness_never_bootstraps_old_history() {
    enum Missing {
        Journal,
        Witness,
    }
    for missing in [Missing::Journal, Missing::Witness] {
        let f = Fixture::new();
        // Opening an empty witness writes the scope header.
        drop(f.witness());
        let [_, empty_witness] = f.bytes();
        let mut owner = f.bootstrap().expect("new owner");
        let first = request(owner.owner().expect("core"), "original-operation");
        owner.publish(first).expect("acknowledged");
        let anchor = owner.current_anchor().expect("current").expect("published");
        drop(owner);
        match missing {
            Missing::Journal => {
                let file = f.file("journal");
                file.set_len(/*size*/ 0).expect("missing journal");
                file.sync_all().expect("durable missing history");
            }
            Missing::Witness => {
                let mut file = f.file("witness");
                file.set_len(/*size*/ 0).expect("lost witness");
                file.write_all(&empty_witness)
                    .expect("only original empty header");
                file.sync_all().expect("durable witness loss");
            }
        }
        let before = f.bytes();
        assert!(matches!(
            f.recover(anchor),
            Err(Error::AcknowledgedHistoryMissing | Error::WitnessMismatch)
        ));
        assert_eq!(f.bytes(), before);
    }
}

#[test]
fn a_complete_invalid_frame_is_not_relabelled_as_a_partial_tail() {
    let f = Fixture::new();
    let mut owner = f.bootstrap().expect("new owner");
    let first = request(owner.owner().expect("core"), "original-operation");
    owner.publish(first).expect("acknowledged");
    let anchor = owner.current_anchor().expect("current").expect("published");
    drop(owner);
    f.append(&0_u32.to_be_bytes());
    let before = f.bytes();
    assert!(matches!(f.recover(anchor), Err(Error::InvalidRecord)));
    assert_eq!(f.bytes(), before);
}
