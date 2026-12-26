use super::super::super::Assignment;
use super::super::super::InferenceRequest;
use super::super::super::Reservation;
use super::super::super::TerminalObservation;
use super::super::super::feature::NeuronFeatureDispatchV1;
use super::Fixture;
use super::assign;
use super::checked;
use super::d;
use super::observation;
use super::owned_journal_bytes as held_bytes;
use super::request;
use super::runtime;
use super::*;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::fs;

fn legacy_dispatch(request: &NeuronFeatureRequestV1) -> NeuronFeatureDispatchV1 {
    NeuronFeatureDispatchV1 {
        request: request.clone(),
        runtime_tuple: runtime(),
        worker_id: checked(StableId::new("worker")),
        control_revision: 3,
        resource_grant_digest: d("grant"),
        authority_epoch: 1,
        admitted_at_ms: 10,
    }
}

fn assign_legacy(control: &mut DurableInferenceControl, request: &NeuronFeatureRequestV1) {
    let mut bytes = b"hepta.infer-worker.neuron-feature-request.v1".to_vec();
    bytes.extend_from_slice(runtime().model_manifest_digest.to_string().as_bytes());
    for digest in [
        request.encoder_digest,
        request.head_digest,
        request.weights_digest,
        request.input_digest,
    ] {
        bytes.extend_from_slice(digest.to_string().as_bytes());
    }
    bytes.extend_from_slice(&(request.feature_vector_q24.len() as u64).to_be_bytes());
    for value in &request.feature_vector_q24 {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes.extend_from_slice(&(request.expected_output_width as u64).to_be_bytes());
    let id = request.request_id.as_str();
    let submitted = checked(control.submit(
        /*now_ms*/ 10,
        InferenceRequest {
            request_id: id.into(),
            principal_id: "principal".into(),
            model_digest: runtime().model_manifest_digest.to_string(),
            payload_digest: codex_hepta_types::Digest32::of_bytes(&bytes).to_string(),
            maximum_tokens: 1,
            deadline_ms: 100,
            semantic_digest: d(id).to_string(),
        },
    ));
    let reserved = checked(control.reserve(
        /*now_ms*/ 10,
        id,
        submitted.revision,
        Reservation {
            reservation_id: format!("reservation:{id}"),
            quota_units: 1,
            maximum_tokens: 1,
            authority_epoch: 1,
            valid_until_ms: 100,
        },
    ));
    checked(control.assign(
        id,
        reserved.revision,
        Assignment {
            worker_id: "worker".into(),
            worker_generation: request.generation.get(),
            assignment_digest: d("assignment").to_string(),
        },
    ));
}

#[test]
fn dispatch_and_request_profiles_reopen_and_compact_with_both_pending_budgets() {
    let fixture = Fixture::new();
    let legacy = request("dispatch-profile");
    let complete = request("request-profile");
    let mut control = fixture.open();
    checked(control.append(&"\n".repeat(8192)));
    assign_legacy(&mut control, &legacy);
    checked(assign(&mut control, &complete));
    let owners = control.records.clone();
    checked(control.begin_neuron_feature_dispatch(legacy_dispatch(&legacy)));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, complete.clone(), runtime()));
    assert_eq!(
        control.features.pending_response_bytes() + control.neuron.pending_receipt_bytes(),
        (32 + 64) * 1024
    );
    let pending = control.journal_capacity_status().reserved_headroom_bytes;
    let before = held_bytes(&mut control);
    drop(control);

    let mut control = fixture.open();
    assert_eq!(control.records, owners);
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        pending
    );
    assert!(checked(control.neuron_feature_dispatch_record(&legacy)).is_some());
    assert!(checked(control.neuron_feature_request_record(&complete)).is_some());
    assert_eq!(held_bytes(&mut control), before);
    let compaction = checked(control.compact_journal());
    assert!(compaction.after_bytes < compaction.before_bytes);
    assert_eq!(compaction.reserved_headroom_bytes, pending);
    let legacy_receipt = checked(build_neuron_feature_receipt_v1(
        &legacy,
        runtime(),
        observation(&legacy),
    ));
    checked(control.record_neuron_feature_receipt(
        &legacy,
        /*expected_control_revision*/ 3,
        &legacy_receipt,
    ));
    assert_eq!(
        control.features.pending_response_bytes() + control.neuron.pending_receipt_bytes(),
        64 * 1024
    );
    let complete_receipt = checked(control.record_neuron_feature_observation(
        &complete,
        runtime(),
        observation(&complete),
    ));
    assert_eq!(
        control.features.pending_response_bytes() + control.neuron.pending_receipt_bytes(),
        0
    );
    assert_eq!(control.records, owners);
    drop(control);

    let control = fixture.open();
    assert_eq!(
        checked(control.neuron_feature_dispatch_record(&legacy))
            .expect("retained dispatch record")
            .receipt,
        Some(legacy_receipt)
    );
    assert_eq!(
        checked(control.neuron_feature_request_record(&complete))
            .expect("retained request record")
            .receipt,
        Some(complete_receipt)
    );
    assert_eq!(control.records, owners);
}

