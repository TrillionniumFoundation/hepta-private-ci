//! Explicit observation and existing evidence-clock units for direct pairs.
//!
//! Memory and direct-pair outcome timestamps use Unix seconds. Native Agentd
//! signed evidence uses its existing Unix millisecond clock. No grant, signed
//! timestamp, or expiry is converted by these values.

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DirectPairEvidenceClockUnitV1 {
    UnixSeconds,
    AgentdUnixMilliseconds,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct DirectPairVerificationTimeV1 {
    observation_unix_seconds: u64,
    evidence_at: u64,
    evidence_unit: DirectPairEvidenceClockUnitV1,
}

impl DirectPairVerificationTimeV1 {
    /// Compatibility for the existing library composition whose signed
    /// evidence and observations both use Unix seconds.
    pub const fn unix_seconds(now: u64) -> Self {
        Self {
            observation_unix_seconds: now,
            evidence_at: now,
            evidence_unit: DirectPairEvidenceClockUnitV1::UnixSeconds,
        }
    }

    /// Derive both views from one actual Agentd clock sample. The signed
    /// evidence keeps the original millisecond unit; only the separate Memory
    /// and observation view is rounded down to Unix seconds.
    pub const fn agentd_unix_milliseconds(now_ms: u64) -> Self {
        Self {
            observation_unix_seconds: now_ms / 1_000,
            evidence_at: now_ms,
            evidence_unit: DirectPairEvidenceClockUnitV1::AgentdUnixMilliseconds,
        }
    }

    pub const fn observation_unix_seconds(self) -> u64 {
        self.observation_unix_seconds
    }

    pub const fn evidence_unit(self) -> DirectPairEvidenceClockUnitV1 {
        self.evidence_unit
    }

    pub const fn evidence_at(self) -> u64 {
        self.evidence_at
    }
}
