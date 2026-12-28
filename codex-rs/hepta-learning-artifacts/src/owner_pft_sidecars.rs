//! Owner-fenced PFT sidecar publication and exact legacy separation.
//!
//! The contract record is an immutable mode/descriptor binding, not authority.
//! Only the authenticated service invokes the live preparation path. Public
//! ordinary host methods cannot produce a sharded PayloadDurable phase or ACK.
//! All bundle bytes live at this artifact owner; this is not distributed storage.

use super::*;
use crate::LearningArtifactPublishRequestV1;
use crate::PftParameterEncodingV1;
use crate::PftParameterShardErrorV1;
use crate::PftParameterShardPayloadV1;
use crate::PftParameterShardStorageErrorV1;
use crate::VerifiedPftParameterShardsV1;
use crate::pft_parameter_shard_storage::open_stored;
use crate::pft_parameter_shard_storage::persist_pft_parameter_shards_v1;
use crate::pft_parameter_shard_storage::recheck_pft_parameter_shards_v1;
use crate::pft_parameter_shard_storage::validate_pft_shard_payloads;
use crate::pft_parameter_shards::is_pft_parameter_shards_v1;
use crate::storage::read_bounded;

#[path = "owner_pft_contract.rs"]
mod contract;
use contract::check_descriptor;
use contract::contract_bytes;
use contract::require_contract;

pub(crate) enum PublicationPayloadV1<'a> {
    Ordinary,
    PftShards {
        verified: &'a VerifiedPftParameterShardsV1,
        payloads: &'a [PftParameterShardPayloadV1<'a>],
    },
}

impl PublicationPayloadV1<'_> {
    pub(crate) fn validate_descriptor(
        &self,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        match self {
            Self::Ordinary if is_pft_parameter_shards_v1(&request.payload) => {
                Err(ArtifactOwnerHostError::ShardedPayloadRequired)
            }
            Self::Ordinary => Ok(()),
            Self::PftShards { verified, .. } => check_descriptor(
                &request.operation_id,
                &request.admission,
                &request.payload,
                verified,
            ),
        }
    }

    pub(crate) fn validate_bytes(
        &self,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.validate_descriptor(request)?;
        match self {
            Self::Ordinary => Ok(()),
            Self::PftShards { verified, payloads } => Ok(validate_pft_shard_payloads(
                verified,
                &request.payload,
                payloads,
            )?),
        }
    }

    pub(crate) fn prepare_contract(
        &self,
        host: &LearningArtifactOwnerHost,
        preview: &ArtifactPublicationTransactionV1,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        match self {
            Self::Ordinary => Ok(()),
            Self::PftShards { verified, payloads } => {
                host.record_pft_contract(preview, &request.payload, verified, payloads, request.now)
            }
        }
    }

    pub(crate) fn persist(
        &self,
        host: &LearningArtifactOwnerHost,
        transaction: &ArtifactPublicationTransactionV1,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<Option<PftSidecarDurabilityV1>, ArtifactOwnerHostError> {
        match self {
            Self::Ordinary => Ok(None),
            Self::PftShards { verified, payloads } => host
                .persist_pft_sidecars(
                    transaction,
                    &request.payload,
                    verified,
                    payloads,
                    request.now,
                )
                .map(Some),
        }
    }

    pub(crate) fn recheck_ack(
        &self,
        host: &LearningArtifactOwnerHost,
        checkpoint: &ArtifactOwnerPublicationCheckpointV1,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        match self {
            Self::Ordinary => Ok(()),
            Self::PftShards { verified, .. } => {
                let bytes = host.payload_for_ack(&request.admission)?;
                host.check_pft_sidecars(
                    checkpoint.intent_digest,
                    &request.admission,
                    &bytes,
                    verified,
                )
            }
        }
    }
}

/// Unforgeable inside the public API, and valid only for this owner and intent.
pub(crate) struct PftSidecarDurabilityV1 {
    root: PathBuf,
    lease_digest: Digest32,
    intent_digest: Digest32,
    verified: VerifiedPftParameterShardsV1,
}

