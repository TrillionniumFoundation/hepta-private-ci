use super::*;
use pretty_assertions::assert_eq;

use std::fs;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::process::Command;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::FixedQ32;

use crate::CrossFoldPartitionV1;
use crate::CrossFoldPlanV1;
use crate::EvaluationClaimScopeV1;
use crate::EvaluationDirectionV1;
use crate::FencedFinalHoldoutOwnerV1;
use crate::HoldoutFenceIssuerV1;
use crate::MetricContractV1;
use crate::freeze_cross_fold_plan;

static NEXT: AtomicU64 = AtomicU64::new(0);

fn id(value: &str) -> StableId {
    match StableId::new(value) {
        Ok(value) => value,
        Err(error) => panic!("invalid test id {value}: {error}"),
    }
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

struct TempFile {
    path: PathBuf,
}

impl TempFile {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!(
            "hepta-fenced-cas-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        Self { path }
    }

    fn create(&self) -> File {
        match OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(&self.path)
        {
            Ok(file) => file,
            Err(error) => panic!("create temp store: {error}"),
        }
    }

    fn open(&self) -> File {
        match OpenOptions::new().read(true).write(true).open(&self.path) {
            Ok(file) => file,
            Err(error) => panic!("open temp store: {error}"),
        }
    }
}

impl Drop for TempFile {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.path);
    }
}

fn plan(name: &str) -> crate::CrossFoldPlanReceiptV1 {
    match freeze_cross_fold_plan(CrossFoldPlanV1 {
        plan_id: id(name),
        claim_scope: EvaluationClaimScopeV1::Qualification,
        candidate_id: id("candidate"),
        baseline_id: id("baseline"),
        objective_digest: digest("objective"),
        dataset_digest: digest("dataset"),
        estimand_digest: digest("estimand"),
        metric_contracts: vec![MetricContractV1 {
            metric_id: id("utility"),
            direction: EvaluationDirectionV1::Maximize,
            safety_floor: Some(FixedQ32::ZERO),
        }],
        family_alpha_ppm: 50_000,
        simultaneous_comparisons: 1,
        folds: vec![
            CrossFoldPartitionV1 {
                fold_id: id("fold-a"),
                training_principals: vec![id("train-a")],
                training_episodes: vec![id("train-episode-a")],
                training_windows: vec![id("train-window-a")],
                holdout_principals: vec![id("holdout-a")],
                holdout_episodes: vec![id("holdout-episode-a")],
                holdout_windows: vec![id("holdout-window-a")],
                model_digest: digest("model-a"),
                predictions_digest: digest("predictions-a"),
            },
            CrossFoldPartitionV1 {
                fold_id: id("fold-b"),
                training_principals: vec![id("train-b")],
                training_episodes: vec![id("train-episode-b")],
                training_windows: vec![id("train-window-b")],
                holdout_principals: vec![id("holdout-b")],
                holdout_episodes: vec![id("holdout-episode-b")],
                holdout_windows: vec![id(&format!("{name}-final-window"))],
                model_digest: digest("model-b"),
                predictions_digest: digest("predictions-b"),
            },
        ],
        final_holdout_window_id: id(&format!("{name}-final-window")),
        final_holdout_digest: digest(&format!("{name}-final-holdout")),
    }) {
        Ok(value) => value,
        Err(error) => panic!("freeze plan: {error}"),
    }
}

fn owner(
    store: LockedFileFinalHoldoutCasStoreV1,
    minimum: Option<FinalHoldoutCasAnchorV1>,
) -> FencedFinalHoldoutOwnerV1<LockedFileFinalHoldoutCasStoreV1> {
    let mut issuer =
        match HoldoutFenceIssuerV1::resume(id("eval-owner"), digest("fence-authority"), minimum) {
            Ok(value) => value,
            Err(error) => panic!("resume fence issuer: {error}"),
        };
    let fence = match issuer.issue(digest("lease")) {
        Ok(value) => value,
        Err(error) => panic!("issue fence: {error}"),
    };
    match minimum {
        None => match FencedFinalHoldoutOwnerV1::initialize(store, digest("binding"), fence) {
            Ok(value) => value,
            Err(error) => panic!("initialize owner: {error}"),
        },
        Some(_) => match FencedFinalHoldoutOwnerV1::recover(store, digest("binding"), fence) {
            Ok(value) => value,
            Err(error) => panic!("recover owner: {error}"),
        },
    }
}

