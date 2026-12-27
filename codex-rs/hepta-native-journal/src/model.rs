//! Historical wire-compatible data labels, not verified platform receipts.
//! `grant_digest` and terminal fields are caller-supplied records. This crate
//! cannot verify a grant, dispatch an effect, or certify external completion.

use std::fmt;

use serde::Deserialize;
use serde::Serialize;
use sha2::Digest as _;
use sha2::Sha256;

use crate::error::ShellError;

pub const MAX_STABLE_ID_BYTES: usize = 128;

pub fn validate_stable_id(value: &str, name: &'static str) -> Result<(), ShellError> {
    if value.is_empty()
        || value.len() > MAX_STABLE_ID_BYTES
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'.' | b'_' | b':' | b'-'))
    {
        return Err(ShellError::InvalidInput(format!(
            "{name} must be a bounded stable identifier"
        )));
    }
    Ok(())
}

pub fn validate_digest(value: &str, name: &'static str) -> Result<(), ShellError> {
    if value.len() != 64
        || value == "0".repeat(/*n*/ 64)
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(ShellError::InvalidInput(format!(
            "{name} must be a non-zero lowercase SHA-256 digest"
        )));
    }
    Ok(())
}

pub fn sha256_bytes(bytes: impl AsRef<[u8]>) -> [u8; 32] {
    Sha256::digest(bytes.as_ref()).into()
}

pub fn sha256_hex(bytes: impl AsRef<[u8]>) -> String {
    let digest = sha256_bytes(bytes);
    let mut out = String::with_capacity(/*capacity*/ 64);
    for byte in digest {
        use std::fmt::Write as _;
        let _ = write!(&mut out, "{byte:02x}");
    }
    out
}

#[derive(Debug, Clone, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct SessionIncarnation {
    pub endpoint_id: String,
    pub session_id: String,
    pub generation: u64,
}

impl SessionIncarnation {
    pub fn validate(&self) -> Result<(), ShellError> {
        validate_stable_id(&self.endpoint_id, "endpoint_id")?;
        validate_stable_id(&self.session_id, "session_id")?;
        if self.generation == 0 {
            return Err(ShellError::InvalidInput(
                "session generation must be positive".to_owned(),
            ));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct OperationKey {
    pub session_id: String,
    pub session_generation: u64,
    pub operation_id: String,
}

impl OperationKey {
    pub fn new(session: &SessionIncarnation, operation_id: &str) -> Result<Self, ShellError> {
        validate_stable_id(operation_id, "operation_id")?;
        Ok(Self {
            session_id: session.session_id.clone(),
            session_generation: session.generation,
            operation_id: operation_id.to_owned(),
        })
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PlatformAction {
    OpenPath,
    RevealPath,
    CopyText,
    Notify,
}

impl fmt::Display for PlatformAction {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::OpenPath => "open_path",
            Self::RevealPath => "reveal_path",
            Self::CopyText => "copy_text",
            Self::Notify => "notify",
        })
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TerminalStatus {
    Succeeded,
    Failed,
    Rejected,
    Quarantined,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PlatformReceipt {
    pub key: OperationKey,
    pub action: PlatformAction,
    pub payload_digest: String,
    pub terminal_status: Option<TerminalStatus>,
    pub outcome_digest: Option<String>,
    pub terminal_observed: bool,
    #[serde(default)]
    pub observation_closed: bool,
    /// Only an indeterminate phase can end automatic observation.
    #[serde(default)]
    pub can_close_observation: bool,
    #[serde(default)]
    pub may_have_executed: bool,
}

impl PlatformReceipt {
    pub fn indeterminate(
        key: OperationKey,
        action: PlatformAction,
        payload_digest: String,
    ) -> Self {
        Self {
            key,
            action,
            payload_digest,
            terminal_status: None,
            outcome_digest: None,
            terminal_observed: false,
            observation_closed: false,
            can_close_observation: true,
            may_have_executed: true,
        }
    }
}
