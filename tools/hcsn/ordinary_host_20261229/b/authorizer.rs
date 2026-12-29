
struct GuardedAuthorizer {
    inner:Arc<dyn super::TurnStartAuthorizer>,
    guard:codex_hepta_agentd::AgentdPromptGuardV1,
    model:String,
}

impl super::TurnStartAuthorizer for GuardedAuthorizer {
    fn claim<'a>(
        &'a self, binding: codex_hepta_contracts::FinalUseBinding,
    ) -> super::TurnStartAuthorityFuture<'a> {
        Box::pin(async move {
            self.guard.require_current(&self.model)?;
            self.inner.claim(binding).await
        })
    }

    fn recheck_prompt(&self, model:&str) -> Result<()> {
        self.inner.recheck_prompt(model)?;
        self.guard.require_current(model)?;
        Ok(())
    }
}