#[test]
fn legacy_inspection_preserves_complete_cross_fold_snapshot() {
    let mut journal = crate::FinalHoldoutJournalV1::new();
    for name in ["inspection-first", "inspection-second"] {
        journal
            .consume(journal.head_digest(), &plan(name))
            .expect("original cross-fold record");
    }
    let expected = journal.snapshot();
    let envelope =
        HoldoutJournalSnapshotV2::try_from(expected.clone()).expect("validated original envelope");
    assert_eq!(legacy_inspection_snapshot(envelope), Ok(expected));
}

#[test]
fn legacy_inspection_rejects_wrong_envelope_and_changed_history() {
    let mut journal = crate::FinalHoldoutJournalV1::new();
    journal
        .consume(Digest32::ZERO, &plan("inspection"))
        .expect("original cross-fold record");
    let valid = HoldoutJournalSnapshotV2::try_from(journal.snapshot())
        .expect("validated original envelope");
    let mut wrong_receipt = valid.clone();
    wrong_receipt.records[0].use_receipt = HoldoutUseEnvelopeV2::Paired(digest("wrong-envelope"));
    let mut wrong_head = valid.clone();
    wrong_head.head_digest = digest("wrong-head");
    let mut wrong_record = valid;
    wrong_record.records[0].predecessor_head_digest = digest("wrong-predecessor");
    for snapshot in [wrong_receipt, wrong_head, wrong_record] {
        assert_eq!(
            legacy_inspection_snapshot(snapshot),
            Err(LockedFileCasErrorV1::Corrupt)
        );
    }
}

#[test]
fn legacy_inspection_rejects_paired_and_mixed_histories_without_changes()
-> Result<(), Box<dyn std::error::Error>> {
    for with_cross_fold in [false, true] {
        let temp = TempFile::new();
        let store = LockedFileFinalHoldoutCasStoreV1::create(temp.create(), digest("binding"))?;
        let mut owner = owner(store, /*minimum*/ None);
        if with_cross_fold {
            owner.consume(&plan("inspection-legacy"))?;
        }
        owner.consume_paired(&crate::paired_owner_tests::paired("inspection-paired"))?;
        let minimum = owner.anchor();
        drop(owner.into_store());
        let before = fs::read(&temp.path)?;
        assert_eq!(
            inspect_locked_file_final_holdout_v1(
                File::open(&temp.path)?,
                digest("binding"),
                minimum,
            )
            .err(),
            Some(LockedFileCasErrorV1::Corrupt)
        );
        assert_eq!(fs::read(&temp.path)?, before);
        let exclusive = temp.open();
        exclusive.try_lock()?;
        exclusive.unlock()?;
    }
    Ok(())
}

#[test]
fn locked_file_store_replays_takeover_and_rejects_backup_rollback() {
    let temp = TempFile::new();
    let store = match LockedFileFinalHoldoutCasStoreV1::create(temp.create(), digest("binding")) {
        Ok(value) => value,
        Err(error) => panic!("create store: {error}"),
    };
    let first = owner(store, /*minimum*/ None);
    let first_anchor = first.anchor();
    let store = first.into_store();
    drop(store);

    let backup = match fs::read(&temp.path) {
        Ok(value) => value,
        Err(error) => panic!("read backup: {error}"),
    };
    let store = match LockedFileFinalHoldoutCasStoreV1::recover(
        temp.open(),
        digest("binding"),
        Some(first_anchor),
    ) {
        Ok(value) => value,
        Err(error) => panic!("recover store: {error}"),
    };
    let mut second = owner(store, Some(first_anchor));
    if let Err(error) = second.consume(&plan("plan-1")) {
        panic!("consume: {error}");
    }
    let committed = second.anchor();
    assert!(committed.record_count > first_anchor.record_count);
    let store = second.into_store();
    drop(store);

    if let Err(error) = fs::write(&temp.path, &backup) {
        panic!("restore backup: {error}");
    }
    assert_eq!(
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(committed),)
            .err(),
        Some(LockedFileCasErrorV1::Rollback)
    );
}

