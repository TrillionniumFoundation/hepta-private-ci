use super::*;
use crate::CrossFoldPartitionV1;
use crate::CrossFoldPlanV1;
use crate::EvaluationClaimScopeV1;
use crate::EvaluationDirectionV1;
use crate::MetricContractV1;
use crate::freeze_cross_fold_plan;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::fs::OpenOptions;
use std::fs::{self};
use std::path::PathBuf;
use std::process::Command;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

#[track_caller]
fn must<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

static NEXT: AtomicU64 = AtomicU64::new(0);
struct Directory(PathBuf);
impl Directory {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!(
            "hepta-holdout-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        must(fs::create_dir(&path));
        Self(path)
    }
    fn path(&self) -> PathBuf {
        self.0.join("holdout")
    }
    fn file(&self) -> File {
        must(OpenOptions::new().read(true).write(true).open(self.path()))
    }
    fn create(&self) -> DurableFinalHoldoutJournalV1 {
        let file = must(
            OpenOptions::new()
                .create_new(true)
                .read(true)
                .write(true)
                .open(self.path()),
        );
        must(DurableFinalHoldoutJournalV1::create(
            file,
            digest("binding"),
        ))
    }
}
impl Drop for Directory {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
// Inspect the original lock-owning handle: Windows locks also exclude other
// handles in this process. Restore its cursor before the next journal operation.
fn locked_bytes(mut file: &File) -> Vec<u8> {
    let position = must(file.stream_position());
    must(file.seek(SeekFrom::Start(0)));
    let mut bytes = Vec::new();
    must(file.read_to_end(&mut bytes));
    must(file.seek(SeekFrom::Start(position)));
    bytes
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn plan(name: &str) -> CrossFoldPlanReceiptV1 {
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
        folds: (0..2)
            .map(|n| CrossFoldPartitionV1 {
                fold_id: id(&format!("fold-{n}")),
                training_principals: vec![id("train")],
                training_episodes: vec![id("train-episode")],
                training_windows: vec![id("train-window")],
                holdout_principals: vec![id(&format!("holdout-{n}"))],
                holdout_episodes: vec![id(&format!("held-episode-{n}"))],
                holdout_windows: vec![id(&format!("held-window-{n}"))],
                model_digest: digest("model"),
                predictions_digest: digest("predictions"),
            })
            .collect(),
        final_holdout_window_id: id("held-window-1"),
        final_holdout_digest: digest("holdout"),
    }) {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

#[test]
fn durable_reopen_prevents_holdout_reuse() {
    // The same test is also launched in a distinct process by the test below.
    let owned;
    let (path, anchor) = if let Some(path) = std::env::var_os("HEPTA_HOLDOUT_REOPEN_PATH") {
        let head = must(must(std::env::var("HEPTA_HOLDOUT_REOPEN_HEAD")).parse());
        (PathBuf::from(path), HoldoutAnchorV1 { sequence: 1, head })
    } else {
        owned = Directory::new();
        let mut store = owned.create();
        must(store.consume_single_host_trusted(store.anchor(), &plan("plan-1")));
        (owned.path(), store.anchor())
    };
    let file = must(OpenOptions::new().read(true).write(true).open(path));
    let mut store = must(DurableFinalHoldoutJournalV1::recover(
        file,
        digest("binding"),
        anchor,
    ));
    assert_eq!(store.anchor(), anchor);
    assert_eq!(
        store.consume_single_host_trusted(anchor, &plan("plan-2")),
        Err(DurableHoldoutError::Semantic)
    );
    assert_eq!(
        must(store.consume_single_host_trusted(anchor, &plan("plan-1"))).disposition,
        HoldoutUseDispositionV1::IdempotentReplay
    );
}

#[test]
#[cfg(unix)]
fn owner_drop_releases_lock_with_an_inherited_description() {
    let directory = Directory::new();
    let store = directory.create();
    let duplicate = must(store.file.try_clone());
    let anchor = store.anchor();
    assert_eq!(
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor).err(),
        Some(DurableHoldoutError::Busy)
    );
    drop(store);
    assert!(
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor).is_ok()
    );
    drop(duplicate);
}