#[test]
fn cross_profile_readback_and_begin_reject_the_existing_request_identity_without_append() {
    let fixture = Fixture::new();
    let legacy = request("legacy-identity");
    let complete = request("complete-identity");
    let mut control = fixture.open();
    assign_legacy(&mut control, &legacy);
    checked(assign(&mut control, &complete));
    checked(control.begin_neuron_feature_dispatch(legacy_dispatch(&legacy)));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, complete.clone(), runtime()));
    let before = held_bytes(&mut control);
    assert_eq!(
        control.neuron_feature_request_record(&legacy),
        Err(Error::Conflict)
    );
    assert_eq!(
        control.neuron_feature_dispatch_record(&complete),
        Err(Error::Conflict)
    );
    assert_eq!(
        control.begin_neuron_feature(/*now_ms*/ 10, legacy.clone(), runtime()),
        Err(Error::Conflict)
    );
    assert_eq!(
        control.begin_neuron_feature_dispatch(legacy_dispatch(&complete)),
        Err(Error::Conflict)
    );
    assert_eq!(held_bytes(&mut control), before);
}

#[test]
fn request_profile_replay_and_compaction_preserve_its_own_frame_size_limit() {
    let fixture = Fixture::new();
    let req = request("complete-frame");
    let mut control = fixture.open();
    checked(control.append(&"\n".repeat(8192)));
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    // Native-only maintenance refuses the independent dispatch profile.
    // The canonical request is appended first and keeps its 64 KiB frame contract.
    let dispatch = request("dispatch-frame-guard");
    assign_legacy(&mut control, &dispatch);
    checked(control.begin_neuron_feature_dispatch(legacy_dispatch(&dispatch)));
    let pending = checked(control.neuron_feature_request_record(&req)).cloned();
    let before_native_maintenance = held_bytes(&mut control);
    assert_eq!(
        control.compact_native_journal(),
        Err(Error::InvalidTransition)
    );
    assert_eq!(held_bytes(&mut control), before_native_maintenance);
    assert_eq!(
        checked(control.neuron_feature_request_record(&req)).cloned(),
        pending
    );
    checked(control.compact_journal());
    drop(control);
    // JSON whitespace is part of an existing valid frame, not a new schema.
    // This retained request profile allows 64 KiB while dispatch frames retain 32 KiB.
    let original = checked(fs::read_to_string(&fixture.0));
    let first_feature = original
        .lines()
        .find_map(|line| line.strip_prefix(JOURNAL_PREFIX))
        .expect("first retained feature frame");
    let first_feature: serde_json::Value = checked(serde_json::from_str(first_feature));
    assert_eq!(
        first_feature["frozen"]["request_id"].as_str(),
        Some(req.request_id.as_str())
    );
    let padded = original.replacen(
        JOURNAL_PREFIX,
        &format!("{JOURNAL_PREFIX}{}", " ".repeat(32 * 1024)),
        1,
    );
    checked(fs::write(&fixture.0, &padded));
    let control = fixture.open();
    assert_eq!(
        checked(control.neuron_feature_request_record(&req)).cloned(),
        pending
    );
    drop(control);
    let too_large = original.replacen(
        JOURNAL_PREFIX,
        &format!("{JOURNAL_PREFIX}{}", " ".repeat(MAX_EVENT_BYTES)),
        1,
    );
    checked(fs::write(&fixture.0, too_large));
    assert!(matches!(
        DurableInferenceControl::open(&fixture.0, /*capacity*/ 2048),
        Err(Error::CapacityExceeded)
    ));
}

