//! Original maintenance regressions on the content-addressed checkpoint owner.
//! Child entry points are invoked by the original parent-process regression.
use super::*;
use crate::durable_control::tests::held_journal_bytes;
use std::io::Write;

#[test]
fn old_overcommitted_journal_can_release_without_admitting_new_work() {
    let path = path("old-liability-migration");
    drop(DurableInferenceControl::open(&path, /*capacity*/ 32).unwrap());
    let mut file = std::fs::OpenOptions::new()
        .append(/*append*/ true)
        .open(&path)
        .unwrap();
    // Valid historical event bytes admitted before per-native liability existed.
    for index in 0..12 {
        let event = Event::Reserve {
            request: request(&format!("old-{index}")),
            maximum_in_flight: 16,
        };
        writeln!(
            file,
            "{JOURNAL_PREFIX}{}",
            serde_json::to_string(&event).unwrap()
        )
        .unwrap();
    }
    file.sync_all().unwrap();
    drop(file);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).unwrap();
    assert!(
        control.journal_capacity_status().reserved_headroom_bytes
            > super::super::super::MAX_JOURNAL_BYTES
    );
    assert_eq!(
        control.reserve_native(request("new"), /*maximum_in_flight*/ 16),
        Err(Error::CapacityExceeded)
    );
    for index in 0..12 {
        let id = format!("old-{index}");
        let released = control
            .stop_native_before_dispatch(&id, "migration drain".into())
            .unwrap();
        assert_eq!(released.state, NativeReservationState::Released);
    }
    assert_eq!(active_reservations(&control), 0);
    control
        .reserve_native(request("new"), /*maximum_in_flight*/ 16)
        .unwrap();
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 32).unwrap();
    assert_eq!(active_reservations(&control), 1);
}

#[test]
fn compaction_failure_retains_old_bytes_and_all_responsibilities() {
    let path = path("failed-checkpoint-publication");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "live");
    let before = control.native_record("live").unwrap().clone();
    let bytes = held_journal_bytes(&control.file).unwrap();
    let mut temporary = path.as_os_str().to_os_string();
    temporary.push(".generation-checkpoint.tmp");
    let temporary = PathBuf::from(temporary);
    std::fs::create_dir(&temporary).unwrap();
    assert!(control.compact_journal().is_err());
    assert_eq!(control.native_record("live"), Some(&before));

    // Native publication is an earlier durable stage. The original bytes must
    // survive in its content-addressed archive, not be claimed to be rolled back.
    let digest = sha256_hex(b"hepta.inference-control.archive-segment.v1\0", &bytes);
    let archive = sibling_directory(&path, "archive").join(format!("{digest}.journal"));
    assert_eq!(std::fs::read(&archive).unwrap(), bytes);
    let published = held_journal_bytes(&control.file).unwrap();
    assert!(
        String::from_utf8(published.clone())
            .unwrap()
            .contains("CheckpointReference")
    );
    assert!(control.poisoned);
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 8),
        Err(Error::WriterUnavailable)
    ));
    let mut terminal = output(NativeRunStatus::Completed, Some(1));
    terminal.output = "finished".into();
    assert_eq!(
        control.settle_native("live", terminal.clone()),
        Err(Error::WriterUnavailable)
    );
    assert_eq!(held_journal_bytes(&control.file).unwrap(), published);
    assert_eq!(control.native_record("live"), Some(&before));
    drop(control);

    std::fs::remove_dir(&temporary).unwrap();
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("live"), Some(&before));
    control.compact_journal().unwrap();
    let final_record = control.settle_native("live", terminal.clone()).unwrap();
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(
        control.settle_native("live", terminal).unwrap(),
        final_record
    );
    assert_eq!(active_reservations(&control), 0);
}

