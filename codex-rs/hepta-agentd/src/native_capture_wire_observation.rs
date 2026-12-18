//! The remote form is an observation claim, not a prepared owner token.

use codex_hepta_contracts::AgentId;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::scalars::*;
use crate::NativeTerminalBoundaryV1;
use crate::NativeTerminalObservationV1;
use crate::NativeTerminalPhysicalStatusV1;

#[derive(Serialize, Deserialize)]
#[serde(remote = "NativeTerminalPhysicalStatusV1", rename_all = "snake_case")]
enum Physical {
    Completed,
    Failed,
    Interrupted,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "NativeTerminalBoundaryV1", rename_all = "snake_case")]
enum Boundary {
    Succeeded,
    Failed,
    Interrupted,
    Cancelled,
    TimedOut,
    Quarantined,
    Indeterminate,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "NativeTerminalObservationV1", deny_unknown_fields)]
pub(super) struct Observation {
    agent_id: AgentId,
    spawn_generation: u64,
    #[serde(with = "id")]
    run_id: StableId,
    handoff_revision: u64,
    #[serde(with = "digest")]
    context_digest: Digest32,
    #[serde(with = "digest")]
    envelope_digest: Digest32,
    #[serde(with = "id")]
    operation_id: StableId,
    #[serde(with = "digest")]
    native_payload_digest: Digest32,
    #[serde(with = "id")]
    thread_id: StableId,
    #[serde(with = "id")]
    turn_id: StableId,
    model: String,
    model_provider: String,
    #[serde(with = "digest")]
    codex_request_digest: Digest32,
    #[serde(with = "digest")]
    source_admission_digest: Digest32,
    #[serde(with = "digest")]
    correlation_digest: Digest32,
    #[serde(with = "digest")]
    output_digest: Digest32,
    output_tokens: Option<u64>,
    #[serde(with = "Physical")]
    physical_status: NativeTerminalPhysicalStatusV1,
    #[serde(with = "Boundary")]
    boundary: NativeTerminalBoundaryV1,
}
