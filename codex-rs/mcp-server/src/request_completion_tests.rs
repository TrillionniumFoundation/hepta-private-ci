use pretty_assertions::assert_eq;
use rmcp::model::ErrorCode;
use rmcp::model::ErrorData;
use rmcp::model::JsonRpcError;
use rmcp::model::RequestId;
use serde_json::json;
use tokio::sync::mpsc;
use tokio::sync::oneshot;

use super::OutgoingMessage;
use super::OutgoingMessageSender;

fn client_error() -> ErrorData {
    ErrorData::new(
        ErrorCode(-32041),
        "approval unavailable",
        Some(json!({"origin": "client", "details": [1, "original"]})),
    )
}

fn request_id(receiver: &mut mpsc::UnboundedReceiver<OutgoingMessage>) -> RequestId {
    let OutgoingMessage::Request(request) = receiver.try_recv().expect("request was queued") else {
        panic!("expected request");
    };
    request.id
}

#[tokio::test]
async fn closed_queue_finishes_and_retires_request() {
    let (tx, rx) = mpsc::unbounded_channel();
    let outgoing = OutgoingMessageSender::new(tx);
    drop(rx);

    let mut response = outgoing
        .send_request("elicitation/create", /*params*/ None)
        .await;
    assert_eq!(
        response
            .try_recv()
            .expect("closed queue must finish immediately"),
        Err(ErrorData::internal_error(
            "outgoing message queue closed",
            /*data*/ None,
        ))
    );
    assert!(outgoing.request_id_to_callback.lock().await.is_empty());
}

#[tokio::test]
async fn client_error_keeps_original_fields_and_wins_over_late_success() {
    let (tx, mut rx) = mpsc::unbounded_channel();
    let outgoing = OutgoingMessageSender::new(tx);
    let mut response = outgoing
        .send_request("elicitation/create", /*params*/ None)
        .await;
    let id = request_id(&mut rx);
    let error = client_error();

    outgoing
        .notify_client_error(JsonRpcError::new(Some(id.clone()), error.clone()))
        .await;
    outgoing
        .notify_client_response(id.clone(), json!({"decision": "approved"}))
        .await;
    outgoing
        .notify_client_error(JsonRpcError::new(
            Some(id),
            ErrorData::invalid_request("duplicate", /*data*/ None),
        ))
        .await;

    assert_eq!(
        response.try_recv().expect("client error must finish"),
        Err(error)
    );
    assert!(outgoing.request_id_to_callback.lock().await.is_empty());
}

#[tokio::test]
async fn unknown_and_missing_error_ids_preserve_other_pending_requests() {
    let (tx, mut rx) = mpsc::unbounded_channel();
    let outgoing = OutgoingMessageSender::new(tx);
    let mut first = outgoing
        .send_request("elicitation/create", /*params*/ None)
        .await;
    let first_id = request_id(&mut rx);
    let mut second = outgoing
        .send_request("elicitation/create", /*params*/ None)
        .await;
    let second_id = request_id(&mut rx);

    outgoing
        .notify_client_error(JsonRpcError::new(
            Some(RequestId::String(first_id.to_string().into())),
            client_error(),
        ))
        .await;
    outgoing
        .notify_client_error(JsonRpcError::new(/*id*/ None, client_error()))
        .await;
    assert!(matches!(
        first.try_recv(),
        Err(oneshot::error::TryRecvError::Empty)
    ));
    assert!(matches!(
        second.try_recv(),
        Err(oneshot::error::TryRecvError::Empty)
    ));
    assert_eq!(outgoing.request_id_to_callback.lock().await.len(), 2);

    let result = json!({"decision": "denied", "reason": "normal response"});
    outgoing
        .notify_client_response(second_id, result.clone())
        .await;
    assert_eq!(second.try_recv().expect("second must finish"), Ok(result));
    assert!(matches!(
        first.try_recv(),
        Err(oneshot::error::TryRecvError::Empty)
    ));
    outgoing
        .notify_client_error(JsonRpcError::new(Some(first_id), client_error()))
        .await;
    assert_eq!(
        first.try_recv().expect("first must finish"),
        Err(client_error())
    );
    assert!(outgoing.request_id_to_callback.lock().await.is_empty());
}

#[tokio::test]
async fn success_wins_over_late_error_and_duplicate_success() {
    let (tx, mut rx) = mpsc::unbounded_channel();
    let outgoing = OutgoingMessageSender::new(tx);
    let mut response = outgoing
        .send_request("elicitation/create", /*params*/ None)
        .await;
    let id = request_id(&mut rx);
    let result = json!({"decision": "approved", "data": [1, 2]});

    outgoing
        .notify_client_response(id.clone(), result.clone())
        .await;
    outgoing
        .notify_client_error(JsonRpcError::new(Some(id.clone()), client_error()))
        .await;
    outgoing
        .notify_client_response(id, json!({"decision": "denied"}))
        .await;

    assert_eq!(
        response.try_recv().expect("success must finish"),
        Ok(result)
    );
    assert!(outgoing.request_id_to_callback.lock().await.is_empty());
}
