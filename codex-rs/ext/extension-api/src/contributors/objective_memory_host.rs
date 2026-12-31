//! Explicit runtime routing for an original Objective Memory capability.
//! This owner manages only bounded in-memory scope reservations. It grants no
//! read, provider, persistence or learning authority and retains no daemon writer.

use std::collections::BTreeMap;
use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use crate::ExtensionData;

use super::EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE;
use super::EphemeralModelInputContext;
use super::EphemeralModelInputContributor;
use super::EphemeralModelInputProposal;
use super::ExtensionFuture;
use super::ModelProviderPolicyError;
use super::ModelProviderPolicyFuture;
use super::TurnAbortInput;
use super::TurnLifecycleContributor;
use super::TurnStartInput;
use super::TurnStopInput;

#[path = "objective_memory_host_guards.rs"]
mod guards;

#[path = "objective_memory_submission.rs"]
mod submission;
pub use submission::ObjectiveMemoryInputReservationV1;
pub use submission::ObjectiveMemoryInputSourceFactoryV1;

type Scope = (String, String);

struct ScopeBinding {
    source: Option<Arc<dyn EphemeralModelInputContributor>>,
    live: AtomicBool,
    claimed: AtomicBool,
}

struct OwnerState {
    capacity: usize,
    scopes: Mutex<BTreeMap<Scope, Arc<ScopeBinding>>>,
}

/// The original runtime owns this value. Dropping it invalidates every host,
/// pending contribution and final-use gate; installed callbacks cannot retain it.
pub struct ObjectiveMemoryInputOwnerV1(Arc<OwnerState>);

impl ObjectiveMemoryInputOwnerV1 {
    /// Bounds staged scopes plus all active turns observed by this host.
    pub fn new(capacity: usize) -> Result<Self, ModelProviderPolicyError> {
        if !(1..=4096).contains(&capacity) {
            return Err(scope_error("capacity must be in 1..=4096"));
        }
        Ok(Self(Arc::new(OwnerState {
            capacity,
            scopes: Mutex::new(BTreeMap::new()),
        })))
    }

    pub fn host(&self) -> ObjectiveMemoryInputHostV1 {
        ObjectiveMemoryInputHostV1 {
            owner: Arc::downgrade(&self.0),
        }
    }

    /// Stage an already-owned source before the actual Core turn starts. These
    /// must be the actual thread and turn IDs, never inferred from a run ID.
    /// A started, withdrawn or duplicate scope cannot be replaced or upgraded.
    pub fn stage(
        &self,
        thread_id: &str,
        turn_id: &str,
        source: Arc<dyn EphemeralModelInputContributor>,
    ) -> Result<(), ModelProviderPolicyError> {
        self.reserve_source(thread_id, turn_id, source).map(|_| ())
    }

    fn reserve_source(
        &self,
        thread_id: &str,
        turn_id: &str,
        source: Arc<dyn EphemeralModelInputContributor>,
    ) -> Result<(Scope, Arc<ScopeBinding>), ModelProviderPolicyError> {
        let scope = checked_scope(thread_id, turn_id)?;
        let mut scopes = self
            .0
            .scopes
            .lock()
            .map_err(|_| scope_error("routing owner poisoned"))?;
        if scopes.contains_key(&scope) || scopes.len() >= self.0.capacity {
            return Err(scope_error(
                "scope already reserved or routing capacity exhausted",
            ));
        }
        let binding = Arc::new(ScopeBinding {
            source: Some(source),
            live: AtomicBool::new(true),
            claimed: AtomicBool::new(false),
        });
        scopes.insert(scope.clone(), binding.clone());
        Ok((scope, binding))
    }

    /// Withdrawal leaves a refusal in place until the actual turn stops or
    /// aborts. It cannot silently enable the ordinary automatic-recall route.
    pub fn withdraw(&self, thread_id: &str, turn_id: &str) -> Result<(), ModelProviderPolicyError> {
        let scope = checked_scope(thread_id, turn_id)?;
        let scopes = self
            .0
            .scopes
            .lock()
            .map_err(|_| scope_error("routing owner poisoned"))?;
        let binding = scopes
            .get(&scope)
            .ok_or_else(|| scope_error("scope is not reserved"))?;
        binding.live.store(false, Ordering::SeqCst);
        Ok(())
    }
}

