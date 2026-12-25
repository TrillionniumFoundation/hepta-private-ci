// Retained Source16d standalone SQLite qualification host.
// Unknown destination effects retain their original immutable quarantine semantics.
// No implicit conversion or dispatch path enters the CognitiveStore product owner.

use std::path::Path;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_automation::AutomationError;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::AutomationTask;
use codex_hepta_automation::AutomationTaskDraft;
use codex_hepta_automation::STANDALONE_AUTOMATION_OPERATION_DESTINATION;
use codex_hepta_automation::standalone_automation_task_operation_intent;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_operations::DurableOperationError;
use codex_hepta_operations::ReconciliationOutcome;
use codex_hepta_operations::standalone_sqlite_qualification::DispatchEffect;
use codex_hepta_operations::standalone_sqlite_qualification::ReconciliationReceiptV1;
use codex_hepta_operations::standalone_sqlite_qualification::StandaloneSqliteOperationIntentV1;
use codex_hepta_operations::standalone_sqlite_qualification::StandaloneSqliteOperationStore;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use tokio::sync::mpsc;
use tokio::sync::oneshot;

const OWNER_QUEUE_CAPACITY: usize = 32;
const CLAIM_LEASE: Duration = Duration::from_secs(30);
const QUEUE_RETRY: Duration = Duration::from_millis(50);
const DISPATCH_DOMAIN: &[u8] = b"hepta.agentd.automation-owner-queue-dispatch.v1\0";
const ACK_DOMAIN: &[u8] = b"hepta.agentd.automation-owner-queue-ack.v1\0";
const NOT_APPLIED_DOMAIN: &[u8] = b"hepta.agentd.automation-owner-queue-not-applied.v1\0";
const UNKNOWN_EFFECT_DOMAIN: &[u8] = b"hepta.agentd.automation-owner-queue-unknown-effect.v1\0";

/// Independent grant source. Implementations may talk to an external issuer or
/// consume an already authenticated owner channel, but agentd never receives a
/// signing key and never self-mints the grant it consumes.
pub trait StandaloneAutomationGrantProviderV1: Send + Sync {
    fn signed_grant(
        &self,
        intent: &StandaloneSqliteOperationIntentV1,
    ) -> Result<SignedFinalUseGrant, StandaloneAutomationHostErrorV1>;
}

