use std::future::Future;
use std::time::Duration;

use tokio::time::Instant;

use super::MemoryFederationHostProfile;
use crate::CognitiveStoreError;

pub const MAX_PRODUCT_FEDERATION_PER_OWNER_BUDGET: Duration = Duration::from_secs(5);

#[derive(Debug)]
pub(super) struct OwnerOperationTimedOut;

impl MemoryFederationHostProfile {
    /// Narrow each owner-discovery or final owner/capability revalidation operation.
    /// The phase's common deadline still caps every operation, including queued
    /// owners. Read attempts retain their existing canonical V2 deadline and
    /// post-I/O authority checks.
    pub fn with_per_owner_budget(
        mut self,
        per_owner_budget: Duration,
    ) -> Result<Self, CognitiveStoreError> {
        if per_owner_budget < Duration::from_millis(1)
            || per_owner_budget > MAX_PRODUCT_FEDERATION_PER_OWNER_BUDGET
            || per_owner_budget > self.total_budget
        {
            return Err(CognitiveStoreError::Invalid(
                "memory federation per-owner budget must be 1ms..=5s and no larger than total budget".to_string(),
            ));
        }
        self.per_owner_budget = per_owner_budget;
        Ok(self)
    }

    pub const fn per_owner_budget(self) -> Duration {
        self.per_owner_budget
    }

    pub(super) async fn bound_owner_operation<F: Future>(
        self,
        common_deadline: Instant,
        operation: F,
    ) -> Result<F::Output, OwnerOperationTimedOut> {
        let deadline = common_deadline.min(Instant::now() + self.per_owner_budget);
        // Tokio polls the inner future before its timer. Check both sides so a
        // ready result cannot be admitted after this same monotonic deadline.
        if Instant::now() >= deadline {
            return Err(OwnerOperationTimedOut);
        }
        let result = tokio::time::timeout_at(deadline, operation)
            .await
            .map_err(|_| OwnerOperationTimedOut)?;
        if Instant::now() >= deadline {
            return Err(OwnerOperationTimedOut);
        }
        Ok(result)
    }
}

#[cfg(test)]
#[path = "cognitive_runtime_owner_budget_tests.rs"]
mod tests;
