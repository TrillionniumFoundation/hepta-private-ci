//! Explicit host-installed, memory-only terminal commitments. No result bytes,
//! capture grant, durable sidecar, dataset or training permission is retained.

use std::sync::Arc;
use std::sync::Mutex;

use codex_extension_api::ToolCallOutcome;
use codex_extension_api::ToolCallSource;
use codex_extension_api::ToolName;
use codex_extension_api::ToolPolicyError;
use codex_extension_api::ToolPolicyTerminalInput;
use codex_extension_api::ToolTerminalMaterial;
use codex_hepta_contracts::ActionId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_evidence::StoredReceipt;

use crate::GovernanceState;
use crate::binding::handler_outcome;
use crate::binding::tool_action_source;

pub const TOOL_TERMINAL_OBSERVATION_PROFILE_V1: &str = "hepta.tool-terminal.memory-observation.v1";

/// Finite material status. Observed hashes a bounded canonical projection of
/// the returned ToolOutput; it does not assert a complete raw provider result.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ToolTerminalProjectionV1 {
    NoMaterial,
    Unsupported,
    Oversize,
    Observed {
        sha256: Sha256Digest,
        canonical_bytes: usize,
    },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ToolTerminalObservationAuthorityV1 {
    DenyAll,
}

/// Constructed only after the original attempt owner reads its committed V1
/// receipt. Private fields and no deserializer keep this separate from wire DTOs.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ToolTerminalObservationV1 {
    attempt_id: String,
    tool_name: ToolName,
    receipt: StoredReceipt,
    projection: ToolTerminalProjectionV1,
    digest: Sha256Digest,
}

impl ToolTerminalObservationV1 {
    pub fn attempt_id(&self) -> &str {
        &self.attempt_id
    }
    pub fn tool_name(&self) -> &ToolName {
        &self.tool_name
    }
    pub fn receipt(&self) -> &StoredReceipt {
        &self.receipt
    }
    pub fn projection(&self) -> &ToolTerminalProjectionV1 {
        &self.projection
    }
    pub fn digest(&self) -> &Sha256Digest {
        &self.digest
    }
    pub const fn authority(&self) -> ToolTerminalObservationAuthorityV1 {
        ToolTerminalObservationAuthorityV1::DenyAll
    }
}

/// One bounded metadata observation, not a history or an anti-rollback witness.
/// Clones can only read; no public operation installs caller-authored evidence.
#[derive(Clone)]
pub struct ToolTerminalObservationHandleV1(Arc<Mutex<Option<ToolTerminalObservationV1>>>);

impl ToolTerminalObservationHandleV1 {
    pub(crate) fn new() -> Self {
        Self(Arc::new(Mutex::new(None)))
    }
    pub fn latest(&self) -> Result<Option<ToolTerminalObservationV1>, ToolPolicyError> {
        self.0.lock().map(|value| value.clone()).map_err(|_| {
            ToolPolicyError::new(
                "hepta_terminal_observation_unavailable",
                "observation lock is poisoned",
            )
        })
    }

    /// The actual attempt is mandatory. A call ID or old AppServer item is not
    /// a substitute. Later original receipts can evict this single-slot view.
    pub fn for_attempt(
        &self,
        attempt_id: &str,
    ) -> Result<Option<ToolTerminalObservationV1>, ToolPolicyError> {
        Ok(self
            .latest()?
            .filter(|value| value.attempt_id == attempt_id))
    }
}

