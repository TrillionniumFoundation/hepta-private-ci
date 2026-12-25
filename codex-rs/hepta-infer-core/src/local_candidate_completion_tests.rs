use super::super::Assignment;
use super::super::InferenceRequest;
use super::super::Reservation;
use super::super::native::NativeRequest;
use super::*;
use pretty_assertions::assert_eq;
use std::fs;
use std::io::Read;
use std::io::Seek;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

type TestResult = Result<(), Box<dyn std::error::Error>>;

struct Directory(PathBuf);

impl Directory {
    fn new() -> Result<Self, Box<dyn std::error::Error>> {
        static NEXT: AtomicU64 = AtomicU64::new(/*v*/ 0);
        let nonce = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let sequence = NEXT.fetch_add(/*val*/ 1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!(
            "hepta-local-candidate-{}-{nonce}-{sequence}",
            std::process::id()
        ));
        fs::create_dir(&path)?;
        Ok(Self(path))
    }

    fn journal(&self) -> PathBuf {
        self.0.join("owner")
    }
}

impl Drop for Directory {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn locked_bytes(owner: &DurableInferenceControl) -> Result<Vec<u8>, std::io::Error> {
    let mut file = owner.file.try_clone()?;
    file.rewind()?;
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes)?;
    Ok(bytes)
}

// Exercise the owner protocol with the same observed-value fixture as the
// original worker integration tests. Worker dispatch is tested in that suite.
fn settled(
    directory: &Directory,
) -> Result<(DurableInferenceControl, LocalCandidateBindingV1, Vec<u8>), Box<dyn std::error::Error>>
{
    let bytes = 5_i64.to_le_bytes().to_vec();
    let mut owner = DurableInferenceControl::open(directory.journal(), /*capacity*/ 8)?;
    let request = InferenceRequest {
        request_id: "candidate".into(),
        principal_id: "principal".into(),
        model_digest: Digest32::of_bytes(b"model").to_string(),
        payload_digest: Digest32::of_bytes(b"input-one").to_string(),
        maximum_tokens: 16,
        deadline_ms: 100,
        semantic_digest: Digest32::of_bytes(b"task").to_string(),
    };
    owner.submit(/*now_ms*/ 1, request.clone())?;
    owner.reserve(
        /*now_ms*/ 1,
        "candidate",
        /*expected_revision*/ 1,
        Reservation {
            reservation_id: "reservation".into(),
            quota_units: 16,
            maximum_tokens: 16,
            authority_epoch: 1,
            valid_until_ms: 100,
        },
    )?;
    owner.assign(
        "candidate",
        /*expected_revision*/ 2,
        Assignment {
            worker_id: "worker".into(),
            worker_generation: 2,
            assignment_digest: Digest32::of_bytes(b"authorized fixture assignment").to_string(),
        },
    )?;
    let observed = Digest32::of_bytes(b"retained actual fixture observation").to_string();
    let output_digest = Digest32::of_bytes(&bytes).to_string();
    owner.settle(
        "candidate",
        /*expected_revision*/ 3,
        observed.clone(),
        TerminalObservation {
            request_id: "candidate".into(),
            reservation_id: "reservation".into(),
            worker_id: "worker".into(),
            worker_generation: 2,
            model_digest: request.model_digest.clone(),
            payload_digest: request.payload_digest.clone(),
            terminal_observed: true,
            terminal_status: Some(RequestState::Completed),
            output_digest: Some(output_digest.clone()),
            consumed_tokens: 1,
            usage_units: 1,
        },
    )?;
    let binding = LocalCandidateBindingV1 {
        run_id: "run".into(),
        principal_id: "principal".into(),
        session_id: 1,
        decision_version: 2,
        decision_digest: Digest32::of_bytes(b"pinned completion decision").to_string(),
        task_digest: request.semantic_digest,
        profile_digest: Digest32::of_bytes(b"pinned validator profile").to_string(),
        model_digest: request.model_digest,
        model_manifest_digest: Digest32::of_bytes(b"loaded manifest").to_string(),
        worker_id: "worker".into(),
        worker_generation: 2,
        source_request_id: "candidate".into(),
        source_reservation_id: "reservation".into(),
        source_payload_digest: request.payload_digest,
        source_revision: 4,
        source_observation_digest: observed,
        source_consumed_tokens: 1,
        source_usage_units: 1,
        output_digest,
    };
    Ok((owner, binding, bytes))
}

#[test]
fn original_output_survives_compaction_before_local_preparation() -> TestResult {
    let directory = Directory::new()?;
    let (mut owner, binding, bytes) = settled(&directory)?;
    let source = owner.get("candidate").cloned().ok_or("missing source")?;
    owner.compact_journal()?;
    let image = String::from_utf8(locked_bytes(&owner)?)?;
    assert!(image.contains(SOURCE_CHECKPOINT_PREFIX));
    drop(owner);
    let mut owner = DurableInferenceControl::open(directory.journal(), /*capacity*/ 8)?;
    let prepared = owner.prepare_local_candidate(binding, bytes.clone())?;
    let committed = owner.commit_local_candidate("run", &prepared.preparation_digest)?;
    assert_eq!(committed.output_bytes, bytes);
    assert_eq!(committed.phase, LocalCandidatePhaseV1::Committed);
    assert_eq!(owner.get("candidate"), Some(&source));
    Ok(())
}

