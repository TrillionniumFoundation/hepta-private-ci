//! Original b73 signature, time and dataset authentication. NOT CURRENT,
//! a new task/fold/window, a new model/program run, or adoption evidence.
#[path = "support/prospective_archive.rs"]
mod archive;
use archive::*;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::AuthorityPosture;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

#[test]
#[ignore = "requires exact retained b73 original bytes; no model or program execution"]
fn original_signed_history_preserves_time_bytes_and_is_not_current() -> Result<()> {
    let root = PathBuf::from(std::env::var("HEPTA_B73_ORIGINALS")?);
    let trust = original_trust(&root)?;
    let originals = signatures(&root)?;
    let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
    assert!(trust.verifier().require_current(now).is_err());
    let mut time_digests = Vec::new();
    for original in &originals {
        let signed = &original.signed;
        let receipt = VerifiedUnixMillisecondTimeReceiptV1::verify_original(
            signed.role,
            signed,
            &original.payload,
            trust.verifier(),
            UnixMillisecondsV1(signed.issued_at),
        )?;
        assert_eq!(receipt.original(), signed);
        assert_eq!(receipt.original_payload(), original.payload);
        assert_eq!(
            receipt.issued_at(),
            UnixMicrosecondsV1(signed.issued_at.checked_mul(1000).unwrap())
        );
        assert!(
            receipt
                .revalidate_current(trust.verifier(), UnixMillisecondsV1(now))
                .is_err()
        );
        let mut changed = signed.clone();
        changed.issued_at = changed.issued_at.checked_mul(1000).unwrap();
        assert!(
            trust
                .verifier()
                .verify(signed.role, &changed, &original.payload, signed.issued_at)
                .is_err()
        );
        time_digests.push(receipt.digest().to_string());
    }
    // Native recovery can reconcile file tails. Only fresh byte-identical
    // temporary copies are writable; the original archive is never opened RW.
    let temp = tempfile::tempdir()?;
    for (name, sha) in [
        (
            "events",
            "f392d081c4e6363275efc1d7550c523773c3f09526b002dd995eebac0703d038",
        ),
        (
            "witness",
            "738b9dfa4e7ed358889898fa395f19ddeeb45923e41a113d2722f6b8d90e4d72",
        ),
    ] {
        std::fs::write(
            temp.path().join(name),
            pinned(&root, &format!("realm/separate-control/ledger/{name}"), sha)?,
        )?;
    }
    let file = |name| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(temp.path().join(name))
    };
    let binding = digest("observed-test-ledger");
    let witness = LedgerWitnessStore::recover(file("witness")?, binding)?;
    let ledger = DurableLedger::recover(
        file("events")?,
        binding,
        64,
        LedgerRecovery::Acknowledged(witness.frontier()?.anchor),
    )?;
    let directory = File::open(temp.path())?;
    let writer = LedgerWriter::from_durable(ledger, witness, trust, &directory, &directory)?;
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("actual-prospective-owner-snapshot"),
        objective_digest: digest("observed-test-objective"),
        inclusion_policy_digest: digest(
            "original complete active objective projection; separately materialize exact prospective Decision/Outcome; no fold claims.v1",
        ),
    };
    let payload = dataset_freeze_signing_payload_v2(&writer.snapshot()?, &plan)?;
    let evaluator = originals
        .iter()
        .find(|s| s.signed.role == LearningEvidenceRoleV1::Evaluator && s.payload == payload)
        .ok_or("original Evaluator signature")?;
    let archived_at = evaluator.signed.issued_at;
    let dataset = writer.freeze_dataset(plan, &evaluator.signed, archived_at)?;
    assert_eq!(
        dataset.snapshot.dataset_digest.to_string(),
        "151395996dfd8bc2bbbccf1059ec87dbc9b6368b3fa8099b1d352d15306bb4eb"
    );
    assert!(writer.revalidate_dataset_snapshot(&dataset, now).is_err());
    assert!(writer.read_dataset_records(&dataset, now).is_err());
    let records = writer.read_dataset_records(&dataset, archived_at)?;
    assert_eq!(records.len(), dataset.snapshot.source_record_digests.len());
    assert_eq!(dataset.snapshot.authority, AuthorityPosture::DENY_ALL);
    println!(
        "{}",
        serde_json::json!({"schema":"hepta.b73.archival-original-authentication.v1", "original_signatures":originals.len(),
        "original_dataset_sha256":dataset.snapshot.dataset_digest.to_string(), "derived_time_receipts":time_digests,
        "new_model_forwards":0, "new_programs":0, "new_scientific_cases":0,
        "authority":"DENY_ALL", "current_admission":"HOLD_EXPIRED_ORIGINAL_TRUST", "candidate_adopted":false})
    );
    Ok(())
}
