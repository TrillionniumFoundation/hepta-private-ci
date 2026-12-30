use super::*;

struct Fixture {
    directory: PathBuf,
    journal: PathBuf,
}

impl Fixture {
    fn new(label: &str) -> Self {
        let directory = path(label).with_extension("directory");
        std::fs::create_dir(&directory).unwrap();
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            std::fs::set_permissions(&directory, std::fs::Permissions::from_mode(0o700)).unwrap();
        }
        let journal = directory.join("owner.journal");
        Self { directory, journal }
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.directory);
    }
}

fn journal_bytes(control: &mut DurableInferenceControl) -> Vec<u8> {
    read_native_private_handle(&mut control.file, crate::durable_control::MAX_JOURNAL_BYTES)
        .unwrap()
}

#[test]
fn one_record_updates_preserve_other_slots_and_unknown_usage_liability() {
    let fixture = Fixture::new(/*label*/ "incremental-global-totals");
    let mut control = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request(/*id*/ "first"), /*maximum_in_flight*/ 2)
        .unwrap();
    let other = control
        .reserve_native(request(/*id*/ "other"), /*maximum_in_flight*/ 2)
        .unwrap();
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        2 * TERMINAL_HEADROOM_BYTES
    );
    assert_eq!(
        control.reserve_native(request(/*id*/ "blocked"), /*maximum_in_flight*/ 2),
        Err(Error::CapacityExceeded)
    );
    control
        .dispatch_native(/*request_id*/ "first", dispatch())
        .unwrap();
    control
        .native_started(/*request_id*/ "first", "turn-1".to_string())
        .unwrap();
    control
        .settle_native(
            /*request_id*/ "first",
            output(NativeRunStatus::Indeterminate, /*tokens*/ None),
        )
        .unwrap();
    assert_eq!(control.native_record(/*request_id*/ "other"), Some(&other));
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        2 * TERMINAL_HEADROOM_BYTES - 64 * 1024
    );
    assert_eq!(
        control.reserve_native(
            request(/*id*/ "still-blocked"),
            /*maximum_in_flight*/ 2
        ),
        Err(Error::CapacityExceeded)
    );
    let terminal = control
        .settle_native(
            /*request_id*/ "first",
            output(NativeRunStatus::Completed, /*tokens*/ None),
        )
        .unwrap();
    assert_eq!(terminal.state, NativeReservationState::Released);
    assert_eq!(
        terminal
            .observation
            .as_ref()
            .unwrap()
            .observed_output_tokens,
        None
    );
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        TERMINAL_HEADROOM_BYTES + USAGE_HEADROOM_BYTES
    );
    let third = control
        .reserve_native(request(/*id*/ "third"), /*maximum_in_flight*/ 2)
        .unwrap();
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        2 * TERMINAL_HEADROOM_BYTES + USAGE_HEADROOM_BYTES
    );
    drop(control);

    let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8).unwrap();
    assert_eq!(
        reopened.native_record(/*request_id*/ "first"),
        Some(&terminal)
    );
    assert_eq!(reopened.native_record(/*request_id*/ "other"), Some(&other));
    assert_eq!(reopened.native_record(/*request_id*/ "third"), Some(&third));
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        2 * TERMINAL_HEADROOM_BYTES + USAGE_HEADROOM_BYTES
    );
    assert_eq!(
        reopened.reserve_native(request(/*id*/ "after-replay"), /*maximum_in_flight*/ 2),
        Err(Error::CapacityExceeded)
    );
}

