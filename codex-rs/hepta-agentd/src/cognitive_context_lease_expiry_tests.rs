use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_memory::RetrievalExecutionContextV1;

use crate::CognitiveContextRevalidation;
use crate::CurrentMemoryRetrievalContext;
use crate::cognitive_context::CognitiveContextError;
use crate::cognitive_context::ContextPlanningHostV1;
use crate::cognitive_context::read_with_retrieval_application_and_learning;
use crate::cognitive_context::revalidate_with_retrieval_context;

struct LeaseExpiryContext {
    owner: AgentId,
    context: RetrievalExecutionContextV1,
    plans: Arc<ContextPlanningHostV1>,
    expire_on_call: Option<usize>,
    calls: AtomicUsize,
}

impl CurrentMemoryRetrievalContext for LeaseExpiryContext {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || body_generation != 1 {
            return Err("wrong retrieval host identity".to_string());
        }
        let call = self.calls.fetch_add(1, Ordering::SeqCst);
        if self.expire_on_call == Some(call) {
            // The second provider call runs inside the core's await, after
            // the wrapper accepted this lease. Advance only the test lease
            // deadline so the race is deterministic and needs no sleep.
            let mut leases = self
                .plans
                .leases
                .lock()
                .map_err(|error| error.to_string())?;
            for lease in leases.values_mut() {
                lease.lease.expires_at = Instant::now();
            }
        }
        Ok(self.context.clone())
    }
}

#[tokio::test]
async fn final_use_rechecks_lease_after_awaiting_live_authorities() {
    let (_temp, store, owner, context, _) = super::fixture(/*suffix*/ 139).await;
    let plans = Arc::new(ContextPlanningHostV1::default());
    let stable: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(LeaseExpiryContext {
        owner: owner.clone(),
        context: context.clone(),
        plans: Arc::clone(&plans),
        expire_on_call: None,
        calls: AtomicUsize::default(),
    });
    let response = read_with_retrieval_application_and_learning(
        &plans,
        &store,
        &owner,
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 4,
        /*ranker*/ None,
        crate::config::CognitiveRetrievalApplication::Apply,
        Some(&stable),
        /*learning_sink*/ None,
        /*request_id*/ None,
    )
    .await
    .expect("published context");
    let accepted = revalidate_with_retrieval_context(
        &plans,
        &store,
        &owner,
        &response.snapshot_digest,
        &response.read_digest,
        response.omitted_records,
        &response.items,
        response.plan.as_ref(),
        /*ranker*/ None,
        /*body_generation*/ 1,
        Some(&stable),
    )
    .await
    .expect("an unexpired lease remains usable");
    assert_eq!(
        accepted,
        CognitiveContextRevalidation {
            snapshot_digest: response.snapshot_digest.clone(),
            read_digest: response.read_digest.clone(),
            verified_item_count: u16::try_from(response.items.len()).expect("bounded context"),
        }
    );

    let calls = Arc::new(LeaseExpiryContext {
        owner: owner.clone(),
        context,
        plans: Arc::clone(&plans),
        expire_on_call: Some(1),
        calls: AtomicUsize::default(),
    });
    let expiring: Arc<dyn CurrentMemoryRetrievalContext> = calls.clone();
    let result = revalidate_with_retrieval_context(
        &plans,
        &store,
        &owner,
        &response.snapshot_digest,
        &response.read_digest,
        response.omitted_records,
        &response.items,
        response.plan.as_ref(),
        /*ranker*/ None,
        /*body_generation*/ 1,
        Some(&expiring),
    )
    .await;
    assert_eq!(calls.calls.load(Ordering::SeqCst), 2);
    assert!(
        matches!(
            &result,
            Err(CognitiveContextError::Store(
                codex_hepta_memory::CognitiveStoreError::Conflict(message)
            )) if message == "context plan monotonic lease expired"
        ),
        "a lease that expires during the core await must fail final use: {result:?}"
    );
}
