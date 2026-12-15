//! Test-only timing for the original read-only discovery phases.
use std::time::Instant;

use crate::CognitiveStoreError;

pub(super) struct DiscoveryTrace {
    enabled: bool,
    started: Instant,
    phase_started: Instant,
    phase: &'static str,
}

impl DiscoveryTrace {
    pub(super) fn begin() -> Self {
        let now = Instant::now();
        Self {
            enabled: std::env::var_os("HEPTA_MEMORY_DISCOVERY_DIAGNOSTICS").is_some(),
            started: now,
            phase_started: now,
            phase: "read_only_pool",
        }
    }

    pub(super) fn record<T>(
        &mut self,
        next_phase: &'static str,
        result: &Result<T, CognitiveStoreError>,
    ) {
        let now = Instant::now();
        if self.enabled {
            match result {
                Ok(_) => eprintln!(
                    "memory discovery phase={} phase_ms={} total_ms={} result=ok",
                    self.phase,
                    now.duration_since(self.phase_started).as_millis(),
                    now.duration_since(self.started).as_millis(),
                ),
                Err(error) => eprintln!(
                    "memory discovery phase={} phase_ms={} total_ms={} result={error:?}",
                    self.phase,
                    now.duration_since(self.phase_started).as_millis(),
                    now.duration_since(self.started).as_millis(),
                ),
            }
        }
        self.phase = if result.is_ok() { next_phase } else { "failed" };
        self.phase_started = now;
    }

    pub(super) fn complete(&mut self) {
        if self.enabled {
            eprintln!(
                "memory discovery phase=complete total_ms={}",
                self.started.elapsed().as_millis(),
            );
        }
        self.phase = "complete";
    }
}

impl Drop for DiscoveryTrace {
    fn drop(&mut self) {
        if self.enabled && self.phase != "complete" {
            eprintln!(
                "memory discovery stopped phase={} phase_ms={} total_ms={}",
                self.phase,
                self.phase_started.elapsed().as_millis(),
                self.started.elapsed().as_millis(),
            );
        }
    }
}
