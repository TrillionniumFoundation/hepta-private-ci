use pretty_assertions::assert_eq;

use super::*;

#[tokio::test]
async fn queued_controls_finish_after_observed_exit_before_terminal_delivery() -> anyhow::Result<()>
{
    for control in [
        ProcessControl::Kill,
        ProcessControl::Write {
            delta: b"input".to_vec(),
            close_stdin: false,
        },
        ProcessControl::Resize {
            size: TerminalSize::default(),
        },
    ] {
        let manager = ProcessExecManager::default();
        let key = ConnectionProcessHandle {
            connection_id: ConnectionId(6),
            process_handle: "exiting".to_string(),
        };
        let (control_tx, control_rx) = mpsc::channel(/*buffer*/ 1);
        let mut guard = manager
            .registry
            .admit(key.clone(), control_tx)
            .map_err(|error| anyhow::anyhow!(error.message))?;
        let mut response =
            Box::pin(manager.send_control(key.connection_id, key.process_handle.clone(), control));
        assert!(futures::poll!(&mut response).is_pending());
        let mut waiting_for_capacity = Box::pin(manager.send_control(
            key.connection_id,
            key.process_handle.clone(),
            ProcessControl::Kill,
        ));
        assert!(futures::poll!(&mut waiting_for_capacity).is_pending());

        guard.observed_exit();
        drop(control_rx);
        assert_eq!(
            waiting_for_capacity.await,
            Err(invalid_request(
                "no active process for process handle \"exiting\"",
            )),
        );
        assert_eq!(
            response.await,
            Err(invalid_request(
                "no active process for process handle \"exiting\"",
            )),
        );
        // The terminal delivery still owns the original guard; unrelated spawns
        // must remain available while that notification drains.
        let (next_tx, _next_rx) = mpsc::channel(/*buffer*/ 1);
        let mut next = manager
            .registry
            .admit(
                ConnectionProcessHandle {
                    connection_id: ConnectionId(7),
                    process_handle: "next".to_string(),
                },
                next_tx,
            )
            .map_err(|error| anyhow::anyhow!(error.message))?;
        next.observed_exit();
    }
    Ok(())
}
