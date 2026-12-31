use std::sync::Arc;
use std::sync::Weak;
use std::sync::atomic::Ordering;

use super::EphemeralModelInputContributor;
use super::ModelProviderPolicyError;
use super::ObjectiveMemoryInputOwnerV1;
use super::OwnerState;
use super::Scope;
use super::ScopeBinding;
use super::scope_error;

/// Original source capability supplied by a trusted embedding, never decoded
/// from a request. Core supplies its own allocated thread/turn IDs. Construction
/// must remain bounded and read-only; it does not authorize a provider send.
pub trait ObjectiveMemoryInputSourceFactoryV1: Send + Sync {
    fn source_for_turn(
        &self,
        thread_id: &str,
        turn_id: &str,
    ) -> Result<Arc<dyn EphemeralModelInputContributor>, ModelProviderPolicyError>;
}

/// One Core submission's routing reservation. Cancellation or ambiguous failure
/// withdraws the source but retains a refusal for a potentially queued message.
/// This type cannot be cloned, serialized or used to provide model authority.
pub struct ObjectiveMemoryInputReservationV1 {
    owner: Weak<OwnerState>,
    scope: Scope,
    binding: Arc<ScopeBinding>,
    cancel_on_drop: bool,
}

impl ObjectiveMemoryInputOwnerV1 {
    /// Core calls this after allocating its submission ID and before sending
    /// that exact StartIfIdle request through the original ordered admission.
    pub fn reserve_submission(
        &self,
        thread_id: &str,
        turn_id: &str,
        source: Arc<dyn EphemeralModelInputContributor>,
    ) -> Result<ObjectiveMemoryInputReservationV1, ModelProviderPolicyError> {
        let (scope, binding) = self.reserve_source(thread_id, turn_id, source)?;
        Ok(ObjectiveMemoryInputReservationV1 {
            owner: Arc::downgrade(&self.0),
            scope,
            binding,
            cancel_on_drop: true,
        })
    }
}

impl ObjectiveMemoryInputReservationV1 {
    /// Called only for the actual ordered Core NotSubmitted reply. A claimed
    /// turn cannot be released this way. Errors and cancellation use Drop,
    /// whose retained refusal protects a late or ambiguously accepted message.
    pub fn release_after_not_submitted(mut self) -> Result<(), ModelProviderPolicyError> {
        let owner = self
            .owner
            .upgrade()
            .ok_or_else(|| scope_error("original routing owner retired"))?;
        let mut scopes = owner
            .scopes
            .lock()
            .map_err(|_| scope_error("routing owner poisoned"))?;
        if self.binding.claimed.load(Ordering::SeqCst)
            || !scopes
                .get(&self.scope)
                .is_some_and(|current| Arc::ptr_eq(current, &self.binding))
        {
            return Err(scope_error(
                "NotSubmitted cannot release a claimed or different scope",
            ));
        }
        self.binding.live.store(false, Ordering::SeqCst);
        scopes.remove(&self.scope);
        self.cancel_on_drop = false;
        Ok(())
    }

    /// Called only after Core has verified this exact Started admission. The
    /// original turn lifecycle now owns retirement; no freshness is renewed.
    pub fn retain_after_started(mut self) {
        self.cancel_on_drop = false;
    }
}

impl Drop for ObjectiveMemoryInputReservationV1 {
    fn drop(&mut self) {
        if self.cancel_on_drop {
            self.binding.live.store(false, Ordering::SeqCst);
        }
    }
}
