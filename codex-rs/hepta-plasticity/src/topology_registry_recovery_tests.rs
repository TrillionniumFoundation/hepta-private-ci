//! Real-file recovery with a per-open completion barrier fault seam.
//!
//! The seam is private; every public constructor supplies File::sync_data.
//! These tests establish ordering and failure propagation, not power-loss testing.

use std::cell::Cell;
use std::error::Error;
use std::fs::File;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

#[cfg(unix)]
use std::os::fd::AsRawFd;
#[cfg(windows)]
use std::os::windows::io::AsRawHandle;

use super::AppendDisposition;
use super::Digest32;
use super::DurableTopologyAppendReceiptV1;
use super::DurableTopologyProposalRegistryV1;
use super::DurableTopologyRegistryAnchorV1;
use super::DurableTopologyRegistryErrorV1;
use super::GovernedTopologyProposalV1;
use super::RecoveryPolicy;
use super::encode_frame;
use super::tests::TestFile;
use super::tests::governed;
use codex_hepta_types::AuthorityPosture;

#[cfg(unix)]
fn descriptor(file: &File) -> std::os::fd::RawFd {
    file.as_raw_fd()
}

#[cfg(windows)]
fn descriptor(file: &File) -> std::os::windows::io::RawHandle {
    file.as_raw_handle()
}

struct CompleteTail {
    file: TestFile,
    scope: Digest32,
    acknowledged: DurableTopologyRegistryAnchorV1,
    second: GovernedTopologyProposalV1,
    second_receipt: DurableTopologyAppendReceiptV1,
    complete_bytes: Vec<u8>,
}

fn read_bytes(file: &TestFile) -> io::Result<Vec<u8>> {
    let mut reader = file.open();
    reader.seek(SeekFrom::Start(0))?;
    let mut bytes = Vec::new();
    reader.read_to_end(&mut bytes)?;
    Ok(bytes)
}

fn visible_complete_tail() -> Result<CompleteTail, Box<dyn Error>> {
    let file = TestFile::new();
    let scope = Digest32::of_bytes(b"complete-recovery-barrier");
    let mut registry = DurableTopologyProposalRegistryV1::bootstrap_empty(
        file.create(),
        scope,
        /*writer_fence*/ 31,
        /*maximum_records*/ 8,
    )?;
    let first = registry.append(Digest32::ZERO, governed("durable-first"))?;
    let acknowledged = DurableTopologyRegistryAnchorV1 {
        sequence: first.sequence,
        frame_digest: first.frame_digest,
    };
    drop(registry);

    let second = governed("visible-second");
    let (frame, frame_digest) =
        encode_frame(/*sequence*/ 2, acknowledged.frame_digest, &second)?;
    let mut writer = file.open();
    writer.seek(SeekFrom::End(0))?;
    writer.write_all(&(frame.len() as u32).to_be_bytes())?;
    writer.write_all(&frame)?;
    // Deliberately no synchronization. Read visibility alone is not durability.
    drop(writer);

    let second_receipt = DurableTopologyAppendReceiptV1 {
        sequence: 2,
        proposal_id: second.proposal.proposal_id.clone(),
        proposal_digest: second.proposal.proposal_digest,
        admission_digest: second.admission_digest,
        frame_digest,
        predecessor_frame_digest: acknowledged.frame_digest,
        disposition: AppendDisposition::Unchanged,
        authority: AuthorityPosture::DENY_ALL,
    };
    let complete_bytes = read_bytes(&file)?;
    Ok(CompleteTail {
        file,
        scope,
        acknowledged,
        second,
        second_receipt,
        complete_bytes,
    })
}

#[test]
fn complete_recovery_syncs_same_registry_before_anchor_and_unchanged_receipt()
-> Result<(), Box<dyn Error>> {
    let tail = visible_complete_tail()?;
    let file = tail.file.open();
    let expected_descriptor = descriptor(&file);
    let barrier_calls = Cell::new(/*value*/ 0_usize);
    let barrier_completed = Cell::new(/*value*/ false);
    let mut reopened = DurableTopologyProposalRegistryV1::open_with_recovery_barrier(
        file,
        tail.scope,
        /*writer_fence*/ 31,
        /*maximum_records*/ 8,
        RecoveryPolicy::Require(tail.acknowledged),
        |registry_file| {
            assert_eq!(descriptor(registry_file), expected_descriptor);
            barrier_calls.set(barrier_calls.get() + 1);
            registry_file.sync_data()?;
            barrier_completed.set(/*val*/ true);
            Ok(())
        },
    )?;
    assert_eq!((barrier_calls.get(), barrier_completed.get()), (1, true));
    assert_eq!(
        reopened.current_anchor()?,
        Some(DurableTopologyRegistryAnchorV1 {
            sequence: tail.second_receipt.sequence,
            frame_digest: tail.second_receipt.frame_digest,
        }),
    );
    let retry = reopened.append(tail.acknowledged.frame_digest, tail.second)?;
    assert_eq!(retry, tail.second_receipt);
    assert_eq!(reopened.record_count()?, 2);
    drop(reopened);
    assert_eq!(read_bytes(&tail.file)?, tail.complete_bytes);
    Ok(())
}

