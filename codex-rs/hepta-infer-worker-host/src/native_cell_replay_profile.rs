//! Explicit label policy for the existing independently granted Native Replay.
//! Neither mode creates source use, training, model selection or adoption rights.
use codex_hepta_memory::{FederationConsumerAccess, SharedExperiencePurposeV1};
use codex_hepta_neuron::{TrajectoryActionMapV1, native_mcp_single_call_label_v1,
    native_mcp_single_call_schema_v1};
use codex_hepta_types::Digest32;
use super::{E, native_cell_observation_schema_v1};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeCellReplayLabelModeV1 {
    FinalText,
    SingleSuccessfulMcpCall,
}

pub struct NativeCellReplayProfileV1 {
    pub(super) consumer: FederationConsumerAccess,
    pub(super) purpose: SharedExperiencePurposeV1,
    pub(super) capture_namespace: Digest32,
    pub(super) teacher_version: Digest32,
    pub(super) action_map: TrajectoryActionMapV1,
    pub(super) label_mode: NativeCellReplayLabelModeV1,
}

impl NativeCellReplayProfileV1 {
    /// Preserves the original exact terminal-text label contract.
    pub fn new(consumer: FederationConsumerAccess, parameter_scope: String,
        capture_namespace: Digest32, teacher_version: Digest32, action_map: TrajectoryActionMapV1,
    ) -> Result<Self, E> {
        Self::new_with_label_mode(consumer, parameter_scope, capture_namespace,
            teacher_version, action_map, NativeCellReplayLabelModeV1::FinalText)
    }

    /// SingleSuccessfulMcpCall maps a complete original request to one canonical
    /// [server, tool] label. It is not a sequence/prefix policy or a reward.
    pub fn new_with_label_mode(consumer: FederationConsumerAccess, parameter_scope: String,
        capture_namespace: Digest32, teacher_version: Digest32, action_map: TrajectoryActionMapV1,
        label_mode: NativeCellReplayLabelModeV1,
    ) -> Result<Self, E> {
        let schema = match label_mode {
            NativeCellReplayLabelModeV1::FinalText => native_cell_observation_schema_v1(),
            NativeCellReplayLabelModeV1::SingleSuccessfulMcpCall => native_mcp_single_call_schema_v1(),
        };
        if parameter_scope.trim().is_empty() || parameter_scope.len() > 128
            || parameter_scope.as_bytes().contains(&0) || capture_namespace.is_zero()
            || teacher_version.is_zero() || action_map.source_schema_digest != schema
            || action_map.label_to_action.is_empty() || action_map.label_to_action.len() > 64
            || action_map.label_to_action.keys().any(|label| label.is_empty() || label.len() > 256)
        { return Err(E::Binding("explicit Native Cell profile")); }
        if label_mode == NativeCellReplayLabelModeV1::SingleSuccessfulMcpCall {
            for label in action_map.label_to_action.keys() {
                let (server, tool): (String, String) = serde_json::from_str(label)
                    .map_err(|_| E::Binding("canonical MCP classification label"))?;
                if native_mcp_single_call_label_v1(&server, &tool)? != *label {
                    return Err(E::Binding("canonical MCP classification label"));
                }
            }
        }
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope, artifact_consumer: consumer.agent_id().clone(),
        };
        Ok(Self { consumer, purpose, capture_namespace, teacher_version, action_map, label_mode })
    }

    pub fn consumer(&self) -> &FederationConsumerAccess { &self.consumer }
    pub fn purpose(&self) -> &SharedExperiencePurposeV1 { &self.purpose }
    pub fn label_mode(&self) -> NativeCellReplayLabelModeV1 { self.label_mode }
}
