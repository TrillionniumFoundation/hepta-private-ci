//! Read existing attestations from an original, separately held evidence owner.
//! This client cannot sign, train, adopt, or reconstruct an owner's history.
//! A different UID is a custody boundary, not proof of scientific independence.

use std::os::fd::OwnedFd;
use std::os::unix::net::UnixStream;
use std::sync::Mutex;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_learning_artifacts::LearningIterationCoordinatorV1;
use codex_hepta_learning_artifacts::LearningIterationReceiptV1;
use codex_hepta_learning_artifacts::LearningIterationSnapshotV1;
use codex_hepta_learning_artifacts::LearningIterationStageV1;
use codex_hepta_learning_artifacts::learning_iteration_receipt_signing_bytes_v1;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
#[cfg(test)]
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdRootAuthorityPeer;
use crate::LearningIterationRuntimeErrorV1 as Error;
use crate::root_observation_stream::RootObservationStream;

#[cfg(test)]
#[path = "q24_stage_probe.rs"]
pub(crate) mod q24_stage_probe;

#[path = "learning_iteration_evidence_wire.rs"]
mod wire;

/// Selected by the original host, before transfer of the connected stream and
/// pidfd. Neither a reply nor a model-selected pathname can select this owner.
pub struct LearningIterationEvidencePeerV1 {
    pub pid: u32,
    pub uid: u32,
    pub boot_id: String,
    pub process_start_ticks: u64,
    pub actor_id: StableId,
}

struct Channel {
    transport: RootObservationStream,
    next_request_id: u64,
}

/// One read-only, purpose-bound connection. The external owner must resolve
/// the exact committed result and its current withdrawal/revocation state.
/// A signed reply authenticates its assertion, not the underlying experiment.
/// Retains the original root-signed distribution through each current read.
/// The host must replace this connection after trust rotation; a reply cannot
/// select or renew trust. Trust/controller separation remains with the worker.
pub struct LearningIterationEvidenceClientV1 {
    channel: Mutex<Option<Channel>>,
    initial: LearningIterationSnapshotV1,
    actor_id: StableId,
    trust: ActivatedLearningTrustV1,
}

impl LearningIterationEvidenceClientV1 {
    /// Consume original capabilities; never connect, open a key or create an
    /// evidence store. Same-UID or same-process ownership is refused. The
    /// inherited transport bounds remain 500 ms per read and 300 s per session.
    pub fn from_owner_stream(
        stream: UnixStream,
        peer: LearningIterationEvidencePeerV1,
        owner_pidfd: OwnedFd,
        initial: LearningIterationSnapshotV1,
        trust: ActivatedLearningTrustV1,
        timeout: Duration,
        lifetime: Duration,
    ) -> Result<Self, Error> {
        let expected =
            LearningIterationCoordinatorV1::new(initial.request.clone(), initial.owners.clone())?;
        require_current_trust(&trust, current_unix_seconds()?)?;
        // SAFETY: these calls only observe this process's credentials.
        let same_uid =
            peer.uid == unsafe { libc::getuid() } || peer.uid == unsafe { libc::geteuid() };
        if same_uid
            || peer.pid == std::process::id()
            || expected.snapshot() != &initial
            || initial.owners.evidence_trust_digest != trust.verifier().trust_digest()
            || initial.request.envelope.objective_digest != trust.verifier().objective_digest()
            || ![
                &initial.owners.experience,
                &initial.owners.dataset,
                &initial.owners.trainer,
                &initial.owners.evaluator,
                &initial.owners.selector,
                &initial.owners.next_use_observer,
            ]
            .contains(&&peer.actor_id)
        {
            return Err(Error::WrongScope);
        }
        let transport = RootObservationStream::from_stream_for_uid(
            stream,
            AgentdRootAuthorityPeer {
                pid: peer.pid,
                boot_id: peer.boot_id,
                process_start_ticks: peer.process_start_ticks,
            },
            owner_pidfd,
            timeout,
            lifetime,
            peer.uid,
        )
        .map_err(|_| unavailable())?;
        Ok(Self {
            channel: Mutex::new(Some(Channel {
                transport,
                next_request_id: 1,
            })),
            initial,
            actor_id: peer.actor_id,
            trust,
        })
    }

