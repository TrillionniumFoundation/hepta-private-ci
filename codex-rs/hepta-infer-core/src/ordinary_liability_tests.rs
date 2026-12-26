use super::*;
use pretty_assertions::assert_eq;

#[test]
fn checkpoint_roundtrips_every_reachable_legacy_state_shape() {
    fn request_for(id: &str) -> InferenceRequest {
        InferenceRequest {
            request_id: id.to_string(),
            principal_id: "principal.legacy".to_string(),
            model_digest: "1".repeat(64),
            payload_digest: "2".repeat(64),
            maximum_tokens: 128,
            deadline_ms: 10_000,
            semantic_digest: "3".repeat(64),
        }
    }

    fn reservation_for(id: &str) -> Reservation {
        Reservation {
            reservation_id: format!("reservation.{id}"),
            quota_units: 100,
            maximum_tokens: 128,
            authority_epoch: 4,
            valid_until_ms: 9_000,
        }
    }

    fn assignment_for(id: &str) -> Assignment {
        Assignment {
            worker_id: format!("worker.{id}"),
            worker_generation: 2,
            assignment_digest: "4".repeat(64),
        }
    }

    fn observation_for(
        id: &str,
        status: Option<RequestState>,
        terminal_observed: bool,
    ) -> TerminalObservation {
        TerminalObservation {
            request_id: id.to_string(),
            reservation_id: format!("reservation.{id}"),
            worker_id: format!("worker.{id}"),
            worker_generation: 2,
            model_digest: "1".repeat(64),
            payload_digest: "2".repeat(64),
            terminal_observed,
            terminal_status: status,
            output_digest: terminal_observed.then(|| "5".repeat(64)),
            consumed_tokens: 64,
            usage_units: 50,
        }
    }

    fn submit_reserved_assigned(
        control: &mut DurableInferenceControl,
        id: &str,
    ) -> Result<(), Error> {
        control.submit(100, request_for(id))?;
        control.reserve(100, id, 1, reservation_for(id))?;
        control.assign(id, 2, assignment_for(id))?;
        Ok(())
    }

    let path = path("checkpoint-all-legacy-states");
    let mut control = DurableInferenceControl::open(&path, 64).unwrap();

    control.submit(100, request_for("pending")).unwrap();

    control.submit(100, request_for("reserved")).unwrap();
    control
        .reserve(100, "reserved", 1, reservation_for("reserved"))
        .unwrap();

    submit_reserved_assigned(&mut control, "assigned").expect("submit, reserve and assign");

    control.submit(100, request_for("cancel-pending")).unwrap();
    control.cancel("cancel-pending", 1).unwrap();

    control.submit(100, request_for("cancel-reserved")).unwrap();
    control
        .reserve(
            100,
            "cancel-reserved",
            1,
            reservation_for("cancel-reserved"),
        )
        .unwrap();
    control.cancel("cancel-reserved", 2).unwrap();

    submit_reserved_assigned(&mut control, "cancelling").expect("submit, reserve and assign");
    control.cancel("cancelling", 3).unwrap();

    submit_reserved_assigned(&mut control, "completed").expect("submit, reserve and assign");
    control
        .settle(
            "completed",
            3,
            "6".repeat(64),
            observation_for("completed", Some(RequestState::Completed), true),
        )
        .unwrap();

    submit_reserved_assigned(&mut control, "failed").expect("submit, reserve and assign");
    control
        .settle(
            "failed",
            3,
            "6".repeat(64),
            observation_for("failed", Some(RequestState::Failed), true),
        )
        .unwrap();

    submit_reserved_assigned(&mut control, "cancelled-terminal")
        .expect("submit, reserve and assign");
    control.cancel("cancelled-terminal", 3).unwrap();
    control
        .settle(
            "cancelled-terminal",
            4,
            "6".repeat(64),
            observation_for("cancelled-terminal", Some(RequestState::Cancelled), true),
        )
        .unwrap();

    submit_reserved_assigned(&mut control, "indeterminate").expect("submit, reserve and assign");
    control
        .settle(
            "indeterminate",
            3,
            "6".repeat(64),
            observation_for("indeterminate", None, false),
        )
        .unwrap();

    let expected = control.records.clone();
    let expected_headroom = control.journal_capacity_status().reserved_headroom_bytes;
    assert_eq!(expected_headroom, (16 + 12 + 8 + 4) * 1024);
    let receipt = control.compact_journal().unwrap();
    assert_eq!(receipt.legacy_records, expected.len());
    assert_eq!(receipt.native_records, 0);
    assert_eq!(receipt.reserved_headroom_bytes, expected_headroom);
    drop(control);

    let reopened = DurableInferenceControl::open(&path, 64).unwrap();
    assert_eq!(reopened.records, expected);
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        expected_headroom
    );
    drop(reopened);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn ordinary_liability_is_not_released_before_the_same_append_is_durable() {
    let path = path("ordinary-liability-sync");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).unwrap();
    control.submit(/*now_ms*/ 100, request()).unwrap();
    let original = control.records.clone();
    let original_bytes = control.journal_bytes;
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        16 * 1024
    );

    let refusal = sync_faults::RejectNext::arm();
    assert_eq!(
        control.reserve(
            /*now_ms*/ 100,
            "request.1",
            /*expected_revision*/ 1,
            reservation()
        ),
        Err(Error::Io(sync_faults::MESSAGE.to_string()))
    );
    assert!(refusal.was_consumed());
    drop(refusal);
    assert!(control.poisoned);
    assert_eq!(control.records, original);
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        16 * 1024
    );
    assert_eq!(control.journal_bytes, original_bytes);
    assert!(control.file.metadata().unwrap().len() > original_bytes);
    assert_eq!(
        control.cancel("request.1", /*expected_revision*/ 1),
        Err(Error::WriterUnavailable)
    );
    let visible = held_journal_bytes(&control.file).unwrap();
    drop(control);

    let control = DurableInferenceControl::open(&path, /*capacity*/ 32).unwrap();
    assert_eq!(
        control.get("request.1"),
        Some(&RequestRecord {
            request: request(),
            revision: 2,
            state: RequestState::Reserved,
            reservation: Some(reservation()),
            assignment: None,
            terminal_observation_digest: None,
            consumed_tokens: 0,
            usage_units: 0,
        })
    );
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        12 * 1024
    );
    assert_eq!(held_journal_bytes(&control.file).unwrap(), visible);
    drop(control);
    fs::remove_file(&path).unwrap();
    let mut lock = path.as_os_str().to_os_string();
    lock.push(".writer.lock");
    fs::remove_file(PathBuf::from(lock)).unwrap();
}