#[test]
fn checkpoint_revision_does_not_expand_into_historical_observation_copies() {
    let path = path("bounded-checkpoint-revision");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "live");
    control
        .settle_native("live", output(NativeRunStatus::Completed, Some(1)))
        .unwrap();
    // Work must depend on record size, never this original revision count.
    control.native.records.get_mut("live").unwrap().revision = 1_000_000_000;
    let expected = control.native_record("live").unwrap().clone();
    control.compact_journal().unwrap();
    let (_, _, _, checkpoint) = checkpoint_image(&control);
    assert!(checkpoint.len() < 32 * 1024);
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("live"), Some(&expected));
}

#[test]
fn oversized_total_journal_is_rejected_without_rewriting_source() {
    let path = path("total-byte-replay-budget");
    let mut file = std::fs::File::create(&path).unwrap();
    // Empty historical lines are replay-valid but still consume real bytes.
    let chunk = vec![b'\n'; 1024 * 1024];
    for _ in 0..64 {
        file.write_all(&chunk).unwrap();
    }
    file.write_all(b"\n").unwrap();
    file.sync_all().unwrap();
    drop(file);
    let before = std::fs::metadata(&path).unwrap().len();
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 8),
        Err(Error::CapacityExceeded)
    ));
    assert_eq!(std::fs::metadata(&path).unwrap().len(), before);
    std::fs::remove_file(path).unwrap();
}

#[test]
#[ignore = "subprocess entry; executed by writer_exclusion_survives_compaction_and_process_handoff"]
fn writer_process_child() {
    let path = std::env::var_os("HEPTA_INFERENCE_WRITER_TEST_PATH").unwrap();
    match DurableInferenceControl::open(PathBuf::from(path), /*capacity*/ 8) {
        Ok(control) => {
            assert!(control.native_record("live").is_some());
            std::process::exit(/*code*/ 81);
        }
        Err(Error::WriterUnavailable) => std::process::exit(/*code*/ 82),
        Err(error) => panic!("unexpected open result: {error}"),
    }
}

#[test]
fn writer_exclusion_survives_compaction_and_process_handoff() {
    let path = path("cross-process-writer");
    let run_child = || {
        std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "durable_control::native::tests::maintenance::writer_process_child",
                "--ignored",
                "--nocapture",
            ])
            .env("HEPTA_INFERENCE_WRITER_TEST_PATH", &path)
            .status()
            .unwrap()
            .code()
    };
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("live"), /*maximum_in_flight*/ 1)
        .unwrap();
    assert_eq!(run_child(), Some(82));
    control.compact_journal().unwrap();
    assert_eq!(run_child(), Some(82));
    let expected = control.native_record("live").unwrap().clone();
    drop(control);
    assert_eq!(run_child(), Some(81));
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("live"), Some(&expected));
}

