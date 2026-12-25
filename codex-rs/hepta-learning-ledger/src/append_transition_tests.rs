use std::fmt::Debug;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::Digest32;
use codex_hepta_types::LogicalSequence;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::LearningLedger;
use super::PreparedAppend;
use crate::AppendDisposition;
use crate::CandidateSetCompleteness;
use crate::DurableLedger;
use crate::DurableLedgerError;
use crate::EpisodeDecision;
use crate::LedgerAnchor;
use crate::LedgerError;
use crate::LedgerEvent;
use crate::LedgerRecovery;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("append transition fixture failed: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn decision(record: &str, episode: &str) -> LedgerEvent {
    LedgerEvent::Decision(EpisodeDecision {
        record_id: id(record),
        episode_id: id(episode),
        objective_digest: Digest32::of_bytes(b"append objective"),
        policy_id: id("append-policy"),
        candidate_ids: vec![id("choice"), id("abstain")],
        selected_candidate_id: id("choice"),
        selected_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompleteness::Complete,
        support_digest: Digest32::of_bytes(b"append support"),
    })
}

// Debug includes every private index as well as records; snapshots alone omit indexes.
fn state(ledger: &LearningLedger) -> String {
    format!("{ledger:?}")
}

#[test]
fn prepare_replay_uses_canonical_digest_without_mutation() {
    let mut ledger = LearningLedger::new();
    let event = decision("first-record", "first-episode");
    let first = must(ledger.append(event.clone()));
    must(ledger.append(decision("later-record", "later-episode")));
    let before = state(&ledger);
    let mut reordered = event;
    if let LedgerEvent::Decision(value) = &mut reordered {
        value.candidate_ids.reverse();
    }
    // Re-validating this accepted decision would reject its existing episode.
    let prepared = must(ledger.prepare(reordered));
    assert_eq!(prepared.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(prepared.record, ledger.records()[0]);
    let replay = must(ledger.apply(prepared));
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(replay.sequence, first.sequence);
    assert_eq!(replay.event_digest, first.event_digest);
    assert_eq!(replay.chain_digest, first.chain_digest);
    assert_eq!(state(&ledger), before);
}

#[test]
fn prepare_conflict_precedes_bad_position_and_semantic_validation() {
    let mut ledger = LearningLedger::new();
    let event = decision("first-record", "first-episode");
    let first = must(ledger.append(event.clone()));
    ledger
        .record_digests
        .insert(id("first-record"), (first.event_digest, usize::MAX));
    let before = state(&ledger);
    let mut conflict = event.clone();
    if let LedgerEvent::Decision(value) = &mut conflict {
        value.selected_candidate_id = id("missing-choice");
    }
    assert_eq!(
        ledger.prepare(conflict).err(),
        Some(LedgerError::IdentityConflict("first-record".to_owned()))
    );
    assert_eq!(state(&ledger), before);
    assert_eq!(
        ledger.prepare(event).err(),
        Some(LedgerError::InternalInvariant)
    );
    assert_eq!(state(&ledger), before);
}

#[test]
fn prepare_normalization_error_precedes_identity_decision() {
    let mut ledger = LearningLedger::new();
    let event = decision("first-record", "first-episode");
    must(ledger.append(event.clone()));
    let before = state(&ledger);
    let mut invalid = event;
    if let LedgerEvent::Decision(value) = &mut invalid {
        value.candidate_ids.push(id("choice"));
    }
    assert_eq!(
        ledger.prepare(invalid).err(),
        Some(LedgerError::DuplicateCandidate("choice".to_owned()))
    );
    assert_eq!(state(&ledger), before);
}

#[test]
fn apply_rejects_stale_predecessor_or_sequence_without_mutation() {
    let mut ledger = LearningLedger::new();
    let pending = must(ledger.prepare(decision("pending-record", "pending-episode")));
    let committed = must(ledger.append(decision("first-record", "first-episode")));
    let before = state(&ledger);

    // The sequence is now correct; the predecessor alone is stale.
    let mut wrong_head = pending.record;
    wrong_head.sequence = must(LogicalSequence::new(2));
    assert_eq!(
        ledger
            .apply(PreparedAppend {
                record: wrong_head,
                disposition: AppendDisposition::Appended,
            })
            .err(),
        Some(LedgerError::InternalInvariant)
    );
    assert_eq!(state(&ledger), before);

    for sequence in [1, 3, u64::MAX] {
        let mut prepared = must(ledger.prepare(decision("next-record", "next-episode")));
        assert_eq!(
            prepared.record.predecessor_chain_digest,
            committed.chain_digest
        );
        prepared.record.sequence = must(LogicalSequence::new(sequence));
        assert_eq!(
            ledger.apply(prepared).err(),
            Some(LedgerError::InternalInvariant)
        );
        assert_eq!(state(&ledger), before);
    }
}

#[test]
fn apply_replay_ignores_changed_head_without_mutation() {
    let mut ledger = LearningLedger::new();
    let event = decision("first-record", "first-episode");
    let first = must(ledger.append(event.clone()));
    let replay = must(ledger.prepare(event));
    must(ledger.append(decision("later-record", "later-episode")));
    let before = state(&ledger);
    assert_ne!(replay.record.chain_digest, ledger.snapshot().head_digest);
    let result = must(ledger.apply(replay));
    assert_eq!(result.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(result.sequence, first.sequence);
    assert_eq!(result.chain_digest, first.chain_digest);
    assert_eq!(state(&ledger), before);
}

#[test]
fn append_sequence_and_chain_match_snapshot_replay() {
    let mut ledger = LearningLedger::new();
    let first = must(ledger.append(decision("first-record", "first-episode")));
    let second = must(ledger.append(decision("next-record", "next-episode")));
    assert_eq!(first.sequence.get(), 1);
    assert_eq!(second.sequence.get(), 2);
    assert_eq!(ledger.records()[0].predecessor_chain_digest, Digest32::ZERO);
    assert_eq!(
        ledger.records()[1].predecessor_chain_digest,
        first.chain_digest
    );
    assert_eq!(
        first.chain_digest,
        super::digest_chain(Digest32::ZERO, first.sequence, first.event_digest)
    );
    assert_eq!(
        second.chain_digest,
        super::digest_chain(first.chain_digest, second.sequence, second.event_digest)
    );
    let snapshot = ledger.snapshot();
    let restored = must(LearningLedger::from_snapshot(snapshot.clone()));
    assert_eq!(restored.snapshot(), snapshot);
    assert_eq!(state(&restored), state(&ledger));
}

static NEXT_DIRECTORY: AtomicU64 = AtomicU64::new(0);

struct DurableFixture(PathBuf);

impl DurableFixture {
    fn new() -> Self {
        let serial = NEXT_DIRECTORY.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-append-transition-{}-{serial}",
            std::process::id()
        ));
        must(fs::create_dir(&root));
        must(
            OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(root.join("ledger")),
        );
        Self(root)
    }

    fn file(&self) -> File {
        must(
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(self.0.join("ledger")),
        )
    }
}

