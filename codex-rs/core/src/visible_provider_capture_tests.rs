//! Authored state-machine controls. The transport tests separately exercise the
//! real UserInput record/emit caller, HTTP encoding, and provider terminal gate.
use super::*;
use codex_extension_api::ExtensionData;
use codex_extension_api::MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION;
use codex_extension_api::ModelProviderSha256Digest;
use codex_protocol::ResponseItemId;
use pretty_assertions::assert_eq;

fn submitted(text: &str) -> ResponseItem {
    serde_json::from_value(serde_json::json!({
        "type":"message","id":"msg_actual_user","role":"user",
        "content":[{"type":"input_text","text":text}]
    }))
    .unwrap()
}

fn request(text: &str) -> Vec<ResponseItem> {
    vec![
        serde_json::from_value(serde_json::json!({
            "type":"message","id":"msg_hidden","role":"user",
            "content":[{"type":"input_text","text":"hidden-runtime-context"}]
        }))
        .unwrap(),
        submitted(text),
    ]
}

fn pending(
    owner: &VisibleProviderCaptureV1,
    request: &[ResponseItem],
    kind: ModelProviderRequestKind,
    ephemeral: bool,
) -> Option<Arc<PendingVisibleAttempt>> {
    let session = ExtensionData::new("session");
    let thread = ExtensionData::new("thread");
    let turn = ExtensionData::new("turn");
    let digest = ModelProviderSha256Digest::parse("1".repeat(/*n*/ 64)).unwrap();
    owner.admit(
        ModelProviderInvocationInput {
            schema_version: MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION,
            session_store: &session,
            thread_store: &thread,
            turn_store: &turn,
            attempt_id: "attempt",
            request_binding_id: "request",
            thread_id: "thread",
            turn_id: "turn",
            request_kind: kind,
            provider_id: "provider",
            provider_config_sha256: &digest,
            model: "model",
            transport: ModelProviderTransport::Http,
            endpoint_sha256: &digest,
            logical_request_sha256: &digest,
            wire_semantic_sha256: &digest,
            ephemeral_input_sha256: ephemeral.then_some(&digest),
            ephemeral_input_witness_sha256: ephemeral.then_some(&digest),
            previous_response_id_sha256: None,
            generate: true,
        },
        request,
    )
}

fn input(request: &[ResponseItem]) -> Vec<u8> {
    serde_json::to_vec(&serde_json::json!({"input":request,"instructions":"hidden-instructions"}))
        .unwrap()
}

fn final_item(text: &str) -> ResponseEvent {
    ResponseEvent::OutputItemDone(ResponseItem::Message {
        id: Some(ResponseItemId::from_server("item-1".to_owned())),
        role: "assistant".to_owned(),
        content: vec![ContentItem::OutputText {
            text: text.to_owned(),
        }],
        phase: Some(MessagePhase::FinalAnswer),
        internal_chat_message_metadata_passthrough: None,
    })
}

#[test]
fn private_submitted_source_excludes_hidden_user_role_and_stays_frozen() {
    let owner = VisibleProviderCaptureV1::new(/*capacity*/ 2).unwrap();
    let request = request("actual user text");
    assert!(
        pending(
            &owner,
            &request,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false
        )
        .is_none()
    );
    owner.record_submitted_input("thread", "turn", &request[1]);
    let capture = pending(
        &owner,
        &request,
        ModelProviderRequestKind::Turn,
        /*ephemeral*/ false,
    )
    .unwrap();
    owner.record_submitted_input("thread", "next-turn", &submitted("later input"));
    assert!(
        pending(
            &owner,
            &request,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false
        )
        .is_none()
    );
    let body = input(&request);
    capture.observe_body(&body);
    capture.observe_event(&final_item("actual final text"));
    assert_eq!(owner.completed_count(), 0);
    capture.complete("response-1", Some(true));
    let record = owner.take().unwrap();
    assert_eq!(record.user_text(), &["actual user text".to_owned()]);
    assert_eq!(record.final_text(), &["actual final text".to_owned()]);
    assert_eq!(record.input_request_item_id(), "msg_actual_user");
    assert_eq!(record.input_item_index(), 1);
    assert_eq!(
        record.encoded_body_sha256(),
        format!("{:x}", Sha256::digest(&body))
    );
    let historical = serde_json::to_string(record.as_ref()).unwrap();
    assert!(!historical.contains("hidden-runtime-context"));
    assert!(!historical.contains("hidden-instructions"));
    assert!(!historical.contains("later input"));
}

