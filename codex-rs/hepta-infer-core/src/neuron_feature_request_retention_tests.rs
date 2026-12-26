//! Original request-journal replay and liability regressions on the current owner.
//! The current owner derives its pending byte liability from retained records.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn request_profile_keeps_original_suffix_and_pending_budget_through_compaction() {
    let fixture = Fixture::new();
    let req = request("compact");
    let mut control = fixture.open();
    checked(control.append(&"\n".repeat(/*n*/ 8192)));
    checked(assign(&mut control, &req));
    let owner = control.get("compact").cloned();
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    let retained = checked(control.neuron_feature_record(&req)).cloned();
    let before = owned_journal_bytes(&mut control);
    let offset = before
        .windows(JOURNAL_PREFIX.len())
        .position(|bytes| bytes == JOURNAL_PREFIX.as_bytes())
        .expect("request frame");
    let reserve = control.journal_capacity_status().reserved_headroom_bytes;
    checked(control.compact_journal());
    assert!(owned_journal_bytes(&mut control).ends_with(&before[offset..]));
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        reserve
    );
    assert_eq!(
        checked(control.neuron_feature_record(&req)).cloned(),
        retained
    );
    assert_eq!(control.get("compact").cloned(), owner);
    drop(control);
    let mut reopened = fixture.open();
    assert_eq!(
        checked(reopened.neuron_feature_record(&req)).cloned(),
        retained
    );
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        reserve
    );
    checked(reopened.record_neuron_feature_observation(&req, runtime(), observation(&req)));
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        reserve - MAX_EVENT_BYTES as u64
    );
    assert_eq!(reopened.get("compact").cloned(), owner);
}

#[test]
fn request_profile_rejects_ambiguous_unknown_and_duplicate_discriminators() {
    let fixture = Fixture::new();
    let req = request("format");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    drop(control);
    let original = checked(fs::read_to_string(&fixture.0));
    drop(fixture.open());
    let offset = original.find(JOURNAL_PREFIX).expect("request frame");
    let prefix = &original[..offset];
    let frame = original[offset + JOURNAL_PREFIX.len()..].trim_end();
    let value: serde_json::Value = checked(serde_json::from_str(frame));
    let mut mixed = value.clone();
    mixed["request"] = serde_json::json!({});
    let mut unknown = value.clone();
    unknown["unknown"] = serde_json::json!(true);
    let mut wrong_profile = value;
    wrong_profile["kind"] = serde_json::json!("receipt");
    let duplicate = frame.replacen('{', "{\"kind\":\"begin\",", /*count*/ 1);
    for json in [
        mixed.to_string(),
        unknown.to_string(),
        wrong_profile.to_string(),
        duplicate,
    ] {
        checked(fs::write(
            &fixture.0,
            format!("{prefix}{JOURNAL_PREFIX}{json}\n"),
        ));
        assert!(DurableInferenceControl::open(&fixture.0, /*capacity*/ 2048).is_err());
    }
    checked(fs::write(&fixture.0, original));
    let reopened = fixture.open();
    assert!(checked(reopened.neuron_feature_record(&req)).is_some());
}

fn assert_pending_budget_matches_records(control: &DurableInferenceControl) {
    let pending = control
        .neuron
        .records
        .values()
        .filter(|record| record.receipt.is_none())
        .count() as u64;
    assert_eq!(
        control.neuron.pending_receipt_bytes(),
        pending * MAX_EVENT_BYTES as u64
    );
}

#[test]
fn pending_cache_preserves_other_ids_rejections_and_cold_replay() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    let requests = [request("cache:a"), request("cache:b"), request("cache:c")];
    for req in &requests {
        checked(assign(&mut control, req));
    }
    let owners = control.records.clone();
    for req in &requests[..2] {
        checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
        assert_pending_budget_matches_records(&control);
    }
    let before = control.neuron.records.clone();
    let bytes = owned_journal_bytes(&mut control);
    control.journal_bytes =
        super::super::super::MAX_JOURNAL_BYTES - control.neuron.pending_receipt_bytes();
    assert_eq!(
        control.begin_neuron_feature(/*now_ms*/ 10, requests[2].clone(), runtime()),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.neuron.records, before);
    assert_pending_budget_matches_records(&control);
    assert_eq!(owned_journal_bytes(&mut control), bytes);
    control.journal_bytes = bytes.len() as u64;
    checked(control.begin_neuron_feature(/*now_ms*/ 10, requests[2].clone(), runtime()));
    let before = control.neuron.records.clone();
    let bytes = owned_journal_bytes(&mut control);
    let mut unknown = observation(&requests[1]);
    unknown.status = NeuronFeatureTerminalStatusV1::Indeterminate;
    assert_eq!(
        control.record_neuron_feature_observation(&requests[1], runtime(), unknown),
        Err(Error::TerminalObservationMissing)
    );
    assert_eq!(control.neuron.records, before);
    assert_pending_budget_matches_records(&control);
    assert_eq!(owned_journal_bytes(&mut control), bytes);
    let receipt = checked(control.record_neuron_feature_observation(
        &requests[0],
        runtime(),
        observation(&requests[0]),
    ));
    assert_pending_budget_matches_records(&control);
    for req in &requests[1..] {
        assert_eq!(
            control.neuron.records.get(req.request_id.as_str()),
            before.get(req.request_id.as_str())
        );
    }
    let expected = control.neuron.records.clone();
    let bytes = owned_journal_bytes(&mut control);
    assert_eq!(
        checked(control.record_neuron_feature_observation(
            &requests[0],
            runtime(),
            observation(&requests[0]),
        )),
        receipt
    );
    let mut conflict = observation(&requests[0]);
    conflict.latency_micros += 1;
    assert_eq!(
        control.record_neuron_feature_observation(&requests[0], runtime(), conflict),
        Err(Error::Conflict)
    );
    assert_eq!(control.neuron.records, expected);
    assert_pending_budget_matches_records(&control);
    assert_eq!(owned_journal_bytes(&mut control), bytes);
    assert_eq!(control.records, owners);
    drop(control);
    let mut reopened = fixture.open();
    assert_eq!(reopened.neuron.records, expected);
    assert_eq!(reopened.records, owners);
    assert_pending_budget_matches_records(&reopened);
    assert_eq!(owned_journal_bytes(&mut reopened), bytes);
}

#[cfg(unix)]
#[test]
fn failed_observation_keeps_all_pending_budgets_until_reopen() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    let requests = [request("write:a"), request("write:b")];
    for req in &requests {
        checked(assign(&mut control, req));
        checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    }
    let before = control.neuron.records.clone();
    let bytes = owned_journal_bytes(&mut control);
    control.file = checked(fs::File::open(&fixture.0));
    checked(control.file.try_lock());
    assert!(
        control
            .record_neuron_feature_observation(&requests[0], runtime(), observation(&requests[0]))
            .is_err()
    );
    assert_eq!(control.neuron.records, before);
    assert_pending_budget_matches_records(&control);
    assert_eq!(
        control.neuron_feature_record(&requests[1]),
        Err(Error::WriterUnavailable)
    );
    assert_eq!(owned_journal_bytes(&mut control), bytes);
    drop(control);
    let reopened = fixture.open();
    assert_eq!(reopened.neuron.records, before);
    assert_pending_budget_matches_records(&reopened);
}