#[test]
fn consumption_survives_a_distinct_process() {
    let directory = Directory::new();
    let mut store = directory.create();
    must(store.consume_single_host_trusted(store.anchor(), &plan("plan-1")));
    let anchor = store.anchor();
    drop(store);
    let output = must(
        Command::new(must(std::env::current_exe()))
            .args([
                "--exact",
                "durable_holdout::tests::durable_reopen_prevents_holdout_reuse",
                "--nocapture",
            ])
            .env("HEPTA_HOLDOUT_REOPEN_PATH", directory.path())
            .env("HEPTA_HOLDOUT_REOPEN_HEAD", anchor.head.to_string())
            .output(),
    );
    assert!(
        output.status.success(),
        "{}\n{}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );
    assert!(String::from_utf8_lossy(&output.stdout).contains("1 passed"));
}

#[test]
fn independent_anchor_rejects_old_backup_and_partial_tail() {
    let directory = Directory::new();
    let mut store = directory.create();
    let old = locked_bytes(&store.file);
    must(store.consume_single_host_trusted(store.anchor(), &plan("plan-1")));
    let anchor = store.anchor();
    drop(store);
    let current = must(fs::read(directory.path()));
    must(fs::write(directory.path(), &old));
    assert!(matches!(
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor),
        Err(DurableHoldoutError::MissingAcknowledgedHistory)
    ));
    must(fs::write(directory.path(), &current[..current.len() - 1]));
    assert!(matches!(
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor),
        Err(DurableHoldoutError::Corrupt)
    ));
    assert_eq!(
        must(fs::read(directory.path())),
        current[..current.len() - 1]
    );
}

#[test]
fn lock_binding_cas_and_invalid_plan_do_not_mutate_storage() {
    let directory = Directory::new();
    let mut store = directory.create();
    assert!(matches!(
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), store.anchor()),
        Err(DurableHoldoutError::Busy)
    ));
    let before = locked_bytes(&store.file);
    assert_eq!(
        store.consume_single_host_trusted(
            HoldoutAnchorV1 {
                sequence: 1,
                head: digest("wrong")
            },
            &plan("plan-1")
        ),
        Err(DurableHoldoutError::Conflict)
    );
    let mut invalid = plan("plan-1");
    invalid.candidate_id = id("mutated");
    assert_eq!(
        store.consume_single_host_trusted(store.anchor(), &invalid),
        Err(DurableHoldoutError::Semantic)
    );
    assert_eq!(locked_bytes(&store.file), before);
    let anchor = store.anchor();
    drop(store);
    assert!(matches!(
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("different-store"), anchor),
        Err(DurableHoldoutError::Corrupt)
    ));
}

#[test]
fn idempotent_retry_does_not_append_and_byte_corruption_rejects() {
    let directory = Directory::new();
    let mut store = directory.create();
    must(store.consume_single_host_trusted(store.anchor(), &plan("plan-1")));
    let anchor = store.anchor();
    let before = locked_bytes(&store.file);
    must(store.consume_single_host_trusted(anchor, &plan("plan-1")));
    assert_eq!(locked_bytes(&store.file), before);
    drop(store);
    let mut bad = before;
    bad[HEADER + 8] ^= 1;
    must(fs::write(directory.path(), bad));
    assert!(matches!(
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor),
        Err(DurableHoldoutError::Corrupt)
    ));
}

#[derive(Clone, Copy)]
struct TestAnchorAuthority {
    binding: Digest32,
    anchor: HoldoutAnchorV1,
}
impl HoldoutAnchorAuthorityV1 for TestAnchorAuthority {
    fn current_anchor(
        &mut self,
        binding: Digest32,
    ) -> Result<HoldoutAnchorV1, DurableHoldoutError> {
        if binding != self.binding {
            return Err(DurableHoldoutError::Binding);
        }
        Ok(self.anchor)
    }

    fn compare_and_swap_anchor(
        &mut self,
        binding: Digest32,
        expected: HoldoutAnchorV1,
        next: HoldoutAnchorV1,
    ) -> Result<bool, DurableHoldoutError> {
        if binding != self.binding {
            return Err(DurableHoldoutError::Binding);
        }
        if self.anchor != expected {
            return Ok(false);
        }
        self.anchor = next;
        Ok(true)
    }
}

