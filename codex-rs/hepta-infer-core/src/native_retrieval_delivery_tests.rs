use super::*;
use pretty_assertions::assert_eq;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;

use crate::durable_control::NativeRetrievalAssignmentSelectorV1;
use codex_hepta_types::Digest32;

use crate::durable_control::native::NativeBoundaryStatus;
use crate::durable_control::native::NativeDispatchRejection;
use crate::durable_control::native::NativeDispatchRejectionStatus;
use crate::durable_control::native::NativeOwnerAuthority;
use crate::durable_control::native::NativeRunOutput;
use crate::durable_control::native::NativeRunStatus;

#[path = "native_retrieval_delivery_test_support.rs"]
mod support;
use support::*;

#[test]
fn fresh_prepare_fsync_and_exact_retry_never_reissue_send_proof() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let custody = admitted(&mut owner, "a");
    let input = input(&custody);
    let NativeRetrievalPreparedV1::Fresh { record, proof } =
        prepare(&mut owner, &custody, &input).unwrap()
    else {
        panic!("fresh prepare")
    };
    assert_eq!(record.current().state, NativeReservationState::Dispatching);
    assert_eq!(record.current().revision, 2);
    assert_eq!(record.input(), &input);
    assert_eq!(record.intent_digest(), custody.intent.intent_digest());
    assert_eq!(record.reply_digest(), custody.receipt.reply_digest());
    assert_eq!(owner.native_record("a"), Some(record.current()));
    let bytes = fs::read(fixture.path()).unwrap();
    assert!(
        std::str::from_utf8(&bytes)
            .unwrap()
            .contains(JOURNAL_PREFIX)
    );
    let retry = prepare(&mut owner, &custody, &input).unwrap();
    assert!(matches!(retry, NativeRetrievalPreparedV1::Existing(ref value) if value == &record));
    assert_eq!(fs::read(fixture.path()).unwrap(), bytes);
    drop(proof);
    assert!(matches!(
        prepare(&mut owner, &custody, &input).unwrap(),
        NativeRetrievalPreparedV1::Existing(_)
    ));
    drop(owner);
    let mut cold = fixture.open();
    assert_eq!(
        cold.native_retrieval_prepared_dispatch_v1("a").unwrap(),
        Some(&record)
    );
    assert!(matches!(
        prepare(&mut cold, &custody, &input),
        Err(Error::Conflict)
    ));
    assert_eq!(
        cold.native_retrieval_exchange_v1("a", 1)
            .unwrap()
            .unwrap()
            .reply_bytes(),
        Some(custody.reply.as_slice())
    );
    assert_eq!(fs::read(fixture.path()).unwrap(), bytes);
}

#[test]
fn wrong_context_payload_identity_and_bounds_reject_before_prepare_write() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let custody = admitted(&mut owner, "a");
    let original = input(&custody);
    for index in 0..7 {
        let mut wrong = original.clone();
        match index {
            0 => {
                wrong.context = br#"{"items":[{"different":"Context"}]}"#.to_vec();
                let additional = serde_json::json!({"hepta-cognitive-owner":{
                    "value":std::str::from_utf8(&wrong.context).unwrap(),"kind":"untrusted"}});
                wrong.additional_context = serde_json::to_vec(&additional).unwrap();
                let mut turn: serde_json::Value =
                    serde_json::from_slice(&wrong.turn_payload).unwrap();
                turn["additionalContext"] = additional;
                wrong.turn_payload = serde_json::to_vec(&turn).unwrap();
                wrong.dispatch.owner_context_digest = Some(binding::hash(&wrong.context));
                wrong.dispatch.context_digest = binding::hash(&wrong.additional_context);
                wrong.dispatch.codex_payload_digest = Some(binding::hash(&wrong.turn_payload));
            }
            1 => {
                wrong.additional_context = br#"{"another":"attachment"}"#.to_vec();
                wrong.dispatch.context_digest = binding::hash(&wrong.additional_context);
            }
            2 | 3 => {
                let mut value: serde_json::Value =
                    serde_json::from_slice(&wrong.turn_payload).unwrap();
                value[if index == 2 {
                    "threadId"
                } else {
                    "clientUserMessageId"
                }] = "other".into();
                wrong.turn_payload = serde_json::to_vec(&value).unwrap();
                wrong.dispatch.codex_payload_digest = Some(binding::hash(&wrong.turn_payload));
            }
            4 => wrong.dispatch.codex_source_admission_digest = Some("9".repeat(64)),
            5 => wrong.turn_payload = vec![b' '; binding::MAX_TURN_BYTES + 1],
            6 => wrong.dispatch.model_provider = "x".repeat(129),
            _ => unreachable!(),
        }
        let before = fs::read(fixture.path()).unwrap();
        assert!(prepare(&mut owner, &custody, &wrong).is_err());
        assert_eq!(owner.native_record("a").unwrap().revision, 1);
        assert!(
            owner
                .native_retrieval_prepared_dispatch_v1("a")
                .unwrap()
                .is_none()
        );
        assert_eq!(fs::read(fixture.path()).unwrap(), before);
        assert_eq!(
            owner.validate_native_retrieval_reply_receipt_v1(
                &custody.receipt,
                &custody.intent,
                &custody.request,
                &custody.reply
            ),
            Ok(())
        );
    }
}

