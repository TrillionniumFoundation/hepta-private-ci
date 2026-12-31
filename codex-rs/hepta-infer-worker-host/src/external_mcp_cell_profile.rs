//! Explicit finite external call classification; never an execution/source grant.
use codex_hepta_memory::{FederationConsumerAccess, SharedExperiencePurposeV1};
use codex_hepta_neuron::{TrajectoryActionMapV1, external_mcp_single_call_schema_v1,
    native_mcp_single_call_label_v1};
use codex_hepta_types::Digest32;
use super::E;

pub struct ExternalMcpCellProfileV1 {
    pub(super) consumer: FederationConsumerAccess,
    pub(super) purpose: SharedExperiencePurposeV1,
    pub(super) namespace: Digest32,
    pub(super) teacher_version: Digest32,
    pub(super) action_map: TrajectoryActionMapV1,
}
impl ExternalMcpCellProfileV1 {
    pub fn new(consumer: FederationConsumerAccess, parameter_scope: String,
        namespace: Digest32, teacher_version: Digest32, action_map: TrajectoryActionMapV1)
        -> Result<Self, E>
    {
        if parameter_scope.trim().is_empty() || parameter_scope.len() > 128
            || parameter_scope.as_bytes().contains(&0) || namespace.is_zero()
            || teacher_version.is_zero() || action_map.source_schema_digest != external_mcp_single_call_schema_v1()
            || action_map.label_to_action.is_empty() || action_map.label_to_action.len() > 64
        { return Err(E::Binding("explicit external MCP classification profile")); }
        for label in action_map.label_to_action.keys() {
            let (server, tool): (String, String) = serde_json::from_str(label)
                .map_err(|_| E::Binding("canonical external MCP label"))?;
            if native_mcp_single_call_label_v1(&server, &tool)? != *label {
                return Err(E::Binding("canonical external MCP label"));
            }
        }
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope, artifact_consumer: consumer.agent_id().clone(),
        };
        Ok(Self { consumer, purpose, namespace, teacher_version, action_map })
    }
    pub fn consumer(&self) -> &FederationConsumerAccess { &self.consumer }
    pub fn purpose(&self) -> &SharedExperiencePurposeV1 { &self.purpose }
}