#[test]
fn complete_recovery_sync_failure_withholds_handle_and_preserves_retry()
-> Result<(), Box<dyn Error>> {
    let tail = visible_complete_tail()?;
    let file = tail.file.open();
    let expected_descriptor = descriptor(&file);
    let barrier_calls = Cell::new(/*value*/ 0_usize);
    let rejected = DurableTopologyProposalRegistryV1::open_with_recovery_barrier(
        file,
        tail.scope,
        /*writer_fence*/ 31,
        /*maximum_records*/ 8,
        RecoveryPolicy::Require(tail.acknowledged),
        |registry_file| {
            assert_eq!(descriptor(registry_file), expected_descriptor);
            barrier_calls.set(barrier_calls.get() + 1);
            Err(io::Error::other(
                "injected complete-tail recovery sync failure",
            ))
        },
    );
    assert_eq!(
        (rejected.err(), barrier_calls.get()),
        (Some(DurableTopologyRegistryErrorV1::Indeterminate), 1),
    );
    assert_eq!(read_bytes(&tail.file)?, tail.complete_bytes);

    // A later explicit reopen uses the normal production File::sync_data path.
    let mut recovered = DurableTopologyProposalRegistryV1::reopen_anchored(
        tail.file.open(),
        tail.scope,
        /*writer_fence*/ 31,
        /*maximum_records*/ 8,
        tail.acknowledged,
    )?;
    assert_eq!(
        recovered.append(tail.acknowledged.frame_digest, tail.second)?,
        tail.second_receipt,
    );
    Ok(())
}

#[test]
fn wrong_anchor_preserves_partial_tail_before_repair_or_completion_barrier()
-> Result<(), Box<dyn Error>> {
    let tail = visible_complete_tail()?;
    let mut writer = tail.file.open();
    writer.seek(SeekFrom::End(0))?;
    writer.write_all(&[0, 0, 0])?;
    drop(writer);
    let bytes_with_partial_tail = read_bytes(&tail.file)?;
    let wrong_anchor = DurableTopologyRegistryAnchorV1 {
        sequence: tail.acknowledged.sequence,
        frame_digest: Digest32::of_bytes(b"wrong-acknowledged-frame"),
    };
    let barrier_calls = Cell::new(/*value*/ 0_usize);
    let rejected = DurableTopologyProposalRegistryV1::open_with_recovery_barrier(
        tail.file.open(),
        tail.scope,
        /*writer_fence*/ 31,
        /*maximum_records*/ 8,
        RecoveryPolicy::Require(wrong_anchor),
        |_| {
            barrier_calls.set(barrier_calls.get() + 1);
            Ok(())
        },
    );
    assert_eq!(
        (rejected.err(), barrier_calls.get()),
        (Some(DurableTopologyRegistryErrorV1::AnchorMismatch), 0),
    );
    assert_eq!(read_bytes(&tail.file)?, bytes_with_partial_tail);

    // Correct-anchor partial-tail recovery retains the original set_len/sync_all.
    // It must not need the new complete-tail sync_data callback as a second barrier.
    let mut recovered = DurableTopologyProposalRegistryV1::open_with_recovery_barrier(
        tail.file.open(),
        tail.scope,
        /*writer_fence*/ 31,
        /*maximum_records*/ 8,
        RecoveryPolicy::Require(tail.acknowledged),
        |_| {
            barrier_calls.set(barrier_calls.get() + 1);
            Err(io::Error::other(
                "complete-tail callback on partial-tail path",
            ))
        },
    )?;
    assert_eq!(barrier_calls.get(), 0);
    assert_eq!(
        recovered.append(tail.acknowledged.frame_digest, tail.second)?,
        tail.second_receipt,
    );
    drop(recovered);
    assert_eq!(read_bytes(&tail.file)?, tail.complete_bytes);
    Ok(())
}
