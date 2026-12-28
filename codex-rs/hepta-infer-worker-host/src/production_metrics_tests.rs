use super::*;
#[cfg(unix)]
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use pretty_assertions::assert_eq;
#[cfg(unix)]
use pretty_assertions::assert_ne;
#[cfg(unix)]
use std::fs::OpenOptions;
#[cfg(unix)]
use std::io::Write;

struct TestDirectory {
    _guard: tempfile::TempDir,
    root: PathBuf,
}

impl TestDirectory {
    fn new() -> io::Result<Self> {
        let guard = tempfile::tempdir()?;
        let root = guard.path().canonicalize()?;
        Ok(Self {
            _guard: guard,
            root,
        })
    }

    fn path(&self) -> &Path {
        &self.root
    }
}

#[cfg(unix)]
fn private_empty_file(path: &Path) -> io::Result<std::fs::File> {
    use std::os::unix::fs::OpenOptionsExt;
    OpenOptions::new()
        .write(/*write*/ true)
        .create_new(/*create_new*/ true)
        .mode(/*mode*/ 0o600)
        .open(path)
}

#[cfg(unix)]
fn native_request(id: &str) -> NativeRequest {
    NativeRequest {
        request_id: id.to_string(),
        principal_id: "principal.1".to_string(),
        worker_generation: 2,
        model: "model".to_string(),
        payload_digest: "a".repeat(/*n*/ 64),
    }
}

#[test]
#[cfg(unix)]
fn live_native_wal_emits_durable_metrics_and_both_journals_reopen() {
    let dir = TestDirectory::new().expect("dir");
    let journal = dir.path().join("native-control.wal");
    let metrics = production_metrics_journal_path_v1(&journal).expect("metrics path");
    assert_ne!(journal, metrics);
    {
        let mut control =
            open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).expect("bootstrap");
        assert!(control.production_metrics_ready());
        control
            .reserve_native(native_request("request.1"), /*maximum_in_flight*/ 1)
            .expect("real WAL commit");
        assert!(control.flush_production_metrics());
        assert!(std::fs::metadata(&metrics).expect("metrics file").len() > 0);
    }
    {
        let reopened =
            open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).expect("replay");
        assert!(reopened.native_record("request.1").is_some());
        assert!(reopened.production_metrics_ready());
        assert!(reopened.flush_production_metrics());
    }
}

#[test]
#[cfg(unix)]
fn damaged_evidence_journal_denies_serving_without_mutating_control_wal() {
    let dir = TestDirectory::new().expect("dir");
    let journal = dir.path().join("native-control.wal");
    let metrics = production_metrics_journal_path_v1(&journal).expect("metrics path");
    {
        let mut control =
            open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).expect("bootstrap");
        control
            .reserve_native(native_request("request.1"), /*maximum_in_flight*/ 1)
            .expect("real WAL commit");
        assert!(control.flush_production_metrics());
    }
    let control_bytes = std::fs::read(&journal).expect("control bytes");
    OpenOptions::new()
        .append(/*append*/ true)
        .open(&metrics)
        .expect("metrics file")
        .write_all(b"torn-group-without-newline")
        .expect("damage metrics");
    assert!(open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).is_err());
    assert_eq!(
        std::fs::read(&journal).expect("control after denial"),
        control_bytes
    );
    let read_only_control =
        DurableInferenceControl::open(&journal, /*capacity*/ 32).expect("WAL integrity");
    assert!(read_only_control.native_record("request.1").is_some());
}

#[test]
fn relative_native_journals_cannot_satisfy_production_readiness() {
    assert!(production_metrics_journal_path_v1(Path::new("control.wal")).is_err());
}