    /// Look up already issued evidence by exact receipt digest. No arbitrary
    /// signing payload is sent. Recovered receipts may be read after the work
    /// deadline, but the root-signed trust distribution and returned signature
    /// must both be valid at the current clock.
    /// Cancellation, malformed replies and failed authentication permanently
    /// consume this connection; only the original host can supply a new one.
    pub async fn readback(
        &self,
        snapshot: &LearningIterationSnapshotV1,
        receipt: &LearningIterationReceiptV1,
    ) -> Result<SignedLearningEvidenceV1, Error> {
        let stage = receipt.observation.stage();
        let role = evidence_role(stage)?;
        if snapshot.request != self.initial.request
            || snapshot.owners != self.initial.owners
            || receipt.actor_id != self.actor_id
            || &receipt.actor_id != snapshot.owners.owner(stage)
        {
            return Err(Error::WrongScope);
        }
        let mut coordinator = LearningIterationCoordinatorV1::from_snapshot(snapshot.clone())?;
        if !snapshot.receipts.contains(receipt) {
            coordinator.record(receipt.clone(), receipt.observed_unix_seconds)?;
        }
        let payload = learning_iteration_receipt_signing_bytes_v1(receipt)?;
        let mut channel = self
            .channel
            .try_lock()
            .map_err(|_| unavailable())?
            .take()
            .ok_or_else(unavailable)?;
        // Consume the original lane on expired or not-yet-effective trust,
        // before asking the external owner to perform any read.
        require_current_trust(&self.trust, current_unix_seconds()?)?;
        let request_id = channel.next_request_id;
        channel.next_request_id = request_id.checked_add(1).ok_or_else(unavailable)?;
        let request = wire::Request {
            schema: 1,
            operation: wire::OPERATION.into(),
            request_id,
            binding: self.initial.head_digest.to_string(),
            snapshot_head: snapshot.head_digest.to_string(),
            operation_id: receipt.operation_id.to_string(),
            actor_id: self.actor_id.to_string(),
            predecessor: receipt.predecessor.to_string(),
            receipt_digest: Digest32::of_bytes(&payload).to_string(),
        };
        let response: wire::Response = channel
            .transport
            .read(&request)
            .await
            .map_err(|_| unavailable())?;
        if response.schema != 1
            || response.operation != request.operation
            || response.request_id != request_id
            || response.binding != request.binding
            || response.snapshot_head != request.snapshot_head
            || response.receipt_digest != request.receipt_digest
        {
            return Err(unavailable());
        }
        let signature = response.evidence.decode()?;
        let now = current_unix_seconds()?;
        require_current_trust(&self.trust, now)?;
        let verified = self
            .trust
            .verifier()
            .verify(role, &signature, &payload, now)
            .map_err(Error::Evidence)?;
        if verified.principal().principal_id != self.actor_id || receipt.observed_unix_seconds > now
        {
            return Err(Error::Evidence(SignedEvidenceError::ContextMismatch));
        }
        crate::root_observation_stream::check_lifetime(channel.transport.root_lifetime().get_ref())
            .map_err(|_| unavailable())?;
        *self.channel.try_lock().map_err(|_| unavailable())? = Some(channel);
        Ok(signature)
    }
}

fn current_unix_seconds() -> Result<u64, Error> {
    Ok(SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| unavailable())?
        .as_secs())
}

fn require_current_trust(trust: &ActivatedLearningTrustV1, now: u64) -> Result<(), Error> {
    if !trust.is_current_at(now) {
        return Err(Error::Evidence(SignedEvidenceError::InvalidTrust));
    }
    Ok(())
}

fn evidence_role(stage: LearningIterationStageV1) -> Result<LearningEvidenceRoleV1, Error> {
    Ok(match stage {
        LearningIterationStageV1::Training => LearningEvidenceRoleV1::Generator,
        LearningIterationStageV1::Evaluation => LearningEvidenceRoleV1::Evaluator,
        LearningIterationStageV1::Selection => LearningEvidenceRoleV1::Selector,
        LearningIterationStageV1::Experience
        | LearningIterationStageV1::Dataset
        | LearningIterationStageV1::NextUse => LearningEvidenceRoleV1::Observer,
        LearningIterationStageV1::Proposal => {
            return Err(Error::Evidence(SignedEvidenceError::RoleMismatch));
        }
    })
}

fn unavailable() -> Error {
    Error::OwnerUnavailable("original learning evidence owner")
}

#[cfg(test)]
#[path = "learning_iteration_evidence_tests.rs"]
mod tests;