impl GovernanceState {
    pub(crate) async fn terminal_with_observation(
        &self,
        input: ToolPolicyTerminalInput<'_>,
        material: ToolTerminalMaterial,
        observations: &ToolTerminalObservationHandleV1,
    ) -> Result<(), ToolPolicyError> {
        let action_id =
            ActionId::for_tool_call(input.thread_store.level_id(), input.turn_id, input.call_id);
        // Core serializes callbacks with its dispatch-attempt terminal phase.
        // Preserve original Shadow/Enforce behavior on missing ownership or a
        // poisoned claim. A replay must never publish a second output for V1.
        if !self
            .owns_action(&action_id, input.attempt_id)
            .unwrap_or(false)
            || !bounded_identity(&input)
        {
            return self.terminal(input).await;
        }
        let attempt_id = input.attempt_id.to_string();
        let tool_name = input.tool_name.clone();
        let thread_id = input.thread_store.level_id().to_string();
        let turn_id = input.turn_id.to_string();
        let call_id = input.call_id.to_string();
        let source = tool_action_source(&input.source);
        let outcome = input.outcome;
        let host_accepted = input.host_accepted;
        let projection = match outcome {
            ToolCallOutcome::Completed { .. } => match material {
                ToolTerminalMaterial::NoMaterial => ToolTerminalProjectionV1::NoMaterial,
                ToolTerminalMaterial::Unsupported => ToolTerminalProjectionV1::Unsupported,
                ToolTerminalMaterial::Oversize => ToolTerminalProjectionV1::Oversize,
                ToolTerminalMaterial::Observed {
                    sha256,
                    canonical_bytes,
                } if canonical_bytes <= ToolTerminalMaterial::MAX_CANONICAL_BYTES => {
                    ToolTerminalProjectionV1::Observed {
                        sha256: Sha256Digest::from_sha256_output(sha256.into()),
                        canonical_bytes,
                    }
                }
                ToolTerminalMaterial::Observed { .. } => ToolTerminalProjectionV1::Oversize,
            },
            ToolCallOutcome::Blocked
            | ToolCallOutcome::Failed { .. }
            | ToolCallOutcome::Aborted
            | ToolCallOutcome::Indeterminate { .. } => ToolTerminalProjectionV1::NoMaterial,
        };
        // The actual insert result closes the read/check/write race. An
        // existing receipt or unknown commit acknowledgement never binds fresh
        // material, even when the original in-process claim is still held.
        let Some(written) = self.terminal_inserted_receipt(input).await? else {
            return Ok(());
        };
        // Readback must equal this exact successful write, not merely another
        // self-consistent V1 receipt for the same action.
        let Ok(evidence) = self.evidence.as_ref() else {
            return Ok(());
        };
        let Ok(stored) = evidence.get_action_evidence(&action_id).await else {
            return Ok(());
        };
        let Some(receipt) = stored.receipt else {
            return Ok(());
        };
        let action = &receipt.receipt.admission.action;
        if receipt.receipt != written
            || action.action_id != action_id
            || action.thread_id != thread_id
            || action.turn_id != turn_id
            || action.call_id != call_id
            || action.tool_name != tool_name.to_string()
            || action.source != source
            || receipt.receipt.host_accepted != host_accepted
            || receipt.receipt.outcome != handler_outcome(outcome, stored.authorization.is_some())
        {
            return Ok(());
        }
        let (tag, hash, bytes) = match &projection {
            ToolTerminalProjectionV1::NoMaterial => (0_u8, None, None),
            ToolTerminalProjectionV1::Unsupported => (1, None, None),
            ToolTerminalProjectionV1::Oversize => (2, None, None),
            ToolTerminalProjectionV1::Observed {
                sha256,
                canonical_bytes,
            } => (3, Some(sha256.as_str()), Some(*canonical_bytes)),
        };
        let mut encoded = BoundedMetadata(Vec::new());
        if serde_json::to_writer(
            &mut encoded,
            &(
                TOOL_TERMINAL_OBSERVATION_PROFILE_V1,
                &attempt_id,
                &tool_name,
                &receipt.receipt,
                receipt.seq,
                tag,
                hash,
                bytes,
            ),
        )
        .is_err()
        {
            return Ok(());
        }
        let observation = ToolTerminalObservationV1 {
            attempt_id,
            tool_name,
            receipt,
            projection,
            digest: Sha256Digest::for_bytes(&encoded.0),
        };
        if let Ok(mut slot) = observations.0.lock()
            && slot
                .as_ref()
                .is_none_or(|prior| prior.receipt.seq < observation.receipt.seq)
        {
            *slot = Some(observation);
        }
        Ok(())
    }
}

fn bounded_identity(input: &ToolPolicyTerminalInput<'_>) -> bool {
    let bounded = |value: &str| !value.is_empty() && value.len() <= 256;
    [
        input.thread_store.level_id(),
        input.turn_id,
        input.call_id,
        input.attempt_id,
        input.tool_name.name.as_str(),
    ]
    .into_iter()
    .all(bounded)
        && input
            .tool_name
            .namespace
            .as_ref()
            .is_none_or(|value| value.len() <= 256)
        && match &input.source {
            ToolCallSource::Direct | ToolCallSource::DirectPlaintextMessage => true,
            ToolCallSource::CodeMode {
                cell_id,
                runtime_tool_call_id,
            } => bounded(cell_id) && bounded(runtime_tool_call_id),
        }
}

// Bound retained receipt metadata as well as the result projection. Rejecting
// this optional view never changes the original terminal's result.
struct BoundedMetadata(Vec<u8>);

impl std::io::Write for BoundedMetadata {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        self.0
            .len()
            .checked_add(bytes.len())
            .filter(|size| *size <= 16 * 1024)
            .ok_or_else(|| std::io::Error::other("terminal metadata byte bound"))?;
        self.0.extend_from_slice(bytes);
        Ok(bytes.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}
