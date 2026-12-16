use super::*;
use std::cell::Cell;

use pretty_assertions::assert_eq;

#[test]
fn complete_run_start_recovery_rejects_sync_failure_and_releases_lock() {
    let fixture = Fixture::new();
    drop(fixture.create());
    let first = record("run-unconfirmed-sync", b"objective-semantic");
    let stored_record = StoredRunStartRecord::Run(Box::new(first.clone()));
    let record_digest = Digest32::of_bytes(&encode_outcome_record(&stored_record));
    let stored = StoredRunStart {
        sequence: 1,
        predecessor_chain_digest: Digest32::ZERO,
        record_digest,
        chain_digest: digest_chain(Digest32::ZERO, /*sequence*/ 1, record_digest),
        record: stored_record,
    };
    let mut file = fixture.file();
    must(file.seek(SeekFrom::End(0)));
    // Model interruption after a full write, before a successful sync receipt.
    must(file.write_all(&must(encode_frame(&stored))));
    drop(file);
    let original = must(fs::read(fixture.path()));
    let anchor = RunStartAnchor {
        sequence: stored.sequence,
        chain_digest: stored.chain_digest,
    };

    for recovery in [
        RunStartRecovery::Unacknowledged,
        RunStartRecovery::Acknowledged(anchor),
    ] {
        let sync_calls = Cell::new(/*value*/ 0);
        let failure = DurableRunStartJournal::recover_with_sync(
            fixture.file(),
            binding(),
            /*max_records*/ 16,
            recovery,
            |file| {
                sync_calls.set(sync_calls.get() + 1);
                assert_eq!(must(file.metadata()).len(), original.len() as u64);
                assert_eq!(locked_bytes(file), original);
                assert!(matches!(
                    fixture.file().try_lock(),
                    Err(TryLockError::WouldBlock)
                ));
                Err(io::Error::other("injected recovery sync failure"))
            },
        );
        assert_eq!(failure.err(), Some(RunStartStoreError::Indeterminate));
        assert_eq!(sync_calls.get(), 1);
        let contender = fixture.file();
        must(contender.try_lock());
        must(contender.unlock());
        drop(contender);
        assert_eq!(must(fs::read(fixture.path())), original);

        let mut recovered = must(DurableRunStartJournal::recover_with_sync(
            fixture.file(),
            binding(),
            /*max_records*/ 16,
            recovery,
            |file| {
                sync_calls.set(sync_calls.get() + 1);
                file.sync_all()
            },
        ));
        assert_eq!(sync_calls.get(), 2);
        assert_eq!(must(recovered.records()), vec![&first]);
        assert_eq!(
            must(recovered.append(Digest32::ZERO, first.clone())),
            RunStartAppendReceipt {
                disposition: RunStartAppendDisposition::IdempotentReplay,
                sequence: stored.sequence,
                record_digest,
                chain_digest: stored.chain_digest,
            }
        );
        assert_eq!(locked_bytes(&recovered.file.0), original);
    }
}
