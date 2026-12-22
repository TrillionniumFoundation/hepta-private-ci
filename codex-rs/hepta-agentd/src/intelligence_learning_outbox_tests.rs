//! Ordinary owned-file storage and version compatibility fixtures.
use super::*;
use pretty_assertions::assert_eq;
use std::fs::OpenOptions;
use std::path::Path;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn directory(path: &Path) -> std::io::Result<File> {
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(/*flags*/ 0x0200_0000 | 0x0020_0000)
            .open(path)
    }
    #[cfg(not(windows))]
    {
        File::open(path)
    }
}

fn open(path: &Path) -> TestResult<IntelligenceLearningOutboxV1> {
    let file = OpenOptions::new()
        .create(true)
        .truncate(false)
        .read(true)
        .write(true)
        .open(path)?;
    Ok(IntelligenceLearningOutboxV1::from_owned_file(
        file,
        &directory(path.parent().ok_or("missing parent")?)?,
    )?)
}

fn intent() -> TestResult<IntelligenceLearningIntentV1> {
    let payload = b"ordinary payload storage fixture".to_vec();
    Ok(IntelligenceLearningIntentV1 {
        intent_id: StableId::new("storage-intent")?,
        run_id: StableId::new("decision")?,
        kind: IntelligenceLearningIntentKindV1::Decision,
        expected_predecessor: Digest32::ZERO,
        run_snapshot_digest: Digest32::of_bytes(b"snapshot"),
        decision_digest: Digest32::of_bytes(b"decision"),
        selected_candidate_id: StableId::new("selected")?,
        payload_digest: Digest32::of_bytes(&payload),
        payload,
    })
}

fn prepared() -> TestResult<IntelligenceLearningOutboxRecordV1> {
    Ok(IntelligenceLearningOutboxRecordV1 {
        revision: 1,
        state: IntelligenceLearningOutboxStateV1::Prepared,
        intent: intent()?,
        terminal_evidence_digest: None,
    })
}

#[test]
fn prepared_intent_survives_reopen_and_exact_retry_is_idempotent() -> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("outbox");
    let request = intent()?;
    let mut owner = open(&path)?;
    let prepared = owner.prepare(request.clone())?;
    assert_eq!(prepared.revision, 1);
    assert_eq!(prepared.state, IntelligenceLearningOutboxStateV1::Prepared);
    assert_eq!(owner.backlog(), 1);
    let prepared_bytes = owner.bytes_for_test()?;
    assert_eq!(owner.prepare(request.clone())?, prepared);
    assert_eq!(owner.bytes_for_test()?, prepared_bytes);
    drop(owner);
    let mut reopened = open(&path)?;
    assert_eq!(reopened.backlog(), 1);
    assert_eq!(reopened.reconcileable().len(), 1);
    assert_eq!(reopened.record(&request.intent_id), Some(prepared.clone()));
    let acknowledged = reopened.transition(
        &request.intent_id,
        prepared.revision,
        IntelligenceLearningOutboxStateV1::Acknowledged,
        Digest32::of_bytes(b"storage-evidence"),
    )?;
    assert_eq!(acknowledged.revision, 2);
    assert_eq!(reopened.backlog(), 0);
    drop(reopened);
    let final_view = open(&path)?;
    assert_eq!(final_view.record(&request.intent_id), Some(acknowledged));
    assert_eq!(final_view.backlog(), 0);
    Ok(())
}

#[test]
fn old_v1_indeterminate_is_read_without_inventing_commit_or_rewriting_bytes() -> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("outbox");
    let prepared = prepared()?;
    let unknown = IntelligenceLearningOutboxRecordV1 {
        revision: 2,
        state: IntelligenceLearningOutboxStateV1::Indeterminate,
        intent: prepared.intent.clone(),
        terminal_evidence_digest: Some(Digest32::of_bytes(b"old-error")),
    };
    let mut bytes = Vec::new();
    for record in [&prepared, &unknown] {
        let mut row = row_from_record(record);
        row.schema_version = 1;
        bytes.extend(serde_json::to_vec(&row)?);
        bytes.push(b'\n');
    }
    std::fs::write(&path, &bytes)?;
    let mut owner = open(&path)?;
    assert_eq!(
        owner.record(&prepared.intent.intent_id),
        Some(unknown.clone())
    );
    assert_eq!(owner.backlog(), 1);
    assert_eq!(owner.bytes_for_test()?, bytes);
    let ack = owner.transition(
        &prepared.intent.intent_id,
        unknown.revision,
        IntelligenceLearningOutboxStateV1::Acknowledged,
        Digest32::of_bytes(b"verified-chain"),
    )?;
    let updated = owner.bytes_for_test()?;
    assert_eq!(&updated[..bytes.len()], bytes);
    let row: JournalRowV1 = serde_json::from_slice(&updated[bytes.len()..updated.len() - 1])?;
    assert_eq!(row.schema_version, OUTBOX_SCHEMA_VERSION);
    drop(owner);
    assert_eq!(open(&path)?.record(&prepared.intent.intent_id), Some(ack));
    Ok(())
}

