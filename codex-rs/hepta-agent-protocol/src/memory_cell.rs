//! Transport-only data contracts for memory decoder requests and observations.
//!
//! These types do not register an Agentd request, start a job, or grant authority.
//! A consumer must validate requests and verify observations against its owner.

use serde::Deserialize;
use serde::Serialize;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum MemoryCellRole {
    Semantic,
    Procedural,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MemoryCellReadIngress {
    pub invocation_id: String,
    pub role: MemoryCellRole,
    pub entity: String,
    pub relation: String,
    pub deadline_unix_ms: u64,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum MemoryCellReadState {
    Running,
    Succeeded,
    Rejected,
    Indeterminate,
}

/// An observation of decoder output. These caller-supplied fields are not proof
/// of execution, a durable source commitment, or permission to perform an effect.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MemoryCellReadSnapshot {
    pub invocation_id: String,
    pub state: MemoryCellReadState,
    pub text: Option<String>,
    pub execution_json: Option<String>,
    pub execution_sha256: Option<String>,
    pub source_commit_event_id: Option<String>,
    pub refusal: Option<String>,
}

#[cfg(test)]
#[path = "memory_cell_tests.rs"]
mod tests;
