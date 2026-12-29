//! New finite request protocol; shared complete configuration remains byte-bound.
pub use crate::shared_wire::Endpoint;
pub use crate::shared_wire::PROJECTION_PROFILE;
pub use crate::shared_wire::Q24;
pub use crate::shared_wire::QUERY_PROFILE;

use serde::Deserialize;
use serde::Serialize;

pub const REQUEST_SCHEMA: &str = "hepta.editable-feedback.builder.request.v1";
pub const COEFFICIENTS: [[u32; 5]; 4] = [
    [11316612, 170811, 1120286, 11930877, 3731867],
    [11316612, 205473, 1252426, 11733238, 3702624],
    [11316612, 245937, 1430280, 11502410, 3668249],
    [11316612, 292715, 1660989, 11235433, 3628184],
];
pub const SUPPORTS: [[usize; 2]; 4] = [[1, 2], [2, 3], [3, 0], [0, 1]];
pub const WITNESS: [i64; 8] = [0, Q24, Q24, Q24, 0, 0, 0, 0];
pub const MAX_EDIT_NUMERATOR: u64 = 51200;

pub fn witness_query() -> Vec<u8> {
    WITNESS
        .iter()
        .flat_map(|word| {
            let encoded: i16 = if *word == Q24 { 4096 } else { -4096 };
            encoded.to_le_bytes()
        })
        .collect()
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    pub schema: String,
    pub execution_id: String,
    pub payload: Payload,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(
    tag = "operation",
    content = "arguments",
    rename_all = "snake_case",
    deny_unknown_fields
)]
pub enum Payload {
    Anchor(Single),
    Readout(Single),
    Compare(Box<Compare>),
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Single {
    pub endpoint: Endpoint,
    pub model_identity: String,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Compare {
    pub source: Endpoint,
    pub candidate: Endpoint,
    pub source_model_identity: String,
    pub candidate_model_identity: String,
    pub expected_frontier: String,
    pub anchor_q24: [i32; 4],
}
