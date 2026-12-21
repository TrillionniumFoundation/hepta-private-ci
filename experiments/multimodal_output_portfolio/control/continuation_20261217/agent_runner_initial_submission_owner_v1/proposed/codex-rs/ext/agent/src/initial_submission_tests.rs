use super::submit_initial_prompt;
use anyhow::Result;
use codex_core::StartThreadOptions;
use codex_protocol::error::CodexErrorDetails;
use core_test_support::responses;
use core_test_support::skip_if_no_network;
use core_test_support::test_codex::test_codex;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::time::Duration;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn initial_submission_error_removes_the_exact_closed_child() -> Result<()> {
    skip_if_no_network!(Ok(()));

    let server = responses::start_mock_server().await;
    let test = test_codex().build_with_auto_env(&server).await?;
    let manager = Arc::clone(&test.thread_manager);
    let parent_id = test.session_configured.session_id.into();
    let parent = manager.get_thread(parent_id).await?;
    let new_thread = manager
        .spawn_subagent(parent_id, StartThreadOptions::new(test.config.clone()))
        .await?;
    let child_id = new_thread.thread_id;
    let child = Arc::clone(&new_thread.thread);

    // A normal host close precedes this phase. The real initial submission must
    // return InternalAgentDied; this does not simulate public start's fork step.
    child.shutdown_and_wait().await?;
    assert!(Arc::ptr_eq(&manager.get_thread(child_id).await?, &child));
    let error = match submit_initial_prompt(
        Arc::clone(&manager),
        new_thread,
        "Submit after a normal host close.".to_string(),
        None,
    )
    .await
    {
        Ok(_) => anyhow::bail!("a closed child accepted its initial submission"),
        Err(error) => error,
    };
    assert!(matches!(
        error.details(),
        CodexErrorDetails::InternalAgentDied
    ));

    // Observe cleanup only. Calling shutdown or remove here would hide a
    // missing owner in the production error branch.
    tokio::time::timeout(Duration::from_secs(10), async {
        loop {
            match manager.get_thread(child_id).await {
                Err(error)
                    if matches!(
                        error.details(),
                        CodexErrorDetails::ThreadNotFound(id) if *id == child_id
                    ) =>
                {
                    return Ok::<(), anyhow::Error>(());
                }
                Err(error) => return Err(error.into()),
                Ok(registered) => assert!(Arc::ptr_eq(&registered, &child)),
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await??;
    assert_eq!(manager.list_thread_ids().await, vec![parent_id]);
    assert!(Arc::ptr_eq(&manager.get_thread(parent_id).await?, &parent));
    parent.shutdown_and_wait().await?;
    Ok(())
}
