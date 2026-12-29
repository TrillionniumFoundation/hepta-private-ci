//! Optional submission capability for one explicitly composed Agentd generation.
//!
//! The client holds a weak State binding, never a writer or a raw runtime handle.
//! Only the unique owner can bind it; dropping that owner closes every clone.

use std::sync::Arc;
use std::sync::OnceLock;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::TopologyPlasticityProductReceiptV1;
use codex_hepta_intelligence::TopologyPlasticityProductRequestV1;

use crate::AgentdError;
use crate::AgentdState;
use crate::PlasticityRuntimeCallErrorV1;

struct SubmissionBindingV1 {
    state: OnceLock<Weak<AgentdState>>,
    closed: AtomicBool,
}

impl SubmissionBindingV1 {
    fn current_state(&self) -> Result<Arc<AgentdState>, PlasticityRuntimeCallErrorV1> {
        if self.closed.load(Ordering::Acquire) {
            return Err(PlasticityRuntimeCallErrorV1::Closed);
        }
        self.state
            .get()
            .and_then(Weak::upgrade)
            .ok_or(PlasticityRuntimeCallErrorV1::Closed)
    }
}

/// In-process submission capability obtained from an explicit plasticity bootstrap.
///
/// Requests use the Agentd State producer and its bounded owner queue. The owner
/// retains all current-generation, evidence, trust and durable-write checks. This
/// capability grants no model installation, topology application or release
/// authority. It cannot be bound or rebound by its recipient.
///
/// Before composition, after owner shutdown, or after the bound State expires,
/// calls fail with [`PlasticityRuntimeCallErrorV1::Closed`]. Clones remain bound
/// to the same generation and do not keep the State or writer owner alive.
#[derive(Clone)]
pub struct AgentdPlasticitySubmissionClientV1 {
    binding: Arc<SubmissionBindingV1>,
}

impl AgentdPlasticitySubmissionClientV1 {
    pub async fn submit_parameter(
        &self,
        request: ParameterPlasticityProductRequestV1,
        now: u64,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        self.binding
            .current_state()?
            .submit_parameter_plasticity_v1(request, now)
            .await
    }

    pub async fn submit_topology(
        &self,
        request: TopologyPlasticityProductRequestV1,
        now: u64,
    ) -> Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        self.binding
            .current_state()?
            .submit_topology_plasticity_v1(request, now)
            .await
    }
}

/// Moved from the bootstrap into the sole runtime owner, never cloned or exposed.
pub(crate) struct PlasticitySubmissionOwnerV1 {
    binding: Arc<SubmissionBindingV1>,
}

impl PlasticitySubmissionOwnerV1 {
    pub(crate) fn new() -> (Self, AgentdPlasticitySubmissionClientV1) {
        let binding = Arc::new(SubmissionBindingV1 {
            state: OnceLock::new(),
            closed: AtomicBool::new(/*v*/ false),
        });
        (
            Self {
                binding: Arc::clone(&binding),
            },
            AgentdPlasticitySubmissionClientV1 { binding },
        )
    }

    pub(crate) fn bind(&self, state: &Arc<AgentdState>) -> Result<(), AgentdError> {
        if self.binding.closed.load(Ordering::Acquire) {
            return Err(AgentdError::Protocol(
                "plasticity submission owner is closed".to_string(),
            ));
        }
        self.binding.state.set(Arc::downgrade(state)).map_err(|_| {
            AgentdError::Protocol(
                "plasticity submission client is already bound to a generation".to_string(),
            )
        })
    }
}

impl Drop for PlasticitySubmissionOwnerV1 {
    fn drop(&mut self) {
        self.binding.closed.store(/*val*/ true, Ordering::Release);
    }
}
