use super::CellSplitCnsCutoverErrorV1;
use super::CellSplitCnsCutoverOwnerV1;
use super::CellSplitCnsRuntimePortV1;
use super::CellSplitDurableEffectBackendV1;
use super::CellSplitExecutionIntentV1;
use super::CellSplitOwnedEffectV1;

impl<P: CellSplitCnsRuntimePortV1> CellSplitDurableEffectBackendV1
    for CellSplitCnsCutoverOwnerV1<P>
{
    type Error = CellSplitCnsCutoverErrorV1;

    fn authorize_execute(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), Self::Error> {
        // A generic caller-selected CNS port cannot prove the original
        // fsynced same-Control Begin -> runtime effect -> Commit chain.
        // Deny compiled product admission BEFORE invoking any caller port
        // callback, regardless of its simulated signed route or Final-use.
        // Crate-local cfg(test) retains reference-only mechanics.
        if !cfg!(test) {
            return Err(CellSplitCnsCutoverErrorV1::OriginalControlUnverified);
        }
        let _ = self.verified_effect(intent)?;
        Ok(())
    }

    fn commit_once(&mut self, intent: &CellSplitExecutionIntentV1) -> Result<(), Self::Error> {
        // The trait is public: a different port implementation could bypass
        // the concrete CNS kernel port's non-test refusal. Block EVERY
        // production effect owner before preflight, Final-use, or callback.
        if !cfg!(test) {
            return Err(CellSplitCnsCutoverErrorV1::OriginalControlUnverified);
        }
        if self.verified_effect(intent)?.is_some() {
            // Current state may belong to another racing writer. Do not
            // acknowledge a fresh Execute for an already published route.
            return Err(CellSplitCnsCutoverErrorV1::Ambiguous);
        }
        // The authoritative CNS port must use its own durable one-shot
        // final-use guard. A lost acknowledgement cannot cause a second
        // runtime generation replacement in this adapter.
        self.port
            .publish_once(&self.plan, &self.binding, intent)
            .map_err(|e| CellSplitCnsCutoverErrorV1::External(e.to_string()))?;
        if self.verified_effect(intent)?.is_none() {
            return Err(CellSplitCnsCutoverErrorV1::Ambiguous);
        }
        Ok(())
    }

    fn read_committed(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<Option<CellSplitOwnedEffectV1>, Self::Error> {
        self.verified_effect(intent)
    }

    fn verify_current(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
        effect: &CellSplitOwnedEffectV1,
    ) -> Result<bool, Self::Error> {
        Ok(self.verified_effect(intent)?.as_ref() == Some(effect))
    }

    fn current_sequence(&mut self) -> Result<u64, Self::Error> {
        self.checked_live()?;
        let sequence = self
            .port
            .committed_sequence(&self.binding.cns_id)
            .map_err(|e| CellSplitCnsCutoverErrorV1::External(e.to_string()))?;
        if sequence == 0 {
            return Err(CellSplitCnsCutoverErrorV1::Invalid);
        }
        Ok(sequence)
    }
}