#[test]
fn prepared_commit_and_lost_reply_retain_exact_dependent_history() -> TestResult {
    let directory = Directory::new()?;
    let (mut owner, binding, bytes) = settled(&directory)?;
    owner.compact_journal()?;
    let source_bytes = locked_bytes(&owner)?;
    let prepared = owner.prepare_local_candidate(binding, bytes)?;
    assert_eq!(
        owner.journal_capacity_status().reserved_headroom_bytes,
        1024
    );
    let before = locked_bytes(&owner)?;
    assert_eq!(
        owner.compact_native_journal(),
        Err(Error::InvalidTransition)
    );
    assert_eq!(locked_bytes(&owner)?, before);
    owner.compact_journal()?;
    assert_eq!(
        &locked_bytes(&owner)?[source_bytes.len()..],
        &before[source_bytes.len()..]
    );
    drop(owner);
    let mut owner = DurableInferenceControl::open(directory.journal(), /*capacity*/ 8)?;
    assert_eq!(owner.local_candidate("run"), Some(&prepared));
    assert_eq!(
        owner.journal_capacity_status().reserved_headroom_bytes,
        1024
    );
    let committed = owner.commit_local_candidate("run", &prepared.preparation_digest)?;
    assert_eq!(owner.journal_capacity_status().reserved_headroom_bytes, 0);
    owner.compact_journal()?;
    drop(owner);
    let mut owner = DurableInferenceControl::open(directory.journal(), /*capacity*/ 8)?;
    let before = locked_bytes(&owner)?;
    assert_eq!(owner.local_candidate("run"), Some(&committed));
    assert_eq!(
        owner.commit_local_candidate("run", &prepared.preparation_digest)?,
        committed
    );
    assert_eq!(locked_bytes(&owner)?, before);
    Ok(())
}

#[test]
fn record_only_checkpoint_cannot_create_an_output_observation() -> TestResult {
    let directory = Directory::new()?;
    let (owner, binding, bytes) = settled(&directory)?;
    let source = owner.get("candidate").cloned().ok_or("missing source")?;
    drop(owner);
    let image = format!(
        "checkpoint-set-v1|1\nlegacy-checkpoint-v1|{}\ncheckpoint-set-end-v1\n",
        serde_json::to_string(&source)?
    );
    fs::write(directory.journal(), image.as_bytes())?;
    let mut owner = DurableInferenceControl::open(directory.journal(), /*capacity*/ 8)?;
    assert_eq!(owner.get("candidate"), Some(&source));
    assert_eq!(
        owner.prepare_local_candidate(binding, bytes),
        Err(Error::TerminalObservationMissing)
    );
    assert_eq!(locked_bytes(&owner)?, image.as_bytes());
    assert!(owner.local_candidate("run").is_none());
    Ok(())
}

#[test]
fn observed_source_requires_matching_assignment_and_complete_frame() -> TestResult {
    let directory = Directory::new()?;
    let (mut owner, _, _) = settled(&directory)?;
    owner.compact_journal()?;
    let image = String::from_utf8(locked_bytes(&owner)?)?;
    drop(owner);
    let mut changed = String::new();
    for line in image.lines() {
        if let Some(json) = line.strip_prefix(SOURCE_CHECKPOINT_PREFIX) {
            let mut source: serde_json::Value = serde_json::from_str(json)?;
            source["observation"]["worker_generation"] = serde_json::json!(3);
            changed.push_str(SOURCE_CHECKPOINT_PREFIX);
            changed.push_str(&serde_json::to_string(&source)?);
        } else {
            changed.push_str(line);
        }
        changed.push('\n');
    }
    fs::write(directory.journal(), changed.as_bytes())?;
    assert!(matches!(
        DurableInferenceControl::open(directory.journal(), /*capacity*/ 8),
        Err(Error::AssignmentMismatch)
    ));
    assert_eq!(fs::read(directory.journal())?, changed.as_bytes());
    let truncated = image.replace("checkpoint-set-end-v1\n", "");
    fs::write(directory.journal(), truncated.as_bytes())?;
    assert!(matches!(
        DurableInferenceControl::open(directory.journal(), /*capacity*/ 8),
        Err(Error::CorruptJournal("checkpoint truncated set"))
    ));
    assert_eq!(fs::read(directory.journal())?, truncated.as_bytes());
    Ok(())
}

