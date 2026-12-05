//! Canonical checksum-bound V2 terminal and audit records. Legacy results that
//! omitted the response digest are not silently adopted as equivalent evidence.

use super::OwnerCommandOutcomeV1;
use super::OwnerJournalError;
use super::OwnerStoredResultV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::str::FromStr;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct RequestIdentity {
    pub request_id: StableId,
    request_digest: Digest32,
    client_id: StableId,
    action: String,
}

impl RequestIdentity {
    pub(super) fn new(
        request_id: &StableId,
        request_digest: Digest32,
        client_id: &StableId,
        action: &str,
    ) -> Result<Self, OwnerJournalError> {
        if action.is_empty()
            || action.len() > 64
            || !action
                .bytes()
                .all(|byte| byte.is_ascii_lowercase() || byte == b'_')
        {
            return Err(OwnerJournalError::Corrupt);
        }
        Ok(Self {
            request_id: request_id.clone(),
            request_digest,
            client_id: client_id.clone(),
            action: action.to_owned(),
        })
    }
    pub(super) fn encode(&self) -> Vec<u8> {
        format!(
            "HEPTA-ARTIFACT-OWNER-PREPARED-V1\n{}\n{}\n{}\n{}\n",
            self.request_id, self.request_digest, self.client_id, self.action
        )
        .into_bytes()
    }
}

pub(super) struct TerminalRecord {
    pub identity: RequestIdentity,
    pub occurred_at: u64,
    pub result: OwnerStoredResultV1,
}

impl TerminalRecord {
    fn body(&self) -> String {
        format!(
            "HEPTA-ARTIFACT-OWNER-RESULT-V2\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n",
            self.identity.request_id,
            self.identity.request_digest,
            self.identity.client_id,
            self.identity.action,
            self.occurred_at,
            outcome_name(self.result.outcome),
            self.result.should_shutdown,
            self.result.response.len(),
            Digest32::of_bytes(&self.result.response),
            encode_hex(&self.result.response)
        )
    }
    pub(super) fn encode(&self) -> Vec<u8> {
        let body = self.body();
        format!("{body}{}\n", Digest32::of_bytes(body.as_bytes())).into_bytes()
    }
    pub(super) fn audit_bytes(&self) -> Vec<u8> {
        format!(
            "HEPTA-ARTIFACT-OWNER-AUDIT-V2\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n",
            self.identity.request_id,
            self.identity.request_digest,
            self.identity.client_id,
            self.identity.action,
            outcome_name(self.result.outcome),
            self.occurred_at,
            Digest32::of_bytes(&self.result.response),
            Digest32::of_bytes(&self.encode())
        )
        .into_bytes()
    }
    pub(super) fn decode(bytes: &[u8]) -> Result<Self, OwnerJournalError> {
        let text = std::str::from_utf8(bytes).map_err(|_| OwnerJournalError::Corrupt)?;
        let lines: Vec<_> = text.lines().collect();
        if lines.len() != 12
            || lines[0] != "HEPTA-ARTIFACT-OWNER-RESULT-V2"
            || !text.ends_with('\n')
        {
            return Err(OwnerJournalError::Corrupt);
        }
        let identity = RequestIdentity::new(
            &StableId::new(lines[1].to_owned()).map_err(|_| OwnerJournalError::Corrupt)?,
            Digest32::from_str(lines[2]).map_err(|_| OwnerJournalError::Corrupt)?,
            &StableId::new(lines[3].to_owned()).map_err(|_| OwnerJournalError::Corrupt)?,
            lines[4],
        )?;
        let occurred_at = lines[5]
            .parse::<u64>()
            .map_err(|_| OwnerJournalError::Corrupt)?;
        let outcome = match lines[6] {
            "success" => OwnerCommandOutcomeV1::Success,
            "error" => OwnerCommandOutcomeV1::Error,
            _ => return Err(OwnerJournalError::Corrupt),
        };
        let should_shutdown = match lines[7] {
            "true"
                if identity.action == "shutdown" && outcome == OwnerCommandOutcomeV1::Success =>
            {
                true
            }
            "false" => false,
            _ => return Err(OwnerJournalError::Corrupt),
        };
        let length = lines[8]
            .parse::<usize>()
            .map_err(|_| OwnerJournalError::Corrupt)?;
        let response = decode_hex(lines[10])?;
        if response.len() != length || Digest32::of_bytes(&response).to_string() != lines[9] {
            return Err(OwnerJournalError::Corrupt);
        }
        let result = Self {
            identity,
            occurred_at,
            result: OwnerStoredResultV1 {
                response,
                should_shutdown,
                outcome,
            },
        };
        if result.encode() != bytes {
            return Err(OwnerJournalError::Corrupt);
        }
        Ok(result)
    }
}

const fn outcome_name(value: OwnerCommandOutcomeV1) -> &'static str {
    match value {
        OwnerCommandOutcomeV1::Success => "success",
        OwnerCommandOutcomeV1::Error => "error",
    }
}
fn encode_hex(bytes: &[u8]) -> String {
    const DIGITS: &[u8; 16] = b"0123456789abcdef";
    let mut output = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        output.push(DIGITS[(byte >> 4) as usize] as char);
        output.push(DIGITS[(byte & 15) as usize] as char);
    }
    output
}
fn decode_hex(text: &str) -> Result<Vec<u8>, OwnerJournalError> {
    if !text.len().is_multiple_of(2) {
        return Err(OwnerJournalError::Corrupt);
    }
    let nibble = |byte| match byte {
        b'0'..=b'9' => Some(byte - b'0'),
        b'a'..=b'f' => Some(byte - b'a' + 10),
        _ => None,
    };
    text.as_bytes()
        .chunks_exact(2)
        .map(|pair| {
            Ok((nibble(pair[0]).ok_or(OwnerJournalError::Corrupt)? << 4)
                | nibble(pair[1]).ok_or(OwnerJournalError::Corrupt)?)
        })
        .collect()
}