#[test]
fn source_and_wire_identity_ambiguity_or_reordering_refuse_capture() {
    let owner = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
    let original = request("submitted");
    owner.record_submitted_input("thread", "turn", &original[1]);
    let mut duplicate = original.clone();
    duplicate.push(original[1].clone());
    assert!(
        pending(
            &owner,
            &duplicate,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false
        )
        .is_none()
    );
    let mut equal_content = original.clone();
    equal_content[0] = submitted("submitted");
    equal_content[0].set_id(Some(ResponseItemId::from_server("msg_other".to_owned())));
    assert!(
        pending(
            &owner,
            &equal_content,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false
        )
        .is_none()
    );
    for case in 0..4 {
        let capture = pending(
            &owner,
            &original,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false,
        )
        .unwrap();
        let mut wire = original.clone();
        match case {
            0 => wire[1].set_id(/*new_id*/ None),
            1 => wire.swap(/*a*/ 0, /*b*/ 1),
            2 => wire.push(wire[1].clone()),
            _ => wire[1] = submitted("changed content"),
        }
        capture.observe_body(&input(&wire));
        capture.observe_event(&final_item("final"));
        capture.complete("response", Some(true));
        assert_eq!(owner.completed_count(), 0);
    }
    owner.record_submitted_input("other-thread", "turn", &original[1]);
    assert!(
        pending(
            &owner,
            &original,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false
        )
        .is_none()
    );
    owner.record_submitted_input(
        "thread",
        "turn",
        &submitted(&"x".repeat(MAX_TEXT_BYTES + 1)),
    );
    assert!(
        pending(
            &owner,
            &original,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false
        )
        .is_none()
    );
}

#[test]
fn missing_or_ambiguous_final_limits_and_abandonment_release_slots() {
    for case in 0..8 {
        let owner = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
        let request = request("bounded input");
        owner.record_submitted_input("thread", "turn", &request[1]);
        let capture = pending(
            &owner,
            &request,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false,
        )
        .unwrap();
        assert!(
            pending(
                &owner,
                &request,
                ModelProviderRequestKind::Turn,
                /*ephemeral*/ false
            )
            .is_none()
        );
        let body = if case == 0 {
            vec![b' '; MAX_ENCODED_BODY_BYTES + 1]
        } else {
            input(&request)
        };
        capture.observe_body(&body);
        match case {
            1 => {
                capture.observe_event(&final_item("first"));
                capture.observe_event(&final_item("second"));
            }
            2 => {
                capture.observe_event(&final_item("final"));
                capture.observe_event(&ResponseEvent::OutputTextDelta("late".to_owned()));
            }
            3 => capture.observe_event(&final_item(&"a".repeat(MAX_TEXT_BYTES + 1))),
            4 => {}
            5 => {
                let mut event = final_item("missing id");
                if let ResponseEvent::OutputItemDone(ResponseItem::Message { id, .. }) = &mut event
                {
                    *id = None;
                }
                capture.observe_event(&event);
                capture.observe_event(&final_item("later cannot repair ambiguity"));
            }
            6 => {
                capture.observe_body(&body);
                capture.observe_event(&final_item("duplicate body"));
            }
            _ => capture.observe_event(&final_item("final")),
        }
        capture.complete("response", Some(case != 7));
        assert_eq!(owner.completed_count(), 0, "case {case}");
        let abandoned = pending(
            &owner,
            &request,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false,
        )
        .unwrap();
        abandoned.observe_body(&input(&request));
        abandoned.observe_event(&final_item("done without terminal ACK"));
        drop(abandoned);
        assert_eq!(owner.completed_count(), 0);
        assert!(
            pending(
                &owner,
                &request,
                ModelProviderRequestKind::Turn,
                /*ephemeral*/ false
            )
            .is_some()
        );
    }
}