impl Drop for DurableFixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[test]
fn durable_retry_at_capacity_preserves_bytes_and_recovers() {
    let fixture = DurableFixture::new();
    let binding = Digest32::of_bytes(b"append transition private fixture");
    let mut ledger = must(DurableLedger::create(fixture.file(), binding, 1));
    let event = decision("first-record", "first-episode");
    let first = must(ledger.append(Digest32::ZERO, event.clone()));
    let before = must(ledger.bytes_for_test());
    let snapshot = must(ledger.snapshot());

    let replay = must(ledger.append(Digest32::ZERO, event.clone()));
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(replay.sequence, first.sequence);
    assert_eq!(replay.chain_digest, first.chain_digest);
    assert_eq!(must(ledger.bytes_for_test()), before);
    assert_eq!(must(ledger.snapshot()), snapshot);

    // A duplicate carries its original predecessor, not the current tail.
    assert_eq!(
        ledger.append(first.chain_digest, event.clone()).err(),
        Some(DurableLedgerError::Conflict)
    );
    let mut conflict = event;
    if let LedgerEvent::Decision(value) = &mut conflict {
        value.support_digest = Digest32::of_bytes(b"changed append support");
    }
    assert_eq!(
        ledger.append(Digest32::ZERO, conflict).err(),
        Some(DurableLedgerError::Semantic(LedgerError::IdentityConflict(
            "first-record".to_owned()
        )))
    );
    assert_eq!(
        ledger
            .append(first.chain_digest, decision("next-record", "next-episode"))
            .err(),
        Some(DurableLedgerError::Capacity)
    );
    assert_eq!(must(ledger.bytes_for_test()), before);
    assert_eq!(must(ledger.snapshot()), snapshot);
    drop(ledger);

    let mut recovered = must(DurableLedger::recover(
        fixture.file(),
        binding,
        1,
        LedgerRecovery::Acknowledged(LedgerAnchor {
            sequence: 1,
            chain_digest: first.chain_digest,
        }),
    ));
    assert_eq!(must(recovered.snapshot()), snapshot);
    assert_eq!(must(recovered.bytes_for_test()), before);
}