#[derive(Clone, Copy)]
struct CommitThenFailAnchorAuthority {
    binding: Digest32,
    anchor: HoldoutAnchorV1,
}
impl HoldoutAnchorAuthorityV1 for CommitThenFailAnchorAuthority {
    fn current_anchor(
        &mut self,
        binding: Digest32,
    ) -> Result<HoldoutAnchorV1, DurableHoldoutError> {
        if binding != self.binding {
            return Err(DurableHoldoutError::Binding);
        }
        Ok(self.anchor)
    }

    fn compare_and_swap_anchor(
        &mut self,
        binding: Digest32,
        expected: HoldoutAnchorV1,
        next: HoldoutAnchorV1,
    ) -> Result<bool, DurableHoldoutError> {
        if binding != self.binding {
            return Err(DurableHoldoutError::Binding);
        }
        if self.anchor != expected {
            return Ok(false);
        }
        self.anchor = next;
        Err(DurableHoldoutError::Indeterminate)
    }
}

#[test]
fn fenced_anchor_cas_rejects_stale_replicas_without_mutation() {
    let primary_directory = Directory::new();
    let replica_directory = Directory::new();
    let primary = primary_directory.create();
    let initial = locked_bytes(&primary.file);
    let start = primary.anchor();
    drop(primary);
    must(fs::write(replica_directory.path(), &initial));

    let mut authority = TestAnchorAuthority {
        binding: digest("binding"),
        anchor: start,
    };
    let mut primary = must(DurableFinalHoldoutJournalV1::recover(
        primary_directory.file(),
        digest("binding"),
        start,
    ));
    must(primary.consume_fenced(&mut authority, start, &plan("plan-1")));
    let committed = primary.anchor();
    assert_eq!(authority.anchor, committed);

    let mut stale = must(DurableFinalHoldoutJournalV1::recover(
        replica_directory.file(),
        digest("binding"),
        start,
    ));
    let before = locked_bytes(&stale.file);
    for index in 0..128 {
        assert_eq!(
            stale.consume_fenced(&mut authority, start, &plan(&format!("stale-plan-{index}"))),
            Err(DurableHoldoutError::Conflict)
        );
    }
    assert_eq!(stale.anchor(), start);
    assert_eq!(locked_bytes(&stale.file), before);
}

#[test]
fn fenced_anchor_error_after_commit_poisoned_without_local_append() {
    let directory = Directory::new();
    let mut store = directory.create();
    let start = store.anchor();
    let before = locked_bytes(&store.file);
    let mut authority = CommitThenFailAnchorAuthority {
        binding: digest("binding"),
        anchor: start,
    };

    assert_eq!(
        store.consume_fenced(&mut authority, start, &plan("plan-1")),
        Err(DurableHoldoutError::Indeterminate)
    );
    assert_eq!(authority.anchor.sequence, 1);
    let advanced = authority.anchor;
    assert_eq!(store.anchor(), start);
    assert_eq!(locked_bytes(&store.file), before);
    assert_eq!(
        store.consume_fenced(&mut authority, advanced, &plan("plan-1")),
        Err(DurableHoldoutError::Poisoned)
    );
}

#[test]
fn fenced_capacity_rejects_before_external_reservation() {
    let directory = Directory::new();
    let mut store = directory.create();
    let start = store.anchor();
    must(store.file.set_len(MAX_BYTES));
    store.length = MAX_BYTES;
    let mut authority = TestAnchorAuthority {
        binding: digest("binding"),
        anchor: start,
    };

    assert_eq!(
        store.consume_fenced(&mut authority, start, &plan("plan-1")),
        Err(DurableHoldoutError::Capacity)
    );
    assert_eq!(authority.anchor, start);
    assert_eq!(store.anchor(), start);
    assert!(!store.poisoned);
}

