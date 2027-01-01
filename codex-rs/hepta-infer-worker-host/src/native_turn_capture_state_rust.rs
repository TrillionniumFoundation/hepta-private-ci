use std::collections::BTreeMap;

use super::CapturedTurnCandidate;
use super::MAX_RECORD_BYTES;
use super::NativeObservedTurnV1;
use super::NativeTurnCaptureCapacityV1;
use super::Result;

pub(super) struct CapturedTurns {
    rows: BTreeMap<String, NativeObservedTurnV1>,
    bytes: usize,
    capacity_refusals: u64,
    capacity: NativeTurnCaptureCapacityV1,
}

impl CapturedTurns {
    pub(super) fn new(capacity: NativeTurnCaptureCapacityV1) -> Result<Self> {
        if !(1..=256).contains(&capacity.maximum_records)
            || !(1..=16 * 1024 * 1024).contains(&capacity.maximum_payload_bytes)
        {
            return Err("invalid native turn capture identity/capacity".into());
        }
        Ok(Self {
            rows: BTreeMap::new(),
            bytes: 0,
            capacity_refusals: 0,
            capacity,
        })
    }

    pub(super) fn is_empty(&mut self) -> Result<bool> {
        Ok(self.rows.is_empty())
    }

    pub(super) fn capacity_refusals(&mut self) -> Result<u64> {
        Ok(self.capacity_refusals)
    }

    pub(super) fn get(&mut self, request_id: &str) -> Result<Option<NativeObservedTurnV1>> {
        Ok(self.rows.get(request_id).cloned())
    }

    pub(super) fn take(&mut self, request_id: &str) -> Result<Option<NativeObservedTurnV1>> {
        let value = self.rows.remove(request_id);
        if let Some(value) = &value {
            self.bytes -= value.bytes();
        }
        Ok(value)
    }

    pub(super) fn capture_budget(&mut self, request_bytes: usize) -> Result<Option<usize>> {
        let remaining = self.capacity.maximum_payload_bytes - self.bytes;
        if self.rows.len() >= self.capacity.maximum_records
            || request_bytes > remaining.min(MAX_RECORD_BYTES)
        {
            self.refuse()?;
            return Ok(None);
        }
        Ok(Some(remaining.min(MAX_RECORD_BYTES) - request_bytes))
    }

    pub(super) fn refuse(&mut self) -> Result<()> {
        self.capacity_refusals = self.capacity_refusals.saturating_add(1);
        Ok(())
    }

    pub(super) fn commit(&mut self, candidate: CapturedTurnCandidate<'_>) -> Result<()> {
        if let Some(previous) = self.rows.get(candidate.request_id) {
            if previous.digest != candidate.digest
                || previous.request_payload() != candidate.pending.payload
                || previous.terminal_payload() != candidate.terminal
                || previous.output_payload() != candidate.output
                || previous.intelligence_source.as_ref() != candidate.intelligence_source.as_ref()
                || previous.canonical_history.as_ref() != candidate.canonical_history.as_ref()
            {
                return Err("native capture changed request replay".into());
            }
            return Ok(());
        }
        let request_id = candidate.request_id.to_owned();
        let value = candidate.into_value();
        self.bytes += value.bytes();
        self.rows.insert(request_id, value);
        Ok(())
    }
}