#[test]
fn known_commit_storage_state_is_monotonic_and_digest_pinned() -> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("outbox");
    let mut owner = open(&path)?;
    let prepared = owner.prepare(intent()?)?;
    let chain = Digest32::of_bytes(b"storage-test-commit");
    let known = owner.transition(
        &prepared.intent.intent_id,
        prepared.revision,
        IntelligenceLearningOutboxStateV1::CommittedUnacknowledged,
        chain,
    )?;
    let before = owner.bytes_for_test()?;
    for state in [
        IntelligenceLearningOutboxStateV1::Indeterminate,
        IntelligenceLearningOutboxStateV1::Rejected,
        IntelligenceLearningOutboxStateV1::Revoked,
    ] {
        assert!(matches!(
            owner.transition(&known.intent.intent_id, known.revision, state, chain),
            Err(IntelligenceLearningOutboxError::InvalidTransition)
        ));
    }
    assert!(matches!(
        owner.transition(
            &known.intent.intent_id,
            known.revision,
            IntelligenceLearningOutboxStateV1::Acknowledged,
            Digest32::of_bytes(b"other-chain")
        ),
        Err(IntelligenceLearningOutboxError::InvalidTransition)
    ));
    assert_eq!(owner.bytes_for_test()?, before);
    assert_eq!(owner.record(&known.intent.intent_id), Some(known.clone()));
    drop(owner);
    let mut reopened = open(&path)?;
    assert_eq!(
        reopened.record(&known.intent.intent_id),
        Some(known.clone())
    );
    assert_eq!(reopened.backlog(), 1);
    reopened.transition(
        &known.intent.intent_id,
        known.revision,
        IntelligenceLearningOutboxStateV1::Acknowledged,
        chain,
    )?;
    assert_eq!(reopened.backlog(), 0);
    Ok(())
}

#[test]
fn incomplete_last_line_is_preserved_and_refused_without_repair() -> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("outbox");
    let mut owner = open(&path)?;
    owner.prepare(intent()?)?;
    drop(owner);
    let mut bytes = std::fs::read(&path)?;
    assert_eq!(bytes.pop(), Some(b'\n'));
    std::fs::write(&path, &bytes)?;
    let file = OpenOptions::new().read(true).write(true).open(&path)?;
    assert!(matches!(
        IntelligenceLearningOutboxV1::from_owned_file(file, &directory(root.path())?),
        Err(IntelligenceLearningOutboxError::Corrupt)
    ));
    assert_eq!(std::fs::read(&path)?, bytes);
    Ok(())
}

#[test]
fn cooperative_file_lease_lasts_until_owner_drop() -> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("outbox");
    let mut owner = open(&path)?;
    let prepared = owner.prepare(intent()?)?;
    let other = OpenOptions::new().read(true).write(true).open(&path)?;
    assert!(matches!(
        IntelligenceLearningOutboxV1::from_owned_file(other, &directory(root.path())?),
        Err(IntelligenceLearningOutboxError::Busy)
    ));
    drop(owner);
    assert_eq!(
        open(&path)?.record(&prepared.intent.intent_id),
        Some(prepared)
    );
    Ok(())
}

#[test]
fn commit_state_requires_v2_and_unknown_schema_is_preserved() -> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("outbox");
    let prepared = prepared()?;
    let mut first = row_from_record(&prepared);
    first.schema_version = 1;
    let mut known = row_from_record(&IntelligenceLearningOutboxRecordV1 {
        revision: 2,
        state: IntelligenceLearningOutboxStateV1::CommittedUnacknowledged,
        intent: prepared.intent,
        terminal_evidence_digest: Some(Digest32::of_bytes(b"storage-evidence")),
    });
    known.schema_version = 1;
    let mut bytes = serde_json::to_vec(&first)?;
    bytes.push(b'\n');
    bytes.extend(serde_json::to_vec(&known)?);
    bytes.push(b'\n');
    std::fs::write(&path, &bytes)?;
    assert!(open(&path).is_err());
    assert_eq!(std::fs::read(&path)?, bytes);
    first.schema_version = POLICY_OUTBOX_SCHEMA_VERSION + 1;
    let mut bytes = serde_json::to_vec(&first)?;
    bytes.push(b'\n');
    std::fs::write(&path, &bytes)?;
    assert!(open(&path).is_err());
    assert_eq!(std::fs::read(&path)?, bytes);
    Ok(())
}

