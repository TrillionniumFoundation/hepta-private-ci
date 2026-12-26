use super::*;
use pretty_assertions::assert_eq;

const SOURCE_PREFIX: &str = "legacy-observed-source-checkpoint-v1|";

#[test]
fn compacted_source_keeps_actual_output_for_later_local_completion() -> TestResult {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("owner");
    let (mut f, mut owner, bytes) = observed(&path)?;
    let source = owner.get("candidate").cloned().ok_or("missing source")?;
    owner.compact_journal()?;
    let image = owner.qualification_file_bytes(/*max_bytes*/ 1024 * 1024)?;
    assert!(std::str::from_utf8(&image)?.contains(SOURCE_PREFIX));
    assert_eq!(owner.get("candidate"), Some(&source));
    drop(owner);

    let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 8)?;
    let mut validation = validator(&f);
    let prepared = f.session.prepare_local_candidate_completion(
        &mut owner,
        "run",
        "principal",
        bytes.clone(),
        &mut validation,
    )?;
    let committed =
        f.session
            .complete_local_candidate(&mut owner, "run", &prepared.preparation_digest)?;
    assert_eq!(committed.output_bytes, bytes);
    assert_eq!(committed.phase, LocalCandidatePhaseV1::Committed);
    assert_eq!(owner.get("candidate"), Some(&source));
    assert_eq!(f.store.borrow().calls, 1);
    assert_eq!(f.session.phase(), GenerationExecutionPhaseV1::Sealed);
    Ok(())
}

#[test]
fn generic_compaction_preserves_prepared_commit_and_lost_reply() -> TestResult {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("owner");
    let (mut f, mut owner, bytes) = observed(&path)?;
    // Establish the same compact source prefix before the dependent suffix.
    owner.compact_journal()?;
    let source_bytes = owner.qualification_file_bytes(/*max_bytes*/ 1024 * 1024)?;
    let mut validation = validator(&f);
    let prepared = f.session.prepare_local_candidate_completion(
        &mut owner,
        "run",
        "principal",
        bytes.clone(),
        &mut validation,
    )?;
    assert_eq!(
        owner.journal_capacity_status().reserved_headroom_bytes,
        1024
    );
    let before = owner.qualification_file_bytes(/*max_bytes*/ 1024 * 1024)?;
    assert_eq!(
        owner.compact_native_journal(),
        Err(OwnerError::InvalidTransition)
    );
    assert_eq!(
        owner.qualification_file_bytes(/*max_bytes*/ 1024 * 1024)?,
        before
    );
    owner.compact_journal()?;
    let compacted = owner.qualification_file_bytes(/*max_bytes*/ 1024 * 1024)?;
    assert_eq!(
        &compacted[source_bytes.len()..],
        &before[source_bytes.len()..]
    );
    drop(owner);

    let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 8)?;
    assert_eq!(owner.local_candidate("run"), Some(&prepared));
    assert_eq!(
        owner.journal_capacity_status().reserved_headroom_bytes,
        1024
    );
    let committed = owner.commit_local_candidate("run", &prepared.preparation_digest)?;
    assert_eq!(owner.journal_capacity_status().reserved_headroom_bytes, 0);
    owner.compact_journal()?;
    drop(owner); // The commit and compaction survive a lost caller reply.

    let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 8)?;
    let exact_before = owner.qualification_file_bytes(/*max_bytes*/ 1024 * 1024)?;
    assert_eq!(owner.local_candidate("run"), Some(&committed));
    assert_eq!(
        f.session
            .complete_local_candidate(&mut owner, "run", &prepared.preparation_digest)?,
        committed
    );
    assert_eq!(
        owner.qualification_file_bytes(/*max_bytes*/ 1024 * 1024)?,
        exact_before
    );
    assert_eq!(committed.output_bytes, bytes);
    assert_eq!(f.store.borrow().calls, 1);
    Ok(())
}

#[test]
fn record_only_legacy_checkpoint_cannot_invent_candidate_output() -> TestResult {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("owner");
    let (mut f, owner, bytes) = observed(&path)?;
    let source = owner.get("candidate").cloned().ok_or("missing source")?;
    drop(owner);
    // This is the actual supported pre-extension checkpoint representation.
    let old_image = format!(
        "checkpoint-set-v1|1\nlegacy-checkpoint-v1|{}\ncheckpoint-set-end-v1\n",
        serde_json::to_string(&source)?
    );
    std::fs::write(&path, old_image.as_bytes())?;
    let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 8)?;
    assert_eq!(owner.get("candidate"), Some(&source));
    let before = owner.qualification_file_bytes(/*max_bytes*/ 1024 * 1024)?;
    let snapshot = f.session.snapshot();
    let mut validation = validator(&f);
    assert!(matches!(
        f.session.prepare_local_candidate_completion(
            &mut owner,
            "run",
            "principal",
            bytes,
            &mut validation
        ),
        Err(LocalCandidateCompletionErrorV1::Owner(
            OwnerError::TerminalObservationMissing
        ))
    ));
    assert_eq!(f.session.snapshot(), snapshot);
    assert_eq!(f.session.phase(), GenerationExecutionPhaseV1::Ready);
    assert!(owner.local_candidate("run").is_none());
    assert_eq!(
        owner.qualification_file_bytes(/*max_bytes*/ 1024 * 1024)?,
        before
    );
    assert_eq!(f.store.borrow().calls, 1);
    Ok(())
}

#[test]
fn observed_source_checkpoint_binding_and_full_frame_are_required() -> TestResult {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("owner");
    let (f, mut owner, _) = observed(&path)?;
    owner.compact_journal()?;
    let image = String::from_utf8(owner.qualification_file_bytes(/*max_bytes*/ 1024 * 1024)?)?;
    drop(owner);

    let mut changed = String::new();
    let mut changed_source = false;
    for line in image.lines() {
        if let Some(json) = line.strip_prefix(SOURCE_PREFIX) {
            let mut source: serde_json::Value = serde_json::from_str(json)?;
            source["observation"]["worker_generation"] = serde_json::json!(3);
            changed.push_str(SOURCE_PREFIX);
            changed.push_str(&serde_json::to_string(&source)?);
            changed_source = true;
        } else {
            changed.push_str(line);
        }
        changed.push('\n');
    }
    assert!(changed_source);
    std::fs::write(&path, changed.as_bytes())?;
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 8),
        Err(OwnerError::AssignmentMismatch)
    ));
    assert_eq!(std::fs::read(&path)?, changed.as_bytes());

    let truncated = image
        .lines()
        .filter(|line| *line != "checkpoint-set-end-v1")
        .map(|line| format!("{line}\n"))
        .collect::<String>();
    std::fs::write(&path, truncated.as_bytes())?;
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 8),
        Err(OwnerError::CorruptJournal("checkpoint truncated set"))
    ));
    assert_eq!(std::fs::read(&path)?, truncated.as_bytes());
    assert_eq!(f.store.borrow().calls, 1);
    Ok(())
}