#[test]
#[cfg(unix)]
fn owner_drop_releases_lock_with_an_inherited_description() {
    let temp = TempFile::new();
    let store = match LockedFileFinalHoldoutCasStoreV1::create(temp.create(), digest("binding")) {
        Ok(value) => value,
        Err(error) => panic!("create store: {error:?}"),
    };
    let duplicate = match store.file.try_clone() {
        Ok(value) => value,
        Err(error) => panic!("duplicate store handle: {error:?}"),
    };
    assert_eq!(
        LockedFileFinalHoldoutCasStoreV1::recover(
            temp.open(),
            digest("binding"),
            /*minimum*/ None
        )
        .err(),
        Some(LockedFileCasErrorV1::Busy)
    );
    drop(store);
    assert!(
        LockedFileFinalHoldoutCasStoreV1::recover(
            temp.open(),
            digest("binding"),
            /*minimum*/ None
        )
        .is_ok()
    );
    drop(duplicate);
}

#[test]
fn child_process_observes_lock_then_recovers_after_owner_exit() {
    if let Ok(path) = std::env::var("HEPTA_FENCED_CAS_CHILD") {
        let file = match OpenOptions::new().read(true).write(true).open(path) {
            Ok(file) => file,
            Err(error) => panic!("child open: {error}"),
        };
        let result = LockedFileFinalHoldoutCasStoreV1::recover(
            file,
            digest("binding"),
            /*minimum*/ None,
        );
        let expect_busy = std::env::var("HEPTA_FENCED_CAS_EXPECT_BUSY").is_ok();
        if expect_busy {
            assert_eq!(result.err(), Some(LockedFileCasErrorV1::Busy));
        } else if let Err(error) = result {
            panic!("child failover recovery: {error}");
        }
        return;
    }

    let temp = TempFile::new();
    let store = match LockedFileFinalHoldoutCasStoreV1::create(temp.create(), digest("binding")) {
        Ok(value) => value,
        Err(error) => panic!("create store: {error}"),
    };
    let first = owner(store, /*minimum*/ None);

    let exe = match std::env::current_exe() {
        Ok(value) => value,
        Err(error) => panic!("current test executable: {error}"),
    };
    let busy = match Command::new(&exe)
        .args([
            "--exact",
            "fenced_holdout_file::tests::child_process_observes_lock_then_recovers_after_owner_exit",
        ])
        .env("HEPTA_FENCED_CAS_CHILD", &temp.path)
        .env("HEPTA_FENCED_CAS_EXPECT_BUSY", "1")
        .status()
    {
        Ok(value) => value,
        Err(error) => panic!("spawn busy child: {error}"),
    };
    assert!(busy.success());

    let store = first.into_store();
    drop(store);
    let recovered = match Command::new(&exe)
        .args([
            "--exact",
            "fenced_holdout_file::tests::child_process_observes_lock_then_recovers_after_owner_exit",
        ])
        .env("HEPTA_FENCED_CAS_CHILD", &temp.path)
        .status()
    {
        Ok(value) => value,
        Err(error) => panic!("spawn failover child: {error}"),
    };
    assert!(recovered.success());
}

#[test]
fn longer_divergent_history_cannot_skip_the_retained_minimum_prefix() {
    let temp = TempFile::new();
    let store = LockedFileFinalHoldoutCasStoreV1::create(temp.create(), digest("binding"))
        .unwrap_or_else(|error| panic!("create store: {error}"));
    let first = owner(store, /*minimum*/ None);
    let fence = first.fence().clone();
    let store = first.into_store();
    drop(store);
    let pre_minimum =
        fs::read(&temp.path).unwrap_or_else(|error| panic!("read pre-minimum backup: {error}"));

    let store = LockedFileFinalHoldoutCasStoreV1::recover(
        temp.open(),
        digest("binding"),
        /*minimum*/ None,
    )
    .unwrap_or_else(|error| panic!("recover store: {error}"));
    let mut canonical = FencedFinalHoldoutOwnerV1::recover(store, digest("binding"), fence.clone())
        .unwrap_or_else(|error| panic!("recover canonical owner: {error}"));
    canonical
        .consume(&plan("canonical-plan"))
        .unwrap_or_else(|error| panic!("consume canonical plan: {error}"));
    let retained = canonical.anchor();
    let store = canonical.into_store();
    drop(store);

    fs::write(&temp.path, pre_minimum)
        .unwrap_or_else(|error| panic!("restore pre-minimum backup: {error}"));
    let store = LockedFileFinalHoldoutCasStoreV1::recover(
        temp.open(),
        digest("binding"),
        /*minimum*/ None,
    )
    .unwrap_or_else(|error| panic!("recover divergent base: {error}"));
    let mut divergent = FencedFinalHoldoutOwnerV1::recover(store, digest("binding"), fence)
        .unwrap_or_else(|error| panic!("recover divergent owner: {error}"));
    divergent
        .consume(&plan("divergent-plan-a"))
        .unwrap_or_else(|error| panic!("consume divergent a: {error}"));
    divergent
        .consume(&plan("divergent-plan-b"))
        .unwrap_or_else(|error| panic!("consume divergent b: {error}"));
    let store = divergent.into_store();
    drop(store);

    assert_eq!(
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(retained),)
            .err(),
        Some(LockedFileCasErrorV1::Rollback)
    );
}

