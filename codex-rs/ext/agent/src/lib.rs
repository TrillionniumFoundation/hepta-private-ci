use codex_core::CodexThread;
use codex_core::NewThread;
use codex_core::StartIfIdleSubmission;
use codex_core::StartThreadOptions;
use codex_core::ThreadManager;
use codex_core::TurnInputRequest;
use codex_core::config::Config;
use codex_protocol::ThreadId;
use codex_protocol::error::CodexErr;
use codex_protocol::error::Result as CodexResult;
use codex_protocol::protocol::W3cTraceContext;
use codex_protocol::user_input::UserInput;
use std::sync::Arc;
use std::sync::Weak;
use std::time::Duration;

const INITIAL_SUBMISSION_CLEANUP_TIMEOUT: Duration = Duration::from_secs(5);

#[cfg(test)]
#[path = "initial_submission_tests.rs"]
mod tests;

/// A fully resolved agent invocation.
///
/// Agent discovery owns rendering `prompt`, including any selected skill
/// references. The runtime only starts that prompt in isolated forked context.
pub struct AgentInvocation {
    pub config: Config,
    pub prompt: String,
    pub parent_trace: Option<W3cTraceContext>,
}

/// A spawned agent whose initial turn has been submitted.
pub struct AgentRun {
    pub thread_id: ThreadId,
    pub turn_id: String,
    pub thread: Arc<CodexThread>,
}

/// Runs resolved agents in threads forked by the owning [`ThreadManager`].
#[derive(Clone)]
pub struct AgentRunner {
    thread_manager: Weak<ThreadManager>,
}

impl AgentRunner {
    pub fn new(thread_manager: Weak<ThreadManager>) -> Self {
        Self { thread_manager }
    }

    /// Starts a resolved agent in a fork of `parent_thread_id`.
    pub async fn start(
        &self,
        parent_thread_id: ThreadId,
        invocation: AgentInvocation,
    ) -> CodexResult<AgentRun> {
        let AgentInvocation {
            config,
            prompt,
            parent_trace,
        } = invocation;
        if prompt.trim().is_empty() {
            return Err(CodexErr::InvalidRequest(
                "agent prompt must not be empty".to_string(),
            ));
        }

        let thread_manager = self
            .thread_manager
            .upgrade()
            .ok_or_else(|| CodexErr::UnsupportedOperation("thread manager dropped".to_string()))?;
        let new_thread = thread_manager
            .spawn_subagent(
                parent_thread_id,
                StartThreadOptions {
                    parent_trace: parent_trace.clone(),
                    ..StartThreadOptions::new(config)
                },
            )
            .await?;
        submit_initial_prompt(thread_manager, new_thread, prompt, parent_trace).await
    }
}

// ThreadManager owns cancellation before NewThread delivery. Once delivery has
// been acknowledged, retain the exact runtime until AgentRun takes ownership.
async fn submit_initial_prompt(
    thread_manager: Arc<ThreadManager>,
    new_thread: NewThread,
    prompt: String,
    parent_trace: Option<W3cTraceContext>,
) -> CodexResult<AgentRun> {
    let NewThread {
        thread_id, thread, ..
    } = new_thread;
    let mut owner = InitialSubmissionOwner {
        thread_manager,
        thread_id,
        thread: Arc::clone(&thread),
        runtime: tokio::runtime::Handle::current(),
        armed: true,
    };
    let turn_id = match thread
        .start_turn_if_idle(
            TurnInputRequest::user_input(vec![UserInput::Text {
                text: prompt,
                text_elements: Vec::new(),
            }])
            .with_trace(parent_trace),
        )
        .await?
    {
        StartIfIdleSubmission::Started { turn_id } => turn_id,
        StartIfIdleSubmission::NotSubmitted { reason } => {
            return Err(CodexErr::InvalidRequest(format!(
                "agent prompt was not submitted: {reason:?}"
            )));
        }
    };

    owner.armed = false;
    Ok(AgentRun {
        thread_id,
        turn_id,
        thread,
    })
}

struct InitialSubmissionOwner {
    thread_manager: Arc<ThreadManager>,
    thread_id: ThreadId,
    thread: Arc<CodexThread>,
    runtime: tokio::runtime::Handle,
    armed: bool,
}

impl Drop for InitialSubmissionOwner {
    fn drop(&mut self) {
        if !self.armed {
            return;
        }

        let thread_manager = Arc::clone(&self.thread_manager);
        let thread_id = self.thread_id;
        let thread = Arc::clone(&self.thread);
        // Detach only this bounded cleanup owner. Cancellation of the original
        // caller must not cancel shutdown or remove a still-running runtime.
        drop(self.runtime.spawn(async move {
            let cleanup = async {
                thread.shutdown_and_wait().await?;
                thread_manager
                    .remove_thread_if_matches(&thread_id, &thread)
                    .await;
                Ok::<(), CodexErr>(())
            };
            match tokio::time::timeout(INITIAL_SUBMISSION_CLEANUP_TIMEOUT, cleanup).await {
                Ok(Ok(())) => {}
                Ok(Err(error)) => {
                    tracing::warn!(
                        %thread_id,
                        %error,
                        "initial agent submission cleanup failed; manager retains any registered child"
                    );
                }
                Err(_) => {
                    tracing::warn!(
                        %thread_id,
                        "initial agent submission cleanup timed out; manager retains any registered child"
                    );
                }
            }
        }));
    }
}
