use super::*;
use pretty_assertions::assert_eq;

/// The public request must reach the durable cancellation path rather than
/// translating a missing observation into an unrecorded terminal response.
#[tokio::test]
async fn original_close_absent_rejects_late_admission_without_a_model_request() -> Result<()> {
    let (mut app, _codex_home, server) = queue_app(Vec::new()).await?;
    let thread_id = app
        .start_thread(ThreadStartParams::default())
        .await?
        .thread
        .id;
    let input = vec![text("original cancelled input")];
    let payload_sha256 = user_input_payload_sha256(
        &input
            .iter()
            .cloned()
            .map(UserInput::into_core)
            .collect::<Vec<_>>(),
    )?;
    let client_id = "root-text-original-cancelled".to_string();
    let original = ThreadQueueReconcileParams {
        thread_id: thread_id.clone(),
        input,
        client_user_message_id: client_id.clone(),
        expected_payload_sha256: payload_sha256.clone(),
        mode: ThreadQueueReconcileMode::CloseIfAbsent,
    };
    let closed: ThreadQueueReconcileResponse = app
        .request(|request_id| ClientRequest::ThreadQueueReconcile {
            request_id,
            params: original.clone(),
        })
        .await?;
    assert_eq!(
        closed,
        ThreadQueueReconcileResponse {
            client_user_message_id: client_id,
            payload_sha256,
            outcome: ThreadQueueReconcileOutcome::Cancelled,
        }
    );
    let late: ThreadQueueReconcileResponse = app
        .request(|request_id| ClientRequest::ThreadQueueReconcile {
            request_id,
            params: ThreadQueueReconcileParams {
                mode: ThreadQueueReconcileMode::AllowIfAbsent,
                ..original.clone()
            },
        })
        .await?;
    assert_eq!(late, closed);
    assert!(list_queue(&mut app, &thread_id).await?.data.is_empty());

    let changed_input = vec![text("different input under the same cancelled identity")];
    let changed_digest = user_input_payload_sha256(
        &changed_input
            .iter()
            .cloned()
            .map(UserInput::into_core)
            .collect::<Vec<_>>(),
    )?;
    let request_id = app
        .send_raw_request(
            "thread/queue/reconcile",
            Some(serde_json::to_value(ThreadQueueReconcileParams {
                input: changed_input,
                expected_payload_sha256: changed_digest,
                mode: ThreadQueueReconcileMode::AllowIfAbsent,
                ..original
            })?),
        )
        .await?;
    let error: JSONRPCError = timeout(
        READ_TIMEOUT,
        app.read_stream_until_error_message(RequestId::Integer(request_id)),
    )
    .await??;
    assert_eq!(
        error.error.message,
        format!(
            "client message id `{}` is already bound to payload digest `{}`",
            closed.client_user_message_id, closed.payload_sha256
        )
    );
    assert!(list_queue(&mut app, &thread_id).await?.data.is_empty());
    let requests = server
        .received_requests()
        .await
        .context("mock request capture unavailable")?;
    assert!(
        !requests
            .iter()
            .any(|request| request.url.path().ends_with("/responses"))
    );
    Ok(())
}