// Exact old-writer HEPTFC01 bytes retained by 366623b9aba6; not regenerated.
const HISTORICAL_FENCED_CAS_BYTES: &[u8] = &[
    72, 69, 80, 84, 70, 67, 48, 49, 128, 247, 10, 254, 239, 60, 170, 87, 100, 111, 210, 10, 251,
    149, 190, 156, 63, 44, 3, 211, 142, 9, 25, 6, 222, 49, 131, 136, 19, 220, 194, 46, 176, 236,
    146, 62, 5, 90, 93, 78, 42, 134, 82, 138, 75, 192, 58, 214, 167, 54, 112, 0, 139, 246, 133, 86,
    216, 24, 77, 32, 48, 47, 241, 30, 0, 0, 0, 55, 0, 0, 12, 112, 97, 105, 114, 101, 100, 45, 111,
    119, 110, 101, 114, 0, 0, 0, 0, 0, 0, 0, 1, 107, 134, 178, 115, 255, 52, 252, 225, 157, 107,
    128, 78, 255, 90, 63, 87, 71, 173, 164, 234, 162, 47, 29, 73, 192, 30, 82, 221, 183, 135, 91,
    75, 160, 124, 105, 106, 178, 23, 142, 163, 242, 167, 67, 61, 129, 129, 218, 161, 81, 191, 209,
    74, 230, 70, 243, 173, 67, 190, 58, 94, 171, 92, 194, 216, 0, 0, 1, 28, 1, 0, 6, 108, 101, 103,
    97, 99, 121, 0, 9, 99, 97, 110, 100, 105, 100, 97, 116, 101, 0, 8, 98, 97, 115, 101, 108, 105,
    110, 101, 0, 15, 108, 101, 103, 97, 99, 121, 45, 119, 105, 110, 100, 111, 119, 45, 49, 0, 212,
    84, 190, 198, 86, 211, 39, 35, 64, 73, 97, 2, 62, 217, 203, 60, 55, 34, 22, 135, 196, 11, 73,
    138, 87, 179, 238, 250, 147, 196, 197, 244, 178, 119, 253, 98, 54, 118, 165, 37, 194, 155, 158,
    177, 85, 175, 200, 201, 1, 6, 129, 129, 76, 234, 251, 45, 118, 39, 244, 123, 154, 35, 37, 118,
    180, 28, 175, 109, 7, 57, 196, 209, 144, 53, 162, 148, 143, 104, 59, 171, 24, 59, 87, 254, 190,
    48, 9, 157, 187, 210, 81, 27, 169, 6, 103, 5, 1, 74, 167, 124, 130, 65, 179, 178, 146, 227,
    253, 88, 167, 218, 168, 39, 108, 150, 209, 191, 164, 72, 46, 197, 40, 200, 86, 94, 218, 244,
    75, 161, 176, 77, 49, 123, 150, 4, 162, 46, 247, 82, 166, 53, 192, 10, 91, 38, 166, 73, 141,
    156, 44, 223, 249, 138, 240, 62, 221, 90, 115, 72, 126, 13, 9, 204, 186, 242, 251, 3, 210, 248,
    129, 161, 216, 6, 94, 171, 171, 227, 208, 201, 50, 205, 96, 35, 13, 234, 252, 45, 181, 100, 89,
    107, 187, 142, 131, 183, 139, 188, 73, 70, 87, 114, 83, 122, 16, 214, 242, 124, 135, 68, 84,
    108, 143, 94, 129, 44, 173, 4, 72, 6, 69, 179, 142, 177, 16, 28, 0, 0, 195, 80, 0, 0, 0, 1, 0,
    0, 0, 2, 147, 90, 182, 72, 50, 73, 34, 106, 168, 192, 62, 35, 23, 32, 79, 199, 99, 221, 24, 73,
    213, 94, 4, 53, 209, 31, 96, 179, 211, 204, 49, 50,
];
const OLD_STATE: Digest32 = Digest32::from_array([
    127, 252, 198, 21, 229, 77, 139, 76, 12, 193, 247, 118, 9, 124, 36, 105, 115, 5, 82, 102, 216,
    175, 141, 254, 109, 101, 243, 172, 133, 165, 93, 98,
]);
const OLD_HEAD: Digest32 = Digest32::from_array([
    92, 190, 32, 77, 209, 168, 232, 237, 30, 249, 34, 28, 224, 214, 114, 213, 219, 41, 70, 195,
    252, 188, 65, 103, 131, 7, 155, 186, 152, 174, 12, 197,
]);