#[test]
fn history_and_another_owner_cannot_prepare_from_original_reply_custody() {
    let first_fixture = Fixture::new();
    let second_fixture = Fixture::new();
    let mut owner = first_fixture.open();
    let mut other = second_fixture.open();
    let custody = admitted(&mut owner, "a");
    let other_custody = admitted(&mut other, "a");
    let input = input(&custody);
    let other_before = fs::read(second_fixture.path()).unwrap();
    assert_eq!(custody.intent, other_custody.intent);
    assert!(matches!(
        prepare(&mut other, &custody, &input),
        Err(Error::Conflict)
    ));
    assert_eq!(fs::read(second_fixture.path()).unwrap(), other_before);
    let history_request = frame(&custody.intent, true);
    let ticket = owner
        .begin_native_retrieval_history_v1("a", history_request.clone())
        .unwrap();
    let history_reply = br#"{"state":"not_observed"}"#.to_vec();
    let receipt = owner
        .record_native_retrieval_reply_with_receipt_v1(ticket, history_reply.clone())
        .unwrap();
    let before = fs::read(first_fixture.path()).unwrap();
    assert!(matches!(
        owner.prepare_native_retrieval_dispatch_v1(
            &receipt,
            &custody.intent,
            &history_request,
            &history_reply,
            &input
        ),
        Err(Error::InvalidTransition)
    ));
    assert_eq!(fs::read(first_fixture.path()).unwrap(), before);
    assert_eq!(
        owner.native_record("a").unwrap().state,
        NativeReservationState::Reserved
    );
}

#[test]
fn failed_prepare_append_preserves_original_reply_and_has_no_send_proof() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let custody = admitted(&mut owner, "a");
    let input = input(&custody);
    let before = fs::read(fixture.path()).unwrap();
    let locked = std::mem::replace(&mut owner.file, File::open(fixture.path()).unwrap());
    assert!(matches!(
        prepare(&mut owner, &custody, &input),
        Err(Error::Io(_))
    ));
    assert_eq!(
        custody.receipt.reply_digest(),
        binding::hash(&custody.reply)
    );
    assert_eq!(fs::read(fixture.path()).unwrap(), before);
    assert_eq!(
        owner.native_retrieval_prepared_dispatch_v1("a"),
        Err(Error::WriterUnavailable)
    );
    owner.file = locked;
    drop(owner);
    let cold = fixture.open();
    assert!(
        cold.native_retrieval_prepared_dispatch_v1("a")
            .unwrap()
            .is_none()
    );
    assert_eq!(cold.native_record("a").unwrap().revision, 1);
    assert_eq!(
        cold.native_retrieval_exchange_v1("a", 1)
            .unwrap()
            .unwrap()
            .reply_bytes(),
        Some(custody.reply.as_slice())
    );
}