#[cfg(feature = "hia-native")]
#[test]
fn native_decisions_match_retained_original_at_context_boundaries() {
    use super::append_transition_oracle as original;
    use crate::append_transition_native as native;

    let record_id = id("append-oracle");
    let incoming = Digest32::of_bytes(b"original append decision");
    for count in [0, 1, 2, 999_999, 1_000_000, 1_000_001, usize::MAX] {
        assert_eq!(
            native::prepare(count, super::MAX_RECORDS, &record_id, incoming, None)
                .map(|position| position.is_none()),
            original::prepare(count, &record_id, incoming, None)
        );
        let mut positions = vec![0, 1, count.saturating_sub(1), count, usize::MAX];
        positions.sort_unstable();
        positions.dedup();
        for position in positions {
            for change in [
                None,
                Some(0),
                Some(7),
                Some(8),
                Some(15),
                Some(16),
                Some(23),
                Some(24),
                Some(31),
            ] {
                let mut bytes = *incoming.as_array();
                if let Some(index) = change {
                    bytes[index] ^= 1;
                }
                let existing = (Digest32::from_array(bytes), position);
                assert_eq!(
                    native::prepare(
                        count,
                        super::MAX_RECORDS,
                        &record_id,
                        incoming,
                        Some(&existing)
                    )
                    .map(|position| position.is_none()),
                    original::prepare(count, &record_id, incoming, Some(&existing))
                );
            }
        }
    }

    let head = Digest32::of_bytes(b"original append head");
    for count in [0, 1, 2, 999_999, 1_000_000, usize::MAX - 1] {
        let head = if count == 0 { Digest32::ZERO } else { head };
        for sequence in [1, count as u64 + 1, u64::MAX] {
            for disposition in [
                AppendDisposition::Appended,
                AppendDisposition::IdempotentReplay,
            ] {
                for predecessor in [head, Digest32::ZERO, Digest32::of_bytes(b"other head")] {
                    assert_eq!(
                        native::apply(count, disposition, sequence, head, predecessor),
                        original::apply(count, disposition, sequence, head, predecessor)
                    );
                }
            }
        }
    }
    assert_eq!(
        native::apply(
            usize::MAX,
            AppendDisposition::IdempotentReplay,
            1,
            head,
            Digest32::ZERO
        ),
        original::apply(
            usize::MAX,
            AppendDisposition::IdempotentReplay,
            1,
            head,
            Digest32::ZERO
        )
    );
}

