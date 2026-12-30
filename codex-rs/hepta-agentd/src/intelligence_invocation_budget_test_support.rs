//! Test-only accessors for actual slot and monotonic-deadline observations.

use super::*;

impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) fn available_slots_for_test(&self) -> usize {
        self.worker_slots.available_permits()
    }
}

impl AgentdInvocationDeadlineV1 {
    pub(crate) fn monotonic_for_test(&self) -> Instant {
        self.monotonic
    }
}
