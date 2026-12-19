//! One retained proposal at the original synchronous HOS2 consumer entry.
//! This bounded, process-local slot owns no K/D, grant or durable outcome.

use crate::AgentdHos2Device;
use crate::CpuBudgetProposal;
use crate::CpuPolicyError;
use codex_hepta_memory::Hos2CpuPolicyAdmission;
use codex_hepta_memory::Hos2CpuPolicyClock;
use codex_hepta_memory::Hos2InstallAdmission;
use codex_hepta_memory::Hos2InstallBudgetV1;
use std::sync::Arc;

/// Required policy state for the original HOS2 target. Native composition uses
/// the closed CLOCK_BOOTTIME reader; scripted atomic time is fixture data only.
/// Attach admission() with ProductionHos2Target::with_cpu_policy before exposing
/// the host. No callback refusal is accepted as non-entry evidence.
pub struct CpuPolicyConsumer {
    native: Arc<AgentdHos2Device>,
    admission: Arc<Hos2CpuPolicyAdmission>,
}

impl CpuPolicyConsumer {
    pub fn new(native: Arc<AgentdHos2Device>, clock: Hos2CpuPolicyClock) -> Result<Self, String> {
        let reader = native.cpu_policy_reader()?;
        Ok(Self {
            native,
            admission: Arc::new(Hos2CpuPolicyAdmission::new(reader, clock)),
        })
    }

    pub fn admission(&self) -> Arc<Hos2CpuPolicyAdmission> {
        Arc::clone(&self.admission)
    }

    /// Recheck the original proposal and retain its exact immutable request.
    /// The sequence comes from the original durable writer. Keep the returned
    /// handle through preparation, grant waits and dispatch; dropping it only
    /// removes local admission and never settles or retries the original K/D.
    pub fn prepare(
        self: &Arc<Self>,
        proposal: CpuBudgetProposal,
        sequence: u64,
    ) -> Result<CpuPolicySubmission, CpuPolicyError> {
        let pending = self.admission.reserve()?;
        let current = self
            .native
            .read_usage(u64::MAX)
            .map_err(CpuPolicyError::Native)?;
        // Latch actual event loss before the clock or any other validation can
        // fail. A stale sample or failed clock must not hide an observed loss.
        if current.dropped_events != 0 {
            self.admission.latch_event_loss();
            return Err(CpuPolicyError::EventLoss);
        }
        let now = self
            .admission
            .read_boottime()
            .map_err(CpuPolicyError::Native)?;
        proposal.revalidate(&current, now)?;
        let request = self
            .native
            .install_request(sequence, current.revision, proposal.cap_ns())
            .map_err(CpuPolicyError::Native)?;
        pending.retain(proposal.admission_snapshot()?, request.clone())?;
        Ok(CpuPolicySubmission {
            consumer: Arc::clone(self),
            request,
        })
    }
}

impl Hos2InstallAdmission for CpuPolicyConsumer {
    fn check(&self, request: &Hos2InstallBudgetV1) -> Result<(), String> {
        self.admission.check(request)
    }
}

/// Non-cloneable, non-serializable lifetime of one policy admission. This
/// handle is not a grant or durable receipt, and cannot revive after restart.
pub struct CpuPolicySubmission {
    consumer: Arc<CpuPolicyConsumer>,
    request: Hos2InstallBudgetV1,
}

impl CpuPolicySubmission {
    pub fn request(&self) -> &Hos2InstallBudgetV1 {
        &self.request
    }
}

impl Drop for CpuPolicySubmission {
    fn drop(&mut self) {
        self.consumer.admission.clear_if_same_request(&self.request);
    }
}
