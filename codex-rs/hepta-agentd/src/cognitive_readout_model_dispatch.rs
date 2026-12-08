//! Closed conjunction of the actual Memory owner and this typed research
//! ModelUse. Neither token nor a generic caller-defined binding is exported.
use super::*;
use crate::research_learning_namespace::DecisionReadoutModelUseV1;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseError;

impl RegistryMemoryAuthorityV1 {
    pub(crate) fn dispatch_readout_model_v1<T>(&self,model:&DecisionReadoutModelUseV1,
        actual_clock:&Arc<dyn AuthorityClock>,dispatch:impl FnOnce(&[VerifiedUseTokenWitnessV1;2])->T)
        -> crate::SemanticPredictionResultV1<std::result::Result<(T,[VerifiedUseTokenWitnessV1;2]),AuthorityLeaseError>> {
        if !Arc::ptr_eq(&self.clock,actual_clock) {return Err("readout dispatch must use the actual Memory protected clock".into());}
        let memory_token=self.current_token()?;
        let (model_token,model_binding)=model.original_dispatch_token()?;
        // The existing kernel rejects a different actual Registry Arc, same
        // lease twice, stale revision, revocation, expiry or changed binding.
        Ok(self.registry.with_dispatch_pair_v1([memory_token,model_token],[&self.binding,model_binding],dispatch))
    }
}