#[test]
fn historical_ordinary_overcommit_can_shrink_and_settle_but_cannot_admit_new_work() {
    use crate::durable_control::generation::GenerationBindingV1;
    use codex_hepta_types::Digest32;

    let path = path("ordinary-historical-overcommit");
    let count = MAX_JOURNAL_BYTES / (16 * 1024) + 1;
    let mut history = Vec::new();
    for index in 0..count {
        let mut req = request();
        req.request_id = format!("historical.{index}");
        history.extend_from_slice(format!("{}\n", encode_event(&Event::Submit(req))).as_bytes());
    }
    let mut first = request();
    first.request_id = "historical.0".into();
    let duplicate = format!("{}\n", encode_event(&Event::Submit(first)));
    history.extend_from_slice(duplicate.repeat(/*n*/ 16 * 1024).as_bytes());
    let mut options = OpenOptions::new();
    options.create_new(true).read(true).write(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut file = options.open(&path).unwrap();
    file.write_all(&history).unwrap();
    file.sync_all().unwrap();
    drop(file);

    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8192).unwrap();
    assert_eq!(control.records.len() as u64, count);
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        count * 16 * 1024
    );
    assert_eq!(control.journal_capacity_status().admissible_bytes, 0);
    let before = control.records.clone();
    assert_eq!(
        control.submit(/*now_ms*/ 100, request()),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.append("\n"), Err(Error::CapacityExceeded));
    let payload = b"independent generation";
    let binding = GenerationBindingV1 {
        request_id: "new.generation".into(),
        principal_id: "principal.1".into(),
        worker_generation: 1,
        manifest_digest: *Digest32::of_bytes(b"manifest").as_array(),
        request_digest: *Digest32::of_bytes(b"request").as_array(),
        predecessor_digest: *Digest32::of_bytes(b"predecessor").as_array(),
        payload_digest: *Digest32::of_bytes(payload).as_array(),
        payload_bytes: u32::try_from(payload.len()).unwrap(),
        result_limit_bytes: 128,
        deadline_micros: 100,
    };
    assert!(matches!(
        control.admit_generation(/*now_micros*/ 10, binding, payload),
        Err(Error::CapacityExceeded)
    ));
    assert_eq!(control.records, before);
    assert_eq!(held_journal_bytes(&control.file).unwrap(), history);

    let cancelled = control
        .cancel("historical.0", /*expected_revision*/ 1)
        .unwrap();
    assert_eq!(cancelled.state, RequestState::Cancelled);
    let retained = control.records.clone();
    let reserved = (count - 1) * 16 * 1024;
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        reserved
    );
    assert_eq!(control.journal_capacity_status().admissible_bytes, 0);
    let compacted = control.compact_journal().unwrap();
    assert!(compacted.after_bytes < compacted.before_bytes);
    assert_eq!(compacted.reserved_headroom_bytes, reserved);
    assert_eq!(control.records, retained);
    let compacted_bytes = held_journal_bytes(&control.file).unwrap();
    drop(control);

    let control = DurableInferenceControl::open(&path, /*capacity*/ 8192).unwrap();
    assert_eq!(control.records, retained);
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        reserved
    );
    assert_eq!(held_journal_bytes(&control.file).unwrap(), compacted_bytes);
    drop(control);
    fs::remove_file(&path).unwrap();
    let mut lock = path.as_os_str().to_os_string();
    lock.push(".writer.lock");
    fs::remove_file(PathBuf::from(lock)).unwrap();
}