#[test]
fn oversized_payload_is_rejected_before_journal_write() -> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("outbox");
    let mut owner = open(&path)?;
    let mut request = intent()?;
    request.payload = vec![0; MAX_OUTBOX_PAYLOAD_BYTES + 1];
    request.payload_digest = Digest32::of_bytes(&request.payload);
    assert!(matches!(
        owner.prepare(request),
        Err(IntelligenceLearningOutboxError::InvalidIntent)
    ));
    assert_eq!(std::fs::metadata(&path)?.len(), 0);
    assert_eq!(owner.backlog(), 0);
    Ok(())
}

#[test]
fn semantic_drift_for_same_intent_is_rejected() -> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("outbox");
    let mut owner = open(&path)?;
    let original = intent()?;
    let prepared = owner.prepare(original.clone())?;
    let before = owner.bytes_for_test()?;
    let mut drifted = original;
    drifted.payload = b"different ordinary payload".to_vec();
    drifted.payload_digest = Digest32::of_bytes(&drifted.payload);
    assert!(matches!(
        owner.prepare(drifted),
        Err(IntelligenceLearningOutboxError::Conflict)
    ));
    assert_eq!(owner.bytes_for_test()?, before);
    assert_eq!(owner.record(&prepared.intent.intent_id), Some(prepared));
    Ok(())
}

#[test]
fn indeterminate_append_reconciles_only_to_an_explicit_terminal_state() -> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("outbox");
    let mut owner = open(&path)?;
    let value = intent()?;
    let prepared = owner.prepare(value.clone())?;
    let unknown = owner.transition(
        &value.intent_id,
        prepared.revision,
        IntelligenceLearningOutboxStateV1::Indeterminate,
        Digest32::of_bytes(b"ambiguous-write"),
    )?;
    assert_eq!(owner.backlog(), 1);
    let acknowledged = owner.transition(
        &value.intent_id,
        unknown.revision,
        IntelligenceLearningOutboxStateV1::Acknowledged,
        Digest32::of_bytes(b"reconciled-receipt"),
    )?;
    assert_eq!(
        acknowledged.state,
        IntelligenceLearningOutboxStateV1::Acknowledged
    );
    let before = owner.bytes_for_test()?;
    assert!(matches!(
        owner.transition(
            &value.intent_id,
            acknowledged.revision,
            IntelligenceLearningOutboxStateV1::Rejected,
            Digest32::of_bytes(b"late-rejection"),
        ),
        Err(IntelligenceLearningOutboxError::InvalidTransition),
    ));
    assert_eq!(owner.bytes_for_test()?, before);
    assert_eq!(owner.record(&value.intent_id), Some(acknowledged));
    Ok(())
}

#[test]
fn policy_v3_rows_preserve_original_v2_bytes_and_reopen_with_provenance() -> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("outbox");
    let mut owner = open(&path)?;
    owner.prepare(intent()?)?;
    let original_v2 = owner.bytes_for_test()?;
    let mut policy = intent()?;
    policy.intent_id = StableId::new("policy-storage-intent")?;
    policy.kind = IntelligenceLearningIntentKindV1::PolicyDecision;
    let original_policy = owner.prepare(policy.clone())?;
    let combined = owner.bytes_for_test()?;
    assert!(combined.starts_with(&original_v2));
    let rows: Vec<JournalRowV1> = String::from_utf8(combined.clone())?
        .lines()
        .map(serde_json::from_str)
        .collect::<Result<_, _>>()?;
    assert_eq!(
        rows.iter()
            .map(|row| row.schema_version)
            .collect::<Vec<_>>(),
        vec![2, 3]
    );
    drop(owner);
    let mut reopened = open(&path)?;
    assert_eq!(reopened.record(&policy.intent_id), Some(original_policy));
    assert_eq!(reopened.bytes_for_test()?, combined);
    Ok(())
}

#[test]
fn policy_provenance_is_not_interpreted_as_an_old_generic_row() -> TestResult {
    let mut record = prepared()?;
    record.intent.kind = IntelligenceLearningIntentKindV1::PolicyDecision;
    for version in [1, 2, 4] {
        let mut row = row_from_record(&record);
        row.schema_version = version;
        assert!(matches!(
            record_from_row(row),
            Err(IntelligenceLearningOutboxError::Corrupt)
        ));
    }
    assert_eq!(record_from_row(row_from_record(&record))?, record);
    Ok(())
}