// The original verifier-backed client remains an explicit nominal profile.
// Current constructors and reads retain ActivatedLearningTrustV1 unchanged.
#[path = "learning_iteration_evidence_source16d.rs"]
pub(crate) mod source16d;
pub use source16d::AuthenticatedCellLearningEvaluationV1;
pub use source16d::CellLearningEvaluationReadbackErrorV1;
pub use source16d::CellLearningEvaluationReadbackRequestV1;
pub use source16d::LearningIterationEvidenceClientV1 as Source16dLearningIterationEvidenceClientV1;
pub(crate) use source16d::OriginalCandidateOperationEvidence;
pub use source16d::OriginalCellQ24CandidateReadbackClientV1;
pub use source16d::OriginalCellQ24CandidateReadbackErrorV1;
pub use source16d::OriginalCellQ24CandidateStageOwnersV1;
pub use source16d::OriginalCellQ24CandidateStageStreamsV1;
pub use source16d::OriginalCellQ24DatasetCommandReadbackV1;
pub use source16d::OriginalCellQ24MaterialCommandClientV1;
pub use source16d::OriginalCellQ24MaterialCommandErrorV1;
pub use source16d::OriginalCellQ24MaterialCommandOwnerV1;
pub use source16d::OriginalCellQ24MaterialCommandReceiptV1;
pub use source16d::OriginalCellQ24MaterialEvidenceErrorV1;
pub use source16d::OriginalCellQ24MaterialEvidenceOwnerV1;
pub use source16d::OriginalCellQ24MaterialEvidenceRoleV1;
pub use source16d::OriginalCellQ24MaterialSourceConnectionV1;
pub use source16d::OriginalCellQ24MaterialSourceErrorV1;
pub use source16d::OriginalCellQ24ModelCommandClientV1;
pub use source16d::OriginalCellQ24ModelCommandConnectionV1;
pub use source16d::OriginalCellQ24ModelCommandErrorV1;
pub use source16d::OriginalCellQ24ModelCommandHostV1;
pub use source16d::OriginalCellQ24ModelCommandReceiptV1;
pub(crate) use source16d::OriginalCellQ24ModelReadCompletionV1;
pub(crate) use source16d::OriginalCellQ24ModelReadV1;
pub use source16d::OriginalCellQ24NoUpdatePeerStreamV1;
pub use source16d::OriginalCellQ24NoUpdateStageOwnersV1;
pub use source16d::OriginalCellQ24NoUpdateStageStreamsV1;
pub use source16d::OriginalCellQ24NoUpdateTaskStreamV1;
pub use source16d::OriginalCellQ24RemoteMaterialClientV1;
pub use source16d::OriginalCellQ24TrainingBootstrapConfigV1;
pub use source16d::OriginalCellQ24TrainingBootstrapConfigV2;
pub use source16d::OriginalCellQ24TrainingBootstrapCustodyV1;
pub use source16d::OriginalCellQ24TrainingBootstrapErrorV1;
pub use source16d::OriginalCellQ24TrainingBootstrapOwnerV1;
pub use source16d::OriginalCellQ24TrainingCommandClientV1;
pub use source16d::OriginalCellQ24TrainingCommandConnectionErrorV1;
pub use source16d::OriginalCellQ24TrainingCommandConnectionV1;
pub use source16d::OriginalCellQ24TrainingCommandContextV1;
pub use source16d::OriginalCellQ24TrainingCommandErrorV1;
pub use source16d::OriginalCellQ24TrainingCommandOwnerV1;
pub use source16d::OriginalCellQ24TrainingCommandReceiptV1;
pub use source16d::OriginalCellQ24TrainingReadbackConnectionV1;
pub use source16d::OriginalCircuitCandidateNextUseCommandClientV1;
pub use source16d::OriginalCircuitCandidateNextUseCommandContextV1;
pub use source16d::OriginalCircuitCandidateNextUseCommandErrorV1;
pub use source16d::OriginalCircuitCandidateNextUseCommandOwnerV1;
pub use source16d::OriginalCircuitCandidateNextUseCommandReceiptV1;
pub use source16d::OriginalCircuitModelSelectionCommandClientV1;
pub use source16d::OriginalCircuitModelSelectionCommandErrorV1;
pub use source16d::OriginalCircuitModelSelectionCommandOwnerV1;
pub use source16d::OriginalCircuitModelSelectionCommandReceiptV1;
pub use source16d::OriginalCircuitNextUseCommandClientV1;
pub use source16d::OriginalCircuitNextUseCommandContextV1;
pub use source16d::OriginalCircuitNextUseCommandErrorV1;
pub use source16d::OriginalCircuitNextUseCommandOwnerV1;
pub use source16d::OriginalCircuitNextUseCommandReceiptV1;
pub use source16d::OriginalCircuitSelectionCommandClientV1;
pub use source16d::OriginalCircuitSelectionCommandContextV1;
pub use source16d::OriginalCircuitSelectionCommandErrorV1;
pub use source16d::OriginalCircuitSelectionCommandOwnerV1;
pub use source16d::OriginalCircuitSelectionCommandReceiptV1;
pub use source16d::OriginalCircuitSelectionReadbackConnectionV1;
pub use source16d::read_cell_learning_evaluation_v1;

#[cfg(test)]
pub(crate) use source16d::command_test_support;
#[cfg(test)]
pub(crate) use source16d::fixture_original_receipt_client;
#[cfg(test)]
pub(crate) use source16d::fixture_original_receipt_client_until_close;
#[cfg(test)]
pub(crate) use source16d::fixture_original_receipt_sequence_until_close;
#[cfg(test)]
pub(crate) use source16d::next_use_command_test_support;
#[cfg(test)]
pub(crate) use source16d::original_bootstrap_test_ports;
#[cfg(test)]
pub(crate) use source16d::original_material_bootstrap_test_ports;
#[cfg(test)]
pub(crate) use source16d::original_readback_test_ports;
#[cfg(test)]
pub(crate) use source16d::retained_version_dataset_fixture;
#[cfg(test)]
pub(crate) use source16d::selection_command_test_support;
