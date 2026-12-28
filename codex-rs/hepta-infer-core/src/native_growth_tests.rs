//! Real file-backed owner curves. This measurement exercises append/replay growth
//! without requesting compaction; separate crash-cut tests qualify current-state
//! checkpoint compaction. Neither suite proves multi-writer replay or archival.
use super::*;
use pretty_assertions::assert_eq;
use std::time::Instant;

const COMPACTION_AT_MS: u64 = 0;

fn rss_kib() -> Option<u64> {
    std::fs::read_to_string("/proc/self/status")
        .ok()?
        .lines()
        .find_map(|line| {
            line.strip_prefix("VmRSS:")?
                .split_whitespace()
                .next()?
                .parse()
                .ok()
        })
}

fn percentile(samples: &mut [u128], percent: usize) -> u128 {
    samples.sort_unstable();
    samples[(samples.len() - 1) * percent / 100]
}

#[test]
#[ignore = "explicit real file-backed history growth measurement"]
fn history_growth_emits_update_recovery_memory_and_disk_curve() {
    let path = path("native-history-growth");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 4096).unwrap();
    let mut count = 0;
    for records in [64_usize, 256, 1024, 4096] {
        let mut samples = Vec::with_capacity((records - count) * 4);
        for index in count..records {
            let id = format!("growth.{index}");
            let began = Instant::now();
            control
                .reserve_native(request(&id), /*maximum_in_flight*/ 1)
                .unwrap();
            samples.push(began.elapsed().as_nanos());
            let began = Instant::now();
            control.dispatch_native(&id, dispatch()).unwrap();
            samples.push(began.elapsed().as_nanos());
            let began = Instant::now();
            control.native_started(&id, "turn-1".to_string()).unwrap();
            samples.push(began.elapsed().as_nanos());
            let mut observed = output(NativeRunStatus::Completed, Some(1));
            observed.output = format!("{index}:{}", "x".repeat(1024));
            let began = Instant::now();
            control.settle_native(&id, observed).unwrap();
            samples.push(began.elapsed().as_nanos());
        }
        assert_eq!(control.native.in_flight_count, 0);
        let first = control.native_record("growth.0").unwrap().clone();
        let mut lookup = Vec::with_capacity(100);
        for _ in 0..100 {
            let began = Instant::now();
            assert_eq!(control.native_record("growth.0"), Some(&first));
            lookup.push(began.elapsed().as_nanos());
        }
        let bytes = std::fs::metadata(&path).unwrap().len();
        let before_rss = rss_kib();
        drop(control);
        let began = Instant::now();
        control = DurableInferenceControl::open(&path, /*capacity*/ 4096).unwrap();
        let reopen_ns = began.elapsed().as_nanos();
        assert_eq!(control.native.records.len(), records);
        assert_eq!(control.native.in_flight_count, 0);
        assert_eq!(
            control
                .reserve_native(request("growth.0"), /*maximum_in_flight*/ 1)
                .unwrap(),
            first
        );
        assert_eq!(std::fs::metadata(&path).unwrap().len(), bytes);
        println!(
            "HEPTA_INFERENCE_GROWTH_V1 {}",
            serde_json::json!({
                "profile": "exclusive_writer_full_replay_v1",
                "records": records, "samples": samples.len(),
                "append_p50_ns": percentile(&mut samples, /*percent*/ 50),
                "append_p95_ns": percentile(&mut samples, /*percent*/ 95),
                "append_p99_ns": percentile(&mut samples, /*percent*/ 99),
                "lookup_p99_ns": percentile(&mut lookup, /*percent*/ 99),
                "reopen_ns": reopen_ns, "journal_bytes": bytes,
                "rss_before_reopen_kib": before_rss, "rss_after_reopen_kib": rss_kib(),
                "compaction_proved": false, "multiwriter_delta_replay_proved": false,
            })
        );
        count = records;
    }
    let bytes = std::fs::metadata(&path).unwrap().len();
    assert_eq!(
        control.reserve_native(request("over-capacity"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(std::fs::metadata(&path).unwrap().len(), bytes);
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn exclusive_owner_handoff_preserves_exact_history_and_pending_admission() {
    let path = path("owner-handoff-history");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 64).unwrap();
    for generation in 0..16 {
        let id = format!("handoff.{generation}");
        control
            .reserve_native(request(&id), /*maximum_in_flight*/ 1)
            .unwrap();
        assert!(matches!(
            DurableInferenceControl::open(&path, /*capacity*/ 64),
            Err(Error::WriterUnavailable)
        ));
        let pending = control.native.records.clone();
        drop(control);
        control = DurableInferenceControl::open(&path, /*capacity*/ 64).unwrap();
        assert_eq!(control.native.records, pending);
        assert_eq!(control.native.in_flight_count, 1);
        assert_eq!(
            control.reserve_native(
                request("cannot-steal-pending"),
                /*maximum_in_flight*/ 1
            ),
            Err(Error::CapacityExceeded)
        );
        control
            .stop_native_before_dispatch(&id, "handoff complete".to_string())
            .unwrap();
        let before_bytes = std::fs::metadata(&path).unwrap().len();
        let original = control.native_record("handoff.0").unwrap().clone();
        assert_eq!(
            control
                .reserve_native(request("handoff.0"), /*maximum_in_flight*/ 1)
                .unwrap(),
            original
        );
        assert_eq!(std::fs::metadata(&path).unwrap().len(), before_bytes);
        assert_eq!(control.native.in_flight_count, 0);
    }
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
#[ignore = "entry point called only by the parent crash test"]
fn native_commit_crash_child() {
    let Some(path) = std::env::var_os("HEPTA_INFERENCE_CRASH_JOURNAL") else {
        return;
    };
    let mut control = DurableInferenceControl::open(PathBuf::from(path), /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("lost-ack"), /*maximum_in_flight*/ 1)
        .unwrap();
    // The file has been fsynced; terminate without destructors or returning the
    // receipt to the parent. No provider is contacted by this owner-state test.
    std::process::exit(73);
}

#[test]
fn process_loss_after_commit_reopens_without_duplicate_admission() {
    let path = path("process-loss");
    let status = std::process::Command::new(std::env::current_exe().unwrap())
        .args([
            "--exact",
            "durable_control::native::tests::growth::native_commit_crash_child",
            "--ignored",
            "--nocapture",
        ])
        .env("HEPTA_INFERENCE_CRASH_JOURNAL", &path)
        .status()
        .unwrap();
    assert_eq!(status.code(), Some(73));
    let before_bytes = std::fs::metadata(&path).unwrap().len();
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let pending = control.native_record("lost-ack").unwrap().clone();
    assert_eq!(
        control
            .reserve_native(request("lost-ack"), /*maximum_in_flight*/ 1)
            .unwrap(),
        pending
    );
    assert_eq!(std::fs::metadata(&path).unwrap().len(), before_bytes);
    assert_eq!(control.native.in_flight_count, 1);
    assert_eq!(
        control.reserve_native(request("another"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    control
        .stop_native_before_dispatch("lost-ack", "reconciled without effect".to_string())
        .unwrap();
    control
        .reserve_native(request("another"), /*maximum_in_flight*/ 1)
        .unwrap();
    assert_eq!(control.native.in_flight_count, 1);
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native.in_flight_count, 1);
    assert_eq!(
        control.native_record("lost-ack").unwrap().state,
        NativeReservationState::Released
    );
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
#[ignore = "entry point called only by the parent compaction crash test"]
fn native_compaction_crash_child() {
    let Some(path) = std::env::var_os("HEPTA_INFERENCE_COMPACTION_JOURNAL") else {
        return;
    };
    let stage =
        std::env::var("HEPTA_INFERENCE_COMPACTION_CRASH_STAGE").expect("compaction crash stage");
    assert!(matches!(stage.as_str(), "before_rename" | "after_rename"));
    let mut control = DurableInferenceControl::open(PathBuf::from(path), /*capacity*/ 8).unwrap();
    let (cut, exit_code) = match stage.as_str() {
        "before_rename" => (NativeMaintenanceStage::AfterGenerationSync, 74),
        "after_rename" => (NativeMaintenanceStage::AfterGenerationRename, 75),
        _ => unreachable!("validated crash stage"),
    };
    let mut failpoint = |observed: NativeMaintenanceStage| -> Result<(), Error> {
        if observed == cut {
            std::process::exit(exit_code);
        }
        Ok(())
    };
    control
        .compact_native_journal_with_failpoint(COMPACTION_AT_MS, &mut failpoint)
        .unwrap();
    panic!("compaction crash hook did not terminate the child");
}

#[test]
fn compaction_crash_cuts_reopen_one_exact_state_without_duplicate_release() {
    let path = path("compaction-crash-cuts");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "r1");
    let mut observed = output(NativeRunStatus::Completed, Some(1));
    observed.output = "x".repeat(64 * 1024);
    for tokens in 1..=4 {
        observed.observed_output_tokens = Some(tokens);
        control.settle_native("r1", observed.clone()).unwrap();
    }
    let expected = control.native_record("r1").unwrap().clone();
    let mut generation = control.native.checkpoint_generation;
    drop(control);

    let mut last_temporary = None;
    let mut retained_temporaries = Vec::new();
    for (stage, exit_code) in [("before_rename", 74), ("after_rename", 75)] {
        let before_journal = std::fs::read(&path).unwrap();
        let next_generation = generation.checked_add(1).unwrap();
        let mut child = std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "durable_control::native::tests::growth::native_compaction_crash_child",
                "--ignored",
                "--nocapture",
            ])
            .env("HEPTA_INFERENCE_COMPACTION_JOURNAL", &path)
            .env("HEPTA_INFERENCE_COMPACTION_CRASH_STAGE", stage)
            .spawn()
            .unwrap();
        let child_id = child.id();
        let status = child.wait().unwrap();
        assert_eq!(status.code(), Some(exit_code), "stage={stage}");

        // This is the exact file created by this terminated child, not a
        // directory search or a guess based on the newest filename.
        let mut temporary = path.as_os_str().to_os_string();
        temporary.push(format!(
            ".compact.{next_generation}.{COMPACTION_AT_MS}.{child_id}"
        ));
        let temporary = PathBuf::from(temporary);
        let retained = if stage == "before_rename" {
            let bytes = std::fs::read(&temporary).unwrap();
            assert!(!bytes.is_empty());
            assert_eq!(std::fs::read(&path).unwrap(), before_journal);
            Some(bytes)
        } else {
            assert!(!temporary.exists());
            None
        };
        let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        assert_eq!(
            reopened.native.checkpoint_generation,
            if stage == "before_rename" {
                generation
            } else {
                next_generation
            }
        );
        generation = reopened.native.checkpoint_generation;
        if let Some(bytes) = retained {
            // A current unpublished generation is retained on cold open.
            // Do not revive the old fixed-name cleanup contract.
            assert_eq!(std::fs::read(&temporary).unwrap(), bytes);
            retained_temporaries.push((temporary.clone(), bytes));
        }
        last_temporary = Some(temporary);
        assert_eq!(reopened.native_record("r1"), Some(&expected));
        assert_eq!(reopened.native.in_flight_count, 0);
        let before_duplicate = reopened.journal_capacity_status().journal_bytes;
        assert_eq!(
            reopened.settle_native("r1", observed.clone()).unwrap(),
            expected
        );
        assert_eq!(
            reopened.journal_capacity_status().journal_bytes,
            before_duplicate
        );
        drop(reopened);
    }
    let published_temporary = last_temporary.expect("both original crash phases ran");
    assert!(!published_temporary.exists());
    // Only the exact child-owned, already verified unpublished file is removed
    // by this fixture, after all production retention and replay assertions.
    for (temporary, expected_bytes) in retained_temporaries {
        assert_eq!(std::fs::read(&temporary).unwrap(), expected_bytes);
        std::fs::remove_file(temporary).unwrap();
    }
    std::fs::remove_file(path).unwrap();
}
