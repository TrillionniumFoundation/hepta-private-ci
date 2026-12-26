#![cfg(unix)]

use std::collections::BTreeMap;
use std::error::Error;
use std::fs;
use std::io::Write;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use crate::PlannerCheckpointAnchorV1;
use crate::PlannerCheckpointV1;
use crate::PlannerJournalV1;
use crate::PlannerStoreOptionsV1;
use crate::SignedPlannerCheckpointV1;
use crate::planner_legacy_state::LegacyPlannerStateError;
use crate::planner_legacy_state::lock_legacy_state;
use crate::planner_legacy_state::open_legacy_directory;

use super::Fixture;
use super::FixtureAnchor;
use super::PlannerStoreError;
use super::PlannerStoreV1;
use super::decision;
use super::digest;
use super::test_key;

fn legacy_bytes(journal: &PlannerJournalV1, schema: u8) -> Result<Vec<u8>, Box<dyn Error>> {
    let raw = journal.export_bytes();
    let revoked = journal.revoked_digests();
    let (mut bytes, mut commitment) = match schema {
        1 => (
            b"HCPSTR01".to_vec(),
            b"hepta.control.planner-store.v1\0".to_vec(),
        ),
        2 => (
            b"HCPSTR02".to_vec(),
            b"hepta.control.planner-store.v2\0".to_vec(),
        ),
        _ => return Err("unknown test schema".into()),
    };
    bytes.extend_from_slice(&u32::try_from(raw.len())?.to_be_bytes());
    if schema == 2 {
        bytes.extend_from_slice(&u32::try_from(revoked.len())?.to_be_bytes());
    }
    bytes.extend_from_slice(&raw);
    commitment.extend_from_slice(&raw);
    if schema == 2 {
        commitment.extend_from_slice(&u32::try_from(revoked.len())?.to_be_bytes());
        for value in revoked {
            bytes.extend_from_slice(value.as_array());
            commitment.extend_from_slice(value.as_array());
        }
    }
    bytes.extend_from_slice(Digest32::of_bytes(&commitment).as_array());
    Ok(bytes)
}

fn private_file(path: &Path, bytes: &[u8]) -> Result<(), Box<dyn Error>> {
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}

fn legacy_directory(path: &Path, bytes: &[u8]) -> Result<(), Box<dyn Error>> {
    fs::DirBuilder::new().mode(0o700).create(path)?;
    private_file(&path.join("planner.lock"), b"")?;
    private_file(&path.join("planner.state"), bytes)?;
    private_file(&path.join("planner.next"), b"uncommitted-tail")?;
    Ok(())
}

#[test]
fn both_legacy_versions_import_real_decisions_and_preserve_source_and_retry_identity()
-> Result<(), Box<dyn Error>> {
    for schema in [1, 2] {
        let fixture = Fixture::new()?;
        let source = fixture.directory.path().join("legacy");
        let (body, receipt) = decision(b"legacy-import")?;
        let operation = digest(b"legacy-operation");
        let mut journal = PlannerJournalV1::new();
        journal.record_decision(&receipt)?;
        journal.record_operation_result(operation, &receipt)?;
        journal.select_plan(digest(b"legacy-selection"), &receipt)?;
        let source_bytes = legacy_bytes(&journal, schema)?;
        legacy_directory(&source, &source_bytes)?;

        let mut store = fixture.open()?;
        assert!(matches!(
            store.migrate_legacy_state(&source, &[], &BTreeMap::new()),
            Err(PlannerStoreError::MissingDecisionBody)
        ));
        assert!(store.records().is_empty());
        assert_eq!(fs::read(source.join("planner.state"))?, source_bytes);
        let bodies = BTreeMap::from([(body.receipt_digest(), body)]);
        let imported = store.migrate_legacy_state(&source, &[], &bodies)?;
        assert_eq!(imported.source_schema_version, schema);
        assert_eq!(imported.source_digest, Digest32::of_bytes(&source_bytes));
        assert_eq!(
            imported.journal_digest,
            Digest32::of_bytes(&journal.export_bytes())
        );
        assert_eq!(store.records().len(), 4);
        assert_eq!(
            store.operation_result_digest(operation)?,
            Some(receipt.receipt_digest())
        );
        assert_eq!(
            store.selected_plan_digest()?,
            Some(receipt.receipt_digest())
        );
        assert_eq!(store.records()[0].body(), journal.export_bytes());
        drop(store);

        let mut reopened = fixture.open()?;
        let repeated = reopened.migrate_legacy_state(&source, &[], &bodies)?;
        assert_eq!(repeated, imported);
        assert_eq!(reopened.records().len(), 4);
        assert_eq!(
            reopened.selected_plan_digest()?,
            Some(receipt.receipt_digest())
        );
        assert_eq!(fs::read(source.join("planner.state"))?, source_bytes);
        assert_eq!(fs::read(source.join("planner.next"))?, b"uncommitted-tail");
    }
    Ok(())
}