#[cfg(unix)]
#[test]
fn fenced_reservation_with_failed_local_write_is_fail_closed() {
    let directory = Directory::new();
    let store = directory.create();
    let start = store.anchor();
    drop(store);

    let mut authority = TestAnchorAuthority {
        binding: digest("binding"),
        anchor: start,
    };
    let mut read_only = must(DurableFinalHoldoutJournalV1::recover(
        must(File::open(directory.path())),
        digest("binding"),
        start,
    ));
    assert_eq!(
        read_only.consume_fenced(&mut authority, start, &plan("plan-1")),
        Err(DurableHoldoutError::Indeterminate)
    );
    assert_eq!(authority.anchor.sequence, 1);
    let advanced = authority.anchor;
    assert_eq!(
        read_only.consume_fenced(&mut authority, advanced, &plan("plan-1")),
        Err(DurableHoldoutError::Poisoned)
    );
    drop(read_only);
    assert!(matches!(
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), advanced),
        Err(DurableHoldoutError::MissingAcknowledgedHistory)
    ));
}
#[cfg(unix)]
#[test]
fn ambiguous_write_fences_the_handle() {
    let directory = Directory::new();
    let store = directory.create();
    let anchor = store.anchor();
    drop(store);
    let mut store = must(DurableFinalHoldoutJournalV1::recover(
        must(File::open(directory.path())),
        digest("binding"),
        anchor,
    ));
    assert_eq!(
        store.consume_single_host_trusted(anchor, &plan("plan-1")),
        Err(DurableHoldoutError::Indeterminate)
    );
    assert_eq!(
        store.consume_single_host_trusted(anchor, &plan("plan-1")),
        Err(DurableHoldoutError::Poisoned)
    );
    assert_eq!(store.anchor(), anchor);
}

#[cfg(any(target_os = "linux", target_vendor = "apple"))]
#[test]
fn owner_drop_and_failed_recovery_release_retained_lock() {
    let directory = Directory::new();
    let store = directory.create();
    let anchor = store.anchor();
    // Model a descriptor retained during spawn, never a second journal owner.
    let retained = store.file.try_clone().unwrap();
    assert!(matches!(
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor),
        Err(DurableHoldoutError::Busy)
    ));
    drop(store);
    let reopened =
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor).unwrap();
    assert_eq!(reopened.anchor(), anchor);
    drop(retained);
    assert!(matches!(
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor),
        Err(DurableHoldoutError::Busy)
    ));
    drop(reopened);

    let file = directory.file();
    let retained = file.try_clone().unwrap();
    assert!(matches!(
        DurableFinalHoldoutJournalV1::recover(file, digest("wrong-binding"), anchor),
        Err(DurableHoldoutError::Corrupt)
    ));
    let recovered =
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor).unwrap();
    assert_eq!(recovered.anchor(), anchor);
    drop(retained);
}

#[test]
fn retired_owner_releases_lock_with_a_retained_open_description() {
    let directory = Directory::new();
    let mut store = directory.create();
    store
        .consume_single_host_trusted(store.anchor(), &plan("plan-1"))
        .expect("record original holdout");
    let anchor = store.anchor();
    let inherited = store.file.try_clone().expect("retain open description");
    drop(store);

    let recovered =
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor);
    drop(inherited);
    let mut recovered = recovered.expect("retired owner released lock");
    assert_eq!(recovered.anchor(), anchor);
    assert_eq!(
        recovered.consume_single_host_trusted(anchor, &plan("plan-2")),
        Err(DurableHoldoutError::Semantic)
    );
    assert_eq!(
        DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor).err(),
        Some(DurableHoldoutError::Busy),
        "closing the old duplicate must not unlock the replacement owner"
    );
}

#[test]
fn failed_constructors_release_locks_with_retained_open_descriptions() {
    enum Attempt {
        Create,
        Recover,
    }
    for attempt in [Attempt::Create, Attempt::Recover] {
        let directory = Directory::new();
        let store = directory.create();
        let anchor = store.anchor();
        drop(store);
        let file = directory.file();
        let inherited = file.try_clone().expect("retain open description");
        let (rejected, expected) = match attempt {
            Attempt::Create => (
                DurableFinalHoldoutJournalV1::create(file, digest("binding")),
                DurableHoldoutError::AlreadyInitialized,
            ),
            Attempt::Recover => (
                DurableFinalHoldoutJournalV1::recover(file, digest("wrong-binding"), anchor),
                DurableHoldoutError::Corrupt,
            ),
        };
        assert_eq!(rejected.err(), Some(expected));
        let recovered =
            DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor);
        drop(inherited);
        let recovered = recovered.expect("failed constructor released lock");
        assert_eq!(recovered.anchor(), anchor);
        assert_eq!(
            DurableFinalHoldoutJournalV1::recover(directory.file(), digest("binding"), anchor)
                .err(),
            Some(DurableHoldoutError::Busy),
            "closing the old duplicate must not unlock the replacement owner"
        );
    }
}