#[test]
fn original_locked_file_recovers_and_appends_without_rewriting_prefix()
-> Result<(), Box<dyn StdError>> {
    let temp = TempFile::new();
    let initial = FinalHoldoutCasAnchorV1 {
        fence_generation: 1,
        record_count: 1,
        state_digest: OLD_STATE,
    };
    let mut file = temp.create();
    file.write_all(HISTORICAL_FENCED_CAS_BYTES)?;
    file.sync_all()?;
    drop(file);

    let mut store =
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(initial))?;
    assert_eq!(store.anchor(), Some(initial));
    let existing = store
        .load(digest("binding"))?
        .ok_or("expected historical record")?;
    let old_plan = existing
        .journal
        .records
        .first()
        .ok_or("expected historical plan")?
        .plan
        .clone();
    let crate::HoldoutPlanEnvelopeV2::CrossFold(old_plan) = old_plan else {
        return Err("historical plan must retain its cross-fold profile".into());
    };
    let fence = existing.fence;
    let mut owner = FencedFinalHoldoutOwnerV1::recover(store, digest("binding"), fence.clone())?;
    assert_eq!(owner.head_digest(), OLD_HEAD);
    let repeated = owner.consume(&old_plan)?;
    assert_eq!(
        repeated.disposition,
        crate::HoldoutUseDispositionV1::IdempotentReplay
    );
    assert_eq!(repeated.record_digest, OLD_HEAD);
    assert_eq!(owner.anchor(), initial);
    drop(owner);
    assert_eq!(fs::read(&temp.path)?, HISTORICAL_FENCED_CAS_BYTES);

    let store =
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(initial))?;
    let mut owner = FencedFinalHoldoutOwnerV1::recover(store, digest("binding"), fence.clone())?;
    let next_plan = plan("after-legacy");
    let recorded = owner.consume(&next_plan)?;
    let committed = owner.anchor();
    assert_eq!(
        recorded.disposition,
        crate::HoldoutUseDispositionV1::Recorded
    );
    assert_eq!(committed.record_count, 2);
    drop(owner);
    let appended = fs::read(&temp.path)?;
    assert!(appended.len() > HISTORICAL_FENCED_CAS_BYTES.len());
    assert!(appended.starts_with(HISTORICAL_FENCED_CAS_BYTES));

    let store =
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(committed))?;
    let mut owner = FencedFinalHoldoutOwnerV1::recover(store, digest("binding"), fence)?;
    assert_eq!(
        owner.consume(&next_plan)?.record_digest,
        recorded.record_digest
    );
    assert_eq!(owner.consume(&old_plan)?.record_digest, OLD_HEAD);
    assert_eq!(owner.anchor(), committed);
    drop(owner);
    assert_eq!(fs::read(&temp.path)?, appended);

    fs::write(&temp.path, HISTORICAL_FENCED_CAS_BYTES)?;
    assert_eq!(
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(committed))
            .err(),
        Some(LockedFileCasErrorV1::Rollback),
    );
    assert_eq!(fs::read(&temp.path)?, HISTORICAL_FENCED_CAS_BYTES);
    Ok(())
}