#[cfg(unix)]
#[test]
fn native_production_wal_refuses_unsafe_files_directories_and_aliases() {
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::fs::symlink;

    let dir = TestDirectory::new().expect("private root");
    let journal = dir.path().join("control.wal");
    {
        let control = open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32)
            .expect("private bootstrap");
        assert!(control.production_metrics_ready());
    }
    let before = std::fs::read(&journal).expect("WAL bytes");

    std::fs::set_permissions(&journal, std::fs::Permissions::from_mode(/*mode*/ 0o644))
        .expect("relax WAL mode");
    assert!(open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).is_err());
    std::fs::set_permissions(&journal, std::fs::Permissions::from_mode(/*mode*/ 0o600))
        .expect("restore WAL mode");

    let alias = dir.path().join("alias.wal");
    symlink(&journal, &alias).expect("alias WAL");
    assert!(open_metrics_bound_native_control_v1(&alias, /*capacity*/ 32).is_err());

    let exposed = dir.path().join("writable-by-others");
    std::fs::create_dir(&exposed).expect("make exposed directory");
    std::fs::set_permissions(&exposed, std::fs::Permissions::from_mode(/*mode*/ 0o777))
        .expect("expose directory");
    assert!(
        open_metrics_bound_native_control_v1(&exposed.join("control.wal"), /*capacity*/ 32)
            .is_err()
    );
    assert_eq!(std::fs::read(&journal).expect("unmodified WAL"), before);
}

#[cfg(unix)]
#[test]
fn native_production_wal_rejects_hardlink_alias() {
    let dir = TestDirectory::new().expect("private root");
    let journal = dir.path().join("control.wal");
    {
        let control = open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32)
            .expect("initial writer");
        assert!(control.production_metrics_ready());
    }
    std::fs::hard_link(&journal, dir.path().join("second-name.wal")).expect("make hardlink");
    assert!(open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).is_err());
}

#[test]
#[cfg(unix)]
fn native_production_bootstrap_requires_exclusive_wal_and_metrics_writers() {
    let dir = TestDirectory::new().expect("private root");
    let journal = dir.path().join("control.wal");
    let metrics = production_metrics_journal_path_v1(&journal).expect("metrics path");
    {
        let first =
            open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).expect("first owner");
        assert!(open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).is_err());
        assert!(first.production_metrics_ready());
    }
    {
        let locked_metrics = codex_hepta_agentd::DurablePhaseMetricSinkV1::open(
            &metrics, /*capacity*/ 16, /*group_size*/ 8, /*flush_interval_ms*/ 25,
        )
        .expect("standalone Evidence writer");
        assert!(open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).is_err());
        assert!(locked_metrics.healthy());
    }
    let reopened = open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32)
        .expect("both locks released");
    assert!(reopened.production_metrics_ready());
}

#[cfg(unix)]
#[test]
fn native_production_bootstrap_denies_hardlinked_metrics_without_touching_wal() {
    let dir = TestDirectory::new().expect("private root");
    let journal = dir.path().join("control.wal");
    let metrics = production_metrics_journal_path_v1(&journal).expect("metrics path");
    {
        let mut owner = open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32)
            .expect("initial production owner");
        owner
            .reserve_native(native_request("request.1"), /*maximum_in_flight*/ 1)
            .expect("durable native WAL");
        assert!(owner.flush_production_metrics());
    }
    let wal_before = std::fs::read(&journal).expect("WAL before");
    let metrics_before = std::fs::read(&metrics).expect("metrics before");
    let alias = dir.path().join("metrics-second-name");
    std::fs::hard_link(&metrics, &alias).expect("hardlink metrics inode");
    assert!(open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).is_err());
    assert_eq!(std::fs::read(&journal).expect("WAL unchanged"), wal_before);
    assert_eq!(
        std::fs::read(&metrics).expect("metrics unchanged"),
        metrics_before
    );
    std::fs::remove_file(&alias).expect("unlink alias");
    let reopened = open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32)
        .expect("recovery once metrics alias removed");
    assert!(reopened.native_record("request.1").is_some());
    assert!(reopened.production_metrics_ready());
}

