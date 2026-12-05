//! Bounded, request-owned cancellation evidence for product federation.
//!
//! Receipts observe local interruption only. They never claim a remote terminal
//! outcome, acknowledge a remote cancellation, or authorize another attempt.

use std::collections::BTreeMap;
use std::future::Future;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_memory_federation::FederatedLeaseV2;
use codex_hepta_memory_federation::FederatedQueryV2;
use codex_hepta_memory_federation::FederationAttemptControlV2;
use codex_hepta_memory_federation::FederationCancellationReceiptV2;
use codex_hepta_memory_federation::FederationCancellationRequestV2;
use codex_hepta_memory_federation::FederationStopFuture;
use codex_hepta_memory_federation::FederationStopReasonV2;
use codex_hepta_memory_federation::observe_cancellation;
use codex_hepta_types::StableId;
use tokio_util::sync::CancellationToken;

use super::CognitiveRuntime;
use super::FederatedProductReadV2;
use super::diagnostics::FederatedDiagnosticLedgerV2;
use super::diagnostics::FederatedPeerDiagnosticV2;
use super::diagnostics::FederationProductDispositionV2;
use super::diagnostics::FederationProductFailureV2;
use super::diagnostics::FederationProductPhaseV2;
use super::diagnostics::peer_digest;
use super::domain_digest32;
use super::elapsed_logical_ms;
use super::retrieve_federated_product_with_control;
use super::revalidate_federated_product_batch;
use crate::CognitiveStoreError;
use crate::FederatedMemoryRevalidationBinding;
use crate::FederatedRevalidationStatus;
use crate::FederationConsumerAccess;
use crate::RetrievalRequest;

pub const MAX_FEDERATION_CANCELLATION_RECEIPTS_V2: usize = 64;

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct FederationCancellationEvidenceV2 {
    pub receipts: Vec<FederationCancellationReceiptV2>,
    pub omitted_receipts: u32,
}

#[derive(Clone, Default)]
pub struct FederationProductControl {
    inner: Arc<ControlInner>,
}

#[derive(Default)]
struct ControlInner {
    token: CancellationToken,
    registry: Mutex<CancellationRegistry>,
}

#[derive(Clone)]
struct CancellationRecord {
    peer_digest: String,
    receipt: FederationCancellationReceiptV2,
}

#[derive(Default)]
struct CancellationRegistry {
    active: BTreeMap<String, CancellationRecord>,
    records: Vec<CancellationRecord>,
    omitted_receipts: u32,
}

impl CancellationRegistry {
    fn record(&mut self, record: CancellationRecord) {
        self.records.push(record);
        self.records
            .sort_by_key(|record| record.receipt.receipt_digest.to_string());
        if self.records.len() > MAX_FEDERATION_CANCELLATION_RECEIPTS_V2 {
            self.records.pop();
            self.omitted_receipts = self.omitted_receipts.saturating_add(1);
        }
    }
}

impl FederationProductControl {
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    #[must_use]
    pub fn is_cancelled(&self) -> bool {
        self.inner.token.is_cancelled()
    }

    pub fn cancel(&self) {
        self.inner.token.cancel();
        if let Ok(mut registry) = self.inner.registry.lock() {
            for receipt in std::mem::take(&mut registry.active).into_values() {
                registry.record(receipt);
            }
        }
    }

    pub fn cancellation_evidence(
        &self,
    ) -> Result<FederationCancellationEvidenceV2, CognitiveStoreError> {
        self.inner
            .registry
            .lock()
            .map(|registry| FederationCancellationEvidenceV2 {
                receipts: registry
                    .records
                    .iter()
                    .map(|record| record.receipt.clone())
                    .collect(),
                omitted_receipts: registry.omitted_receipts,
            })
            .map_err(|_| {
                CognitiveStoreError::Unavailable(
                    "memory federation cancellation registry is unavailable".to_string(),
                )
            })
    }