/// Weak runtime capability installed through the existing extension registry.
/// It can latch/retire real turn scopes, but cannot stage or replace a source.
#[derive(Clone)]
pub struct ObjectiveMemoryInputHostV1 {
    owner: Weak<OwnerState>,
}

impl fmt::Debug for ObjectiveMemoryInputHostV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ObjectiveMemoryInputHostV1")
            .finish_non_exhaustive()
    }
}

impl PartialEq for ObjectiveMemoryInputHostV1 {
    fn eq(&self, other: &Self) -> bool {
        Weak::ptr_eq(&self.owner, &other.owner)
    }
}

impl Eq for ObjectiveMemoryInputHostV1 {}

struct TurnClaim {
    owner: Weak<OwnerState>,
    scope: Scope,
    binding: Option<Arc<ScopeBinding>>,
    stopped: AtomicBool,
}

impl TurnClaim {
    fn current_source(
        &self,
    ) -> Result<Option<Arc<dyn EphemeralModelInputContributor>>, ModelProviderPolicyError> {
        if self.stopped.load(Ordering::SeqCst) {
            return Err(scope_error("turn scope retired"));
        }
        let owner = self
            .owner
            .upgrade()
            .ok_or_else(|| scope_error("original routing owner retired"))?;
        let scopes = owner
            .scopes
            .lock()
            .map_err(|_| scope_error("routing owner poisoned"))?;
        let binding = self
            .binding
            .as_ref()
            .ok_or_else(|| scope_error("turn scope reservation failed"))?;
        if !scopes
            .get(&self.scope)
            .is_some_and(|current| Arc::ptr_eq(current, binding))
            || !binding.live.load(Ordering::SeqCst)
        {
            return Err(scope_error("original turn scope withdrawn or replaced"));
        }
        Ok(binding.source.clone())
    }

    fn require_bound_current(&self) -> Result<(), ModelProviderPolicyError> {
        self.current_source()?
            .ok_or_else(|| scope_error("turn has no staged Objective source"))?;
        Ok(())
    }

    fn retire(&self) {
        self.stopped.store(true, Ordering::SeqCst);
        let Some(binding) = &self.binding else {
            return;
        };
        binding.live.store(false, Ordering::SeqCst);
        let Some(owner) = self.owner.upgrade() else {
            return;
        };
        let Ok(mut scopes) = owner.scopes.lock() else {
            return;
        };
        if scopes
            .get(&self.scope)
            .is_some_and(|current| Arc::ptr_eq(current, binding))
        {
            scopes.remove(&self.scope);
        }
    }
}

impl ObjectiveMemoryInputHostV1 {
    /// The original ordered Core dispatcher calls this only after its actual
    /// NotSubmitted decision, before replying to a possibly cancelled waiter.
    /// There is no turn lifecycle for that result. Release only an unclaimed
    /// reservation in this exact host/thread/submission scope. Unknown outcomes
    /// and claimed turns retain their refusal and original lifecycle owner.
    pub fn on_ordered_turn_input_not_submitted(
        &self,
        thread: &ExtensionData,
        submission_id: &str,
    ) -> Result<(), ModelProviderPolicyError> {
        let scope = checked_scope(thread.level_id(), submission_id)?;
        let Some(owner) = self.owner.upgrade() else {
            return Ok(());
        };
        let mut scopes = owner
            .scopes
            .lock()
            .map_err(|_| scope_error("routing owner poisoned"))?;
        let Some(binding) = scopes.get(&scope) else {
            return Ok(());
        };
        if binding.claimed.load(Ordering::SeqCst) {
            return Err(scope_error(
                "ordered NotSubmitted cannot retire a claimed turn",
            ));
        }
        binding.live.store(false, Ordering::SeqCst);
        scopes.remove(&scope);
        Ok(())
    }

    /// A startup check, never a provider or source authorization.
    pub fn require_available(&self) -> Result<(), ModelProviderPolicyError> {
        let owner = self
            .owner
            .upgrade()
            .ok_or_else(|| scope_error("original routing owner retired"))?;
        drop(
            owner
                .scopes
                .lock()
                .map_err(|_| scope_error("routing owner poisoned"))?,
        );
        Ok(())
    }