impl LearningArtifactOwnerHost {
    pub(crate) fn record_pft_contract(
        &self,
        transaction: &ArtifactPublicationTransactionV1,
        bytes: &[u8],
        verified: &VerifiedPftParameterShardsV1,
        payloads: &[PftParameterShardPayloadV1<'_>],
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        let writer = self.require_current_writer(now)?;
        let intent = transaction.intent();
        self.require_no_pending_dataset_revocation()?;
        self.require_settled_revocations()?;
        self.require_unretired_operation(&intent.operation_id)?;
        if intent.admission.validated_manifest.manifest.producer_id != writer.producer_id
            || intent.admission.withdrawal_scope_digest
                != self.verifier.trust.withdrawal_scope_digest
        {
            return Err(ArtifactOwnerHostError::WriterLeaseContext);
        }
        check_descriptor(&intent.operation_id, &intent.admission, bytes, verified)?;
        validate_pft_shard_payloads(verified, bytes, payloads)?;
        let path = self.pft_contract_path(&intent.operation_id);
        let record = contract_bytes(
            intent.intent_digest,
            intent.admission.admission_digest,
            verified,
        );
        if let Some(recovery) = self.recover_publication(&intent.operation_id)? {
            if recovery.checkpoint.intent_digest != intent.intent_digest {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
            // An old checkpoint can never manufacture the new contract marker.
            require_contract(&path, &record)?;
        } else {
            write_create_only_or_exact(&path, &record)?;
        }
        Ok(())
    }

    pub(crate) fn persist_pft_sidecars(
        &self,
        transaction: &ArtifactPublicationTransactionV1,
        bytes: &[u8],
        verified: &VerifiedPftParameterShardsV1,
        payloads: &[PftParameterShardPayloadV1<'_>],
        now: u64,
    ) -> Result<PftSidecarDurabilityV1, ArtifactOwnerHostError> {
        let writer = self.require_current_writer(now)?;
        let intent = transaction.intent();
        self.require_no_pending_dataset_revocation()?;
        self.require_settled_revocations()?;
        self.require_unretired_operation(&intent.operation_id)?;
        let recovery = self
            .recover_publication(&intent.operation_id)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
        if intent.admission.validated_manifest.manifest.producer_id != writer.producer_id
            || intent.admission.withdrawal_scope_digest
                != self.verifier.trust.withdrawal_scope_digest
            || recovery.checkpoint.intent_digest != intent.intent_digest
            || recovery.checkpoint.phase != transaction.phase()
            || recovery.checkpoint.state_digest != transaction.state_digest()
            || transaction.phase() == ArtifactPublicationPhaseV1::Acknowledged
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        check_descriptor(&intent.operation_id, &intent.admission, bytes, verified)?;
        require_contract(
            &self.pft_contract_path(&intent.operation_id),
            &contract_bytes(
                intent.intent_digest,
                intent.admission.admission_digest,
                verified,
            ),
        )?;
        persist_pft_parameter_shards_v1(&self.root, verified, bytes, payloads)?;
        Ok(PftSidecarDurabilityV1 {
            root: self.root.clone(),
            lease_digest: self.writer_lease_digest(),
            intent_digest: intent.intent_digest,
            verified: verified.clone(),
        })
    }

    pub(crate) fn ensure_pft_payload_durable(
        &self,
        transaction: &mut ArtifactPublicationTransactionV1,
        registry: &ArtifactRegistry,
        bytes: &[u8],
        guard: &PftSidecarDurabilityV1,
        now: u64,
    ) -> Result<PathBuf, ArtifactOwnerHostError> {
        self.check_pft_guard(transaction, guard)?;
        if Digest32::of_bytes(bytes) != guard.verified.manifest_digest() {
            return Err(ArtifactOwnerHostError::IdentityConflict);
        }
        self.ensure_payload_durable_inner(transaction, registry, bytes, now)
    }

    pub(crate) fn acknowledge_pft(
        &self,
        transaction: &mut ArtifactPublicationTransactionV1,
        guard: &PftSidecarDurabilityV1,
        withdrawals: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<crate::ArtifactPublicationReceiptV1, ArtifactOwnerHostError> {
        self.recheck_pft_guard_and_disk(transaction, guard, now)?;
        self.acknowledge_inner(transaction, withdrawals, now)
    }

    pub(crate) fn ensure_pft_registry_durable(
        &self,
        transaction: &mut ArtifactPublicationTransactionV1,
        registry: &ArtifactRegistry,
        withdrawals: &DatasetWithdrawalRegistry,
        binding: Digest32,
        guard: &PftSidecarDurabilityV1,
        now: u64,
    ) -> Result<RegistrySnapshotReceipt, ArtifactOwnerHostError> {
        self.recheck_pft_guard_and_disk(transaction, guard, now)?;
        self.ensure_registry_durable_inner(transaction, registry, withdrawals, binding, now)
    }

    pub(crate) fn ensure_pft_witness_durable(
        &self,
        transaction: &mut ArtifactPublicationTransactionV1,
        signed: &SignedCurrentArtifactHeadV1,
        withdrawals: &DatasetWithdrawalRegistry,
        guard: &PftSidecarDurabilityV1,
        now: u64,
    ) -> Result<RegistryHeadWitnessReceipt, ArtifactOwnerHostError> {
        self.recheck_pft_guard_and_disk(transaction, guard, now)?;
        self.ensure_witness_durable_inner(transaction, signed, withdrawals, now)
    }

    fn recheck_pft_guard_and_disk(
        &self,
        transaction: &ArtifactPublicationTransactionV1,
        guard: &PftSidecarDurabilityV1,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.require_unretired_operation(&transaction.intent().operation_id)?;
        self.check_pft_guard(transaction, guard)?;
        let bytes = self.payload_for_ack(&transaction.intent().admission)?;
        self.check_pft_sidecars(
            transaction.intent().intent_digest,
            &transaction.intent().admission,
            &bytes,
            &guard.verified,
        )
    }

    pub(super) fn require_ordinary_payload(
        &self,
        transaction: &ArtifactPublicationTransactionV1,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.require_unretired_operation(&transaction.intent().operation_id)?;
        if is_pft_parameter_shards_v1(&self.payload_for_ack(&transaction.intent().admission)?) {
            return Err(ArtifactOwnerHostError::ShardedPayloadRequired);
        }
        Ok(())
    }

    fn check_pft_guard(
        &self,
        transaction: &ArtifactPublicationTransactionV1,
        guard: &PftSidecarDurabilityV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        if guard.root != self.root
            || guard.lease_digest != self.writer_lease_digest()
            || guard.intent_digest != transaction.intent().intent_digest
            || guard.verified.manifest_digest()
                != transaction
                    .intent()
                    .admission
                    .validated_manifest
                    .manifest
                    .bytes_digest
        {
            return Err(ArtifactOwnerHostError::IdentityConflict);
        }
        Ok(())
    }

    fn check_pft_sidecars(
        &self,
        intent_digest: Digest32,
        admission: &WithdrawalBoundArtifactAdmissionV3,
        bytes: &[u8],
        verified: &VerifiedPftParameterShardsV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        let binding = verified.binding();
        check_descriptor(&binding.operation_id, admission, bytes, verified)?;
        require_contract(
            &self.pft_contract_path(&binding.operation_id),
            &contract_bytes(intent_digest, admission.admission_digest, verified),
        )?;
        recheck_pft_parameter_shards_v1(&self.root, verified, bytes)?;
        Ok(())
    }

    pub(super) fn payload_for_ack(
        &self,
        admission: &WithdrawalBoundArtifactAdmissionV3,
    ) -> Result<Vec<u8>, ArtifactOwnerHostError> {
        let manifest = &admission.validated_manifest.manifest;
        let relative = PathBuf::from("payloads").join(format!(
            "{}-{}.bin",
            manifest.artifact_id, manifest.bytes_digest,
        ));
        let bytes = read_bounded(
            open_stored(&self.root, &relative)?,
            64 * 1024 * 1024,
            manifest.encoded_size_bytes,
            crate::ArtifactStorageError::PayloadMismatch,
        )?;
        if Digest32::of_bytes(&bytes) != manifest.bytes_digest {
            return Err(crate::ArtifactStorageError::PayloadMismatch.into());
        }
        Ok(bytes)
    }

    fn pft_contract_path(&self, operation: &StableId) -> PathBuf {
        let digest = Digest32::of_bytes(operation.as_str().as_bytes());
        self.root
            .join("transactions")
            .join(format!("{digest}.pft-contract-v1"))
    }
}