#[cfg(feature = "hia-native")]
#[test]
fn native_context_rejection_preserves_output_and_workspace() {
    use codex_utils_hia_native::NativeAbiError;
    use codex_utils_hia_native::learning_ledger_append;

    let mut prepare = vec![0_u8; 96];
    prepare[8..16].copy_from_slice(&(super::MAX_RECORDS as u64).to_le_bytes());
    let mut control = [0_u8; 32];
    control[..8].copy_from_slice(&1_u64.to_le_bytes());
    let mut cases: Vec<(Vec<u8>, Vec<u8>, usize, NativeAbiError)> = Vec::new();
    for size in [0, 1, 31, 32, 88, 95, 97] {
        let mut source = prepare.clone();
        source.resize(size, 0);
        cases.push((source, control.to_vec(), 8, NativeAbiError::InvalidRequest));
    }
    for size in [0, 1, 31, 33] {
        let mut workspace = control.to_vec();
        workspace.resize(size, 0);
        cases.push((
            prepare.clone(),
            workspace,
            8,
            NativeAbiError::InvalidRequest,
        ));
    }
    for (offset, value) in [(0, 0_u64), (0, 2), (8, 2), (16, 1), (24, 1)] {
        let mut workspace = control.to_vec();
        workspace[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        cases.push((
            prepare.clone(),
            workspace,
            8,
            NativeAbiError::InvalidRequest,
        ));
    }
    for (offset, value) in [(8, 999_999_u64), (16, 2), (24, 1), (64, 1), (88, 1)] {
        let mut source = prepare.clone();
        source[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        cases.push((source, control.to_vec(), 8, NativeAbiError::InvalidRequest));
    }
    for size in 0..8 {
        cases.push((
            prepare.clone(),
            control.to_vec(),
            size,
            NativeAbiError::InsufficientBuffer,
        ));
    }
    // The impossible appended count u64::MAX has no original Vec interpretation.
    let mut apply = vec![0_u8; 88];
    apply[8..16].copy_from_slice(&u64::MAX.to_le_bytes());
    apply[16..24].copy_from_slice(&1_u64.to_le_bytes());
    let mut apply_control = control;
    apply_control[8..16].copy_from_slice(&1_u64.to_le_bytes());
    cases.push((
        apply,
        apply_control.to_vec(),
        8,
        NativeAbiError::InvalidRequest,
    ));
    let mut empty_apply = vec![0_u8; 88];
    empty_apply[16..24].copy_from_slice(&1_u64.to_le_bytes());
    for (offset, value) in [(0, 2_u64), (16, 0), (24, 1)] {
        let mut source = empty_apply.clone();
        source[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        cases.push((
            source.clone(),
            apply_control.to_vec(),
            8,
            NativeAbiError::InvalidRequest,
        ));
        // Context validity takes priority over insufficient output capacity.
        cases.push((
            source,
            apply_control.to_vec(),
            0,
            NativeAbiError::InvalidRequest,
        ));
    }
    for size in [87, 89] {
        let mut source = empty_apply.clone();
        source.resize(size, 0);
        cases.push((
            source,
            apply_control.to_vec(),
            8,
            NativeAbiError::InvalidRequest,
        ));
    }

    for (source, mut workspace, capacity, error) in cases {
        let source_before = source.clone();
        let workspace_before = workspace.clone();
        let mut output = vec![0xa5; capacity];
        let output_before = output.clone();
        assert_eq!(
            learning_ledger_append(&source, &mut output, &mut workspace),
            Err(error)
        );
        assert_eq!(source, source_before);
        assert_eq!(workspace, workspace_before);
        assert_eq!(output, output_before);
    }
    let mut output = vec![0xa5; 16];
    let mut workspace = control;
    assert_eq!(
        learning_ledger_append(&prepare, &mut output, &mut workspace),
        Ok(8)
    );
    assert_eq!(&output[..8], &0_u64.to_le_bytes());
    assert_eq!(&output[8..], &[0xa5; 8]);
    assert_eq!(workspace, control);
}
