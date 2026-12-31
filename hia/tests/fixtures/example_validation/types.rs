//! Input descriptions construct the real crate types; they are not policy outcomes.
use serde::Deserialize;
use serde::Serialize;

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum Case {
    Direct {
        label: String,
        rules: Vec<RuleInput>,
        groups: Vec<GroupInput>,
        builder_map: Vec<MapEntry>,
        networks: Vec<NetworkInput>,
        hosts: Vec<HostInput>,
        starts: Vec<u64>,
    },
    Parse {
        label: String,
        files: Vec<SourceInput>,
        queries: Vec<Vec<String>>,
    },
}

impl Case {
    pub fn label(&self) -> &str {
        match self {
            Self::Direct { label, .. } | Self::Parse { label, .. } => label,
        }
    }
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct RuleInput {
    pub kind: String,
    pub id: String,
    pub program: String,
    pub pattern: Vec<TokenInput>,
    pub decision: u8,
    pub justification: Option<String>,
    pub always: bool,
    pub accepted: Vec<Vec<String>>,
    pub match_kind: String,
    pub payload: Vec<String>,
    pub payload_from_command: bool,
    pub resolved: Option<String>,
    pub debug_text: String,
    pub panic: Option<PanicInput>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct TokenInput {
    pub single: bool,
    pub alternatives: Vec<String>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PanicInput {
    pub operation: String,
    pub ordinal: u64,
    pub message: String,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct GroupInput {
    pub rules: Vec<usize>,
    pub matches: Vec<Vec<String>>,
    pub not_matches: Vec<Vec<String>>,
    pub location: Option<LocationInput>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct LocationInput {
    pub path: String,
    pub start_line: usize,
    pub start_column: usize,
    pub end_line: usize,
    pub end_column: usize,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MapEntry {
    pub program: String,
    pub rules: Vec<usize>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NetworkInput {
    pub host: String,
    pub protocol: u8,
    pub decision: u8,
    pub justification: Option<String>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct HostInput {
    pub name: String,
    pub paths: Vec<String>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SourceInput {
    pub identifier: String,
    pub body: String,
}