#[test]
fn checkpoint_and_usage_refinement_rebuild_complete_global_totals() {
    let fixture = Fixture::new(/*label*/ "incremental-checkpoint");
    let mut control = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request(/*id*/ "first"), /*maximum_in_flight*/ 2)
        .unwrap();
    let other = control
        .reserve_native(request(/*id*/ "other"), /*maximum_in_flight*/ 2)
        .unwrap();
    control
        .dispatch_native(/*request_id*/ "first", dispatch())
        .unwrap();
    control
        .native_started(/*request_id*/ "first", "turn-1".to_string())
        .unwrap();
    control
        .settle_native(
            /*request_id*/ "first",
            output(NativeRunStatus::Completed, /*tokens*/ None),
        )
        .unwrap();
    let first_checkpoint = control.compact_native_journal().unwrap();
    assert_eq!(first_checkpoint.generation, 1);
    assert_eq!(first_checkpoint.record_count, 2);
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        TERMINAL_HEADROOM_BYTES + USAGE_HEADROOM_BYTES
    );
    let third = control
        .reserve_native(request(/*id*/ "third"), /*maximum_in_flight*/ 2)
        .unwrap();
    assert_eq!(
        control.native.checkpoint_generation,
        first_checkpoint.generation
    );
    let stopped = control
        .stop_native_before_dispatch(
            /*request_id*/ "other",
            "proven-before-effect".to_string(),
        )
        .unwrap();
    assert_ne!(stopped, other);
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        TERMINAL_HEADROOM_BYTES + USAGE_HEADROOM_BYTES
    );
    drop(control);

    let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8).unwrap();
    assert_eq!(
        reopened.native_record(/*request_id*/ "other"),
        Some(&stopped)
    );
    assert_eq!(reopened.native_record(/*request_id*/ "third"), Some(&third));
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        TERMINAL_HEADROOM_BYTES + USAGE_HEADROOM_BYTES
    );
    let refined = reopened
        .settle_native(
            /*request_id*/ "first",
            output(NativeRunStatus::Completed, Some(0)),
        )
        .unwrap();
    assert_eq!(
        refined.observation.as_ref().unwrap().observed_output_tokens,
        Some(0)
    );
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        TERMINAL_HEADROOM_BYTES
    );
    let persisted = journal_bytes(&mut reopened);
    assert!(
        String::from_utf8(persisted.clone())
            .unwrap()
            .contains("RefineUsage")
    );
    assert_eq!(
        reopened
            .settle_native(
                /*request_id*/ "first",
                output(NativeRunStatus::Completed, Some(0))
            )
            .unwrap(),
        refined
    );
    assert_eq!(journal_bytes(&mut reopened), persisted);
    assert_eq!(reopened.native_record(/*request_id*/ "third"), Some(&third));
    let fourth = reopened
        .reserve_native(request(/*id*/ "fourth"), /*maximum_in_flight*/ 2)
        .unwrap();
    assert_eq!(
        reopened.reserve_native(request(/*id*/ "blocked"), /*maximum_in_flight*/ 2),
        Err(Error::CapacityExceeded)
    );
    let second_checkpoint = reopened.compact_native_journal().unwrap();
    assert_eq!(
        second_checkpoint.generation,
        first_checkpoint.generation + 1
    );
    assert_ne!(
        second_checkpoint.archive_chain_digest,
        first_checkpoint.archive_chain_digest
    );
    drop(reopened);

    let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8).unwrap();
    assert_eq!(
        reopened.native_record(/*request_id*/ "first"),
        Some(&refined)
    );
    assert_eq!(reopened.native_record(/*request_id*/ "third"), Some(&third));
    assert_eq!(
        reopened.native_record(/*request_id*/ "fourth"),
        Some(&fourth)
    );
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        2 * TERMINAL_HEADROOM_BYTES
    );
    assert_eq!(
        reopened.reserve_native(
            request(/*id*/ "still-blocked"),
            /*maximum_in_flight*/ 2
        ),
        Err(Error::CapacityExceeded)
    );
}

#[test]
fn actual_append_failures_do_not_publish_records_slots_or_liability() {
    for transition in ["reserve", "release", "refine"] {
        let fixture = Fixture::new(transition);
        let mut control = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8).unwrap();
        control
            .reserve_native(request(/*id*/ "keeper"), /*maximum_in_flight*/ 2)
            .unwrap();
        if transition != "reserve" {
            control
                .reserve_native(request(/*id*/ "target"), /*maximum_in_flight*/ 2)
                .unwrap();
        }
        if transition == "refine" {
            control
                .dispatch_native(/*request_id*/ "target", dispatch())
                .unwrap();
            control
                .native_started(/*request_id*/ "target", "turn-1".to_string())
                .unwrap();
            control
                .settle_native(
                    /*request_id*/ "target",
                    output(NativeRunStatus::Completed, /*tokens*/ None),
                )
                .unwrap();
        }
        let records = control.native.records.clone();
        let in_flight = control.native.in_flight_count;
        let liability = control.journal_capacity_status().reserved_headroom_bytes;
        let before = journal_bytes(&mut control);
        // A separate private read-only sink causes an actual write error while
        // the original descriptor continues to hold the exclusive journal lock.
        let sink_path = fixture.directory.join("read-only-sink");
        let created = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&sink_path)
            .unwrap();
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            created
                .set_permissions(std::fs::Permissions::from_mode(0o600))
                .unwrap();
        }
        drop(created);
        let sink = std::fs::File::open(&sink_path).unwrap();
        let locked = std::mem::replace(&mut control.file, sink);
        let failed = match transition {
            "reserve" => {
                control.reserve_native(request(/*id*/ "target"), /*maximum_in_flight*/ 2)
            }
            "release" => control.stop_native_before_dispatch(
                /*request_id*/ "target",
                "proven-before-effect".to_string(),
            ),
            "refine" => control.settle_native(
                /*request_id*/ "target",
                output(NativeRunStatus::Completed, Some(0)),
            ),
            _ => unreachable!(),
        };
        assert!(matches!(failed, Err(Error::Io(_))));
        assert!(control.poisoned);
        assert_eq!(control.native.records, records);
        assert_eq!(control.native.in_flight_count, in_flight);
        assert_eq!(control.native.required_headroom_bytes().unwrap(), liability);
        control.file = locked;
        assert_eq!(journal_bytes(&mut control), before);
        assert_eq!(
            control.reserve_native(request(/*id*/ "fenced"), /*maximum_in_flight*/ 2),
            Err(Error::WriterUnavailable)
        );
        drop(control);

        let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8).unwrap();
        assert_eq!(reopened.native.records, records);
        assert_eq!(
            reopened.journal_capacity_status().reserved_headroom_bytes,
            liability
        );
        assert_eq!(journal_bytes(&mut reopened), before);
        if transition == "release" {
            assert_eq!(
                reopened.reserve_native(request(/*id*/ "after"), /*maximum_in_flight*/ 2),
                Err(Error::CapacityExceeded)
            );
        } else {
            reopened
                .reserve_native(request(/*id*/ "after"), /*maximum_in_flight*/ 2)
                .unwrap();
        }
    }
}

