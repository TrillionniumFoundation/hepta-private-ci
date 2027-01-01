use super::session::Session;
use super::turn_context::TurnContext;
use codex_protocol::config_types::AutoCompactTokenLimitScope;
use codex_protocol::error::Result as CodexResult;
use codex_protocol::protocol::TokenUsage;

impl Session {
    pub(crate) async fn record_token_usage_info(
        &self,
        turn_context: &TurnContext,
        token_usage: Option<&TokenUsage>,
    ) -> CodexResult<()> {
        let budget_result =
            token_usage.map_or(Ok(()), |usage| self.record_rollout_budget_usage(usage));
        self.record_token_usage_info_after_budget(turn_context, token_usage, budget_result)
            .await
    }

    /// Apply presentation state and contributors after the caller has charged usage.
    /// Keep the original budget result through these awaits without charging again.
    pub(super) async fn record_token_usage_info_after_budget(
        &self,
        turn_context: &TurnContext,
        token_usage: Option<&TokenUsage>,
        budget_result: CodexResult<()>,
    ) -> CodexResult<()> {
        if let Some(token_usage) = token_usage {
            let token_info = {
                let mut state = self.state.lock().await;
                state
                    .update_token_info_from_usage(token_usage, turn_context.model_context_window());
                if matches!(
                    turn_context.config.model_auto_compact_token_limit_scope,
                    AutoCompactTokenLimitScope::BodyAfterPrefix
                ) {
                    state.ensure_auto_compact_window_server_prefill_from_usage(token_usage);
                }
                state.token_info()
            };
            if let Some(token_info) = token_info.as_ref() {
                for contributor in self.services.extensions.token_usage_contributors() {
                    contributor
                        .on_token_usage(
                            &self.services.session_extension_data,
                            &self.services.thread_extension_data,
                            turn_context.extension_data.as_ref(),
                            token_info,
                        )
                        .await;
                }
            }
        }
        budget_result
    }
}