#[test]
fn reserved_metadata_and_maximum_terminal_can_consume_their_own_headroom() {
    let path = path("liability-at-byte-boundary");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("live"), /*maximum_in_flight*/ 1)
        .unwrap();
    fill_admissible_bytes(&mut control);
    let full = control.journal_capacity_status();
    assert_eq!(full.admissible_bytes, 0);
    control.dispatch_native("live", dispatch()).unwrap();
    control.native_started("live", "turn-1".into()).unwrap();
    control.cancel_native("live").unwrap();
    let mut terminal = output(NativeRunStatus::Interrupted, None);
    terminal.output = "\0".repeat(/*n*/ 1024 * 1024);
    let settled = control.settle_native("live", terminal).unwrap();
    assert_eq!(settled.state, NativeReservationState::Released);
    let final_capacity = control.journal_capacity_status();
    assert_eq!(final_capacity.reserved_headroom_bytes, USAGE_HEADROOM_BYTES);
    // Already-owned bytes were consumed without checkpoint reclamation.
    assert!(final_capacity.journal_bytes > full.journal_bytes);
    assert_eq!(control.native.checkpoint_generation, 0);

    let mut real_usage = settled.observation.unwrap();
    assert_eq!(real_usage.observed_output_tokens, None);
    real_usage.observed_output_tokens = Some(7);
    let refined = control.settle_native("live", real_usage.clone()).unwrap();
    assert_eq!(refined.observation.as_ref(), Some(&real_usage));
    assert_eq!(control.journal_capacity_status().reserved_headroom_bytes, 0);
    assert!(control.journal_bytes - final_capacity.journal_bytes < USAGE_HEADROOM_BYTES);
    assert_eq!(control.native.checkpoint_generation, 0);
    let durable = held_journal_bytes(&control.file).unwrap();
    assert!(String::from_utf8(durable).unwrap().contains("RefineUsage"));
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("live"), Some(&refined));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn checkpoint_truncation_at_a_complete_record_never_publishes_a_prefix() {
    let path = path("checkpoint-prefix-truncation");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("first"), /*maximum_in_flight*/ 2)
        .unwrap();
    control
        .reserve_native(request("second"), /*maximum_in_flight*/ 2)
        .unwrap();
    control.compact_journal().unwrap();
    let (wal, _, checkpoint_path, full) = checkpoint_image(&control);
    let checkpoint: serde_json::Value = serde_json::from_slice(&full).unwrap();
    assert_eq!(checkpoint["schema_version"], 1);
    assert_eq!(checkpoint["records"].as_object().unwrap().len(), 2);
    let separator = b",\"second\":";
    let first_record_end = full
        .windows(separator.len())
        .position(|window| window == separator)
        .unwrap();
    drop(control);
    // Cut at a complete first record and immediately before the final object
    // trailer. The WAL reference still commits the entire content-addressed set.
    for prefix in [first_record_end, full.len() - 1] {
        let bytes = &full[..prefix];
        std::fs::write(&checkpoint_path, bytes).unwrap();
        assert!(matches!(
            DurableInferenceControl::open(&path, /*capacity*/ 8),
            Err(Error::CorruptJournal(_))
        ));
        assert_eq!(std::fs::read(&checkpoint_path).unwrap(), bytes);
        assert_eq!(std::fs::read(&path).unwrap(), wal);
    }
    let mut missing_header = checkpoint.clone();
    missing_header
        .as_object_mut()
        .unwrap()
        .remove("schema_version");
    let mut missing_identity = checkpoint;
    missing_identity["records"]
        .as_object_mut()
        .unwrap()
        .remove("second");
    for changed in [missing_header, missing_identity] {
        let bytes = serde_json::to_vec(&changed).unwrap();
        std::fs::write(&checkpoint_path, &bytes).unwrap();
        assert!(matches!(
            DurableInferenceControl::open(&path, /*capacity*/ 8),
            Err(Error::CorruptJournal(_))
        ));
        assert_eq!(std::fs::read(&checkpoint_path).unwrap(), bytes);
        assert_eq!(std::fs::read(&path).unwrap(), wal);
    }
    std::fs::write(&checkpoint_path, &full).unwrap();
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(active_reservations(&control), 2);
}

