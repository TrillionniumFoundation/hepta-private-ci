//! Bounded advisory phase dwell; authoritative lifecycle state remains in the coordinator.

use crate::RunPhase;
use crate::RunReceipt;
use std::collections::BTreeMap;
use std::sync::Mutex;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

const RUN_PHASE_COUNT: usize = 8;
const MAX_TRACKED_RUN_DWELL: usize = 1_024;
const MAX_RUN_ID_BYTES: usize = 128;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdIntelligenceRunPhaseDurationV1 {
    pub phase: RunPhase,
    pub elapsed_ms: u64,
    pub current: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdIntelligenceRunDwellSnapshotV1 {
    pub run_id: String,
    pub observed_at_ms: u64,
    pub current_phase_entered_at_ms: u64,
    pub durations: Vec<AgentdIntelligenceRunPhaseDurationV1>,
}

#[derive(Clone, Debug)]
struct RunDwellRecord {
    phase: RunPhase,
    revision: u64,
    entered_at_ms: u64,
    last_observed_at_ms: u64,
    accumulated_ms: [u64; RUN_PHASE_COUNT],
}

#[derive(Default)]
pub(super) struct RunDwellTracker {
    records: Mutex<BTreeMap<String, RunDwellRecord>>,
    evictions: AtomicU64,
}

impl RunDwellTracker {
    pub(super) fn observe(&self, receipt: &RunReceipt, observed_at_ms: u64) {
        if receipt.run_id.is_empty() || receipt.run_id.len() > MAX_RUN_ID_BYTES {
            return;
        }
        let Ok(mut records) = self.records.lock() else {
            return;
        };
        if let Some(record) = records.get_mut(&receipt.run_id) {
            if observed_at_ms < record.last_observed_at_ms {
                return;
            }
            // A released, closed run may later be admitted with the same public ID.
            // Only a real fresh admission resets that advisory history.
            let fresh_admission = receipt.phase == RunPhase::Admitted
                && receipt.revision == 1
                && !receipt.idempotent
                && matches!(
                    record.phase,
                    RunPhase::Cancelled | RunPhase::Succeeded | RunPhase::Failed
                );
            if !fresh_admission {
                if receipt.revision < record.revision
                    || (receipt.revision == record.revision && receipt.phase != record.phase)
                {
                    return;
                }
                record.revision = receipt.revision;
                record.last_observed_at_ms = observed_at_ms;
                if receipt.phase == record.phase {
                    return;
                }
                let elapsed = observed_at_ms.saturating_sub(record.entered_at_ms);
                let slot = &mut record.accumulated_ms[run_phase_index(record.phase)];
                *slot = slot.saturating_add(elapsed);
                record.phase = receipt.phase;
                record.entered_at_ms = observed_at_ms;
                return;
            }
        } else if records.len() >= MAX_TRACKED_RUN_DWELL {
            let oldest_key = records
                .iter()
                .min_by_key(|(_, value)| value.entered_at_ms)
                .map(|(key, _)| key.clone());
            if let Some(key) = oldest_key {
                records.remove(&key);
                super::saturating_increment(&self.evictions);
            }
        }
        records.insert(
            receipt.run_id.clone(),
            RunDwellRecord {
                phase: receipt.phase,
                revision: receipt.revision,
                entered_at_ms: observed_at_ms,
                last_observed_at_ms: observed_at_ms,
                accumulated_ms: [0; RUN_PHASE_COUNT],
            },
        );
    }

    pub(super) fn tracks(&self, run_id: &str) -> bool {
        self.records
            .lock()
            .is_ok_and(|records| records.contains_key(run_id))
    }

    pub(super) fn tracked_run_ids(&self) -> Vec<String> {
        self.records
            .lock()
            .map(|records| records.keys().cloned().collect())
            .unwrap_or_default()
    }

    pub(super) fn counts(&self) -> (u64, u64) {
        let count = self
            .records
            .lock()
            .ok()
            .and_then(|records| u64::try_from(records.len()).ok())
            .unwrap_or(u64::MAX);
        (count, self.evictions.load(Ordering::Acquire))
    }

    pub(super) fn snapshot(
        &self,
        run_id: &str,
        observed_at_ms: u64,
    ) -> Option<AgentdIntelligenceRunDwellSnapshotV1> {
        let records = self.records.lock().ok()?;
        let record = records.get(run_id)?;
        if observed_at_ms < record.last_observed_at_ms {
            return None;
        }
        let current_elapsed = observed_at_ms.saturating_sub(record.entered_at_ms);
        let durations = run_phase_order()
            .into_iter()
            .map(|phase| {
                let mut elapsed_ms = record.accumulated_ms[run_phase_index(phase)];
                let current = phase == record.phase;
                if current {
                    elapsed_ms = elapsed_ms.saturating_add(current_elapsed);
                }
                AgentdIntelligenceRunPhaseDurationV1 {
                    phase,
                    elapsed_ms,
                    current,
                }
            })
            .collect();
        Some(AgentdIntelligenceRunDwellSnapshotV1 {
            run_id: run_id.to_string(),
            observed_at_ms,
            current_phase_entered_at_ms: record.entered_at_ms,
            durations,
        })
    }
}

fn run_phase_order() -> [RunPhase; RUN_PHASE_COUNT] {
    [
        RunPhase::Admitted,
        RunPhase::ContextAttached,
        RunPhase::Dispatched,
        RunPhase::Cancelling,
        RunPhase::Cancelled,
        RunPhase::Succeeded,
        RunPhase::Failed,
        RunPhase::Indeterminate,
    ]
}

const fn run_phase_index(phase: RunPhase) -> usize {
    match phase {
        RunPhase::Admitted => 0,
        RunPhase::ContextAttached => 1,
        RunPhase::Dispatched => 2,
        RunPhase::Cancelling => 3,
        RunPhase::Cancelled => 4,
        RunPhase::Succeeded => 5,
        RunPhase::Failed => 6,
        RunPhase::Indeterminate => 7,
    }
}

#[cfg(test)]
#[path = "intelligence_observability_dwell_tests.rs"]
mod tests;