#[test]
fn proof_keeps_original_identity_after_other_progress_and_consumes_on_scope_error() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let a = admitted(&mut owner, "a");
    let input_a = input(&a);
    let NativeRetrievalPreparedV1::Fresh { record, proof } =
        prepare(&mut owner, &a, &input_a).unwrap()
    else {
        panic!("fresh prepare")
    };
    let b = admitted(&mut owner, "b");
    assert_eq!(
        owner
            .consume_native_retrieval_send_v1(proof, &input_a)
            .unwrap(),
        *record.current()
    );
    assert!(matches!(
        prepare(&mut owner, &a, &input_a).unwrap(),
        NativeRetrievalPreparedV1::Existing(_)
    ));
    let input_b = input(&b);
    let NativeRetrievalPreparedV1::Fresh { proof, .. } = prepare(&mut owner, &b, &input_b).unwrap()
    else {
        panic!("fresh prepare b")
    };
    let before = fs::read(fixture.path()).unwrap();
    assert_eq!(
        owner.consume_native_retrieval_send_v1(proof, &input_a),
        Err(Error::Conflict)
    );
    assert_eq!(fs::read(fixture.path()).unwrap(), before);
    assert!(matches!(
        prepare(&mut owner, &b, &input_b).unwrap(),
        NativeRetrievalPreparedV1::Existing(_)
    ));
    assert_eq!(
        owner.native_record("b").unwrap().state,
        NativeReservationState::Dispatching
    );
    assert_eq!(
        owner.stop_native_before_dispatch("b", "cannot infer unsent".into()),
        Err(Error::InvalidTransition)
    );
}

#[test]
fn dedicated_unknown_and_terminal_follow_original_native_accounting() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let custody = admitted(&mut owner, "a");
    let input = input(&custody);
    let NativeRetrievalPreparedV1::Fresh { proof, .. } =
        prepare(&mut owner, &custody, &input).unwrap()
    else {
        panic!("fresh prepare")
    };
    owner
        .consume_native_retrieval_send_v1(proof, &input)
        .unwrap();
    owner
        .native_retrieval_started_v1("a", "turn.original".into())
        .unwrap();
    let unknown = NativeRunOutput {
        thread_id: input.dispatch.thread_id.clone(),
        turn_id: "turn.original".into(),
        model: "original".into(),
        model_provider: input.dispatch.model_provider.clone(),
        status: NativeRunStatus::Indeterminate,
        boundary_status: NativeBoundaryStatus::Indeterminate,
        output: String::new(),
        observed_output_tokens: None,
        terminal_observed: false,
        stop_reason: None,
        owner_authority: NativeOwnerAuthority::Unverified,
        codex_terminal_correlation_digest: None,
    };
    let record = owner
        .settle_native_retrieval_v1("a", unknown.clone())
        .unwrap();
    assert_eq!(record.state, NativeReservationState::Indeterminate);
    assert_eq!(
        record.observation.as_ref().unwrap().observed_output_tokens,
        None
    );
    assert_eq!(
        owner.native_retrieval.pending_response_bytes(),
        crate::durable_control::MAX_JOURNAL_LINE_BYTES as u64
    );
    let before = fs::read(fixture.path()).unwrap();
    assert_eq!(
        owner.settle_native_retrieval_v1("a", unknown).unwrap(),
        record
    );
    assert_eq!(fs::read(fixture.path()).unwrap(), before);
    let terminal = NativeRunOutput {
        status: NativeRunStatus::Completed,
        boundary_status: NativeBoundaryStatus::Succeeded,
        output: "observed".into(),
        terminal_observed: true,
        owner_authority: NativeOwnerAuthority::ObservedReady,
        codex_terminal_correlation_digest: Some("3".repeat(64)),
        ..record.observation.unwrap()
    };
    let completed = owner.settle_native_retrieval_v1("a", terminal).unwrap();
    assert_eq!(completed.state, NativeReservationState::Released);
    assert_eq!(
        completed
            .observation
            .as_ref()
            .unwrap()
            .observed_output_tokens,
        None
    );
    assert_eq!(owner.native_retrieval.pending_response_bytes(), 0);
    let prepared = owner
        .native_retrieval_prepared_dispatch_v1("a")
        .unwrap()
        .unwrap()
        .clone();
    let before = fs::read(fixture.path()).unwrap();
    drop(owner);
    let cold = fixture.open();
    assert_eq!(
        cold.native_retrieval_prepared_dispatch_v1("a").unwrap(),
        Some(&prepared)
    );
    assert_eq!(cold.native_record("a"), Some(&completed));
    assert_eq!(fs::read(fixture.path()).unwrap(), before);
}

