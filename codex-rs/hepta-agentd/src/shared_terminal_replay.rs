//! Freeze and derive the exact Replay relations on the existing owner queue.
//! Only unsigned relation material leaves the owner. The original Generator
//! must attest each relation, and fitting repeats the live authorization checks.

use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use tokio::sync::oneshot;
use tokio_util::sync::CancellationToken;

use super::Command;
use super::SharedTerminalRuntimeErrorV1 as Error;
use super::SharedTerminalRuntimeHandleV1;
use super::SharedTerminalRuntimeOwnerV1;
use super::SharedTerminalRuntimeReplyV1;
use crate::AgentdState;
use crate::DecisionReplayBindingV1;
use crate::SharedTerminalCellError;
use crate::SignedDecisionReplayBindingV1;
use crate::shared_terminal_clock::SharedTerminalClockV1;

pub(super) struct PrepareReplay {
    policy: Sha256Digest,
    plan: DatasetFreezePlanV2,
    evidence: SignedLearningEvidenceV1,
    pub(super) response: oneshot::Sender<Result<Projection, Error>>,
}

pub(super) struct Projection {
    dataset: Box<DatasetSnapshotReceiptV3>,
    bindings: Vec<DecisionReplayBindingV1>,
}

/// In-process signing request. Keeps one owner, one Memory policy, the original
/// Evaluator evidence and the witnessed projection together across signing.
pub struct PreparedTerminalReplayV4 {
    queue: SharedTerminalRuntimeHandleV1,
    policy: Sha256Digest,
    evidence: SignedLearningEvidenceV1,
    projection: Projection,
}

impl SharedTerminalRuntimeHandleV1 {
    /// Obtain the signing material without borrowing the writer or copying
    /// the whole ledger into the caller. No relation or model is admitted yet.
    pub async fn prepare_executable_replay_v4(
        &self,
        policy: Sha256Digest,
        plan: DatasetFreezePlanV2,
        evidence: SignedLearningEvidenceV1,
    ) -> Result<PreparedTerminalReplayV4, Error> {
        let (response, receive) = oneshot::channel();
        self.send(Command::PrepareReplay(Box::new(PrepareReplay {
            policy: policy.clone(),
            plan,
            evidence: evidence.clone(),
            response,
        })))?;
        Ok(PreparedTerminalReplayV4 {
            queue: self.clone(),
            policy,
            evidence,
            projection: receive.await.map_err(|_| Error::Closed)??,
        })
    }
}

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) async fn prepare_replay(
        &self,
        request: &PrepareReplay,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Projection, Error> {
        Self::require_admission(state, cancellation)?;
        let source = self.replay.read_source(&request.policy).await?;
        let projection = self.learning.with_writer(|writer| -> Result<_, Error> {
            Self::require_admission(state, cancellation)?;
            let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
            let dataset = writer.freeze_dataset(request.plan.clone(), &request.evidence, now)?;
            writer.verify_witnessed_projection_v4(&dataset, &request.evidence, now)?;
            let mut bindings = Vec::new();
            for record in writer.read_dataset_records(&dataset, now)? {
                match &record.event {
                    LedgerEvent::AuthenticatedDecisionV2(_) => {
                        let binding = DecisionReplayBindingV1::for_decision(
                            &source,
                            dataset.snapshot.dataset_digest,
                            record,
                        )
                        .map_err(SharedTerminalCellError::from)?;
                        bindings.push(binding);
                    }
                    LedgerEvent::Decision(_) => return Err(Error::Binding("legacy Decision")),
                    _ => {}
                }
            }
            if !(2..=2048).contains(&bindings.len())
                || dataset.snapshot.source_record_digests.len() < 2 * bindings.len()
            {
                return Err(Error::Binding("executable cohort bounds"));
            }
            Ok(Projection {
                dataset: Box::new(dataset),
                bindings,
            })
        })??;
        // Memory and the ledger have separate clocks and locks. A signing
        // request is never proof of a continuing Replay grant.
        if source != self.replay.read_source(&request.policy).await? {
            return Err(Error::Binding("Replay use changed during preparation"));
        }
        Ok(projection)
    }
}

impl PreparedTerminalReplayV4 {
    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 {
        &self.projection.dataset
    }

    /// In ledger sequence order. Use decision_replay_binding_payload_v1 on
    /// every entry. The host cannot supply its own Decision support here.
    pub fn bindings(&self) -> &[DecisionReplayBindingV1] {
        &self.projection.bindings
    }

    /// Supply one Generator signature per binding in the original order.
    /// Completeness receipts must come from the original selected Decisions.
    pub async fn train(
        &self,
        profile: TerminalCellProfileV1,
        receipts: Vec<CandidateSetCompletenessReceiptV1>,
        signatures: Vec<SignedLearningEvidenceV1>,
    ) -> Result<SharedTerminalRuntimeReplyV1, Error> {
        if self.bindings().len() != signatures.len() || receipts.len() != signatures.len() {
            return Err(Error::Binding("Replay signature or receipt count"));
        }
        let signed = self
            .bindings()
            .iter()
            .cloned()
            .zip(signatures)
            .map(|(binding, evidence)| SignedDecisionReplayBindingV1 { binding, evidence })
            .collect();
        self.queue
            .train_executable_bound_v4(
                self.policy.clone(),
                self.projection.dataset.clone(),
                profile,
                signed,
                receipts,
                self.evidence.clone(),
            )
            .await
    }
}