#[derive(Debug, thiserror::Error)]
pub enum StandaloneAutomationHostErrorV1 {
    #[error("automation final-use grant unavailable: {0}")]
    Grant(String),
    #[error("durable operation failure: {0}")]
    Operation(#[from] DurableOperationError),
    #[error("automation destination failure: {0}")]
    Automation(#[from] AutomationError),
    #[error("automation owner queue unavailable")]
    QueueUnavailable,
    #[error("automation owner queue response dropped")]
    ResponseDropped,
    #[error("durable operation is not claimable")]
    NotClaimable,
}

#[derive(Clone)]
pub struct StandaloneAutomationHostV1 {
    source: StandaloneSqliteOperationStore,
    automation: AutomationStore,
    authority: FinalUseAuthority,
    grants: Arc<dyn StandaloneAutomationGrantProviderV1>,
    sender: mpsc::Sender<AutomationApplyRequest>,
    generation: Generation,
    worker_id: StableId,
    observer_id: StableId,
}

struct AutomationApplyRequest {
    operation: StandaloneSqliteOperationIntentV1,
    draft: AutomationTaskDraft,
    response: oneshot::Sender<Result<AutomationTask, StandaloneAutomationHostErrorV1>>,
}

impl StandaloneAutomationHostV1 {
    pub async fn open(
        path: &Path,
        automation: AutomationStore,
        authority: FinalUseAuthority,
        grants: Arc<dyn StandaloneAutomationGrantProviderV1>,
        generation: Generation,
    ) -> Result<Self, StandaloneAutomationHostErrorV1> {
        let source = StandaloneSqliteOperationStore::open(path).await?;
        let worker_id = StableId::new("agentd:automation-owner-queue")
            .map_err(|error| StandaloneAutomationHostErrorV1::Grant(error.to_string()))?;
        let observer_id = StableId::new("agentd:automation-terminal-observer")
            .map_err(|error| StandaloneAutomationHostErrorV1::Grant(error.to_string()))?;
        reconcile_reopened_operations(&source, &automation, &observer_id, generation).await?;
        let (sender, receiver) = mpsc::channel(OWNER_QUEUE_CAPACITY);
        tokio::spawn(run_destination_worker(
            source.clone(),
            automation.clone(),
            observer_id.clone(),
            generation,
            receiver,
        ));
        Ok(Self {
            source,
            automation,
            authority,
            grants,
            sender,
            generation,
            worker_id,
            observer_id,
        })
    }

    pub fn source_store(&self) -> &StandaloneSqliteOperationStore {
        &self.source
    }

    pub fn generation(&self) -> Generation {
        self.generation
    }

    pub async fn create_automation_task(
        &self,
        draft: AutomationTaskDraft,
    ) -> Result<AutomationTask, StandaloneAutomationHostErrorV1> {
        let intent = standalone_automation_task_operation_intent(
            self.automation.owner_agent_id(),
            &draft,
            self.generation,
        )?;
        self.source.prepare_intent(&intent).await?;

        if let Some(receipt) = self
            .automation
            .observe_standalone_qualification_operation(&intent)
            .await?
        {
            self.source
                .reconcile_destination_receipt(&receipt, self.observer_id.clone(), self.generation)
                .await?;
            return self
                .automation
                .task(draft.task_id)
                .await?
                .ok_or(StandaloneAutomationHostErrorV1::ResponseDropped);
        }

        let signed = self.grants.signed_grant(&intent)?;
        let claim = self
            .source
            .claim_operation(
                &intent.scope_id,
                &intent.operation_id,
                &self.worker_id,
                self.generation,
                CLAIM_LEASE,
            )
            .await?
            .ok_or(StandaloneAutomationHostErrorV1::NotClaimable)?;
        let authorized = self
            .source
            .authorize_dispatch(&self.authority, &signed, &claim)
            .await?;
        let (response_tx, response_rx) = oneshot::channel();
        let request = AutomationApplyRequest {
            operation: intent.clone(),
            draft,
            response: response_tx,
        };
        let sender = self.sender.clone();
        let dispatch_digest = queue_digest(DISPATCH_DOMAIN, &intent, claim.fence);
        let acknowledgement_digest = queue_digest(ACK_DOMAIN, &intent, claim.fence);
        self.source
            .execute_authorized(authorized, move |_| match sender.try_send(request) {
                Ok(()) => DispatchEffect::Dispatched {
                    value: (),
                    dispatch_digest,
                    acknowledgement_digest: Some(acknowledgement_digest),
                },
                Err(mpsc::error::TrySendError::Full(_)) => DispatchEffect::NotDispatched {
                    value: (),
                    reason_digest: Digest32::of_bytes(
                        b"hepta.agentd.automation-owner-queue-full.v1\0",
                    ),
                    retry_after: QUEUE_RETRY,
                },
                Err(mpsc::error::TrySendError::Closed(_)) => DispatchEffect::NotDispatched {
                    value: (),
                    reason_digest: Digest32::of_bytes(
                        b"hepta.agentd.automation-owner-queue-closed.v1\0",
                    ),
                    retry_after: QUEUE_RETRY,
                },
            })
            .await?;
        response_rx
            .await
            .map_err(|_| StandaloneAutomationHostErrorV1::ResponseDropped)?
    }
}

async fn run_destination_worker(
    source: StandaloneSqliteOperationStore,
    automation: AutomationStore,
    observer_id: StableId,
    generation: Generation,
    mut receiver: mpsc::Receiver<AutomationApplyRequest>,
) {
    while let Some(request) = receiver.recv().await {
        let result = apply_and_reconcile(
            &source,
            &automation,
            &observer_id,
            generation,
            &request.operation,
            &request.draft,
        )
        .await;
        let _ = request.response.send(result);
    }
}

async fn apply_and_reconcile(
    source: &StandaloneSqliteOperationStore,
    automation: &AutomationStore,
    observer_id: &StableId,
    generation: Generation,
    operation: &StandaloneSqliteOperationIntentV1,
    draft: &AutomationTaskDraft,
) -> Result<AutomationTask, StandaloneAutomationHostErrorV1> {
    match automation
        .create_task_from_standalone_qualification_operation(operation, draft)
        .await
    {
        Ok(receipt) => {
            source
                .reconcile_destination_receipt(
                    &receipt.destination_receipt,
                    observer_id.clone(),
                    generation,
                )
                .await?;
            Ok(receipt.task)
        }
        Err(error) => {
            match automation
                .observe_standalone_qualification_operation(operation)
                .await
            {
                Ok(Some(receipt)) => {
                    source
                        .reconcile_destination_receipt(&receipt, observer_id.clone(), generation)
                        .await?;
                    if let Some(task_id) = task_id_from_operation(operation) {
                        if let Some(task) = automation.task(task_id).await? {
                            return Ok(task);
                        }
                    }
                }
                Ok(None) => {
                    let (outcome, evidence_digest) = classify_destination_absence(&error);
                    source
                        .observe_terminal(
                            &operation.scope_id,
                            &operation.operation_id,
                            &ReconciliationReceiptV1 {
                                outcome,
                                evidence_digest,
                                observer_id: observer_id.clone(),
                                observer_generation: generation,
                            },
                        )
                        .await?;
                }
                Err(_) => {
                    // Observation itself is unavailable. Leave the source row
                    // dispatched so the durable reopen reconciler can retry.
                }
            }
            Err(error.into())
        }
    }
}

async fn reconcile_reopened_operations(
    source: &StandaloneSqliteOperationStore,
    automation: &AutomationStore,
    observer_id: &StableId,
    generation: Generation,
) -> Result<(), StandaloneAutomationHostErrorV1> {
    let destination = StableId::new(STANDALONE_AUTOMATION_OPERATION_DESTINATION)
        .map_err(|error| StandaloneAutomationHostErrorV1::Grant(error.to_string()))?;
    loop {
        let unsettled = source.unsettled_operations(&destination, 256).await?;
        if unsettled.is_empty() {
            return Ok(());
        }
        for record in &unsettled {
            let record = source
                .adopt_unsettled_generation(
                    &record.intent.scope_id,
                    &record.intent.operation_id,
                    generation,
                )
                .await?;
            match automation
                .observe_standalone_qualification_operation(&record.intent)
                .await?
            {
                Some(receipt) => {
                    source
                        .reconcile_destination_receipt(&receipt, observer_id.clone(), generation)
                        .await?;
                }
                None => {
                    source
                        .observe_terminal(
                            &record.intent.scope_id,
                            &record.intent.operation_id,
                            &ReconciliationReceiptV1 {
                                outcome: ReconciliationOutcome::NotApplied,
                                evidence_digest: Digest32::of_bytes(NOT_APPLIED_DOMAIN),
                                observer_id: observer_id.clone(),
                                observer_generation: generation,
                            },
                        )
                        .await?;
                }
            }
        }
        if unsettled.len() < 256 {
            return Ok(());
        }
    }
}

/// Preserve uncertainty after an owner error and a missing receipt observation.
///
/// An error label is not an authenticated absence proof: even `AccessDenied`
/// can arise while reading the task after its transaction has committed. The
/// caller handles a present authoritative receipt before reaching this path.
/// A missing receipt snapshot alone does not fence an outstanding effect, so
/// no error here authorizes another dispatch.
///
/// `Quarantined` is an immutable terminal state in the current source store.
/// Reopen reconciliation skips it, and a later destination receipt cannot
/// replace it through this host. An authenticated quarantine-recovery path is
/// still missing; this terminal marker is not proof that no effect committed.
fn classify_destination_absence(error: &AutomationError) -> (ReconciliationOutcome, Digest32) {
    let mut bytes = UNKNOWN_EFFECT_DOMAIN.to_vec();
    bytes.extend_from_slice(error.to_string().as_bytes());
    (
        ReconciliationOutcome::Quarantined,
        Digest32::of_bytes(&bytes),
    )
}

fn queue_digest(domain: &[u8], intent: &StandaloneSqliteOperationIntentV1, fence: u64) -> Digest32 {
    let mut bytes = domain.to_vec();
    bytes.extend_from_slice(intent.semantic_digest().as_array());
    bytes.extend_from_slice(&fence.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

fn task_id_from_operation(
    operation: &StandaloneSqliteOperationIntentV1,
) -> Option<codex_hepta_automation::AutomationTaskId> {
    let value = operation.operation_id.as_str();
    let raw = value.strip_prefix("automation.task.create:")?;
    raw.parse().ok()
}

#[cfg(test)]
#[path = "operations_host_classification_tests.rs"]
mod classification_tests;

#[cfg(test)]
#[path = "operations_host_tests.rs"]
mod tests;