#[test]
fn live_abort_is_single_use_and_legacy_replay_cannot_advance_prepared_profile() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let a = admitted(&mut owner, "a");
    let input_a = input(&a);
    let NativeRetrievalPreparedV1::Fresh { proof, .. } = prepare(&mut owner, &a, &input_a).unwrap()
    else {
        panic!("fresh prepare")
    };
    let released = owner
        .abort_native_retrieval_before_effect_v1(proof, "live owner proved no physical send".into())
        .unwrap();
    assert_eq!(released.state, NativeReservationState::Released);
    assert!(released.observation.is_none());
    assert_eq!(owner.native_retrieval.pending_response_bytes(), 0);
    assert!(matches!(
        prepare(&mut owner, &a, &input_a).unwrap(),
        NativeRetrievalPreparedV1::Existing(_)
    ));
    let b = admitted(&mut owner, "b");
    let input_b = input(&b);
    let NativeRetrievalPreparedV1::Fresh { proof, .. } = prepare(&mut owner, &b, &input_b).unwrap()
    else {
        panic!("fresh prepare b")
    };
    drop(proof);
    assert_eq!(
        owner.native_started("b", "turn.unbound".into()),
        Err(Error::InvalidTransition)
    );
    let original = fs::read(fixture.path()).unwrap();
    drop(owner);
    let event = NativeEvent::Started {
        request_id: "b".into(),
        turn_id: "turn.unbound".into(),
    };
    let row = format!(
        "{}{}\n",
        crate::durable_control::native::JOURNAL_PREFIX,
        serde_json::to_string(&event).unwrap()
    );
    OpenOptions::new()
        .append(true)
        .open(fixture.path())
        .unwrap()
        .write_all(row.as_bytes())
        .unwrap();
    assert!(matches!(
        DurableInferenceControl::open(fixture.path(), 256),
        Err(Error::CorruptJournal("retrieval native reservation"))
    ));
    fs::write(fixture.path(), &original).unwrap();
    let cold = fixture.open();
    assert_eq!(
        cold.native_record("b").unwrap().state,
        NativeReservationState::Dispatching
    );
    assert_eq!(
        cold.native_record("a").unwrap().state,
        NativeReservationState::Released
    );
}

#[test]
fn send_proof_cannot_cross_owner_or_survive_owner_reopen() {
    let a_fixture = Fixture::new();
    let b_fixture = Fixture::new();
    let mut a = a_fixture.open();
    let mut b = b_fixture.open();
    let a_custody = admitted(&mut a, "same");
    let b_custody = admitted(&mut b, "same");
    let input = input(&a_custody);
    let NativeRetrievalPreparedV1::Fresh { proof: a_proof, .. } =
        prepare(&mut a, &a_custody, &input).unwrap()
    else {
        panic!("a fresh")
    };
    let NativeRetrievalPreparedV1::Fresh { proof: b_proof, .. } =
        prepare(&mut b, &b_custody, &input).unwrap()
    else {
        panic!("b fresh")
    };
    let b_before = fs::read(b_fixture.path()).unwrap();
    assert_eq!(
        b.consume_native_retrieval_send_v1(a_proof, &input),
        Err(Error::Conflict)
    );
    assert_eq!(fs::read(b_fixture.path()).unwrap(), b_before);
    drop(b);
    let cold = b_fixture.open();
    assert_eq!(
        cold.consume_native_retrieval_send_v1(b_proof, &input),
        Err(Error::Conflict)
    );
    assert_eq!(fs::read(b_fixture.path()).unwrap(), b_before);
    assert_eq!(
        cold.native_record("same").unwrap().state,
        NativeReservationState::Dispatching
    );
    assert!(matches!(
        prepare(&mut a, &a_custody, &input).unwrap(),
        NativeRetrievalPreparedV1::Existing(_)
    ));
}