#[test]
fn corrupt_original_locked_file_is_refused_without_rewrite() -> Result<(), Box<dyn StdError>> {
    let mut corrupt = HISTORICAL_FENCED_CAS_BYTES.to_vec();
    let last = corrupt.last_mut().ok_or("expected historical checksum")?;
    *last ^= 1;
    for data in [
        corrupt.as_slice(),
        &HISTORICAL_FENCED_CAS_BYTES[..HISTORICAL_FENCED_CAS_BYTES.len() - 1],
    ] {
        let temp = TempFile::new();
        let mut file = temp.create();
        file.write_all(data)?;
        file.sync_all()?;
        drop(file);
        assert_eq!(
            LockedFileFinalHoldoutCasStoreV1::recover(
                temp.open(),
                digest("binding"),
                /*minimum*/ None
            )
            .err(),
            Some(LockedFileCasErrorV1::Corrupt),
        );
        assert_eq!(fs::read(&temp.path)?, data);
    }
    Ok(())
}

#[test]
fn readonly_inspection_replays_original_writer_bytes_and_preserves_exclusive_recovery()
-> Result<(), Box<dyn StdError>> {
    let temp = TempFile::new();
    let initial = FinalHoldoutCasAnchorV1 {
        fence_generation: 1,
        record_count: 1,
        state_digest: OLD_STATE,
    };
    let mut file = temp.create();
    file.write_all(HISTORICAL_FENCED_CAS_BYTES)?;
    file.sync_all()?;
    drop(file);

    // A read-only descriptor is sufficient; inspection grants no writer/fence.
    let original =
        inspect_locked_file_final_holdout_v1(File::open(&temp.path)?, digest("binding"), initial)?;
    assert_eq!(original.records.len(), 1);
    assert_eq!(original.head_digest, OLD_HEAD);
    assert_eq!(original.records[0].record_digest, OLD_HEAD);
    assert_eq!(fs::read(&temp.path)?, HISTORICAL_FENCED_CAS_BYTES);

    let store =
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(initial))?;
    assert_eq!(
        inspect_locked_file_final_holdout_v1(File::open(&temp.path)?, digest("binding"), initial)
            .err(),
        Some(LockedFileCasErrorV1::Busy),
    );
    let mut recovered = owner(store, Some(initial));
    let appended = recovered.consume(&plan("after-readonly-inspection"))?;
    let latest = recovered.anchor();
    assert_eq!(latest.record_count, 2);
    drop(recovered);

    let bytes = fs::read(&temp.path)?;
    assert!(bytes.starts_with(HISTORICAL_FENCED_CAS_BYTES));
    let current =
        inspect_locked_file_final_holdout_v1(File::open(&temp.path)?, digest("binding"), latest)?;
    assert_eq!(current.records[0], original.records[0]);
    assert_eq!(current.records[1].record_digest, appended.record_digest);
    // A later valid tail is returned as history; the caller still uses its
    // independent ACK anchor to decide which receipt it may rely upon.
    let from_old_minimum =
        inspect_locked_file_final_holdout_v1(File::open(&temp.path)?, digest("binding"), initial)?;
    assert_eq!(from_old_minimum, current);
    assert_eq!(fs::read(&temp.path)?, bytes);

    let shared = File::open(&temp.path)?;
    shared.try_lock_shared()?;
    assert_eq!(
        inspect_locked_file_final_holdout_v1(File::open(&temp.path)?, digest("binding"), latest,)?,
        current
    );
    assert_eq!(
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(latest),)
            .err(),
        Some(LockedFileCasErrorV1::Busy)
    );
    shared.unlock()?;
    assert!(
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(latest),)
            .is_ok()
    );
    assert_eq!(fs::read(&temp.path)?, bytes);
    Ok(())
}