#[cfg(unix)]
#[test]
fn native_startup_denies_directory_sync_failure_before_admitting_effects() {
    let dir = TestDirectory::new().expect("private journal directory");
    let journal = dir.path().join("native-control.wal");
    let metrics = production_metrics_journal_path_v1(&journal).expect("metrics path");
    let mut barrier_called = false;
    let error =
        open_native_control_with_directory_barrier_v1(&journal, /*capacity*/ 32, |path| {
            barrier_called = true;
            assert_eq!(path, journal.as_path());
            assert!(
                path.exists(),
                "control WAL must be created before directory fsync"
            );
            assert!(
                metrics.exists(),
                "Evidence journal must be created before directory fsync"
            );
            Err(io::Error::other("injected parent fsync failure"))
        });
    assert!(error.is_err(), "startup must fail closed on sync failure");
    assert!(barrier_called);
    // A failed bootstrap releases both exclusive locks without forging a
    // successful journal record or discarding either journal.
    assert_eq!(std::fs::metadata(&journal).expect("control WAL").len(), 0);
    let reopened = open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32)
        .expect("locks released after failed directory fsync");
    assert!(reopened.production_metrics_ready());
    assert_eq!(std::fs::metadata(&metrics).expect("metrics").len(), 0);
}

#[cfg(not(unix))]
#[test]
fn unsupported_platform_denies_native_startup_before_serving_or_claiming_durability() {
    let dir = TestDirectory::new().expect("temporary root");
    let journal = dir.path().join("control.wal");
    let metrics = production_metrics_journal_path_v1(&journal).expect("metrics path");
    let opened = open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32);
    assert!(opened.is_err());
    // No request or external effect can have been admitted by this bootstrap.
    // Creation of empty journal files is not production readiness.
    if journal.exists() {
        assert_eq!(std::fs::metadata(&journal).expect("control").len(), 0);
    }
    if metrics.exists() {
        assert_eq!(std::fs::metadata(&metrics).expect("metrics").len(), 0);
    }
}

#[test]
fn native_production_bootstrap_rejects_parent_traversal_without_creating_files() {
    let dir = TestDirectory::new().expect("protected root");
    let nested = dir.path().join("nested");
    std::fs::create_dir(&nested).expect("nested directory");
    // PathBuf::push normalizes traversal in Windows verbatim paths. Preserve
    // the actual traversal bytes so the rejection predicate is exercised.
    let mut unsafe_journal = nested.into_os_string();
    unsafe_journal.push(std::path::MAIN_SEPARATOR_STR);
    unsafe_journal.push("..");
    unsafe_journal.push(std::path::MAIN_SEPARATOR_STR);
    unsafe_journal.push("escaped-control.wal");
    let unsafe_journal = std::path::PathBuf::from(unsafe_journal);
    assert!(
        unsafe_journal
            .components()
            .any(|part| part == std::path::Component::ParentDir)
    );
    assert!(production_metrics_journal_path_v1(&unsafe_journal).is_err());
    assert!(open_metrics_bound_native_control_v1(&unsafe_journal, /*capacity*/ 32).is_err());
    assert!(!dir.path().join("escaped-control.wal").exists());
    assert!(!dir.path().join("escaped-control.wal.metrics").exists());
}

#[cfg(unix)]
#[test]
fn recovered_business_wal_refuses_deleted_metrics_history() {
    let dir = TestDirectory::new().expect("protected root");
    let journal = dir.path().join("control.wal");
    let metrics = production_metrics_journal_path_v1(&journal).expect("metrics path");
    {
        let mut owner =
            open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).expect("first boot");
        owner
            .reserve_native(native_request("request.1"), /*maximum_in_flight*/ 1)
            .expect("durable business WAL");
        assert!(owner.flush_production_metrics());
    }
    let prior_wal = std::fs::read(&journal).expect("WAL bytes");
    std::fs::remove_file(&metrics).expect("simulate evidence loss");
    assert!(open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).is_err());
    assert!(
        !metrics.exists(),
        "a failed recovery must not invent new history"
    );
    assert_eq!(std::fs::read(&journal).expect("unchanged WAL"), prior_wal);
    let repair = DurableInferenceControl::open(&journal, /*capacity*/ 32).expect("repair-only WAL");
    assert!(repair.native_record("request.1").is_some());
}

