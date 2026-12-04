//! Explicit local operator control for physical observations from an existing thread.
//! No request carries raw observations, owner identity, verification, or Replay grants.

use serde::Deserialize;
use serde::Serialize;

pub const ORDINARY_MEMORY_CONTROL_CAPABILITY: &str = "ordinary.physical-observation.memory";
pub const MAX_ORDINARY_MEMORY_QUERY_BYTES: usize = 8 * 1024;

/// Untrusted historical query coordinates. Deserializing this metadata never
/// constructs a live observation, a write capability, or permission to retry.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[serde(transparent)]
pub struct OrdinaryMemoryQueryV1(String);

impl OrdinaryMemoryQueryV1 {
    pub fn new(value: String) -> Result<Self, String> {
        if value.is_empty() || value.len() > MAX_ORDINARY_MEMORY_QUERY_BYTES {
            return Err("ordinary observation query exceeds its metadata limit".into());
        }
        Ok(Self(value))
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}

impl<'de> Deserialize<'de> for OrdinaryMemoryQueryV1 {
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: serde::Deserializer<'de>,
    {
        Self::new(String::deserialize(deserializer)?).map_err(serde::de::Error::custom)
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "action", rename_all = "snake_case", deny_unknown_fields)]
pub enum OrdinaryMemoryControlV1 {
    Enable {
        thread_id: String,
    },
    Disable {
        thread_id: String,
    },
    Prepare {
        thread_id: String,
    },
    Commit {
        thread_id: String,
        query: OrdinaryMemoryQueryV1,
    },
    ReadCommit {
        query: OrdinaryMemoryQueryV1,
    },
}

impl OrdinaryMemoryControlV1 {
    pub fn validate(&self) -> Result<(), String> {
        let id = match self {
            Self::Enable { thread_id }
            | Self::Disable { thread_id }
            | Self::Prepare { thread_id }
            | Self::Commit { thread_id, .. } => Some(thread_id),
            Self::ReadCommit { .. } => None,
        };
        if id.is_some_and(|id| id.is_empty() || id.len() > 128) {
            return Err("invalid ordinary observation thread identifier".into());
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "state", rename_all = "snake_case", deny_unknown_fields)]
pub enum OrdinaryMemoryReadOutcomeV1 {
    /// No committed occurrence was visible at this read cut. Not retry permission.
    AbsentAtObservedCut,
    /// Legacy/generic events lack the private same-transaction marker.
    UnprovenHistoricalCommit,
    Committed {
        acknowledgement_json: String,
    },
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "state", rename_all = "snake_case", deny_unknown_fields)]
pub enum OrdinaryMemoryResultV1 {
    Enabled,
    Disabled {
        query: Option<OrdinaryMemoryQueryV1>,
    },
    Prepared {
        query: OrdinaryMemoryQueryV1,
    },
    /// The original write was submitted once. Missing acknowledgement means
    /// query-only recovery, never a request to submit it again.
    Submitted {
        query: OrdinaryMemoryQueryV1,
        acknowledgement_json: Option<String>,
    },
    ReadBack {
        query: OrdinaryMemoryQueryV1,
        outcome: OrdinaryMemoryReadOutcomeV1,
    },
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct OrdinaryMemoryResponseV1 {
    /// Final observed lifecycle cut only; not an atomic Fleet/SQLite fence.
    /// Historical submitted/committed results remain reported when false.
    pub owner_current_observed: bool,
    pub result: OrdinaryMemoryResultV1,
}

#[cfg(test)]
#[path = "ordinary_memory_tests.rs"]
mod tests;
