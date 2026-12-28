//! The run owner's bounded append-only effect and lifecycle frontier.
//!
//! No new authority or execution owner is introduced. The existing coordinator
//! holds this file under its mutex. Decisions are persisted before publication;
//! an uncertain write permanently fences this instance. Complete invalid frames
//! and torn tails fail closed, and are never silently discarded on recovery.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::io::BufRead;
use std::io::BufReader;
use std::io::Read;
#[cfg(test)]
use std::io::Write;
use std::path::Path;

use codex_hepta_agent_protocol::CodexEffectBinding;
use codex_hepta_agent_protocol::CodexEffectDecision;
use codex_hepta_agent_protocol::CodexEffectReceipt;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use crate::AgentRunError;
use crate::codex_effect_file::CodexEffectFile;
use crate::lane_b_runtime::RunRecord;

#[path = "codex_effect_lifecycle.rs"]
mod lifecycle;
pub(crate) use lifecycle::SavedRevision;

#[derive(Deserialize)]
struct EnvelopeVersion {
    schema: u32,
}

const MAX_FRAME: usize = 4096;
const MAX_BYTES: u64 = 32 * 1024 * 1024;
const MAX_RECORDS: usize = 16_384;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct Frame {
    schema: u32,
    agent_id: String,
    predecessor: String,
    receipt: CodexEffectReceipt,
    legacy: bool,
}

#[derive(Debug)]
pub(crate) struct CodexEffectJournal {
    file: CodexEffectFile,
    agent_id: String,
    predecessor: String,
    bytes: u64,
    records: BTreeMap<String, Frame>,
    owners: BTreeMap<String, RunRecord>,
    released: BTreeMap<String, RunRecord>,
    revisions: BTreeMap<(String, u64), SavedRevision>,
    decision_owners: BTreeMap<String, RunRecord>,
    reopened: BTreeSet<String>,
    incarnations: BTreeSet<u64>,
    maximum_incarnation: u64,
    failed: bool,
}

impl CodexEffectJournal {
    pub(crate) fn open(path: &Path, agent_id: &str) -> Result<Self, AgentRunError> {
        if !path.is_absolute() || agent_id.is_empty() || agent_id.len() > 128 {
            return Err(AgentRunError::InvalidIdentity("effect frontier"));
        }
        let file = CodexEffectFile::open(path, MAX_BYTES)?;
        let mut result = Self {
            file,
            agent_id: agent_id.to_string(),
            predecessor: "0".repeat(/*n*/ 64),
            bytes: 0,
            records: BTreeMap::new(),
            owners: BTreeMap::new(),
            released: BTreeMap::new(),
            revisions: BTreeMap::new(),
            decision_owners: BTreeMap::new(),
            reopened: BTreeSet::new(),
            incarnations: BTreeSet::new(),
            maximum_incarnation: 0,
            failed: false,
        };
        result.file.validate(/*expected_bytes*/ None)?;
        let mut reader = BufReader::new(result.file.reader()?);
        loop {
            let mut bytes = Vec::new();
            let count = reader
                .by_ref()
                .take(MAX_FRAME as u64 + 1)
                .read_until(b'\n', &mut bytes)
                .map_err(unavailable)?;
            if count == 0 {
                break;
            }
            if count > MAX_FRAME || !bytes.ends_with(b"\n") {
                return Err(AgentRunError::EffectFrontierCorrupt);
            }
            result.bytes += count as u64;
            if result.bytes > MAX_BYTES {
                return Err(AgentRunError::CapacityExceeded);
            }
            let version: EnvelopeVersion =
                serde_json::from_slice(&bytes).map_err(|_| AgentRunError::EffectFrontierCorrupt)?;
            match version.schema {
                1 => {
                    let frame: Frame = serde_json::from_slice(&bytes)
                        .map_err(|_| AgentRunError::EffectFrontierCorrupt)?;
                    validate_frame(&frame)?;
                    if frame.agent_id != result.agent_id
                        || frame.predecessor != result.predecessor
                        || result.records.contains_key(&frame.receipt.binding.run_id)
                        || result.owners.contains_key(&frame.receipt.binding.run_id)
                        || result.released.contains_key(&frame.receipt.binding.run_id)
                    {
                        return Err(AgentRunError::EffectFrontierCorrupt);
                    }
                    if result.retained_run_count() >= MAX_RECORDS {
                        return Err(AgentRunError::CapacityExceeded);
                    }
                    result
                        .records
                        .insert(frame.receipt.binding.run_id.clone(), frame);
                }
                2 | 3 => result.replay_owner_frame(&bytes)?,
                _ => return Err(AgentRunError::EffectFrontierCorrupt),
            }
            result.predecessor = Digest32::of_bytes(&bytes).to_string();
        }
        // A new directory entry and all replayed bytes must be durable before
        // this owner can acknowledge any decision.
        result.reopened = result.records.keys().cloned().collect();
        result.file.sync()?;
        result.file.sync_directory()?;
        result.validate_current()?;
        Ok(result)
    }

