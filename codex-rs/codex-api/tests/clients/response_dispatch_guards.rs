//! Exercise final request policy through the real client send entry points.
use super::*;
use codex_api::EncodedRequestBodyObserver;
use codex_api::RawResponsesInput;
use codex_api::RequestedOutputLimit;
use codex_api::ResponseCapture;
use codex_api::ResponseStream;
use futures::future::BoxFuture;
use pretty_assertions::assert_eq;

#[derive(Clone, Copy)]
enum Entry {
    Original,
    Captured,
    Capped,
}

#[derive(Debug, Default)]
struct BodyObserver {
    observed: Mutex<Vec<Vec<u8>>>,
    reject: bool,
}

impl BodyObserver {
    fn take(&self) -> Vec<Vec<u8>> {
        std::mem::take(&mut *self.observed.lock().expect("observer lock"))
    }
}

impl EncodedRequestBodyObserver for BodyObserver {
    fn observe_encoded_body<'a>(&'a self, body: &'a [u8]) -> BoxFuture<'a, Result<(), String>> {
        self.observed
            .lock()
            .expect("observer lock")
            .push(body.to_vec());
        let reject = self.reject;
        Box::pin(async move {
            if reject {
                Err("fixture final request policy denied".into())
            } else {
                Ok(())
            }
        })
    }
}

fn client() -> (ResponsesClient<RecordingTransport>, RecordingState) {
    let state = RecordingState::default();
    (
        ResponsesClient::new(
            RecordingTransport::new(state.clone()),
            provider("fixture"),
            Arc::new(NoAuth),
        ),
        state,
    )
}

async fn send(
    entry: Entry,
    client: &ResponsesClient<RecordingTransport>,
    options: ResponsesOptions,
    dispatch: RequestDispatchMetadata,
) -> Result<ResponseStream, ApiError> {
    let items = vec![ResponseItem::Message {
        id: Some(ResponseItemId::with_suffix("msg", "guard")),
        role: "user".into(),
        content: vec![ContentItem::InputText {
            text: "current owner input".into(),
        }],
        phase: None,
        internal_chat_message_metadata_passthrough: None,
    }];
    let mut request = ResponsesApiRequest {
        model: "guard-fixture".into(),
        instructions: "current owner instructions".into(),
        input: Vec::new(),
        tools: Some(empty_tools().into()),
        tool_choice: "auto".into(),
        parallel_tool_calls: false,
        reasoning: None,
        store: false,
        stream: true,
        stream_options: None,
        include: Vec::new(),
        service_tier: None,
        prompt_cache_key: None,
        text: None,
        client_metadata: None,
    };
    if matches!(entry, Entry::Original) {
        request.input = items;
        return client
            .stream_request_single_attempt(request, options, dispatch)
            .await;
    }
    let mut input = RawResponsesInput::new(4, 8192);
    input.append_typed(&items).expect("owner input");
    let capture = Arc::new(ResponseCapture::new(4, 8192));
    match entry {
        Entry::Captured => {
            client
                .stream_request_single_attempt_captured(
                    request,
                    options,
                    dispatch,
                    capture,
                    Some(input),
                )
                .await
        }
        Entry::Capped => {
            client
                .stream_request_single_attempt_capped(
                    request,
                    options,
                    dispatch,
                    capture,
                    Some(input),
                    RequestedOutputLimit::new(37).expect("fixture output limit"),
                )
                .await
        }
        Entry::Original => unreachable!("handled before raw input construction"),
    }
}

#[tokio::test]
async fn all_single_attempt_entries_reject_missing_or_conflicting_final_policy() {
    for entry in [Entry::Original, Entry::Captured, Entry::Capped] {
        for conflicting in [false, true] {
            let (client, state) = client();
            let dispatch = RequestDispatchMetadata::new();
            dispatch.require_final_request_observation();
            let observer = Arc::new(BodyObserver::default());
            if conflicting {
                dispatch
                    .install_final_request_observer(observer.clone())
                    .expect("first observer");
                assert!(
                    dispatch
                        .install_final_request_observer(Arc::new(BodyObserver::default()))
                        .is_err()
                );
            }
            let result = send(
                entry,
                &client,
                ResponsesOptions::default(),
                dispatch.clone(),
            )
            .await;
            assert!(matches!(result, Err(ApiError::Stream(message))
                if message.starts_with("encoded responses request rejected by provider policy:")));
            assert!(state.take_stream_requests().is_empty());
            assert!(!dispatch.transport_invoked());
            assert!(observer.take().is_empty());
        }
    }
}

#[tokio::test]
async fn all_single_attempt_entries_observe_exact_encoded_input_and_limit() -> Result<()> {
    for entry in [Entry::Original, Entry::Captured, Entry::Capped] {
        let (client, state) = client();
        let dispatch = RequestDispatchMetadata::new();
        dispatch.require_final_request_observation();
        let final_observer = Arc::new(BodyObserver::default());
        dispatch
            .install_final_request_observer(final_observer.clone())
            .expect("final observer");
        let option_observer = Arc::new(BodyObserver::default());
        let _stream = send(
            entry,
            &client,
            ResponsesOptions {
                encoded_body_observer: Some(option_observer.clone()),
                ..Default::default()
            },
            dispatch.clone(),
        )
        .await?;
        let requests = state.take_stream_requests();
        assert_eq!(requests.len(), 1);
        assert!(dispatch.transport_invoked());
        let sent = request_body_bytes(&requests[0]).to_vec();
        assert_eq!(option_observer.take(), vec![sent.clone()]);
        assert_eq!(final_observer.take(), vec![sent.clone()]);
        let value: serde_json::Value = serde_json::from_slice(&sent)?;
        assert_eq!(value["input"][0]["id"], "msg_guard");
        assert_eq!(
            value["input"][0]["content"][0]["text"],
            "current owner input"
        );
        assert_eq!(
            value
                .get("max_output_tokens")
                .and_then(serde_json::Value::as_u64),
            matches!(entry, Entry::Capped).then_some(37)
        );
    }
    Ok(())
}

#[tokio::test]
async fn final_policy_rejection_prevents_transport_for_all_single_attempt_entries() {
    for entry in [Entry::Original, Entry::Captured, Entry::Capped] {
        let (client, state) = client();
        let dispatch = RequestDispatchMetadata::new();
        let observer = Arc::new(BodyObserver {
            reject: true,
            ..Default::default()
        });
        dispatch
            .install_final_request_observer(observer.clone())
            .expect("rejecting observer");
        let result = send(
            entry,
            &client,
            ResponsesOptions::default(),
            dispatch.clone(),
        )
        .await;
        assert!(matches!(result, Err(ApiError::Stream(message))
            if message.ends_with("fixture final request policy denied")));
        assert_eq!(observer.take().len(), 1);
        assert!(state.take_stream_requests().is_empty());
        assert!(!dispatch.transport_invoked());
    }
}