#[test]
fn checkpoint_state_mutation_is_rejected_without_repairing_the_source() {
    let path = path("checkpoint-state-mutation");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "live");
    control
        .settle_native("live", output(NativeRunStatus::Completed, Some(1)))
        .unwrap();
    control.compact_journal().unwrap();
    let (wal, reference, checkpoint_path, full) = checkpoint_image(&control);
    let checkpoint: serde_json::Value = serde_json::from_slice(&full).unwrap();
    drop(control);
    for field in ["state", "revision", "turn_id"] {
        let mut changed = checkpoint.clone();
        changed["records"]["live"][field] = match field {
            "state" => serde_json::json!("reserved"),
            "revision" => serde_json::json!(0),
            "turn_id" => serde_json::json!("different-turn"),
            _ => unreachable!(),
        };
        let bytes = serde_json::to_vec(&changed).unwrap();
        // Re-address the changed body, so this exercises typed state validation
        // as well as the independent same-name digest rejection below.
        let digest = sha256_hex(b"hepta.inference-control.checkpoint.v1\0", &bytes);
        let changed_path = checkpoint_path
            .parent()
            .unwrap()
            .join(format!("{digest}.json"));
        write_content_addressed(&changed_path, &bytes).unwrap();
        let mut changed_reference = reference.clone();
        let Event::CheckpointReference {
            checkpoint_path,
            checkpoint_digest,
            ..
        } = &mut changed_reference
        else {
            unreachable!();
        };
        *checkpoint_path = changed_path.to_str().unwrap().to_string();
        *checkpoint_digest = digest;
        let changed_wal = replace_reference(&wal, &changed_reference);
        std::fs::write(&path, &changed_wal).unwrap();
        assert!(matches!(
            DurableInferenceControl::open(&path, /*capacity*/ 8),
            Err(Error::CorruptJournal(_))
        ));
        assert_eq!(std::fs::read(&path).unwrap(), changed_wal);
        assert_eq!(std::fs::read(&changed_path).unwrap(), bytes);
    }
    std::fs::write(&path, &wal).unwrap();
    let mut changed = full.clone();
    changed[0] = b'[';
    std::fs::write(&checkpoint_path, &changed).unwrap();
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 8),
        Err(Error::CorruptJournal(_))
    ));
    assert_eq!(std::fs::read(&checkpoint_path).unwrap(), changed);
    std::fs::write(&checkpoint_path, full).unwrap();
    assert!(DurableInferenceControl::open(&path, /*capacity*/ 8).is_ok());
}

fn active_reservations(control: &DurableInferenceControl) -> usize {
    control
        .native
        .records
        .values()
        .filter(|record| record.state != NativeReservationState::Released)
        .count()
}

fn checkpoint_image(control: &DurableInferenceControl) -> (Vec<u8>, Event, PathBuf, Vec<u8>) {
    let wal = held_journal_bytes(&control.file).unwrap();
    let text = std::str::from_utf8(&wal).unwrap();
    let references: Vec<_> = text
        .lines()
        .filter_map(|line| line.strip_prefix(JOURNAL_PREFIX))
        .collect();
    assert_eq!(references.len(), 1);
    let reference: Event = serde_json::from_str(references[0]).unwrap();
    let Event::CheckpointReference {
        checkpoint_path,
        checkpoint_digest,
        ..
    } = &reference
    else {
        unreachable!();
    };
    let path = PathBuf::from(checkpoint_path);
    let bytes = read_native_private_file(&path, MAX_CHECKPOINT_BYTES).unwrap();
    assert_eq!(
        sha256_hex(b"hepta.inference-control.checkpoint.v1\0", &bytes),
        *checkpoint_digest
    );
    (wal, reference, path, bytes)
}

fn replace_reference(wal: &[u8], reference: &Event) -> Vec<u8> {
    let replacement = format!(
        "{JOURNAL_PREFIX}{}\n",
        serde_json::to_string(reference).unwrap()
    );
    let mut replaced = 0;
    let mut result = Vec::new();
    for line in wal.split_inclusive(|byte| *byte == b'\n') {
        if line.starts_with(JOURNAL_PREFIX.as_bytes()) {
            replaced += 1;
            result.extend_from_slice(replacement.as_bytes());
        } else {
            result.extend_from_slice(line);
        }
    }
    assert_eq!(replaced, 1);
    result
}

/// Real durable padding. Keep the original capacity boundary and verify the
/// counter against the actual same-owner File after flush and sync.
pub(super) fn fill_admissible_bytes(control: &mut DurableInferenceControl) {
    let padding = vec![b'\n'; 1024 * 1024];
    let amount = control.journal_capacity_status().admissible_bytes;
    let mut remaining = amount;
    while remaining > 0 {
        let bytes = remaining.min(padding.len() as u64) as usize;
        control.file.write_all(&padding[..bytes]).unwrap();
        remaining -= bytes as u64;
    }
    control.file.flush().unwrap();
    control.file.sync_all().unwrap();
    control.journal_bytes += amount;
    assert_eq!(
        control.file.metadata().unwrap().len(),
        control.journal_bytes
    );
}

#[path = "native_checkpoint_reference_validation_tests.rs"]
mod reference_validation;
