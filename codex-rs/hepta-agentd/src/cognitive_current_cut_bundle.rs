//! One original current-cut guard for bounded source evidence materialization.
use super::*;

impl HostCurrentCutMemoryV1 {
    /// Bounded descriptive source material for the original evaluation owner.
    /// All Memory/citation reads share one current-cut guard; this confers no
    /// Replay, fitting, fold qualification, or effect authority.
    pub(crate) async fn read_memory_citation_bundle(
        &self,
        access: &CognitiveAccess,
        memory_id: &StableMemoryId,
    ) -> Result<(
        MemoryRevisionRecord,
        Vec<codex_hepta_memory::SourceCitationRecord>,
    )> {
        self.check_access(access)?;
        let mut guard = self.current.lock().await;
        self.require_current(&mut guard)?;
        let record = self.store.read_memory_head(access, memory_id).await?;
        if record.citations.len() > 8 {
            return Err(E::Fenced("bounded evaluation source citation count"));
        }
        let mut sources = Vec::new();
        for citation in &record.citations {
            sources.push(self.store.read_citation(access, citation).await?);
        }
        self.require_current(&mut guard)?;
        Ok((record, sources))
    }
}
