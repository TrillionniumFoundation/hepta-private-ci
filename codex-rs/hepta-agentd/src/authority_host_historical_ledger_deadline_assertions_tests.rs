//! Test-only checks on a capability produced by real original enrollment.
//! No LedgerRecord, FilePin, trust capsule or refusal record is fabricated.

use super::*;
use serde_json::Value;
use std::path::Path;

fn refusal_owner(target: &CellGenerationOwnerBindingV1) -> io::Result<String> {
    Ok(format!(
        "initial-data-refusal/historical-ledger/{}",
        crate::neuron_generation_current::types::scope_digest(target.scope())
            .map_err(io::Error::other)?
    ))
}

fn original_refusal(
    root: Arc<RootAuthorityDirectory>,
    target: &CellGenerationOwnerBindingV1,
) -> io::Result<Value> {
    let owner = refusal_owner(target)?;
    let record = HostAuthorityFrontierStore::<Value>::open(root, owner.clone())
        .map_err(io::Error::other)?
        .load(&owner)
        .map_err(io::Error::other)?;
    assert_eq!(record["schema"], 1);
    assert_eq!(record["purpose"], "runtime.initial-data-refusal.v1");
    assert_eq!(record["kind"], "historical_ledger");
    assert_eq!(
        record["target"],
        serde_json::to_value(target).map_err(io::Error::other)?
    );
    Ok(record)
}

impl RegisteredOriginalLedgerCaptureV1 {
    pub(crate) fn require_actual_deadlines_for_test(
        &self,
        request_end: std::time::Instant,
        session_end: std::time::Instant,
    ) -> io::Result<()> {
        original_root()?;
        assert!(request_end < session_end);
        assert_eq!(self.capture_end, session_end);
        assert_ne!(self.capture_end, request_end);
        assert_eq!(self.baseline.phase, LedgerPhase::Enrolled);
        assert_eq!(
            self.store.load(&self.owner).map_err(io::Error::other)?,
            self.baseline
        );
        self.files.require_original_files()
    }

    pub(crate) fn assert_expired_capture_stays_armed_for_test(
        self,
        root_path: &Path,
    ) -> io::Result<Value> {
        original_root()?;
        assert!(std::time::Instant::now() >= self.capture_end);
        let baseline = self.baseline.clone();
        let owner = self.owner.clone();
        assert_eq!(baseline.phase, LedgerPhase::Enrolled);
        assert_eq!(self.store.load(&owner).map_err(io::Error::other)?, baseline);
        self.files.require_original_files()?;
        let held = self.files.deployment.original_descriptors()?;
        let before_files: Vec<_> = held
            .iter()
            .map(|file| {
                use std::os::unix::fs::MetadataExt;
                let metadata = file.metadata()?;
                assert_eq!(metadata.len(), 0);
                Ok((
                    metadata.dev(),
                    metadata.ino(),
                    metadata.uid(),
                    metadata.gid(),
                    metadata.mode(),
                    metadata.nlink(),
                    metadata.len(),
                ))
            })
            .collect::<io::Result<_>>()?;
        let root = RootAuthorityDirectory::open(root_path).map_err(io::Error::other)?;
        let before = original_refusal(Arc::clone(&root), &baseline.target)?;
        assert_eq!(before["phase"], "ready");
        assert_eq!(before["attempt"], 1);
        RootDataRefusalV1::open_existing(
            Arc::clone(&root),
            RootDataKind::HistoricalLedger,
            &baseline.target,
        )?;
        let mut action_entered = false;
        let result = Self::with_original_ledger_capture(Some(self), |_| {
            action_entered = true;
            Err::<(), _>(io::Error::other("unexpected expired capture action"))
        });
        assert!(!action_entered);
        let error = result.expect_err("the actual expired capture must be refused");
        assert_eq!(error.kind(), io::ErrorKind::Other);
        assert_eq!(
            error.to_string(),
            "original Ledger enrollment changed or expired"
        );
        let after = original_refusal(Arc::clone(&root), &baseline.target)?;
        let mut expected = before.clone();
        expected["attempt"] = serde_json::json!(2);
        expected["phase"] = serde_json::json!("armed");
        assert_eq!(after, expected);
        assert_eq!(
            HostAuthorityFrontierStore::<LedgerRecord>::open(Arc::clone(&root), owner.clone())
                .map_err(io::Error::other)?
                .load(&owner)
                .map_err(io::Error::other)?,
            baseline
        );
        for (file, before) in held.iter().zip(&before_files) {
            use std::os::unix::fs::MetadataExt;
            let metadata = file.metadata()?;
            assert_eq!(
                (
                    metadata.dev(),
                    metadata.ino(),
                    metadata.uid(),
                    metadata.gid(),
                    metadata.mode(),
                    metadata.nlink(),
                    metadata.len()
                ),
                *before
            );
        }
        assert!(
            RootDataRefusalV1::open_existing(
                Arc::clone(&root),
                RootDataKind::HistoricalLedger,
                &baseline.target
            )
            .is_err()
        );
        assert_eq!(original_refusal(root, &baseline.target)?, after);
        Ok(serde_json::json!({
            "registered_original_baseline": baseline,
            "original_four_file_entities": before_files,
            "capture_action_entered": action_entered,
            "refusal_before": before,
            "refusal_after": after,
            "primary_and_original_files_unchanged": true,
            "refusal_reopen_rejected_without_mutation": true
        }))
    }

    pub(crate) fn assert_expired_refusal_after_new_process_open_for_test(
        root_path: &Path,
        target: &CellGenerationOwnerBindingV1,
    ) -> io::Result<()> {
        original_root()?;
        let root = RootAuthorityDirectory::open(root_path).map_err(io::Error::other)?;
        let before = original_refusal(Arc::clone(&root), target)?;
        assert_eq!(before["phase"], "armed");
        assert_eq!(before["attempt"], 2);
        assert!(
            RootDataRefusalV1::open_existing(
                Arc::clone(&root),
                RootDataKind::HistoricalLedger,
                target
            )
            .is_err()
        );
        assert_eq!(original_refusal(root, target)?, before);
        Ok(())
    }
}
