//! Bounded read-only telemetry for the actual authority maintenance task.
//!
//! One latest observation and two counters are retained. This is an in-process
//! exporter boundary, not an installed network endpoint or a durable audit log.

use std::sync::Mutex;

use codex_hepta_authbus::AuthorityMaintenanceReport;

use crate::AgentdError;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdAuthBusMaintenanceObservation {
    pub trusted_time_ms: u64,
    pub trusted_source_revision: u64,
    pub report: AuthorityMaintenanceReport,
}

impl AgentdAuthBusMaintenanceObservation {
    pub fn permits_readiness(&self) -> bool {
        !self.report.snapshot.checkpoint_dirty
            && !self.report.snapshot.recovery_required
            && self.report.snapshot.expired_active_reservations == 0
    }
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct AgentdAuthBusMaintenanceStatus {
    pub available: bool,
    pub successful_ticks: u64,
    pub failed_ticks: u64,
    pub latest: Option<AgentdAuthBusMaintenanceObservation>,
}

/// Readers obtain observations only. No host, issuer handle, signed input or
/// database writer is exposed by retaining this telemetry handle.
#[derive(Default)]
pub struct AgentdAuthBusMaintenanceMetrics {
    state: Mutex<AgentdAuthBusMaintenanceStatus>,
}

impl AgentdAuthBusMaintenanceMetrics {
    pub fn snapshot(&self) -> Result<AgentdAuthBusMaintenanceStatus, AgentdError> {
        self.state
            .lock()
            .map(|state| state.clone())
            .map_err(|_| poisoned())
    }

    /// Fixed metric names and types; owner/principal/message identifiers never
    /// become labels. A previous observation remains visible with available=0
    /// during a new time request, cancellation or failure. No missing sample is
    /// rendered as a successful empty checkpoint or an invented current time.
    pub fn prometheus_text(&self) -> Result<String, AgentdError> {
        let state = self.snapshot()?;
        let ready = state.available
            && state
                .latest
                .as_ref()
                .is_some_and(AgentdAuthBusMaintenanceObservation::permits_readiness);
        let mut output = String::new();
        metric(
            &mut output,
            "authbus_maintenance_available",
            "gauge",
            u64::from(state.available),
        );
        metric(
            &mut output,
            "authbus_maintenance_ready",
            "gauge",
            u64::from(ready),
        );
        metric(
            &mut output,
            "authbus_maintenance_ticks_total",
            "counter",
            state.successful_ticks,
        );
        metric(
            &mut output,
            "authbus_maintenance_failures_total",
            "counter",
            state.failed_ticks,
        );
        if let Some(observation) = state.latest {
            let snapshot = observation.report.snapshot;
            metric(
                &mut output,
                "authbus_maintenance_trusted_time_ms",
                "gauge",
                observation.trusted_time_ms,
            );
            metric(
                &mut output,
                "authbus_maintenance_source_revision",
                "gauge",
                observation.trusted_source_revision,
            );
            metric(
                &mut output,
                "authbus_checkpoint_generation",
                "gauge",
                snapshot.checkpoint.generation,
            );
            metric(
                &mut output,
                "authbus_checkpoint_dirty",
                "gauge",
                u64::from(snapshot.checkpoint_dirty),
            );
            metric(
                &mut output,
                "authbus_recovery_required",
                "gauge",
                u64::from(snapshot.recovery_required),
            );
            metric(
                &mut output,
                "authbus_active_reservations",
                "gauge",
                snapshot.active_reservations,
            );
            metric(
                &mut output,
                "authbus_expired_active_reservations",
                "gauge",
                snapshot.expired_active_reservations,
            );
            metric(
                &mut output,
                "authbus_indeterminate_reservations",
                "gauge",
                snapshot.indeterminate_reservations,
            );
            if let Some(expired_at) = snapshot.oldest_expired_at_ms {
                metric(
                    &mut output,
                    "authbus_oldest_expired_reservation_age_ms",
                    "gauge",
                    observation.trusted_time_ms.saturating_sub(expired_at),
                );
            }
        }
        Ok(output)
    }

    pub(crate) fn publish(
        &self,
        observation: AgentdAuthBusMaintenanceObservation,
    ) -> Result<(), AgentdError> {
        let mut state = self.state.lock().map_err(|_| poisoned())?;
        let count = state.successful_ticks.checked_add(1).ok_or_else(|| {
            AgentdError::Protocol("AuthBus maintenance telemetry counter exhausted".to_string())
        })?;
        state.successful_ticks = count;
        state.latest = Some(observation);
        state.available = true;
        Ok(())
    }

    pub(crate) fn failure(&self) -> Result<(), AgentdError> {
        let mut state = self.state.lock().map_err(|_| poisoned())?;
        state.available = false;
        state.failed_ticks = state.failed_ticks.checked_add(1).ok_or_else(|| {
            AgentdError::Protocol("AuthBus maintenance telemetry counter exhausted".to_string())
        })?;
        Ok(())
    }

    pub(crate) fn unavailable(&self) {
        if let Ok(mut state) = self.state.lock() {
            state.available = false;
        }
    }
}

fn metric(output: &mut String, name: &str, kind: &str, value: u64) {
    output.push_str(&format!("# TYPE {name} {kind}\n{name} {value}\n"));
}

fn poisoned() -> AgentdError {
    AgentdError::Protocol("AuthBus maintenance telemetry is unavailable".to_string())
}