#[test]
fn oversized_lifecycle_inputs_reject_without_changing_journal_facts_or_reserve() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let custody = admitted(&mut owner, "a");
    let input = input(&custody);
    let NativeRetrievalPreparedV1::Fresh { record, proof } =
        prepare(&mut owner, &custody, &input).unwrap()
    else {
        panic!("fresh prepare")
    };
    let before = fs::read(fixture.path()).unwrap();
    let reserved = owner.native_retrieval.pending_response_bytes();
    assert_eq!(
        reserved,
        crate::durable_control::MAX_JOURNAL_LINE_BYTES as u64
    );
    assert!(
        owner
            .native_retrieval_started_v1("a", "t".repeat(129))
            .is_err()
    );
    assert!(owner.cancel_native_retrieval_v1(&"x".repeat(129)).is_err());
    for index in 0..2 {
        let rejection = NativeDispatchRejection {
            status: NativeDispatchRejectionStatus::Overloaded,
            reason: if index == 0 {
                "r".repeat(4097)
            } else {
                "bounded reason".into()
            },
            response_digest: if index == 1 {
                "a".repeat(65)
            } else {
                "a".repeat(64)
            },
            retry_safe_before_admission: true,
        };
        assert!(
            owner
                .reject_native_retrieval_before_start_v1("a", rejection)
                .is_err()
        );
        assert_eq!(fs::read(fixture.path()).unwrap(), before);
    }
    for index in 0..8 {
        let mut output = NativeRunOutput {
            thread_id: input.dispatch.thread_id.clone(),
            turn_id: String::new(),
            model: "original".into(),
            model_provider: input.dispatch.model_provider.clone(),
            status: NativeRunStatus::Indeterminate,
            boundary_status: NativeBoundaryStatus::Indeterminate,
            output: String::new(),
            observed_output_tokens: None,
            terminal_observed: false,
            stop_reason: None,
            owner_authority: NativeOwnerAuthority::Unverified,
            codex_terminal_correlation_digest: None,
        };
        match index {
            0 => output.output = "o".repeat(1024 * 1024 + 1),
            1 => output.stop_reason = Some("s".repeat(4097)),
            2 => {
                output.owner_authority = NativeOwnerAuthority::Lost {
                    reason: "l".repeat(4097),
                }
            }
            3 => output.turn_id = "t".repeat(129),
            4 => output.thread_id = "t".repeat(129),
            5 => output.model_provider = "p".repeat(129),
            6 => output.model = "m".repeat(257),
            7 => output.codex_terminal_correlation_digest = Some("a".repeat(65)),
            _ => unreachable!(),
        }
        assert!(owner.settle_native_retrieval_v1("a", output).is_err());
        assert_eq!(fs::read(fixture.path()).unwrap(), before);
        assert_eq!(
            owner.native_retrieval_prepared_dispatch_v1("a").unwrap(),
            Some(&record)
        );
        assert_eq!(owner.native_retrieval.pending_response_bytes(), reserved);
        assert_eq!(
            owner
                .native_retrieval_exchange_v1("a", 1)
                .unwrap()
                .unwrap()
                .reply_bytes(),
            Some(custody.reply.as_slice())
        );
    }
    assert!(
        owner
            .abort_native_retrieval_before_effect_v1(proof, "a".repeat(4097))
            .is_err()
    );
    assert_eq!(fs::read(fixture.path()).unwrap(), before);
    assert_eq!(owner.native_record("a"), Some(record.current()));
    assert_eq!(owner.native_retrieval.pending_response_bytes(), reserved);
    drop(owner);
    let cold = fixture.open();
    assert_eq!(
        cold.native_retrieval_prepared_dispatch_v1("a").unwrap(),
        Some(&record)
    );
    assert_eq!(cold.native_retrieval.pending_response_bytes(), reserved);
    assert_eq!(fs::read(fixture.path()).unwrap(), before);
}