#[test]
fn readonly_inspection_rejects_bad_or_unacknowledged_history_without_rewrite_or_lock_leak()
-> Result<(), Box<dyn StdError>> {
    let initial = FinalHoldoutCasAnchorV1 {
        fence_generation: 1,
        record_count: 1,
        state_digest: OLD_STATE,
    };
    let mut corrupt = HISTORICAL_FENCED_CAS_BYTES.to_vec();
    *corrupt.last_mut().ok_or("original checksum")? ^= 1;
    let truncated = HISTORICAL_FENCED_CAS_BYTES[..HISTORICAL_FENCED_CAS_BYTES.len() - 1].to_vec();
    let mut missing_ack = initial;
    missing_ack.record_count += 1;
    let mut divergent_ack = initial;
    divergent_ack.state_digest = digest("different-acknowledged-history");
    let mut unowned_anchor = initial;
    unowned_anchor.fence_generation = 0;
    for (bytes, binding, anchor, expected) in [
        (
            corrupt,
            digest("binding"),
            initial,
            LockedFileCasErrorV1::Corrupt,
        ),
        (
            truncated,
            digest("binding"),
            initial,
            LockedFileCasErrorV1::Corrupt,
        ),
        (
            HISTORICAL_FENCED_CAS_BYTES.to_vec(),
            digest("other-binding"),
            initial,
            LockedFileCasErrorV1::Corrupt,
        ),
        (
            HISTORICAL_FENCED_CAS_BYTES.to_vec(),
            digest("binding"),
            missing_ack,
            LockedFileCasErrorV1::Rollback,
        ),
        (
            HISTORICAL_FENCED_CAS_BYTES.to_vec(),
            digest("binding"),
            divergent_ack,
            LockedFileCasErrorV1::Rollback,
        ),
        (
            HISTORICAL_FENCED_CAS_BYTES.to_vec(),
            digest("binding"),
            unowned_anchor,
            LockedFileCasErrorV1::Binding,
        ),
    ] {
        let temp = TempFile::new();
        let mut file = temp.create();
        file.write_all(&bytes)?;
        file.sync_all()?;
        drop(file);
        assert_eq!(
            inspect_locked_file_final_holdout_v1(File::open(&temp.path)?, binding, anchor,).err(),
            Some(expected)
        );
        assert_eq!(fs::read(&temp.path)?, bytes);
        let exclusive = temp.open();
        exclusive.try_lock()?;
        exclusive.unlock()?;
    }
    Ok(())
}

#[path = "fenced_holdout_current_tests.rs"]
mod current_tests;

#[path = "fenced_holdout_file_physical_tests.rs"]
mod physical_tests;

#[test]
fn dropping_store_unlocks_while_a_duplicate_file_remains_open() {
    let temp = TempFile::new();
    let file = temp.create();
    let duplicate = file
        .try_clone()
        .unwrap_or_else(|error| panic!("duplicate store file: {error}"));
    let store = LockedFileFinalHoldoutCasStoreV1::create(file, digest("binding"))
        .unwrap_or_else(|error| panic!("create store: {error}"));
    let first = owner(store, /*minimum*/ None);
    let minimum = first.anchor();
    let store = first.into_store();
    pretty_assertions::assert_eq!(
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(minimum))
            .err(),
        Some(LockedFileCasErrorV1::Busy)
    );
    drop(store);

    let recovered =
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(minimum))
            .unwrap_or_else(|error| panic!("recover after store drop: {error}"));
    pretty_assertions::assert_eq!(recovered.anchor(), Some(minimum));
    drop(duplicate);
    pretty_assertions::assert_eq!(
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(minimum))
            .err(),
        Some(LockedFileCasErrorV1::Busy)
    );
}

#[test]
fn failed_create_unlocks_while_a_duplicate_file_remains_open() {
    let temp = TempFile::new();
    let mut file = temp.create();
    file.write_all(b"existing")
        .unwrap_or_else(|error| panic!("write existing file: {error}"));
    let duplicate = file
        .try_clone()
        .unwrap_or_else(|error| panic!("duplicate existing file: {error}"));
    pretty_assertions::assert_eq!(
        LockedFileFinalHoldoutCasStoreV1::create(file, digest("binding")).err(),
        Some(LockedFileCasErrorV1::AlreadyInitialized)
    );
    let contender = temp.open();
    contender
        .try_lock()
        .unwrap_or_else(|error| panic!("lock after rejected creation: {error}"));
    drop(duplicate);
}

#[test]
fn failed_recover_unlocks_while_a_duplicate_file_remains_open() {
    let temp = TempFile::new();
    let file = temp.create();
    let duplicate = file
        .try_clone()
        .unwrap_or_else(|error| panic!("duplicate empty file: {error}"));
    pretty_assertions::assert_eq!(
        LockedFileFinalHoldoutCasStoreV1::recover(file, digest("binding"), /*minimum*/ None).err(),
        Some(LockedFileCasErrorV1::MissingHeader)
    );
    let store = LockedFileFinalHoldoutCasStoreV1::create(temp.open(), digest("binding"))
        .unwrap_or_else(|error| panic!("create after rejected recovery: {error}"));
    drop(duplicate);
    pretty_assertions::assert_eq!(
        LockedFileFinalHoldoutCasStoreV1::recover(
            temp.open(),
            digest("binding"),
            /*minimum*/ None
        )
        .err(),
        Some(LockedFileCasErrorV1::Busy)
    );
    drop(store);
}
