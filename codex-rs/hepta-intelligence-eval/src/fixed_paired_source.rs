//! The original protected pinned-source reader shared by fixed host consumers.
use codex_hepta_learning_ledger::read_root_review_input;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use std::path::PathBuf;

pub(super) type HostResult<T> = Result<T, Box<dyn std::error::Error>>;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub(super) struct Source {
    pub path: PathBuf,
    pub digest: String,
}
impl Source {
    pub fn read(&self, maximum: u64) -> HostResult<Vec<u8>> {
        let bytes = read_root_review_input(&self.path, maximum)?;
        let expected: Digest32 = self.digest.parse()?;
        if expected.is_zero() || Digest32::of_bytes(&bytes) != expected {
            return Err("initial operational source pin changed".into());
        }
        Ok(bytes)
    }
}