#[test]
fn legacy_recovery_floor_rejects_regression_before_any_destination_commit()
-> Result<(), Box<dyn Error>> {
    let fixture = Fixture::new()?;
    let source = fixture.directory.path().join("legacy");
    let (body, receipt) = decision(b"legacy-revocation")?;
    let mut journal = PlannerJournalV1::new();
    journal.record_decision(&receipt)?;
    journal.select_plan(digest(b"legacy-selection"), &receipt)?;
    let before = legacy_bytes(&journal, /*schema*/ 2)?;
    legacy_directory(&source, &before)?;
    let bodies = BTreeMap::from([(body.receipt_digest(), body)]);
    let floor = [receipt.receipt_digest()];
    let mut store = fixture.open()?;
    assert!(matches!(
        store.migrate_legacy_state(&source, &floor, &bodies),
        Err(PlannerStoreError::Rollback)
    ));
    assert!(store.records().is_empty());
    assert_eq!(fs::read(source.join("planner.state"))?, before);

    journal.revoke(digest(b"legacy-revoke"), receipt.receipt_digest())?;
    let revoked = legacy_bytes(&journal, /*schema*/ 2)?;
    fs::write(source.join("planner.state"), &revoked)?;
    store.migrate_legacy_state(&source, &floor, &bodies)?;
    assert_eq!(store.selected_plan_digest()?, None);
    assert!(matches!(
        store.select_plan(digest(b"legacy-forbidden"), receipt.receipt_digest()),
        Err(PlannerStoreError::InvalidTransition)
    ));
    drop(store);
    assert_eq!(fixture.open()?.selected_plan_digest()?, None);
    assert_eq!(fs::read(source.join("planner.state"))?, revoked);
    Ok(())
}

struct AckLossAnchor {
    inner: FixtureAnchor,
    legacy: PathBuf,
}

impl PlannerCheckpointAnchorV1 for AckLossAnchor {
    fn load(&mut self, store: Digest32) -> Result<Option<SignedPlannerCheckpointV1>, String> {
        self.inner.load(store)
    }

    fn compare_exchange(
        &mut self,
        expected: Option<PlannerCheckpointV1>,
        next: PlannerCheckpointV1,
    ) -> Result<SignedPlannerCheckpointV1, String> {
        if next.sequence != 0 {
            let directory =
                open_legacy_directory(&self.legacy).map_err(|error| error.to_string())?;
            if !matches!(
                lock_legacy_state(&directory),
                Err(LegacyPlannerStateError::StateLocked)
            ) {
                return Err("legacy writer lock released before destination commit".to_string());
            }
        }
        let signed = self.inner.compare_exchange(expected, next)?;
        if next.sequence != 0 {
            return Err("lost acknowledgement after signed destination commit".to_string());
        }
        Ok(signed)
    }
}

#[test]
fn legacy_lock_spans_signed_commit_and_uncertain_ack_requires_reopen() -> Result<(), Box<dyn Error>>
{
    let fixture = Fixture::new()?;
    let source = fixture.directory.path().join("legacy");
    let (body, receipt) = decision(b"legacy-ack-loss")?;
    let mut journal = PlannerJournalV1::new();
    journal.record_decision(&receipt)?;
    journal.select_plan(digest(b"legacy-selection"), &receipt)?;
    let before = legacy_bytes(&journal, /*schema*/ 1)?;
    legacy_directory(&source, &before)?;
    let bodies = BTreeMap::from([(body.receipt_digest(), body)]);
    let mut store = PlannerStoreV1::open(
        &fixture.root(),
        digest(b"store"),
        test_key().verifying_key(),
        Box::new(AckLossAnchor {
            inner: fixture.anchor.clone(),
            legacy: source.clone(),
        }),
        PlannerStoreOptionsV1::default(),
    )?;
    assert!(matches!(
        store.migrate_legacy_state(&source, &[], &bodies),
        Err(PlannerStoreError::AnchorUnavailable)
    ));
    assert!(matches!(
        store.selected_plan_digest(),
        Err(PlannerStoreError::Poisoned)
    ));
    assert_eq!(fs::read(source.join("planner.state"))?, before);
    drop(store);

    let mut reopened = fixture.open()?;
    assert_eq!(reopened.records().len(), 3);
    assert_eq!(
        reopened.selected_plan_digest()?,
        Some(receipt.receipt_digest())
    );
    reopened.migrate_legacy_state(&source, &[], &bodies)?;
    assert_eq!(reopened.records().len(), 3);
    assert_eq!(fs::read(source.join("planner.state"))?, before);
    Ok(())
}