#[test]
fn automatic_compaction_during_commit_preserves_new_lineage_and_other_records() {
    let fixture = Fixture::new(/*label*/ "incremental-auto-compaction");
    let mut control = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request(/*id*/ "active"), /*maximum_in_flight*/ 2)
        .unwrap();
    let other = control
        .reserve_native(request(/*id*/ "other"), /*maximum_in_flight*/ 2)
        .unwrap();
    control
        .dispatch_native(/*request_id*/ "active", dispatch())
        .unwrap();
    control
        .native_started(/*request_id*/ "active", "turn-1".to_string())
        .unwrap();
    assert_eq!(control.native.checkpoint_generation, 0);
    let mut observation = output(NativeRunStatus::Indeterminate, /*tokens*/ None);
    observation.output = "x".repeat(1024 * 1024);
    let mut observed = None;
    // Persist real, distinct observations until this transition needs native
    // compaction. Blank padding would survive as non-native journal history.
    // Running/Indeterminate transitions release no native liability.
    for revision in 0..80 {
        observation.stop_reason = Some(format!("still-observing-{revision}"));
        let committed = control
            .settle_native(/*request_id*/ "active", observation.clone())
            .unwrap();
        if control.native.checkpoint_generation != 0 {
            observed = Some(committed);
            break;
        }
    }
    let observed = observed.expect("the bounded workload must trigger actual compaction");
    assert_eq!(control.native.checkpoint_generation, 1);
    assert!(control.native.archive_chain_digest.is_some());
    assert!(control.native.checkpoint_digest.is_some());
    assert_eq!(control.native_record(/*request_id*/ "other"), Some(&other));
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        2 * TERMINAL_HEADROOM_BYTES - 64 * 1024
    );
    assert_eq!(
        control.reserve_native(request(/*id*/ "blocked"), /*maximum_in_flight*/ 2),
        Err(Error::CapacityExceeded)
    );
    drop(control);

    let mut reopened = DurableInferenceControl::open(&fixture.journal, /*capacity*/ 8).unwrap();
    assert_eq!(
        reopened.native_record(/*request_id*/ "active"),
        Some(&observed)
    );
    assert_eq!(reopened.native_record(/*request_id*/ "other"), Some(&other));
    assert_eq!(reopened.native.checkpoint_generation, 1);
    let next = reopened.compact_native_journal().unwrap();
    assert_eq!(next.generation, 2);
    assert_eq!(next.record_count, 2);
}

#[test]
fn completed_native_ids_still_collide_with_legacy_history_in_either_replay_order() {
    let native_fixture = Fixture::new(/*label*/ "incremental-native-collision");
    let mut native =
        DurableInferenceControl::open(&native_fixture.journal, /*capacity*/ 8).unwrap();
    native
        .reserve_native(request(/*id*/ "shared-id"), /*maximum_in_flight*/ 1)
        .unwrap();
    native
        .stop_native_before_dispatch(/*request_id*/ "shared-id", "before-effect".to_string())
        .unwrap();
    let native_bytes = journal_bytes(&mut native);
    drop(native);

    let legacy_fixture = Fixture::new(/*label*/ "incremental-legacy-collision");
    let mut legacy =
        DurableInferenceControl::open(&legacy_fixture.journal, /*capacity*/ 8).unwrap();
    legacy
        .submit(
            /*now_ms*/ 1,
            crate::durable_control::InferenceRequest {
                request_id: "shared-id".to_string(),
                principal_id: "legacy-principal".to_string(),
                model_digest: "1".repeat(64),
                payload_digest: "2".repeat(64),
                maximum_tokens: 16,
                deadline_ms: 10_000,
                semantic_digest: "3".repeat(64),
            },
        )
        .unwrap();
    let legacy_bytes = journal_bytes(&mut legacy);
    drop(legacy);

    for native_first in [true, false] {
        let mut combined = if native_first {
            native_bytes.clone()
        } else {
            legacy_bytes.clone()
        };
        combined.extend_from_slice(if native_first {
            &legacy_bytes
        } else {
            &native_bytes
        });
        std::fs::write(&native_fixture.journal, &combined).unwrap();
        assert!(matches!(
            DurableInferenceControl::open(&native_fixture.journal, /*capacity*/ 8),
            Err(Error::CapacityExceeded)
        ));
        assert_eq!(std::fs::read(&native_fixture.journal).unwrap(), combined);
    }
}
