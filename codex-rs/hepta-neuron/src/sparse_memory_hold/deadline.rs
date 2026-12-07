//! Explicit bounded receive-time extension for unchanged HNM1 sender frames.
//! This receiver does not alter V1 time admission or grant runtime authority.
use super::SparseMemoryErrorV1;
use super::SparseMemoryObservationV1;
use super::SparseMemoryReceiverV1;
use codex_hepta_types::Digest32;

/// A separately selected receive contract for the fixed 40-tick source profile.
/// The caller supplies actual arrival time; no timestamp is clamped or rewritten.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SparseMemoryDeadlineReceiverV1 {
    inner: SparseMemoryReceiverV1,
    deadline: u16,
    last_arrival: u16,
    contract_digest: Digest32,
}

/// Availability refers only to the fixed single-value source task. It does not
/// establish freshness or completeness for general streams with later changes.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SparseMemoryDeadlineObservationV1 {
    pub received: SparseMemoryObservationV1,
    pub receive_deadline: u16,
    pub last_arrival: u16,
    pub contract_digest: Digest32,
    pub both_sources_observed: bool,
}

impl SparseMemoryDeadlineReceiverV1 {
    pub fn new(
        selected: [u8; 2],
        scope: Digest32,
        profile: Digest32,
        keys: [[u8; 32]; 2],
        receive_deadline: u16,
    ) -> Result<Self, SparseMemoryErrorV1> {
        if !(39..=43).contains(&receive_deadline) {
            return Err(SparseMemoryErrorV1::Time);
        }
        let inner = SparseMemoryReceiverV1::new(selected, scope, profile, keys)?;
        let mut bytes = b"hepta.neuron.sparse-memory-receive-deadline.v1".to_vec();
        bytes.extend_from_slice(scope.as_array());
        bytes.extend_from_slice(profile.as_array());
        bytes.extend_from_slice(&selected);
        bytes.extend_from_slice(&receive_deadline.to_le_bytes());
        Ok(Self {
            inner,
            deadline: receive_deadline,
            last_arrival: 0,
            contract_digest: Digest32::of_bytes(&bytes),
        })
    }

    /// Refuse clocks after the selected deadline or before a prior accepted
    /// arrival. Invalid, stale and duplicate packets leave all state unchanged.
    pub fn accept(&mut self, raw: &[u8], arrival: u16) -> Result<(), SparseMemoryErrorV1> {
        if arrival < self.last_arrival {
            return Err(SparseMemoryErrorV1::Time);
        }
        self.inner
            .accept_with_deadline(raw, arrival, self.deadline)?;
        self.last_arrival = arrival;
        Ok(())
    }

    pub fn observation(&self) -> SparseMemoryDeadlineObservationV1 {
        let received = self.inner.observation();
        let both_sources_observed =
            received.features_q24[1] == 1 << 24 && received.features_q24[3] == 1 << 24;
        SparseMemoryDeadlineObservationV1 {
            received,
            receive_deadline: self.deadline,
            last_arrival: self.last_arrival,
            contract_digest: self.contract_digest,
            both_sources_observed,
        }
    }
}

#[cfg(test)]
#[path = "deadline_tests.rs"]
mod tests;