    fn claim(
        &self,
        thread: &ExtensionData,
        turn: &ExtensionData,
    ) -> Result<Arc<TurnClaim>, ModelProviderPolicyError> {
        let scope = checked_scope(thread.level_id(), turn.level_id())?;
        let claim = turn.get_or_init(|| {
            let binding = self.owner.upgrade().and_then(|owner| {
                let mut scopes = owner.scopes.lock().ok()?;
                if let Some(binding) = scopes.get(&scope) {
                    binding.claimed.store(true, Ordering::SeqCst);
                    return Some(binding.clone());
                }
                if scopes.len() >= owner.capacity {
                    return None;
                }
                let binding = Arc::new(ScopeBinding {
                    source: None,
                    live: AtomicBool::new(true),
                    claimed: AtomicBool::new(true),
                });
                scopes.insert(scope.clone(), binding.clone());
                Some(binding)
            });
            TurnClaim {
                owner: self.owner.clone(),
                scope: scope.clone(),
                binding,
                stopped: AtomicBool::new(false),
            }
        });
        if claim.scope != scope || !Weak::ptr_eq(&claim.owner, &self.owner) {
            return Err(scope_error(
                "turn store belongs to a different scope or routing owner",
            ));
        }
        Ok(claim)
    }
}

impl EphemeralModelInputContributor for ObjectiveMemoryInputHostV1 {
    fn objective_memory_input_host(&self) -> Option<ObjectiveMemoryInputHostV1> {
        Some(self.clone())
    }

    fn is_active(&self, thread: &ExtensionData, turn: &ExtensionData) -> bool {
        match self
            .claim(thread, turn)
            .and_then(|claim| claim.current_source())
        {
            Ok(source) => source.is_some(),
            Err(_) => true,
        }
    }

    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        Box::pin(async move {
            if input.thread_id != input.thread_store.level_id()
                || input.turn_id != input.turn_store.level_id()
            {
                return Err(scope_error(
                    "actual provider context differs from its turn stores",
                ));
            }
            let claim = self.claim(input.thread_store, input.turn_store)?;
            let Some(source) = claim.current_source()? else {
                return Ok(None);
            };
            if !source.is_active(input.thread_store, input.turn_store) {
                return Err(scope_error("staged source is inactive for its exact turn"));
            }
            let proposal = source
                .contribute(input)
                .await?
                .ok_or_else(|| scope_error("staged source did not produce its required input"))?;
            claim.require_bound_current()?;
            if proposal.source().as_str() != EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE
                || proposal.thread_id() != claim.scope.0.as_str()
                || proposal.turn_id() != claim.scope.1.as_str()
            {
                return Err(scope_error(
                    "staged source returned a different source or scope",
                ));
            }
            let observer_claim = claim.clone();
            proposal
                .map_required_attempt_gates(
                    |guard| Box::new(guards::ScopeGuard { claim, guard }),
                    |observer| {
                        Arc::new(guards::ScopeObserver {
                            claim: observer_claim,
                            observer,
                        })
                    },
                )
                .map(Some)
        })
    }
}

impl TurnLifecycleContributor for ObjectiveMemoryInputHostV1 {
    fn on_turn_start<'a>(&'a self, input: TurnStartInput<'a>) -> ExtensionFuture<'a, ()> {
        Box::pin(async move {
            // Reserving an ordinary turn also prevents a late source from
            // changing its already-selected routing mode.
            if let Ok(claim) = self.claim(input.thread_store, input.turn_store)
                && input.turn_id != input.turn_store.level_id()
            {
                claim.retire();
            }
        })
    }

    fn on_turn_stop<'a>(&'a self, input: TurnStopInput<'a>) -> ExtensionFuture<'a, ()> {
        Box::pin(async move {
            if let Ok(claim) = self.claim(input.thread_store, input.turn_store) {
                claim.retire();
            }
        })
    }

    fn on_turn_abort<'a>(&'a self, input: TurnAbortInput<'a>) -> ExtensionFuture<'a, ()> {
        Box::pin(async move {
            if let Ok(claim) = self.claim(input.thread_store, input.turn_store) {
                claim.retire();
            }
        })
    }
    // An observed error may be retried; it does not release or reopen a scope.
}

fn checked_scope(thread: &str, turn: &str) -> Result<Scope, ModelProviderPolicyError> {
    if [thread, turn]
        .iter()
        .any(|value| value.trim().is_empty() || value.len() > 256)
    {
        return Err(scope_error(
            "actual thread and turn IDs must be nonempty and bounded",
        ));
    }
    Ok((thread.to_string(), turn.to_string()))
}

fn scope_error(detail: &'static str) -> ModelProviderPolicyError {
    ModelProviderPolicyError::new("objective_memory_input_scope_unavailable", detail)
}