    pub(super) fn cancellation_diagnostics(
        &self,
    ) -> Result<FederatedDiagnosticLedgerV2, CognitiveStoreError> {
        let registry = self.inner.registry.lock().map_err(|_| {
            CognitiveStoreError::Unavailable(
                "memory federation cancellation registry is unavailable".to_string(),
            )
        })?;
        Ok(FederatedDiagnosticLedgerV2 {
            entries: registry
                .records
                .iter()
                .map(|record| FederatedPeerDiagnosticV2 {
                    peer_digest: record.peer_digest.clone(),
                    phase: FederationProductPhaseV2::Cancellation,
                    disposition: FederationProductDispositionV2::Cancelled,
                    failure: Some(FederationProductFailureV2::DeadlineOrCancelled),
                    cancellation_receipt_digest: Some(record.receipt.receipt_digest.to_string()),
                })
                .collect(),
            omitted_entries: registry.omitted_receipts,
        })
    }

    pub(super) fn require_uncancelled(&self) -> Result<(), CognitiveStoreError> {
        if self.is_cancelled() {
            return Err(CognitiveStoreError::Unavailable(
                "memory federation read was cancelled".to_string(),
            ));
        }
        Ok(())
    }

    async fn until_cancelled<T>(
        &self,
        operation: impl Future<Output = Result<T, CognitiveStoreError>>,
    ) -> Result<T, CognitiveStoreError> {
        self.require_uncancelled()?;
        let result = tokio::select! {
            biased;
            () = self.cancelled() => {
                return Err(CognitiveStoreError::Unavailable("memory federation read was cancelled".to_string()));
            }
            result = operation => result,
        };
        self.require_uncancelled()?;
        result
    }

    pub(super) async fn cancelled(&self) {
        self.inner.token.cancelled().await;
    }

    pub(super) fn register_query(
        &self,
        query: &FederatedQueryV2,
    ) -> Result<RegisteredQuery, CognitiveStoreError> {
        let binding = query.binding_digest();
        let key = binding.to_string();
        let receipt = observe_cancellation(
            FederationCancellationRequestV2 {
                cancellation_id: StableId::new(format!("cancel:{binding}"))
                    .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?,
                query_id: query.query_id.clone(),
                peer_id: query.peer_id.clone(),
                query_binding_digest: binding,
                lease_epoch: query.lease_epoch,
                cancellation_nonce_digest: domain_digest32(
                    b"hepta.memory-federation.product-cancellation.v2",
                    &[binding.as_array(), query.nonce_digest.as_array()],
                ),
            },
            /*terminal_observed*/ false,
        )
        .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?;
        let mut registry = self.inner.registry.lock().map_err(|_| {
            CognitiveStoreError::Unavailable(
                "memory federation cancellation registry is unavailable".to_string(),
            )
        })?;
        if self.is_cancelled()
            || registry.active.len() >= MAX_FEDERATION_CANCELLATION_RECEIPTS_V2
            || registry.active.contains_key(&key)
        {
            return Err(CognitiveStoreError::Unavailable(
                "memory federation query registration is closed or full".to_string(),
            ));
        }
        registry.active.insert(
            key.clone(),
            CancellationRecord {
                peer_digest: peer_digest(query.peer_id.as_str()),
                receipt,
            },
        );
        Ok(RegisteredQuery {
            control: self.clone(),
            key,
            completed: false,
        })
    }
}

pub(super) struct RegisteredQuery {
    control: FederationProductControl,
    key: String,
    completed: bool,
}

impl RegisteredQuery {
    pub(super) fn complete(mut self) -> Result<(), CognitiveStoreError> {
        let mut registry = self.control.inner.registry.lock().map_err(|_| {
            CognitiveStoreError::Unavailable(
                "memory federation cancellation registry is unavailable".to_string(),
            )
        })?;
        if let Some(receipt) = registry.active.remove(&self.key)
            && self.control.is_cancelled()
        {
            registry.record(receipt);
        }
        self.completed = true;
        Ok(())
    }
}

