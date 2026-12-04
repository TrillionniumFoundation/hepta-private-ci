//! Explicit Generator admission on the existing writer. Preflight remains
//! read-only. A failed/lost reply is reconciled with the original signed intent,
//! never by rebasing its predecessor, repeating provider work or resigning it.

use super::*;
use crate::NativeCaptureDecisionAdmissionV1;

impl NativeTerminalCaptureOwnerV1 {
    pub(crate) async fn admit_original_decision(
        &self,
        request: NativeCaptureDecisionAdmissionV1,
        trust_valid_until_ms: u64,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<AppendReceipt, Error> {
        Self::require_admission(state, cancellation)?;
        let policy = Sha256Digest::parse(request.policy_id.clone())
            .map_err(|_| Error::Binding("capture Decision source policy"))?;
        let source = self
            .replay
            .read_source(&policy)
            .await
            .map_err(|error| Error::CaptureRefused(Box::new(error.into())))?;
        // Lock ordering is the original writer -> runtime -> runs ordering.
        // The run lock is held through append; no Memory/Observer await occurs
        // under any of these synchronous owner locks.
        let append = self.learning.with_writer(|writer| {
            state.with_native_capture_decision_run(&request, |now| {
                let admission = (|| -> Result<(), Error> {
                    if cancellation.is_cancelled() {
                        return Err(Error::NotReady);
                    }
                    require_source_time(&source, now)?;
                    if now >= trust_valid_until_ms || request.deadline_ms > trust_valid_until_ms {
                        return Err(Error::Binding("capture Decision configured trust lifetime"));
                    }
                    Ok(())
                })();
                admission.map_err(|error| Error::CaptureRefused(Box::new(error)))?;
                let original = &request.decision.original;
                // The sole original API performs every signature, role, scope,
                // objective, learning epoch and completeness check. Run epochs
                // and provider effect epochs are not learning credentials.
                Ok(writer.append_decision(
                    original.predecessor,
                    original.decision.clone(),
                    &original.evidence,
                    now,
                )?)
            })
        })??;
        let current = self.replay.read_source(&policy).await;
        if current.as_ref().ok() != Some(&source)
            || Self::require_admission(state, cancellation).is_err()
        {
            return Err(Error::AdmissionChanged {
                recovery: Some(Box::new(
                    SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append),
                )),
            });
        }
        Ok(append)
    }
}