#[test]
fn binding_drift_and_changed_bytes_do_not_prepare_or_consume_reserve() -> TestResult {
    let directory = Directory::new()?;
    let (mut owner, binding, bytes) = settled(&directory)?;
    let before = locked_bytes(&owner)?;
    let source = owner.get("candidate").cloned();
    let capacity = owner.journal_capacity_status();
    let mut changed = binding.clone();
    changed.principal_id = "another-principal".into();
    assert_eq!(
        owner.prepare_local_candidate(changed, bytes),
        Err(Error::AssignmentMismatch)
    );
    assert_eq!(
        owner.prepare_local_candidate(binding, b"different bytes".to_vec()),
        Err(Error::AssignmentMismatch)
    );
    assert_eq!(owner.get("candidate"), source.as_ref());
    assert_eq!(owner.journal_capacity_status(), capacity);
    assert_eq!(locked_bytes(&owner)?, before);
    Ok(())
}

#[test]
fn mixed_native_and_local_candidates_survive_whole_owner_compaction() -> TestResult {
    let directory = Directory::new()?;
    let (mut owner, binding, bytes) = settled(&directory)?;
    let prepared = owner.prepare_local_candidate(binding, bytes)?;
    owner.reserve_native(
        NativeRequest {
            request_id: "native".into(),
            principal_id: "principal.1".into(),
            worker_generation: 7,
            model: "model.1".into(),
            payload_digest: "4".repeat(/*n*/ 64),
        },
        /*maximum_in_flight*/ 1,
    )?;
    let native = owner.native.records.clone();
    let reserved = owner.journal_capacity_status().reserved_headroom_bytes;
    owner.compact_journal()?;
    assert_eq!(owner.local_candidate("run"), Some(&prepared));
    assert_eq!(owner.native.records, native);
    drop(owner);
    let mut owner = DurableInferenceControl::open(directory.journal(), /*capacity*/ 8)?;
    assert_eq!(owner.native.records, native);
    assert_eq!(owner.local_candidate("run"), Some(&prepared));
    assert_eq!(
        owner.journal_capacity_status().reserved_headroom_bytes,
        reserved
    );
    owner.commit_local_candidate("run", &prepared.preparation_digest)?;
    assert_eq!(owner.native.records, native);
    assert_eq!(
        owner.journal_capacity_status().reserved_headroom_bytes,
        reserved - 1024
    );
    Ok(())
}

#[test]
fn intermediate_native_checkpoint_preserves_local_commit_headroom() -> TestResult {
    let directory = Directory::new()?;
    let (mut owner, binding, bytes) = settled(&directory)?;
    let prepared = owner.prepare_local_candidate(binding, bytes)?;
    owner.reserve_native(
        NativeRequest {
            request_id: "native".into(),
            principal_id: "principal.1".into(),
            worker_generation: 7,
            model: "model.1".into(),
            payload_digest: "4".repeat(/*n*/ 64),
        },
        /*maximum_in_flight*/ 1,
    )?;
    // Empty lines are valid retained history. Reproduce a historical native
    // overcommit while still reserving every byte owed to this local commit.
    let limit = super::super::MAX_JOURNAL_BYTES - owner.local_candidate.pending_commit_bytes();
    assert!(owner.journal_bytes < limit);
    let padding = vec![b'\n'; 1024 * 1024];
    let mut remaining = limit - owner.journal_bytes;
    while remaining != 0 {
        let count = usize::try_from(remaining.min(padding.len() as u64))?;
        owner.file.write_all(&padding[..count])?;
        remaining -= count as u64;
    }
    owner.file.flush()?;
    owner.file.sync_all()?;
    owner.journal_bytes = owner.file.metadata()?.len();
    assert_eq!(owner.journal_bytes, limit);
    drop(owner);

    // The historical image is genuinely replayable before maintenance.
    let mut owner = DurableInferenceControl::open(directory.journal(), /*capacity*/ 8)?;
    let original_digest = Digest32::of_bytes(&locked_bytes(&owner)?);
    let native = owner.native.records.clone();
    let capacity = owner.journal_capacity_status();
    // The intermediate native reference grows the retained stream. It must
    // not consume local commit headroom even if a later whole-owner rewrite
    // would be smaller, because interruption can expose that intermediate WAL.
    assert_eq!(owner.compact_journal(), Err(Error::CapacityExceeded));
    assert_eq!(owner.native.records, native);
    assert_eq!(owner.local_candidate("run"), Some(&prepared));
    assert_eq!(owner.journal_capacity_status(), capacity);
    assert_eq!(Digest32::of_bytes(&locked_bytes(&owner)?), original_digest);
    let committed = owner.commit_local_candidate("run", &prepared.preparation_digest)?;
    assert_eq!(committed.phase, LocalCandidatePhaseV1::Committed);
    assert_eq!(owner.local_candidate.pending_commit_bytes(), 0);
    assert!(owner.file.metadata()?.len() <= super::super::MAX_JOURNAL_BYTES);
    Ok(())
}
