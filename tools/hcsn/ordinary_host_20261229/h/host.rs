
/// No derived "success" bit. Preserve both physical and observation states.
/// Per-turn errors do not become a second enqueue or an inferred Outcome.
pub struct OrdinaryNativeReportV1 {
    pub run_id: String,
    pub result: Result<NativeDurableLearningRunOutputV1>,
}

impl OrdinaryNativeWorkerV1 {
    /// A consuming entry for a deployment that has already bound real owners
    /// through Self::bind. Keep the sole journal owner on this worker. The
    /// local report acceptor must be bounded, nonblocking and fail on loss.
    pub async fn serve<R>(
        mut self,
        agentd: AgentdConfig,
        arg0_paths: codex_hepta_agentd::AgentdArg0PathsV1,
        mut control: DurableInferenceControl,
        mut report: R,
    ) -> std::result::Result<(), codex_hepta_agentd::AgentdError>
    where
        R: FnMut(OrdinaryNativeReportV1) -> std::result::Result<(), codex_hepta_agentd::AgentdError>
            + Send + 'static,
    {
        let provider = self.bound_provider.upgrade().ok_or_else(|| {
            codex_hepta_agentd::AgentdError::Invalid("ordinary provider was dropped".into())
        })?;
        codex_hepta_agentd::run_ordinary_agentd_v1(
            agentd, arg0_paths, provider, move |cancellation| async move {
                loop {
                    let turn = tokio::select! {
                        biased;
                        _ = cancellation.cancelled() => return Ok(()),
                        turn = self.turns.recv() => turn.ok_or_else(|| {
                            codex_hepta_agentd::AgentdError::Protocol(
                                "ordinary handoff channel closed".into(),
                            )
                        })?,
                    };
                    let run_id = turn.run_id().to_string();
                    let result = self.execute_turn(turn, &mut control, &cancellation).await;
                    report(OrdinaryNativeReportV1 { run_id, result })?;
                }
            },
        ).await
    }
}
