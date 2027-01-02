//! Best-effort observations of receipts returned by the run coordinator.
//!
//! Keep the existing run lock during observation. These helpers acquire no
//! State/Fleet/AuthBus lock and never alter an owner's result on telemetry failure.

use super::*;

impl AgentdState {
    pub(super) fn track_intelligence_receipt(&self, receipt: &RunReceipt) {
        let Some(runner) = self.intelligence_product.get() else {
            return;
        };
        if let Ok(observed_at_ms) = unix_now_ms() {
            runner
                .telemetry()
                .observe_run_receipt(receipt, observed_at_ms);
        }
    }

    pub(super) fn observe_intelligence_receipt(&self, receipt: &RunReceipt) {
        let Some(runner) = self.intelligence_product.get() else {
            return;
        };
        if runner.telemetry().tracks_run(&receipt.run_id) {
            self.track_intelligence_receipt(receipt);
        }
    }

    pub(super) fn observe_intelligence_runs(&self, runs: &AgentRunCoordinator) {
        let Some(runner) = self.intelligence_product.get() else {
            return;
        };
        let Ok(observed_at_ms) = unix_now_ms() else {
            return;
        };
        let telemetry = runner.telemetry();
        // At most the bounded advisory set is scanned. No synthesized phase or
        // cached receipt is used after a bulk lifecycle mutation.
        for run_id in telemetry.tracked_run_ids() {
            if let Some(receipt) = runs.run(&run_id) {
                telemetry.observe_run_receipt(&receipt, observed_at_ms);
            }
        }
    }
}

#[cfg(test)]
#[path = "state_intelligence_observability_tests.rs"]
mod tests;