    #[cfg(all(test, windows))]
    pub(crate) fn bytes_for_test(&mut self, path: &Path) -> std::io::Result<Vec<u8>> {
        self.file.bytes_for_test(path)
    }

    fn validate_path(&self) -> Result<(), AgentRunError> {
        self.file.validate(Some(self.bytes))
    }

    pub(crate) fn validate_current(&self) -> Result<(), AgentRunError> {
        if self.failed {
            return Err(AgentRunError::EffectFrontierUnavailable);
        }
        self.validate_path()
    }

    pub(crate) fn contains(&self, run_id: &str) -> bool {
        self.records.contains_key(run_id)
    }

    pub(crate) fn has_retained_run_identity(&self, run_id: &str) -> bool {
        self.contains(run_id)
            || self.owners.contains_key(run_id)
            || self.released.contains_key(run_id)
    }

    fn retained_run_count(&self) -> usize {
        self.records.len()
            + self
                .owners
                .keys()
                .filter(|run| !self.records.contains_key(*run))
                .count()
            + self
                .released
                .keys()
                .filter(|run| !self.records.contains_key(*run))
                .count()
    }

    pub(crate) fn released_run(&self, run_id: &str) -> Option<&RunRecord> {
        self.released.get(run_id)
    }

    /// Observe an exact previously committed decision without issuing a permit.
    pub(crate) fn effect_status(
        &self,
        binding: &CodexEffectBinding,
    ) -> Result<Option<CodexEffectReceipt>, AgentRunError> {
        binding
            .validate()
            .map_err(|_| AgentRunError::InvalidIdentity("Codex effect binding"))?;
        self.validate_current()?;
        let Some(frame) = self.records.get(&binding.run_id) else {
            return Ok(None);
        };
        if frame.legacy || &frame.receipt.binding != binding {
            return Err(AgentRunError::Conflict);
        }
        let mut receipt = frame.receipt.clone();
        receipt.idempotent = true;
        Ok(Some(receipt))
    }

    pub(crate) fn replay(
        &self,
        binding: &CodexEffectBinding,
        decision: CodexEffectDecision,
        reason: Option<&str>,
    ) -> Result<Option<CodexEffectReceipt>, AgentRunError> {
        if self.failed {
            return Err(AgentRunError::EffectFrontierUnavailable);
        }
        self.validate_path()?;
        let Some(frame) = self.records.get(&binding.run_id) else {
            return Ok(None);
        };
        if frame.legacy
            || &frame.receipt.binding != binding
            || frame.receipt.decision != decision
            || frame.receipt.reason.as_deref() != reason
        {
            return Err(AgentRunError::Conflict);
        }
        let mut receipt = frame.receipt.clone();
        receipt.idempotent = true;
        Ok(Some(receipt))
    }
}

fn validate_frame(frame: &Frame) -> Result<(), AgentRunError> {
    frame
        .receipt
        .binding
        .validate()
        .map_err(|_| AgentRunError::EffectFrontierCorrupt)?;
    if frame.schema != 1
        || frame.receipt.idempotent
        || frame.receipt.owner_revision != frame.receipt.binding.expected_revision + 1
        || (frame.legacy && frame.receipt.decision != CodexEffectDecision::Entered)
    {
        return Err(AgentRunError::EffectFrontierCorrupt);
    }
    match (frame.receipt.decision, frame.receipt.reason.as_deref()) {
        (CodexEffectDecision::Entered, None) => Ok(()),
        (CodexEffectDecision::AbortedBeforeEffect, Some(reason))
            if !reason.trim().is_empty() && reason.len() <= 512 && !reason.contains('\0') =>
        {
            Ok(())
        }
        _ => Err(AgentRunError::EffectFrontierCorrupt),
    }
}

fn unavailable(_: std::io::Error) -> AgentRunError {
    AgentRunError::EffectFrontierUnavailable
}

#[cfg(test)]
pub(crate) fn crash_cut(cut: &str) {
    if std::env::var("HEPTA_CODEX_OWNER_CRASH_CUT").ok().as_deref() == Some(cut) {
        println!("HEPTA_CODEX_CUT_REACHED");
        std::io::stdout().flush().unwrap();
        loop {
            std::thread::park();
        }
    }
}