#[test]
fn complete_receipt_binds_existing_ordinary_settlement_and_survives_reopen() {
    let fixture = Fixture::new();
    let req = request("complete-settlement");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    let receipt =
        checked(control.record_neuron_feature_observation(&req, runtime(), observation(&req)));
    let mut terminal = TerminalObservation {
        request_id: req.request_id.to_string(),
        reservation_id: format!("reservation:{}", req.request_id),
        worker_id: "worker".into(),
        worker_generation: 1,
        model_digest: runtime().model_manifest_digest.to_string(),
        payload_digest: checked(neuron_feature_request_digest_v1(&req)).to_string(),
        terminal_observed: true,
        terminal_status: Some(RequestState::Completed),
        output_digest: Some(d("different-output").to_string()),
        consumed_tokens: 1,
        usage_units: 1,
    };
    let before = held_bytes(&mut control);
    assert_eq!(
        control.settle(
            req.request_id.as_str(),
            /*expected_revision*/ 3,
            d("settlement").to_string(),
            terminal.clone(),
        ),
        Err(Error::Conflict)
    );
    assert_eq!(held_bytes(&mut control), before);
    terminal.output_digest = Some(receipt.output_digest.to_string());
    checked(control.settle(
        req.request_id.as_str(),
        /*expected_revision*/ 3,
        d("settlement").to_string(),
        terminal,
    ));
    drop(control);
    let control = fixture.open();
    assert_eq!(
        checked(control.neuron_feature_request_record(&req))
            .expect("retained completed request")
            .receipt,
        Some(receipt)
    );
    assert_eq!(
        control
            .get(req.request_id.as_str())
            .expect("ordinary owner")
            .state,
        RequestState::Completed
    );
}

#[test]
fn profile_frame_budgets_count_crlf_bytes_before_normalization() {
    for (label, maximum, dispatch_profile) in [
        ("canonical-crlf", 64 * 1024, false),
        ("dispatch-crlf", 32 * 1024, true),
    ] {
        let fixture = Fixture::new();
        let req = request(label);
        let mut control = fixture.open();
        if dispatch_profile {
            assign_legacy(&mut control, &req);
            checked(control.begin_neuron_feature_dispatch(legacy_dispatch(&req)));
        } else {
            checked(assign(&mut control, &req));
            checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
        }
        let ordinary = control.records.clone();
        let canonical = control.neuron.records.clone();
        let dispatch = control.features.records.clone();
        drop(control);

        let original = checked(fs::read_to_string(&fixture.0));
        let start = original.find(JOURNAL_PREFIX).expect("actual feature frame");
        let end = start
            + original[start..]
                .find('\n')
                .expect("actual frame terminator");
        let frame = &original[start..end];
        let padding = maximum - frame.len() - 2;
        let at_limit = format!(
            "{}{frame}{}\r\n{}",
            &original[..start],
            " ".repeat(padding),
            &original[end + 1..],
        );
        assert_eq!(frame.len() + padding + 2, maximum);
        checked(fs::write(&fixture.0, &at_limit));
        let mut reopened = fixture.open();
        assert_eq!(reopened.records, ordinary);
        assert_eq!(reopened.neuron.records, canonical);
        assert_eq!(reopened.features.records, dispatch);
        assert_eq!(held_bytes(&mut reopened), at_limit.as_bytes());
        drop(reopened);

        let too_large = format!(
            "{}{frame}{} \r\n{}",
            &original[..start],
            " ".repeat(padding),
            &original[end + 1..],
        );
        assert_eq!(too_large.len(), at_limit.len() + 1);
        checked(fs::write(&fixture.0, &too_large));
        assert!(matches!(
            DurableInferenceControl::open(&fixture.0, /*capacity*/ 2048),
            Err(Error::CapacityExceeded)
        ));
        assert_eq!(checked(fs::read(&fixture.0)), too_large.as_bytes());
    }
}
