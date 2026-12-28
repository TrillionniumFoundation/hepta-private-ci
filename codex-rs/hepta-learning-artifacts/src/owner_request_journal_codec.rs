//! Canonical V2 request evidence. V1 files remain untouched and require explicit
//! reconciliation because their terminal records lack the complete binding.

use std::str::FromStr;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::OwnerJournalBindingV1;
use super::OwnerJournalError;
use super::request_journal::OwnerRequestIdentityV1;
use super::request_journal::OwnerRequestOutcomeV1;
use super::request_store::MAX_OWNER_RECORD_BYTES;

pub(super) const MAX_REQUEST_RECORD_BYTES: usize = 64 * 1024;
const PREPARED_MAGIC: &str = "HEPTA-ARTIFACT-OWNER-PREPARED-V2";
const AUDIT_MAGIC: &str = "HEPTA-ARTIFACT-OWNER-AUDIT-V2";
const RESULT_MAGIC: &str = "HEPTA-ARTIFACT-OWNER-RESULT-V2";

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

pub(super) struct AuditRecordV2 {
    pub(super) prepared_digest: Digest32,
    pub(super) outcome: OwnerRequestOutcomeV1,
    pub(super) occurred_at: u64,
    pub(super) response_digest: Digest32,
}

impl AuditRecordV2 {
    pub(super) fn encode(&self) -> Vec<u8> {
        let outcome = match self.outcome {
            OwnerRequestOutcomeV1::Succeeded => "succeeded",
            OwnerRequestOutcomeV1::Rejected => "rejected",
        };
        format!(
            "{AUDIT_MAGIC}\n{}\n{outcome}\n{}\n{}\n",
            self.prepared_digest, self.occurred_at, self.response_digest
        )
        .into_bytes()
    }

    pub(super) fn decode(bytes: &[u8]) -> Result<Self, OwnerJournalError> {
        let fields = fields::<5>(bytes, MAX_REQUEST_RECORD_BYTES)?;
        if fields[0] != AUDIT_MAGIC {
            return Err(OwnerJournalError::Corrupt);
        }
        let record = Self {
            prepared_digest: digest(fields[1])?,
            outcome: match fields[2] {
                "succeeded" => OwnerRequestOutcomeV1::Succeeded,
                "rejected" => OwnerRequestOutcomeV1::Rejected,
                _ => return Err(OwnerJournalError::Corrupt),
            },
            occurred_at: fields[3].parse().map_err(|_| OwnerJournalError::Corrupt)?,
            response_digest: digest(fields[4])?,
        };
        if record.encode() != bytes {
            return Err(OwnerJournalError::Corrupt);
        }
        Ok(record)
    }
}

pub(super) struct ResultRecordV2 {
    pub(super) prepared_digest: Digest32,
    pub(super) audit_digest: Digest32,
    pub(super) response: Vec<u8>,
}

impl ResultRecordV2 {
    /// Bound the entire encoded frame before hashing or copying the response.
    pub(super) fn check_response_size(length: usize) -> Result<usize, OwnerJournalError> {
        let header = result_header(Digest32::ZERO, Digest32::ZERO, length);
        let size = length
            .checked_mul(2)
            .and_then(|size| size.checked_add(header.len()))
            .and_then(|size| size.checked_add(1))
            .ok_or(OwnerJournalError::Capacity)?;
        if size > MAX_OWNER_RECORD_BYTES {
            return Err(OwnerJournalError::Capacity);
        }
        Ok(size)
    }

    pub(super) fn encode(
        prepared_digest: Digest32,
        audit_digest: Digest32,
        response: &[u8],
    ) -> Result<Vec<u8>, OwnerJournalError> {
        let size = Self::check_response_size(response.len())?;
        let header = result_header(prepared_digest, audit_digest, response.len());
        let mut bytes = Vec::with_capacity(size);
        bytes.extend_from_slice(header.as_bytes());
        const DIGITS: &[u8; 16] = b"0123456789abcdef";
        for byte in response {
            bytes.push(DIGITS[(byte >> 4) as usize]);
            bytes.push(DIGITS[(byte & 15) as usize]);
        }
        bytes.push(b'\n');
        Ok(bytes)
    }

    pub(super) fn decode(bytes: &[u8]) -> Result<Self, OwnerJournalError> {
        let fields = fields::<5>(bytes, MAX_OWNER_RECORD_BYTES)?;
        if fields[0] != RESULT_MAGIC {
            return Err(OwnerJournalError::Corrupt);
        }
        let length: usize = fields[3].parse().map_err(|_| OwnerJournalError::Corrupt)?;
        if length.checked_mul(2) != Some(fields[4].len()) {
            return Err(OwnerJournalError::Corrupt);
        }
        let mut response = Vec::with_capacity(length);
        for pair in fields[4].as_bytes().as_chunks::<2>().0 {
            response.push((nibble(pair[0])? << 4) | nibble(pair[1])?);
        }
        let record = Self {
            prepared_digest: digest(fields[1])?,
            audit_digest: digest(fields[2])?,
            response,
        };
        if Self::encode(
            record.prepared_digest,
            record.audit_digest,
            &record.response,
        )? != bytes
        {
            return Err(OwnerJournalError::Corrupt);
        }
        Ok(record)
    }
}

fn result_header(prepared_digest: Digest32, audit_digest: Digest32, length: usize) -> String {
    format!("{RESULT_MAGIC}\n{prepared_digest}\n{audit_digest}\n{length}\n")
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

fn nibble(value: u8) -> Result<u8, OwnerJournalError> {
    match value {
        b'0'..=b'9' => Ok(value - b'0'),
        b'a'..=b'f' => Ok(value - b'a' + 10),
        _ => Err(OwnerJournalError::Corrupt),
    }
}
