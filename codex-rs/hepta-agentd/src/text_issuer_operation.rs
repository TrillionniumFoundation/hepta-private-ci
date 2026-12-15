//! The original wire operation tag; this data supplies no signing authority.
use serde::Deserialize;
use serde::Serialize;

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum TextIssuerOperation {
    Sign,
    Lookup,
}

