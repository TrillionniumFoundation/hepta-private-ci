//! Closed authority profiles. Names cannot be supplied by an input document.
use super::*;
use crate::authored_tool_state_root::AuthoredToolStateRootV1;

#[derive(Clone,Copy,Debug,Eq,PartialEq)]
pub(super) enum ArtifactProfile { Readout, ToolState }
pub(super) enum AuthoredProfile<'a> { Readout(&'a AuthoredGoalErrorRootV1), ToolState(&'a AuthoredToolStateRootV1) }
pub(super) struct Names {
    pub directory:&'static str,pub floor:&'static str,pub floor_owner:&'static str,
    pub enrollment:&'static str,pub store:&'static str,pub signature:&'static [u8],
    pub registry:&'static str,pub withdrawals:&'static str,pub scope:&'static str,
    pub dataset_owner:&'static str,pub writer:&'static str,pub head:&'static str,pub lease:&'static str,pub producer:&'static str,
}
impl ArtifactProfile {
    pub fn names(self) -> Names { match self {
        Self::Readout=>Names {directory:DIRECTORY,floor:FLOOR,floor_owner:"readout-artifact-floor",
            enrollment:"hepta.research-readout-artifact-enrollment.v1",store:"hepta.research-readout-artifact-store.v1",
            signature:b"hepta.research-readout-artifact-root-enrollment.v1\0",registry:"fresh-readout-artifacts",withdrawals:"fresh-readout-withdrawals",
            scope:"fresh-readout-scope",dataset_owner:"native-dataset-owner",writer:"artifact-writer",head:"artifact-head",
            lease:"fresh-readout-writer-lease",producer:"fresh-readout-learner"},
        Self::ToolState=>Names {directory:"conditional-tool-state-artifact-owner",floor:"hepta.research-tool-state-artifact-floor.v1",floor_owner:"tool-state-artifact-floor",
            enrollment:"hepta.research-tool-state-artifact-enrollment.v1",store:"hepta.research-tool-state-artifact-store.v1",
            signature:b"hepta.research-tool-state-artifact-root-enrollment.v1\0",registry:"conditional-tool-state-artifacts",withdrawals:"conditional-tool-state-withdrawals",
            scope:"conditional-tool-state-scope",dataset_owner:"conditional-tool-observation-owner",writer:"tool-state-artifact-writer",head:"tool-state-artifact-head",
            lease:"conditional-tool-state-writer-lease",producer:"conditional-tool-state-learner"},
    }}
    pub fn from_schema(schema:&str) -> Result<Self> {
        match schema {
            "hepta.research-readout-artifact-enrollment.v1"=>Ok(Self::Readout),
            "hepta.research-tool-state-artifact-enrollment.v1"=>Ok(Self::ToolState),
            _=>Err("unknown closed Artifact enrollment profile".into()),
        }
    }
}
impl AuthoredProfile<'_> {
    pub fn kind(&self) -> ArtifactProfile {match self {Self::Readout(_)=>ArtifactProfile::Readout,Self::ToolState(_)=>ArtifactProfile::ToolState}}
    pub fn digest(&self) -> Digest32 {match self {Self::Readout(root)=>root.digest(),Self::ToolState(root)=>root.digest()}}
    pub fn check_namespace(&self,namespace:&ResearchLearningNamespaceV1) -> Result<()> {
        if matches!(self,Self::ToolState(_)) && namespace.identity.objective_sha256!=Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1").to_string() {
            return Err("Tool Artifact requires the explicit conditional-state objective".into());
        }Ok(())
    }
}
