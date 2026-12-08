//! Current ancestry through the same enrolled writer and independent floor.
use super::*;
use crate::current_artifact_replay_source::CurrentArtifactReplayEntryV1;
use crate::policy_tool_artifact_lineage::ToolArtifactLineageV1;

impl ResearchToolStateArtifactOwnerV1<'_> {
    pub(crate) fn check_current_tool_lineage(
        &self,
        source: &CurrentArtifactReplayEntryV1<'_>,
        lineage: &ToolArtifactLineageV1,
    ) -> Result<()> {
        self.check_tool_lineage_using(source, lineage, || self.0.current())
    }
    pub(crate) fn check_tool_lineage_in_learning_scope(
        &self,
        source: &CurrentArtifactReplayEntryV1<'_>,
        lineage: &ToolArtifactLineageV1,
        scope: &crate::file_learning_custody::FileLearningWriterScopeV1<'_>,
    ) -> Result<()> {
        self.check_tool_lineage_using(source, lineage, || self.0.current_in_learning_scope(scope))
    }
    fn check_tool_lineage_using(
        &self,
        source: &CurrentArtifactReplayEntryV1<'_>,
        lineage: &ToolArtifactLineageV1,
        current: impl Fn() -> Result<u64>,
    ) -> Result<()> {
        if self.0.profile != profile::ArtifactProfile::ToolState {
            return Err("exact enrolled Tool owner required".into());
        }
        current()?;
        lineage.check_current(source, &self.0.owner)?;
        // The final independent floor read may itself take time. Only bounded
        // immutable time comparisons follow its fresh protected timestamp.
        current()?;
        let fresh = self.0.namespace.clock.now_unix_ms()?;
        self.0.recheck_tool_observed_time(fresh)?;
        lineage.recheck_observed_time(fresh / 1000)
    }
}

impl ResearchArtifactOwnerV1<'_> {
    /// Only immutable time bounds after actual owner I/O. This cannot establish
    /// a floor, signature, current registry or source grant on its own.
    pub(super) fn recheck_tool_observed_time(&self, now_ms: u64) -> Result<()> {
        let now = now_ms / 1000;
        let head = self
            .expected
            .current
            .as_ref()
            .ok_or("original Tool current head absent")?;
        if self.profile != profile::ArtifactProfile::ToolState
            || now_ms < self.namespace.identity.issued_at_unix_ms
            || now_ms > self.namespace.identity.expires_at_unix_ms
            || now < self.identity.issued_at
            || now > self.identity.expires_at
            || now < head.issued_at
            || now > head.expires_at
        {
            return Err("original Tool namespace, issuer or CURRENT time ended after actual owner verification".into());
        }
        Ok(())
    }
}
