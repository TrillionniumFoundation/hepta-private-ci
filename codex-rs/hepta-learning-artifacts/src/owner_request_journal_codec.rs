//! Canonical V2 request evidence. V1 files remain untouched and require explicit
//! reconciliation because their terminal records lack the complete binding.

use std::str::FromStr;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::OwnerJournalBindingV1;
use super::OwnerJournalError;
use super::request_journal::OwnerRequestIdentityV1;

pub(super) const MAX_REQUEST_RECORD_BYTES: usize = 64 * 1024;
const PREPARED_MAGIC: &str = "HEPTA-ARTIFACT-OWNER-PREPARED-V2";

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct PreparedRecordV2 {
    trust_digest: Digest32,
    storage_binding: Digest32,
    identity: OwnerRequestIdentityV1,
}

impl PreparedRecordV2 {
    pub(super) fn new(binding: OwnerJournalBindingV1, identity: OwnerRequestIdentityV1) -> Self {
        Self {
            trust_digest: binding.trust_digest(),
            storage_binding: binding.storage_binding(),
            identity,
        }
    }

    pub(super) fn encode(&self) -> Vec<u8> {
        let id = &self.identity;
        format!(
            "{PREPARED_MAGIC}\n{}\n{}\n{}\n{}\n{}\n{}\n",
            self.trust_digest,
            self.storage_binding,
            id.request_id,
            id.request_digest,
            id.client_id,
            id.action,
        )
        .into_bytes()
    }

    pub(super) fn decode(bytes: &[u8]) -> Result<Self, OwnerJournalError> {
        let fields = fields::<7>(bytes, MAX_REQUEST_RECORD_BYTES)?;
        if fields[0] != PREPARED_MAGIC {
            return Err(OwnerJournalError::Corrupt);
        }
        let identity = OwnerRequestIdentityV1::new(
            StableId::new(fields[3]).map_err(|_| OwnerJournalError::Corrupt)?,
            digest(fields[4])?,
            StableId::new(fields[5]).map_err(|_| OwnerJournalError::Corrupt)?,
            fields[6].to_owned(),
        )
        .map_err(|_| OwnerJournalError::Corrupt)?;
        let record = Self {
            trust_digest: digest(fields[1])?,
            storage_binding: digest(fields[2])?,
            identity,
        };
        if record.encode() != bytes {
            return Err(OwnerJournalError::Corrupt);
        }
        Ok(record)
    }
}

fn fields<const N: usize>(bytes: &[u8], maximum: usize) -> Result<[&str; N], OwnerJournalError> {
    if bytes.len() > maximum {
        return Err(OwnerJournalError::Capacity);
    }
    let text = std::str::from_utf8(bytes).map_err(|_| OwnerJournalError::Corrupt)?;
    let text = text.strip_suffix('\n').ok_or(OwnerJournalError::Corrupt)?;
    let mut lines = text.split('\n');
    let mut values = [""; N];
    for value in &mut values {
        *value = lines.next().ok_or(OwnerJournalError::Corrupt)?;
    }
    if lines.next().is_some() {
        return Err(OwnerJournalError::Corrupt);
    }
    Ok(values)
}

fn digest(value: &str) -> Result<Digest32, OwnerJournalError> {
    Digest32::from_str(value).map_err(|_| OwnerJournalError::Corrupt)
}