#[test]
fn nonturn_and_ephemeral_requests_never_acquire_material_slots() {
    let owner = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
    let request = request("submitted");
    owner.record_submitted_input("thread", "turn", &request[1]);
    for kind in [
        ModelProviderRequestKind::Memory,
        ModelProviderRequestKind::Prewarm,
        ModelProviderRequestKind::Compaction,
    ] {
        assert!(pending(&owner, &request, kind, /*ephemeral*/ false).is_none());
    }
    assert!(
        pending(
            &owner,
            &request,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ true
        )
        .is_none()
    );
    assert!(
        pending(
            &owner,
            &request,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false
        )
        .is_some()
    );
}

#[derive(Debug)]
struct RejectingObserver;
impl EncodedRequestBodyObserver for RejectingObserver {
    fn observe_encoded_body<'a>(&'a self, _body: &'a [u8]) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async { Err("original observer rejected".to_owned()) })
    }
}

#[tokio::test]
async fn existing_observer_rejection_is_preserved_without_capture() {
    let owner = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
    let request = request("submitted");
    owner.record_submitted_input("thread", "turn", &request[1]);
    let capture = pending(
        &owner,
        &request,
        ModelProviderRequestKind::Turn,
        /*ephemeral*/ false,
    )
    .unwrap();
    let observer = VisibleBodyObserver {
        previous: Some(Arc::new(RejectingObserver)),
        capture: Arc::clone(&capture),
    };
    assert_eq!(
        observer.observe_encoded_body(&input(&request)).await,
        Err("original observer rejected".to_owned())
    );
    capture.observe_event(&final_item("final"));
    capture.complete("response", Some(true));
    assert_eq!(owner.completed_count(), 0);
}

#[test]
fn completed_or_refused_pending_releases_payload_before_its_mapper_drops() {
    for case in 0..4 {
        let owner = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
        let request = request("submitted source retained only while needed");
        owner.record_submitted_input("thread", "turn", &request[1]);
        let source = Arc::downgrade(owner.state.lock().unwrap().source.as_ref().unwrap());
        let capture = pending(
            &owner,
            &request,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false,
        )
        .unwrap();
        // A later source while full clears the latest source. The admitted
        // attempt alone owns the old immutable source from this point.
        owner.record_submitted_input("thread", "next-turn", &submitted("later source"));
        assert_eq!(source.strong_count(), 1);
        capture.observe_body(&input(&request));
        capture.observe_event(&final_item(&"a".repeat(MAX_TEXT_BYTES)));
        if case == 3 {
            capture.observe_event(&ResponseEvent::OutputTextDelta("late delta".to_owned()));
        }
        capture.complete(if case == 1 { "" } else { "response" }, Some(case != 2));
        {
            let retained = capture.state.lock().unwrap();
            assert!(retained.completed);
            assert!(retained.source.is_none());
            assert!(retained.final_item.is_none());
            assert!(retained.encoded_body_sha256.is_none());
        }
        if case != 0 {
            assert_eq!(owner.completed_count(), 0);
        } else {
            let record = owner.take().unwrap();
            assert_eq!(
                record.user_text(),
                &["submitted source retained only while needed".to_owned()]
            );
            assert_eq!(source.strong_count(), 1);
            drop(record);
        }
        // The actual PendingVisibleAttempt remains alive, like a mapper whose
        // Completed send is blocked, but it no longer holds the source bytes.
        assert!(source.upgrade().is_none());
        capture.observe_body(&input(&request));
        capture.observe_event(&final_item("cannot repopulate a completed attempt"));
        assert!(capture.state.lock().unwrap().final_item.is_none());
        owner.record_submitted_input("thread", "turn", &request[1]);
        let next = pending(
            &owner,
            &request,
            ModelProviderRequestKind::Turn,
            /*ephemeral*/ false,
        )
        .unwrap();
        capture.complete("duplicate-must-not-release-new-slot", Some(true));
        assert!(
            pending(
                &owner,
                &request,
                ModelProviderRequestKind::Turn,
                /*ephemeral*/ false
            )
            .is_none()
        );
        drop(capture);
        assert!(
            pending(
                &owner,
                &request,
                ModelProviderRequestKind::Turn,
                /*ephemeral*/ false
            )
            .is_none()
        );
        drop(next);
        assert!(
            pending(
                &owner,
                &request,
                ModelProviderRequestKind::Turn,
                /*ephemeral*/ false
            )
            .is_some()
        );
    }
}

#[path = "visible_provider_bridge_lifecycle_tests.rs"]
mod bridge_lifecycle;
