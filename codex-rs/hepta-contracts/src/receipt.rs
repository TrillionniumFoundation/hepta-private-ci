use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;

use crate::ActionId;
use crate::DecisionId;
use crate::ReceiptId;

pub const GOVERNANCE_SCHEMA_VERSION: u32 = 1;

#[derive(Clone, Debug, Deserialize, Eq, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(transparent)]
pub struct Sha256Digest(String);

impl Sha256Digest {
    pub fn for_bytes(bytes: &[u8]) -> Self {
        Self::from_sha256_output(Sha256::digest(bytes))
    }

    /// Wraps the exact output of an already-populated SHA-256 hasher.
    ///
    /// This avoids formatting and reparsing a digest when callers hash a
    /// bounded stream instead of retaining all source bytes in memory.
    pub fn from_sha256_output(output: sha2::digest::Output<Sha256>) -> Self {
        // The digest is already validated output from the same SHA-256
        // implementation. Encode its exact bytes without a formatter call
        // for each byte; full row and chain verification remains unchanged.
        const HEX: &[u8; 16] = b"0123456789abcdef";
        // Fill the fixed-width ASCII bytes before constructing the String.
        let mut encoded = vec![0_u8; 64];
        for (pair, &byte) in encoded
            .as_chunks_mut::<2>()
            .0
            .iter_mut()
            .zip(output.iter())
        {
            pair[0] = HEX[usize::from(byte >> 4)];
            pair[1] = HEX[usize::from(byte & 0x0f)];
        }
        // The table emits ASCII. Retain the standard formatter's exact digest
        // if UTF-8 conversion ever fails, without introducing a panic path.
        match String::from_utf8(encoded) {
            Ok(encoded) => Self(encoded),
            Err(_) => Self::format_output_fallback(&output),
        }
    }

    #[cold]
    #[inline(never)]
    fn format_output_fallback(output: &sha2::digest::Output<Sha256>) -> Self {
        Self(format!("{output:x}"))
    }

    pub fn parse(value: impl Into<String>) -> Result<Self, String> {
        let value = value.into();
        if value.len() != 64
            || !value
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        {
            return Err(
                "SHA-256 digests must contain exactly 64 lowercase hexadecimal characters"
                    .to_string(),
            );
        }
        Ok(Self(value))
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ToolActionSource {
    Direct,
    DirectPlaintextMessage,
    CodeMode {
        cell_id: String,
        runtime_tool_call_id: String,
    },
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
pub struct ToolAction {
    pub schema_version: u32,
    pub action_id: ActionId,
    pub thread_id: String,
    pub turn_id: String,
    pub call_id: String,
    pub tool_name: String,
    pub source: ToolActionSource,
    pub payload_sha256: Sha256Digest,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum GovernanceMode {
    Shadow,
    Enforce,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum PolicyPhase {
    Admission,
    Authorization,
}

impl PolicyPhase {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Admission => "admission",
            Self::Authorization => "authorization",
        }
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "decision", rename_all = "snake_case")]
pub enum GovernanceDecision {
    NotEvaluated,
    Allow,
    Block { reason_code: String },
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
pub struct PolicyStamp {
    pub policy_id: String,
    pub revision: u64,
    pub content_sha256: Sha256Digest,
}

impl PolicyStamp {
    pub fn new(policy_id: impl Into<String>, revision: u64, canonical_content: &[u8]) -> Self {
        Self {
            policy_id: policy_id.into(),
            revision,
            content_sha256: Sha256Digest::for_bytes(canonical_content),
        }
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
pub struct GovernanceDecisionRecord {
    pub decision_id: DecisionId,
    pub action: ToolAction,
    pub phase: PolicyPhase,
    pub mode: GovernanceMode,
    pub policy: PolicyStamp,
    pub decision: GovernanceDecision,
}

impl GovernanceDecisionRecord {
    pub fn new(
        action: ToolAction,
        phase: PolicyPhase,
        mode: GovernanceMode,
        policy: PolicyStamp,
        decision: GovernanceDecision,
    ) -> Self {
        Self {
            decision_id: DecisionId::for_action(&action.action_id, phase.as_str()),
            action,
            phase,
            mode,
            policy,
            decision,
        }
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "outcome", rename_all = "snake_case")]
pub enum HandlerOutcome {
    HandlerCompleted { reported_success: bool },
    Blocked,
    HandlerFailed { handler_executed: bool },
    Aborted,
    Indeterminate { reason_code: String },
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
pub struct GovernanceReceipt {
    pub receipt_id: ReceiptId,
    pub action_id: ActionId,
    pub admission: GovernanceDecisionRecord,
    pub authorization: Option<GovernanceDecisionRecord>,
    pub host_accepted: bool,
    pub outcome: HandlerOutcome,
}

impl GovernanceReceipt {
    pub fn new(
        admission: GovernanceDecisionRecord,
        authorization: Option<GovernanceDecisionRecord>,
        host_accepted: bool,
        outcome: HandlerOutcome,
    ) -> Self {
        let action_id = admission.action.action_id.clone();
        Self {
            receipt_id: ReceiptId::for_action(&action_id),
            action_id,
            admission,
            authorization,
            host_accepted,
            outcome,
        }
    }
}

#[cfg(test)]
mod digest_output_tests {
    use super::Sha256Digest;
    use sha2::Digest;
    use sha2::Sha256;

    #[test]
    fn canonical_output_encoding_matches_the_original_for_every_byte() -> Result<(), String> {
        for first in 0..=u8::MAX {
            let bytes = std::array::from_fn::<_, 32, _>(|index| first.wrapping_add(index as u8));
            let output: sha2::digest::Output<Sha256> = bytes.into();
            let expected = format!("{output:x}");
            let actual = Sha256Digest::from_sha256_output(output);
            assert_eq!(actual.as_str(), expected);
            assert_eq!(Sha256Digest::parse(expected)?, actual);
        }
        Ok(())
    }

    #[test]
    fn one_shot_and_streaming_preserve_original_digest_bytes() {
        for length in [0, 1, 55, 56, 63, 64, 65, 1_024, 65_536] {
            let bytes = (0..length).map(|index| index as u8).collect::<Vec<_>>();
            let expected = format!("{:x}", Sha256::digest(&bytes));
            assert_eq!(Sha256Digest::for_bytes(&bytes).as_str(), expected);
            for chunk_size in [1, 13, 64, 1_024] {
                let mut hasher = Sha256::new();
                for chunk in bytes.chunks(chunk_size) {
                    hasher.update(chunk);
                }
                assert_eq!(
                    Sha256Digest::from_sha256_output(hasher.finalize()).as_str(),
                    expected
                );
            }
        }
    }
}
