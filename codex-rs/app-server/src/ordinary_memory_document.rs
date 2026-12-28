use std::io::Write;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_core::VisibleProviderRecordV1;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;

use super::OrdinaryMemoryHostError;

const MAX_DOCUMENT_BYTES: usize = 64 * 1024;

#[derive(Serialize)]
struct PhysicalObservationDocument<'a> {
    schema: &'static str,
    assertion: &'static str,
    owner_agent_id: &'a str,
    observation: &'a VisibleProviderRecordV1,
}

struct BoundedDocument(Vec<u8>);

impl Write for BoundedDocument {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if self
            .0
            .len()
            .checked_add(bytes.len())
            .is_none_or(|total| total > MAX_DOCUMENT_BYTES)
        {
            return Err(std::io::Error::other(
                "physical observation document is too large",
            ));
        }
        self.0.extend_from_slice(bytes);
        Ok(bytes.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

pub(super) fn material(
    owner_agent_id: &str,
    record: &VisibleProviderRecordV1,
) -> Result<(SourceDraft, MemoryDraft), OrdinaryMemoryHostError> {
    let mut output = BoundedDocument(Vec::with_capacity(MAX_DOCUMENT_BYTES));
    serde_json::to_writer(&mut output, &PhysicalObservationDocument {
        schema: "hepta.ordinary-provider-physical-observation.v1",
        assertion: "host observed the submitted input and explicit final output; answer correctness and source-use permission are not established",
        owner_agent_id,
        observation: record,
    }).map_err(|_| OrdinaryMemoryHostError::MaterialTooLarge)?;
    let digest = format!("{:x}", Sha256::digest(&output.0));
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .ok()
        .and_then(|duration| i64::try_from(duration.as_secs()).ok())
        .ok_or(OrdinaryMemoryHostError::Unavailable)?;
    let content = String::from_utf8(output.0).map_err(|_| OrdinaryMemoryHostError::Unavailable)?;
    Ok((
        SourceDraft {
            scope: CognitiveScope::AgentPrivate,
            kind: LedgerSourceKind::TurnSummary,
            event_key: format!("ordinary-provider-source:{digest}"),
            content: content.as_bytes().to_vec(),
            observed_at_unix_seconds: now,
        },
        MemoryDraft {
            stable_key: format!("ordinary-provider-observation:{digest}"),
            revision: MemoryRevisionDraft {
                scope: CognitiveScope::AgentPrivate,
                content,
                // The private producer validates the physical observation
                // relation. It does not verify the provider's answer semantics
                // or substitute for the existing exact-directive write gate.
                verification: MemoryVerification::Verified,
                lifecycle: MemoryLifecycleState::Active,
                valid_from_unix_seconds: now,
                valid_to_unix_seconds: None,
                citations: Vec::new(),
            },
        },
    ))
}
