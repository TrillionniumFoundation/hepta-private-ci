//! Closed Memory roots. The original Readout wire remains byte-for-byte flat;
//! Tool uses a distinct strict wire variant, directory and parameter family.
use super::*;
use crate::authored_tool_state_root::AuthoredToolStateRootV1;

pub(super) enum Profile<'a> { Readout(&'a AuthoredGoalErrorRootV1), ToolState(&'a AuthoredToolStateRootV1) }
pub(super) struct Names {
    pub directory:&'static str,pub schema:&'static str,pub workspace:&'static str,pub custody:&'static str,
    pub label:&'static str,pub lease:&'static str,pub root_file:&'static str,
}
impl Profile<'_> {
    pub fn names(&self) -> Names { match self {
        Self::Readout(_)=>Names { directory:DIRECTORY,schema:"hepta.research-authored-readout-memory.v1",workspace:"hepta.research-readout-workspace.v1",
            custody:"hepta.actual-research-readout-custody.v1",label:"readout",lease:"memory-source",root_file:"AUTHORED-READOUT-ROOT.bin" },
        Self::ToolState(_)=>Names { directory:"authored-tool-state-memory",schema:"hepta.research-authored-tool-state-memory.v1",workspace:"hepta.research-tool-state-workspace.v1",
            custody:"hepta.actual-research-tool-state-custody.v1",label:"tool-state",lease:"tool-state-memory-source",root_file:"AUTHORED-TOOL-STATE-ROOT.json" },
    }}
    pub fn digest(&self) -> Digest32 { match self {Self::Readout(root)=>root.digest(),Self::ToolState(root)=>root.digest()} }
    pub fn payload(&self) -> &[u8] { match self {Self::Readout(root)=>root.payload(),Self::ToolState(root)=>root.payload()} }
    pub fn parameter_scope(&self) -> String { match self {Self::Readout(root)=>format!("authored-goal-error:{}",root.digest()),Self::ToolState(root)=>root.parameter_scope().into()} }
    pub fn check_namespace(&self,namespace:&ResearchLearningNamespaceV1) -> Result<()> {
        if matches!(self,Self::ToolState(_)) && namespace.identity.objective_sha256!=Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1").to_string() {
            return Err("Tool Memory requires its explicit conditional-state research objective".into());
        }Ok(())
    }
}

#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ReadoutIdentity {
    schema:String,namespace_pin:ResearchLearningNamespacePinV1,agent:AgentId,
    readout_root_sha256:String,scope:HostMemoryRecoveryScopeV1,lease_id:String,lease_revision:u64,
}
#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ToolIdentity {
    schema:String,namespace_pin:ResearchLearningNamespacePinV1,agent:AgentId,
    tool_state_root_sha256:String,scope:HostMemoryRecoveryScopeV1,lease_id:String,lease_revision:u64,
}
#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(untagged)]
pub(super) enum MemoryIdentity { Readout(ReadoutIdentity), ToolState(ToolIdentity) }
pub(super) struct IdentityView<'a> {
    pub schema:&'a str,pub namespace_pin:&'a ResearchLearningNamespacePinV1,pub agent:&'a AgentId,
    pub root_sha256:&'a str,pub scope:&'a HostMemoryRecoveryScopeV1,pub lease_id:&'a str,pub lease_revision:u64,
}
impl MemoryIdentity {
    pub fn new(profile:&Profile<'_>,namespace_pin:ResearchLearningNamespacePinV1,agent:AgentId,scope:HostMemoryRecoveryScopeV1) -> Self {
        let names=profile.names();let schema=names.schema.into();let root_sha256=profile.digest().to_string();
        let lease_id=format!("{}:{}",namespace_pin.namespace,names.lease);
        match profile {
            Profile::Readout(_)=>Self::Readout(ReadoutIdentity {schema,namespace_pin,agent,readout_root_sha256:root_sha256,scope,lease_id,lease_revision:1}),
            Profile::ToolState(_)=>Self::ToolState(ToolIdentity {schema,namespace_pin,agent,tool_state_root_sha256:root_sha256,scope,lease_id,lease_revision:1}),
        }
    }
    pub fn matches(&self,profile:&Profile<'_>) -> bool {
        matches!((self,profile),(Self::Readout(_),Profile::Readout(_))|(Self::ToolState(_),Profile::ToolState(_)))
    }
    pub fn view(&self) -> IdentityView<'_> { match self {
        Self::Readout(value)=>IdentityView {schema:&value.schema,namespace_pin:&value.namespace_pin,agent:&value.agent,root_sha256:&value.readout_root_sha256,
            scope:&value.scope,lease_id:&value.lease_id,lease_revision:value.lease_revision},
        Self::ToolState(value)=>IdentityView {schema:&value.schema,namespace_pin:&value.namespace_pin,agent:&value.agent,root_sha256:&value.tool_state_root_sha256,
            scope:&value.scope,lease_id:&value.lease_id,lease_revision:value.lease_revision},
    }}
}