#[cfg(unix)]
#[test]
fn recovered_business_wal_refuses_truncated_metrics_history() {
    let dir = TestDirectory::new().expect("protected root");
    let journal = dir.path().join("control.wal");
    let metrics = production_metrics_journal_path_v1(&journal).expect("metrics path");
    {
        let mut owner =
            open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).expect("first boot");
        owner
            .reserve_native(native_request("request.1"), /*maximum_in_flight*/ 1)
            .expect("durable business WAL");
        assert!(owner.flush_production_metrics());
    }
    OpenOptions::new()
        .write(/*write*/ true)
        .open(&metrics)
        .expect("existing journal")
        .set_len(/*size*/ 0)
        .expect("simulate evidence truncation");
    assert!(open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).is_err());
    assert_eq!(
        std::fs::metadata(&metrics)
            .expect("truncated journal")
            .len(),
        0
    );
}

#[cfg(unix)]
#[test]
fn native_metrics_symlink_to_empty_private_file_is_rejected_without_following() {
    let dir = TestDirectory::new().expect("private root");
    let journal = dir.path().join("control.wal");
    let metrics = production_metrics_journal_path_v1(&journal).expect("metrics path");
    let target = dir.path().join("empty-target");
    drop(private_empty_file(&target).expect("private empty target"));
    std::os::unix::fs::symlink(&target, &metrics).expect("metrics symlink");

    assert!(open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).is_err());
    assert_eq!(std::fs::metadata(&target).expect("target").len(), 0);
    assert!(
        std::fs::symlink_metadata(&metrics)
            .expect("alias")
            .is_symlink()
    );
    assert_eq!(std::fs::metadata(&journal).expect("WAL").len(), 0);
}

#[cfg(unix)]
#[test]
fn metrics_owner_replacement_fences_readiness_without_replaying_wal() {
    let dir = TestDirectory::new().expect("private root");
    let journal = dir.path().join("control.wal");
    let metrics = production_metrics_journal_path_v1(&journal).expect("metrics path");
    let detached = dir.path().join("retained-metrics");
    let mut control =
        open_metrics_bound_native_control_v1(&journal, /*capacity*/ 32).expect("owner");
    control
        .reserve_native(native_request("request.1"), /*maximum_in_flight*/ 2)
        .expect("first WAL commit");
    assert!(control.flush_production_metrics());
    let before_wal = std::fs::read(&journal).expect("WAL before");

    std::fs::rename(&metrics, &detached).expect("retain original inode");
    drop(private_empty_file(&metrics).expect("replacement inode"));
    assert!(!control.production_metrics_ready());
    assert!(!control.flush_production_metrics());
    control
        .reserve_native(native_request("request.2"), /*maximum_in_flight*/ 2)
        .expect("metrics failure cannot change a successful WAL result");
    assert!(control.native_record("request.2").is_some());
    assert!(std::fs::read(&journal).expect("WAL after").len() > before_wal.len());
    assert_eq!(
        std::fs::metadata(&metrics)
            .expect("untouched replacement")
            .len(),
        0
    );

    std::fs::remove_file(&metrics).expect("remove empty replacement");
    std::fs::rename(&detached, &metrics).expect("restore original name");
    assert!(
        !control.production_metrics_ready(),
        "owner failure remains sticky"
    );
    assert!(!control.flush_production_metrics());
}

#[cfg(unix)]
#[test]
fn wal_replacement_during_directory_barrier_denies_startup() {
    let dir = TestDirectory::new().expect("private root");
    let journal = dir.path().join("control.wal");
    let held = dir.path().join("retained-wal");
    let metrics = production_metrics_journal_path_v1(&journal).expect("metrics path");
    let mut barrier_called = false;
    let opened =
        open_native_control_with_directory_barrier_v1(&journal, /*capacity*/ 32, |path| {
            barrier_called = true;
            std::fs::rename(path, &held)?;
            drop(private_empty_file(path)?);
            Ok(())
        });
    assert!(barrier_called);
    assert!(
        opened.is_err(),
        "named WAL must still be the retained owner"
    );
    assert_eq!(
        std::fs::metadata(&journal).expect("replacement WAL").len(),
        0
    );
    assert_eq!(std::fs::metadata(&held).expect("retained WAL").len(), 0);
    assert_eq!(std::fs::metadata(&metrics).expect("metrics").len(), 0);
}