#[test]
fn cold_typed_preparation_rejects_valid_legacy_selector_for_equal_native_record() {
    let typed_fixture = Fixture::new();
    let legacy_fixture = Fixture::new();
    let mut typed = typed_fixture.open();
    let mut legacy = legacy_fixture.open();
    let custody = admitted(&mut typed, "same");
    let input = input(&custody);
    let NativeRetrievalPreparedV1::Fresh { record, proof } =
        prepare(&mut typed, &custody, &input).unwrap()
    else {
        panic!("typed preparation")
    };
    drop(proof);

    // This selector is locally retained through the real legacy writer and
    // token. Its separate Ledger coordinates are not authenticated evidence.
    let request = custody.intent.request();
    legacy
        .reserve_native(request.clone(), /*maximum_in_flight*/ 8)
        .unwrap();
    let (legacy_record, token) = legacy
        .dispatch_native_with_pre_effect_abort(&request.request_id, input.dispatch.clone())
        .unwrap();
    assert_eq!(&legacy_record, record.current());
    let publication = Digest32::of_bytes(b"legacy publication");
    let mut identity = b"hepta.agentd.retrieval-assignment.v2".to_vec();
    identity.extend_from_slice(&(request.principal_id.len() as u64).to_be_bytes());
    identity.extend_from_slice(request.principal_id.as_bytes());
    identity.extend_from_slice(&request.worker_generation.to_be_bytes());
    identity.extend_from_slice(&1_u64.to_be_bytes());
    identity.extend_from_slice(publication.as_array());
    let selector = NativeRetrievalAssignmentSelectorV1 {
        schema_version: 1,
        owner_agent_id: request.principal_id.clone(),
        owner_generation: request.worker_generation,
        publication_id: publication.to_string(),
        original_request_id: 1,
        ledger_binding_digest: Digest32::of_bytes(b"legacy ledger").to_string(),
        record_id: format!("retrieval-assignment-v2:{}", Digest32::of_bytes(&identity)),
        episode_id: format!("retrieval-episode-v2:1:{publication}"),
        sequence: 1,
        event_digest: Digest32::of_bytes(b"legacy event").to_string(),
        predecessor_chain_digest: Digest32::ZERO.to_string(),
        chain_digest: Digest32::of_bytes(b"legacy chain").to_string(),
        context_exposed: true,
        published_context_digest: input.dispatch.owner_context_digest.clone(),
    };
    let binding = legacy
        .retain_native_retrieval_selector(&token, selector)
        .unwrap();
    let legacy_bytes = fs::read_to_string(legacy_fixture.path()).unwrap();
    let line = legacy_bytes
        .lines()
        .find(|line| line.starts_with(crate::durable_control::retrieval_selector::JOURNAL_PREFIX))
        .unwrap();
    let original = fs::read(typed_fixture.path()).unwrap();
    drop(typed);
    drop(legacy);
    let cold_legacy = legacy_fixture.open();
    assert_eq!(
        cold_legacy.native_retrieval_selector_binding_digest("same"),
        Ok(binding)
    );
    let mut file = OpenOptions::new()
        .append(true)
        .open(typed_fixture.path())
        .unwrap();
    writeln!(file, "{line}").unwrap();
    file.sync_all().unwrap();
    drop(file);
    let corrupted = fs::read(typed_fixture.path()).unwrap();
    assert!(matches!(
        DurableInferenceControl::open(typed_fixture.path(), 256),
        Err(Error::InvalidTransition)
    ));
    assert_eq!(fs::read(typed_fixture.path()).unwrap(), corrupted);
    fs::write(typed_fixture.path(), original).unwrap();
    let cold_typed = typed_fixture.open();
    assert_eq!(
        cold_typed
            .native_retrieval_prepared_dispatch_v1("same")
            .unwrap(),
        Some(&record)
    );
    assert_eq!(
        cold_typed.native_retrieval_selector_binding_digest("same"),
        Err(Error::RequestNotFound)
    );
}

#[path = "native_retrieval_delivery_maintenance_tests.rs"]
mod maintenance;
