//! Closed references to the actual sole Artifact owner. Neither variant can
//! substitute a caller boolean, remembered CURRENT digest or cloned writer.
use super::*;
use crate::research_learning_namespace::ResearchToolStateArtifactOwnerV1;

#[derive(Clone, Copy)]
pub(crate) enum PolicyToolArtifactOwnerV1<'a, 'realm> {
    Mechanism(&'a RefCell<LearningArtifactOwnerService>),
    Enrolled(&'a RefCell<ResearchToolStateArtifactOwnerV1<'realm>>),
}
impl<'a, 'realm> From<&'a RefCell<LearningArtifactOwnerService>>
    for PolicyToolArtifactOwnerV1<'a, 'realm>
{
    fn from(owner: &'a RefCell<LearningArtifactOwnerService>) -> Self {
        Self::Mechanism(owner)
    }
}
impl<'a, 'realm> From<&'a RefCell<ResearchToolStateArtifactOwnerV1<'realm>>>
    for PolicyToolArtifactOwnerV1<'a, 'realm>
{
    fn from(owner: &'a RefCell<ResearchToolStateArtifactOwnerV1<'realm>>) -> Self {
        Self::Enrolled(owner)
    }
}
impl PolicyToolArtifactOwnerV1<'_, '_> {
    pub(super) fn check_current_in_learning_scope(
        self,
        source: &CurrentArtifactReplayEntryV1<'_>,
        lineage: &ToolArtifactLineageV1,
        scope: &crate::file_learning_custody::FileLearningWriterScopeV1<'_>,
    ) -> Result<()> {
        match self {
            Self::Mechanism(_) => self.check_current(source, lineage),
            Self::Enrolled(owner) => {
                let owner = owner
                    .try_borrow()
                    .map_err(|_| "enrolled Tool Artifact owner is already mutably borrowed")?;
                owner.check_tool_lineage_in_learning_scope(source, lineage, scope)
            }
        }
    }
    pub(super) fn check_current(
        self,
        source: &CurrentArtifactReplayEntryV1<'_>,
        lineage: &ToolArtifactLineageV1,
    ) -> Result<()> {
        match self {
            Self::Mechanism(owner) => {
                let owner = owner
                    .try_borrow()
                    .map_err(|_| "actual Artifact owner is already mutably borrowed")?;
                lineage.check_current(source, &owner)
            }
            Self::Enrolled(owner) => {
                let owner = owner
                    .try_borrow()
                    .map_err(|_| "enrolled Tool Artifact owner is already mutably borrowed")?;
                owner.check_current_tool_lineage(source, lineage)
            }
        }
    }
}