impl Drop for RegisteredQuery {
    fn drop(&mut self) {
        if !self.completed
            && let Ok(mut registry) = self.control.inner.registry.lock()
            && let Some(receipt) = registry.active.remove(&self.key)
        {
            registry.record(receipt);
        }
    }
}

pub(super) struct ProductReadContext<'a> {
    pub(super) access: &'a FederationConsumerAccess,
    pub(super) request: &'a RetrievalRequest,
    pub(super) control: &'a FederationProductControl,
}

pub(super) struct ProductAttemptControl<'a> {
    pub(super) logical_start_ms: u64,
    pub(super) started_at: Instant,
    pub(super) product: &'a FederationProductControl,
}

impl FederationAttemptControlV2 for ProductAttemptControl<'_> {
    fn wait_for_stop<'a>(
        &'a self,
        query: &'a FederatedQueryV2,
        lease: &'a FederatedLeaseV2,
    ) -> FederationStopFuture<'a> {
        let current = elapsed_logical_ms(self.logical_start_ms, self.started_at);
        let remaining = query
            .deadline_unix_ms
            .min(lease.expires_unix_ms)
            .saturating_sub(current);
        Box::pin(async move {
            tokio::select! {
                biased;
                () = self.product.cancelled() => FederationStopReasonV2::Cancelled,
                () = tokio::time::sleep(Duration::from_millis(remaining)) => FederationStopReasonV2::DeadlineExpired,
            }
        })
    }
}

impl CognitiveRuntime {
    /// Runs the canonical product path with explicit cancellation custody.
    /// Dropping an unfinished read retains local interruption receipts in the
    /// caller's control handle, with no assertion of remote terminality.
    pub async fn retrieve_product_federated_with_control(
        &self,
        access: &FederationConsumerAccess,
        request: &RetrievalRequest,
        control: &FederationProductControl,
    ) -> Result<FederatedProductReadV2, CognitiveStoreError> {
        match self {
            Self::AvailableFederatedV2 {
                consumer_agent_id,
                owner_layouts,
                omitted_owner_candidates,
                host_profile,
                ..
            } => {
                control
                    .until_cancelled(retrieve_federated_product_with_control(
                        consumer_agent_id,
                        owner_layouts,
                        *omitted_owner_candidates,
                        host_profile,
                        host_profile.total_budget(),
                        ProductReadContext {
                            access,
                            request,
                            control,
                        },
                    ))
                    .await
            }
            Self::Absent
            | Self::Available(_)
            | Self::AvailableFederated { .. }
            | Self::Unavailable(_) => Err(CognitiveStoreError::AccessDenied(
                "canonical memory federation V2 is unavailable".to_string(),
            )),
        }
    }
    /// Interrupts the final local owner batch using the original request's
    /// control. An already queued SQLite read may finish; no remote cancellation
    /// acknowledgement or terminal outcome is inferred from dropping this batch.
    pub async fn revalidate_product_federated_batch_with_control(
        &self,
        access: &FederationConsumerAccess,
        bindings: &[FederatedMemoryRevalidationBinding],
        now_unix_seconds: i64,
        control: &FederationProductControl,
    ) -> Result<Vec<FederatedRevalidationStatus>, CognitiveStoreError> {
        match self {
            Self::AvailableFederatedV2 {
                consumer_agent_id,
                owner_layouts,
                host_profile,
                ..
            } => {
                control
                    .until_cancelled(revalidate_federated_product_batch(
                        consumer_agent_id,
                        owner_layouts,
                        host_profile,
                        access,
                        bindings,
                        now_unix_seconds,
                        control,
                    ))
                    .await
            }
            Self::Absent
            | Self::Available(_)
            | Self::AvailableFederated { .. }
            | Self::Unavailable(_) => Err(CognitiveStoreError::AccessDenied(
                "canonical memory federation V2 is unavailable".to_string(),
            )),
        }
    }
}

#[cfg(test)]
#[path = "cognitive_runtime_control_tests.rs"]
mod tests;
