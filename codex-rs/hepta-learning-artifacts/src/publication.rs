//! Crash-recoverable host publication contract for V2 artifact admission.
//!
//! The stable V1 registry remains a compatibility index. A V1 manifest cannot
//! represent every V2 lineage field, so this transaction keeps the complete
//! validated V2 admission as the authoritative sidecar and binds it to the exact
//! durable V1 registry snapshot and current-head witness. A host may acknowledge
//! publication only after all ordered durability phases have completed.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ArtifactAdmissionError;
use crate::ArtifactEvent;
use crate::ArtifactRegistry;
use crate::DatasetWithdrawalRegistry;
use crate::RegistryHeadRequirementV1;
use crate::RegistryHeadWitnessReceipt;
use crate::RegistryHeadWitnessV1;
use crate::RegistrySnapshotReceipt;
use crate::WithdrawalBoundArtifactAdmissionV3;
use crate::validate_artifact_publication_v3;
use crate::validate_registry_head_witness;
use crate::verify_artifact_admission_v3;

#[path = "publication_original.rs"]
mod original_registry;
pub(crate) use original_registry::digest_original_registry_intent;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ArtifactPublicationPhaseV1 {
    Prepared,
    PayloadDurable,
    RegistryDurable,
    WitnessDurable,
    Acknowledged,
}

impl ArtifactPublicationPhaseV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::Prepared => 0,
            Self::PayloadDurable => 1,
            Self::RegistryDurable => 2,
            Self::WitnessDurable => 3,
            Self::Acknowledged => 4,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactPublicationIntentV1 {
    pub operation_id: StableId,
    pub admission: WithdrawalBoundArtifactAdmissionV3,
    pub expected_registry_predecessor_head: Digest32,
    pub intent_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactPublicationTransactionSnapshotV1 {
    pub intent: ArtifactPublicationIntentV1,
    pub phase: ArtifactPublicationPhaseV1,
    pub registry_receipt: Option<RegistrySnapshotReceipt>,
    pub witness_receipt: Option<RegistryHeadWitnessReceipt>,
    pub acknowledged_at: Option<u64>,
    pub state_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactPublicationReceiptV1 {
    pub operation_id: StableId,
    pub admission_digest: Digest32,
    pub registry_head_digest: Digest32,
    pub witness_digest: Digest32,
    pub state_digest: Digest32,
    pub acknowledged_at: u64,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactPublicationStatusV1 {
    pub operation_id: StableId,
    pub phase: ArtifactPublicationPhaseV1,
    pub admission_digest: Digest32,
    pub withdrawal_scope_digest: Digest32,
    pub withdrawal_head_digest: Digest32,
    pub registry_head_digest: Option<Digest32>,
    pub witness_digest: Option<Digest32>,
    pub acknowledged_at: Option<u64>,
    pub state_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug)]
pub struct ArtifactPublicationTransactionV1 {
    intent: ArtifactPublicationIntentV1,
    phase: ArtifactPublicationPhaseV1,
    registry_receipt: Option<RegistrySnapshotReceipt>,
    witness_receipt: Option<RegistryHeadWitnessReceipt>,
    acknowledged_at: Option<u64>,
    state_digest: Digest32,
}

impl ArtifactPublicationTransactionV1 {
    pub fn begin(
        operation_id: StableId,
        admission: WithdrawalBoundArtifactAdmissionV3,
        withdrawal_registry: &DatasetWithdrawalRegistry,
        registry: &ArtifactRegistry,
        expected_registry_predecessor_head: Digest32,
        now: u64,
    ) -> Result<Self, ArtifactPublicationError> {
        validate_artifact_publication_v3(&admission, withdrawal_registry, now)?;
        if registry.snapshot().head_digest != expected_registry_predecessor_head {
            return Err(ArtifactPublicationError::RegistryPredecessorMismatch);
        }
        let intent_digest = digest_intent(
            &operation_id,
            &admission,
            expected_registry_predecessor_head,
        );
        let intent = ArtifactPublicationIntentV1 {
            operation_id,
            admission,
            expected_registry_predecessor_head,
            intent_digest,
        };
        let phase = ArtifactPublicationPhaseV1::Prepared;
        let state_digest = digest_state(
            &intent, phase, /*registry_receipt*/ None, /*witness_receipt*/ None,
            /*acknowledged_at*/ None,
        );
        Ok(Self {
            intent,
            phase,
            registry_receipt: None,
            witness_receipt: None,
            acknowledged_at: None,
            state_digest,
        })
    }

    #[must_use]
    pub fn intent(&self) -> &ArtifactPublicationIntentV1 {
        &self.intent
    }

    #[must_use]
    pub const fn phase(&self) -> ArtifactPublicationPhaseV1 {
        self.phase
    }

    #[must_use]
    pub const fn state_digest(&self) -> Digest32 {
        self.state_digest
    }

    #[must_use]
    pub fn status(&self) -> ArtifactPublicationStatusV1 {
        ArtifactPublicationStatusV1 {
            operation_id: self.intent.operation_id.clone(),
            phase: self.phase,
            admission_digest: self.intent.admission.admission_digest,
            withdrawal_scope_digest: self.intent.admission.withdrawal_scope_digest,
            withdrawal_head_digest: self.intent.admission.withdrawal_head_digest,
            registry_head_digest: self.registry_receipt.map(|receipt| receipt.head_digest),
            witness_digest: self.witness_receipt.map(|receipt| receipt.witness_digest),
            acknowledged_at: self.acknowledged_at,
            state_digest: self.state_digest,
            authority: AuthorityPosture::DENY_ALL,
        }
    }

    pub fn record_payload_durable(
        &mut self,
        payload_digest: Digest32,
        encoded_bytes: u64,
    ) -> Result<(), ArtifactPublicationError> {
        self.require_phase(ArtifactPublicationPhaseV1::Prepared)?;
        let manifest = &self.intent.admission.validated_manifest.manifest;
        if payload_digest != manifest.bytes_digest || encoded_bytes != manifest.encoded_size_bytes {
            return Err(ArtifactPublicationError::PayloadMismatch);
        }
        self.phase = ArtifactPublicationPhaseV1::PayloadDurable;
        self.refresh_state_digest();
        Ok(())
    }

    pub fn record_registry_durable(
        &mut self,
        registry: &ArtifactRegistry,
        receipt: RegistrySnapshotReceipt,
        withdrawal_registry: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<(), ArtifactPublicationError> {
        self.require_phase(ArtifactPublicationPhaseV1::PayloadDurable)?;
        self.revalidate_withdrawal_frontier(withdrawal_registry, now)?;
        if receipt.binding.is_zero()
            || receipt.file_digest.is_zero()
            || receipt.head_digest.is_zero()
            || receipt.records != registry.records().len()
            || receipt.head_digest != registry.snapshot().head_digest
        {
            return Err(ArtifactPublicationError::RegistryReceiptMismatch);
        }
        let record = registry
            .records()
            .last()
            .ok_or(ArtifactPublicationError::RegistryProjectionMismatch)?;
        if matches!(&record.event, ArtifactEvent::Register { .. }) {
            if record.predecessor_chain_digest != self.intent.expected_registry_predecessor_head {
                return Err(ArtifactPublicationError::RegistryPredecessorMismatch);
            }
            let ArtifactEvent::Register { manifest: v1, .. } = &record.event else {
                return Err(ArtifactPublicationError::RegistryProjectionMismatch);
            };
            if v1
                != &crate::published_manifest::project_published_manifest_v2(
                    &self.intent.admission.validated_manifest,
                )
            {
                return Err(ArtifactPublicationError::RegistryProjectionMismatch);
            }
        } else {
            self.validate_registry_projection(registry)?;
        }

        self.registry_receipt = Some(receipt);
        self.phase = ArtifactPublicationPhaseV1::RegistryDurable;
        self.refresh_state_digest();
        Ok(())
    }

    /// Validate the complete V2 projection and the bounded state suffix.
    /// This observation neither advances a phase nor grants publication authority.
    pub fn validate_registry_projection(
        &self,
        registry: &ArtifactRegistry,
    ) -> Result<(), ArtifactPublicationError> {
        crate::publication_registry_suffix::validate_registry_suffix(&self.intent, registry)?;
        Ok(())
    }

    pub fn record_witness_durable(
        &mut self,
        witness: &RegistryHeadWitnessV1,
        requirement: &RegistryHeadRequirementV1,
        receipt: RegistryHeadWitnessReceipt,
        withdrawal_registry: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<(), ArtifactPublicationError> {
        self.require_phase(ArtifactPublicationPhaseV1::RegistryDurable)?;
        self.revalidate_withdrawal_frontier(withdrawal_registry, now)?;
        let registry_receipt = self
            .registry_receipt
            .ok_or(ArtifactPublicationError::InternalInvariant)?;
        let validated = validate_registry_head_witness(witness, requirement)
            .map_err(|_| ArtifactPublicationError::WitnessReceiptMismatch)?;
        if receipt.binding.is_zero()
            || receipt.file_digest.is_zero()
            || receipt.witness_digest != validated.witness_digest
            || witness.head_digest != registry_receipt.head_digest
            || witness.predecessor_head_digest != self.intent.expected_registry_predecessor_head
            || receipt.binding != registry_receipt.binding
        {
            return Err(ArtifactPublicationError::WitnessReceiptMismatch);
        }

        self.witness_receipt = Some(receipt);
        self.phase = ArtifactPublicationPhaseV1::WitnessDurable;
        self.refresh_state_digest();
        Ok(())
    }

    pub fn acknowledge(
        &mut self,
        withdrawal_registry: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<ArtifactPublicationReceiptV1, ArtifactPublicationError> {
        self.require_phase(ArtifactPublicationPhaseV1::WitnessDurable)?;
        self.revalidate_withdrawal_frontier(withdrawal_registry, now)?;
        if now < self.intent.admission.admitted_at {
            return Err(ArtifactPublicationError::AcknowledgementTime);
        }
        let registry_receipt = self
            .registry_receipt
            .ok_or(ArtifactPublicationError::InternalInvariant)?;
        let witness_receipt = self
            .witness_receipt
            .ok_or(ArtifactPublicationError::InternalInvariant)?;
        self.acknowledged_at = Some(now);
        self.phase = ArtifactPublicationPhaseV1::Acknowledged;
        self.refresh_state_digest();
        Ok(ArtifactPublicationReceiptV1 {
            operation_id: self.intent.operation_id.clone(),
            admission_digest: self.intent.admission.admission_digest,
            registry_head_digest: registry_receipt.head_digest,
            witness_digest: witness_receipt.witness_digest,
            state_digest: self.state_digest,
            acknowledged_at: now,
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    #[must_use]
    pub fn snapshot(&self) -> ArtifactPublicationTransactionSnapshotV1 {
        ArtifactPublicationTransactionSnapshotV1 {
            intent: self.intent.clone(),
            phase: self.phase,
            registry_receipt: self.registry_receipt,
            witness_receipt: self.witness_receipt,
            acknowledged_at: self.acknowledged_at,
            state_digest: self.state_digest,
        }
    }

    pub fn from_snapshot(
        snapshot: ArtifactPublicationTransactionSnapshotV1,
    ) -> Result<Self, ArtifactPublicationError> {
        let expected_intent = digest_intent(
            &snapshot.intent.operation_id,
            &snapshot.intent.admission,
            snapshot.intent.expected_registry_predecessor_head,
        );
        Self::from_snapshot_with_intent_digest(snapshot, expected_intent)
    }

    fn from_snapshot_with_intent_digest(
        snapshot: ArtifactPublicationTransactionSnapshotV1,
        expected_intent: Digest32,
    ) -> Result<Self, ArtifactPublicationError> {
        verify_artifact_admission_v3(
            &snapshot.intent.admission,
            snapshot.intent.admission.withdrawal_head_digest,
            snapshot.intent.admission.admitted_at,
        )?;
        if expected_intent != snapshot.intent.intent_digest {
            return Err(ArtifactPublicationError::SnapshotMismatch);
        }
        validate_snapshot_shape(&snapshot)?;
        let expected_state = digest_state(
            &snapshot.intent,
            snapshot.phase,
            snapshot.registry_receipt,
            snapshot.witness_receipt,
            snapshot.acknowledged_at,
        );
        if expected_state != snapshot.state_digest {
            return Err(ArtifactPublicationError::SnapshotMismatch);
        }
        Ok(Self {
            intent: snapshot.intent,
            phase: snapshot.phase,
            registry_receipt: snapshot.registry_receipt,
            witness_receipt: snapshot.witness_receipt,
            acknowledged_at: snapshot.acknowledged_at,
            state_digest: snapshot.state_digest,
        })
    }

    fn revalidate_withdrawal_frontier(
        &self,
        withdrawal_registry: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<(), ArtifactPublicationError> {
        validate_artifact_publication_v3(&self.intent.admission, withdrawal_registry, now)?;
        Ok(())
    }

    fn require_phase(
        &self,
        expected: ArtifactPublicationPhaseV1,
    ) -> Result<(), ArtifactPublicationError> {
        if self.phase != expected {
            return Err(ArtifactPublicationError::InvalidPhase);
        }
        Ok(())
    }

    fn refresh_state_digest(&mut self) {
        self.state_digest = digest_state(
            &self.intent,
            self.phase,
            self.registry_receipt,
            self.witness_receipt,
            self.acknowledged_at,
        );
    }
}

fn validate_snapshot_shape(
    snapshot: &ArtifactPublicationTransactionSnapshotV1,
) -> Result<(), ArtifactPublicationError> {
    let shape_ok = match snapshot.phase {
        ArtifactPublicationPhaseV1::Prepared | ArtifactPublicationPhaseV1::PayloadDurable => {
            snapshot.registry_receipt.is_none()
                && snapshot.witness_receipt.is_none()
                && snapshot.acknowledged_at.is_none()
        }
        ArtifactPublicationPhaseV1::RegistryDurable => {
            snapshot.registry_receipt.is_some()
                && snapshot.witness_receipt.is_none()
                && snapshot.acknowledged_at.is_none()
        }
        ArtifactPublicationPhaseV1::WitnessDurable => {
            snapshot.registry_receipt.is_some()
                && snapshot.witness_receipt.is_some()
                && snapshot.acknowledged_at.is_none()
        }
        ArtifactPublicationPhaseV1::Acknowledged => {
            snapshot.registry_receipt.is_some()
                && snapshot.witness_receipt.is_some()
                && snapshot.acknowledged_at.is_some()
        }
    };
    if !shape_ok {
        return Err(ArtifactPublicationError::SnapshotMismatch);
    }
    Ok(())
}

fn digest_intent(
    operation_id: &StableId,
    admission: &WithdrawalBoundArtifactAdmissionV3,
    expected_registry_predecessor_head: Digest32,
) -> Digest32 {
    let mut bytes = b"hepta.learning-artifacts.publication-intent.v1".to_vec();
    push_id(&mut bytes, operation_id);
    bytes.extend_from_slice(admission.validated_manifest.manifest_digest.as_array());
    bytes.extend_from_slice(admission.withdrawal_scope_digest.as_array());
    bytes.extend_from_slice(admission.withdrawal_head_digest.as_array());
    bytes.extend_from_slice(admission.admission_digest.as_array());
    bytes.extend_from_slice(expected_registry_predecessor_head.as_array());
    Digest32::of_bytes(&bytes)
}

fn digest_state(
    intent: &ArtifactPublicationIntentV1,
    phase: ArtifactPublicationPhaseV1,
    registry_receipt: Option<RegistrySnapshotReceipt>,
    witness_receipt: Option<RegistryHeadWitnessReceipt>,
    acknowledged_at: Option<u64>,
) -> Digest32 {
    let mut bytes = b"hepta.learning-artifacts.publication-transaction.v1".to_vec();
    bytes.extend_from_slice(intent.intent_digest.as_array());
    bytes.push(phase.tag());
    match registry_receipt {
        Some(receipt) => {
            bytes.push(1);
            bytes.extend_from_slice(receipt.binding.as_array());
            bytes.extend_from_slice(receipt.head_digest.as_array());
            bytes.extend_from_slice(receipt.file_digest.as_array());
            push_usize(&mut bytes, receipt.records);
            push_usize(&mut bytes, receipt.encoded_bytes);
        }
        None => bytes.push(0),
    }
    match witness_receipt {
        Some(receipt) => {
            bytes.push(1);
            bytes.extend_from_slice(receipt.binding.as_array());
            bytes.extend_from_slice(receipt.witness_digest.as_array());
            bytes.extend_from_slice(receipt.file_digest.as_array());
            push_usize(&mut bytes, receipt.encoded_bytes);
        }
        None => bytes.push(0),
    }
    match acknowledged_at {
        Some(value) => {
            bytes.push(1);
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        None => bytes.push(0),
    }
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(value.as_str().as_bytes());
    bytes.push(0);
}

fn push_usize(bytes: &mut Vec<u8>, value: usize) {
    bytes.extend_from_slice(value.to_string().as_bytes());
    bytes.push(0);
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ArtifactPublicationError {
    Admission(ArtifactAdmissionError),
    InvalidPhase,
    PayloadMismatch,
    RegistryPredecessorMismatch,
    RegistryProjectionMismatch,
    UnsupportedMultiPredecessorLineage,
    RegistryReceiptMismatch,
    WitnessReceiptMismatch,
    AcknowledgementTime,
    SnapshotMismatch,
    InternalInvariant,
}

impl fmt::Display for ArtifactPublicationError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for ArtifactPublicationError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Admission(error) => Some(error),
            Self::InvalidPhase
            | Self::PayloadMismatch
            | Self::RegistryPredecessorMismatch
            | Self::RegistryProjectionMismatch
            | Self::UnsupportedMultiPredecessorLineage
            | Self::RegistryReceiptMismatch
            | Self::WitnessReceiptMismatch
            | Self::AcknowledgementTime
            | Self::SnapshotMismatch
            | Self::InternalInvariant => None,
        }
    }
}

impl From<ArtifactAdmissionError> for ArtifactPublicationError {
    fn from(value: ArtifactAdmissionError) -> Self {
        Self::Admission(value)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    use codex_hepta_types::Generation;
    use pretty_assertions::assert_eq;

    use crate::ArtifactKind;
    use crate::ArtifactManifest;
    use crate::DatasetWithdrawalNoticeV1;
    use crate::DatasetWithdrawalScopeV1;
    use crate::LearningArtifactManifestV2;
    use crate::ProvenanceModeV1;
    use crate::admit_manifest_at_withdrawal_head_v3;

    fn id(value: &str) -> StableId {
        match StableId::new(value.to_owned()) {
            Ok(value) => value,
            Err(error) => panic!("invalid test id {value}: {error}"),
        }
    }

    fn digest(value: &str) -> Digest32 {
        Digest32::of_bytes(value.as_bytes())
    }

    fn generation(value: u64) -> Generation {
        match Generation::new(value) {
            Ok(value) => value,
            Err(error) => panic!("invalid generation {value}: {error}"),
        }
    }

    fn withdrawal_registry() -> DatasetWithdrawalRegistry {
        DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
            authority_domain_id: id("dataset-authority"),
            registry_id: id("withdrawal-registry"),
            scope_id: id("tenant-a"),
        })
    }

    fn v2_manifest() -> LearningArtifactManifestV2 {
        LearningArtifactManifestV2 {
            artifact_id: id("artifact-v2"),
            kind: ArtifactKind::Model,
            generation: generation(/*value*/ 2),
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![digest("dataset-a"), digest("dataset-b")],
            lineage_digests: vec![digest("lineage-a"), digest("lineage-b")],
            predecessor_ids: vec![id("artifact-parent-a"), id("artifact-parent-b")],
            rollback_predecessor: Some(id("artifact-parent-a")),
            bytes_digest: digest("payload"),
            encoded_size_bytes: 7,
            training_code_digest: digest("training"),
            runtime_tuple_digest: digest("runtime"),
            device_profile_digest: digest("device"),
            objective_class_digest: digest("objective"),
            compatibility_digest: digest("compatibility"),
            schema_profile_digest: digest("schema"),
            normalization_digest: digest("normalization"),
            producer_id: id("producer"),
            created_at: 10,
            expires_at: 100,
        }
    }

    fn registry_with_candidate(predecessor_head: Digest32) -> ArtifactRegistry {
        let mut registry = ArtifactRegistry::new();
        if !predecessor_head.is_zero() {
            panic!("fixture only supports genesis registry publication");
        }
        let event = ArtifactEvent::Register {
            event_id: id("register-v2"),
            manifest: crate::published_manifest::project_published_manifest_v2(
                &crate::validate_artifact_manifest_v2(v2_manifest(), /*now*/ 20)
                    .unwrap_or_else(|error| panic!("original V2 fixture: {error}")),
            ),
        };
        if let Err(error) = registry.append(event) {
            panic!("registry fixture append failed: {error}");
        }
        registry
    }

    fn snapshot_receipt(registry: &ArtifactRegistry) -> RegistrySnapshotReceipt {
        RegistrySnapshotReceipt {
            binding: digest("publication-scope"),
            head_digest: registry.snapshot().head_digest,
            file_digest: digest("registry-file"),
            records: registry.records().len(),
            encoded_bytes: 128,
        }
    }

    fn head_witness(registry: &ArtifactRegistry) -> RegistryHeadWitnessV1 {
        RegistryHeadWitnessV1 {
            registry_id: id("artifact-registry"),
            generation: generation(/*value*/ 2),
            head_digest: registry.snapshot().head_digest,
            predecessor_head_digest: Digest32::ZERO,
            authority_epoch: 5,
            signer_id: id("registry-signer"),
            signing_key_digest: digest("registry-key"),
            issued_at: 20,
            expires_at: 100,
        }
    }

    fn head_requirement() -> RegistryHeadRequirementV1 {
        RegistryHeadRequirementV1 {
            registry_id: id("artifact-registry"),
            minimum_generation: generation(/*value*/ 2),
            expected_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 5,
            now: 20,
        }
    }

    fn witness_receipt(witness: &RegistryHeadWitnessV1) -> RegistryHeadWitnessReceipt {
        let validated = match validate_registry_head_witness(witness, &head_requirement()) {
            Ok(value) => value,
            Err(error) => panic!("valid witness fixture failed: {error}"),
        };
        RegistryHeadWitnessReceipt {
            binding: digest("publication-scope"),
            witness_digest: validated.witness_digest,
            file_digest: digest("witness-file"),
            encoded_bytes: 128,
        }
    }

    fn prepared() -> ArtifactPublicationTransactionV1 {
        let withdrawal = withdrawal_registry();
        let admission = match admit_manifest_at_withdrawal_head_v3(
            &withdrawal,
            withdrawal.head_digest(),
            v2_manifest(),
            /*now*/ 20,
        ) {
            Ok(value) => value,
            Err(error) => panic!("valid admission fixture failed: {error}"),
        };
        let registry = ArtifactRegistry::new();
        match ArtifactPublicationTransactionV1::begin(
            id("publication-op"),
            admission,
            &withdrawal,
            &registry,
            Digest32::ZERO,
            /*now*/ 20,
        ) {
            Ok(value) => value,
            Err(error) => panic!("publication preparation failed: {error}"),
        }
    }

    #[test]
    fn art_07_publication_requires_ordered_durable_phases_before_ack() {
        let mut transaction = prepared();
        assert_eq!(
            transaction.acknowledge(&withdrawal_registry(), /*now*/ 20),
            Err(ArtifactPublicationError::InvalidPhase)
        );
        if let Err(error) =
            transaction.record_payload_durable(digest("payload"), /*encoded_bytes*/ 7)
        {
            panic!("payload durability failed: {error}");
        }
        assert_eq!(
            transaction.acknowledge(&withdrawal_registry(), /*now*/ 20),
            Err(ArtifactPublicationError::InvalidPhase)
        );

        let registry = registry_with_candidate(Digest32::ZERO);
        let registry_receipt = snapshot_receipt(&registry);
        if let Err(error) = transaction.record_registry_durable(
            &registry,
            registry_receipt,
            &withdrawal_registry(),
            /*now*/ 20,
        ) {
            panic!("registry durability failed: {error}");
        }
        assert_eq!(
            transaction.acknowledge(&withdrawal_registry(), /*now*/ 20),
            Err(ArtifactPublicationError::InvalidPhase)
        );

        let witness = head_witness(&registry);
        if let Err(error) = transaction.record_witness_durable(
            &witness,
            &head_requirement(),
            witness_receipt(&witness),
            &withdrawal_registry(),
            /*now*/ 20,
        ) {
            panic!("witness durability failed: {error}");
        }
        let receipt = match transaction.acknowledge(&withdrawal_registry(), /*now*/ 21) {
            Ok(value) => value,
            Err(error) => panic!("acknowledgement failed: {error}"),
        };
        assert_eq!(
            transaction.phase(),
            ArtifactPublicationPhaseV1::Acknowledged
        );
        assert!(!receipt.authority.grants_any());
        let status = transaction.status();
        assert_eq!(status.phase, ArtifactPublicationPhaseV1::Acknowledged);
        assert_eq!(
            status.registry_head_digest,
            Some(receipt.registry_head_digest)
        );
        assert_eq!(status.witness_digest, Some(receipt.witness_digest));
        assert!(!status.authority.grants_any());
    }

    #[test]
    fn published_v2_source_cannot_be_substituted_behind_equal_v1_bytes() {
        let registry = registry_with_candidate(Digest32::ZERO);
        let indexed = registry.manifest(&id("artifact-v2")).unwrap();
        let full =
            crate::validate_published_artifact_manifest_v2(indexed, v2_manifest(), /*now*/ 20)
                .unwrap();
        assert_eq!(indexed.support_digest, full.manifest_digest);
        for field in ["dataset", "training", "runtime", "lineage"] {
            let mut altered = full.manifest.clone();
            match field {
                "dataset" => altered.source_dataset_digests = vec![digest("wrong-dataset")],
                "training" => altered.training_code_digest = digest("wrong-training"),
                "runtime" => altered.runtime_tuple_digest = digest("wrong-runtime"),
                "lineage" => altered.lineage_digests = vec![digest("wrong-lineage")],
                other => panic!("unexpected fixture: {other}"),
            }
            assert_eq!(
                crate::validate_published_artifact_manifest_v2(indexed, altered, /*now*/ 20),
                Err(ArtifactPublicationError::RegistryProjectionMismatch),
                "same V1 bytes and identity must not bind altered {field}",
            );
        }
        for field in ["support", "objective", "predecessor"] {
            let mut altered = indexed.clone();
            match field {
                "support" => altered.support_digest = digest("wrong-support"),
                "objective" => altered.objective_digest = digest("wrong-objective"),
                "predecessor" => altered.predecessor_id = Some(id("wrong-predecessor")),
                other => panic!("unexpected fixture: {other}"),
            }
            assert_eq!(
                crate::validate_published_artifact_manifest_v2(
                    &altered,
                    full.manifest.clone(),
                    /*now*/ 20
                ),
                Err(ArtifactPublicationError::RegistryProjectionMismatch),
            );
        }
    }

    #[test]
    fn art_07_crash_snapshots_never_promote_partial_publication() {
        let mut transaction = prepared();
        let prepared = match ArtifactPublicationTransactionV1::from_snapshot(transaction.snapshot())
        {
            Ok(value) => value,
            Err(error) => panic!("prepared recovery failed: {error}"),
        };
        assert_eq!(prepared.phase(), ArtifactPublicationPhaseV1::Prepared);

        if let Err(error) =
            transaction.record_payload_durable(digest("payload"), /*encoded_bytes*/ 7)
        {
            panic!("payload durability failed: {error}");
        }
        let mut recovered =
            match ArtifactPublicationTransactionV1::from_snapshot(transaction.snapshot()) {
                Ok(value) => value,
                Err(error) => panic!("payload recovery failed: {error}"),
            };
        assert_eq!(
            recovered.acknowledge(&withdrawal_registry(), /*now*/ 20),
            Err(ArtifactPublicationError::InvalidPhase)
        );

        let registry = registry_with_candidate(Digest32::ZERO);
        if let Err(error) = transaction.record_registry_durable(
            &registry,
            snapshot_receipt(&registry),
            &withdrawal_registry(),
            /*now*/ 20,
        ) {
            panic!("registry durability failed: {error}");
        }
        let mut recovered =
            match ArtifactPublicationTransactionV1::from_snapshot(transaction.snapshot()) {
                Ok(value) => value,
                Err(error) => panic!("registry recovery failed: {error}"),
            };
        assert_eq!(
            recovered.acknowledge(&withdrawal_registry(), /*now*/ 20),
            Err(ArtifactPublicationError::InvalidPhase)
        );

        let witness = head_witness(&registry);
        if let Err(error) = transaction.record_witness_durable(
            &witness,
            &head_requirement(),
            witness_receipt(&witness),
            &withdrawal_registry(),
            /*now*/ 20,
        ) {
            panic!("witness durability failed: {error}");
        }
        let mut recovered =
            match ArtifactPublicationTransactionV1::from_snapshot(transaction.snapshot()) {
                Ok(value) => value,
                Err(error) => panic!("witness recovery failed: {error}"),
            };
        assert!(
            recovered
                .acknowledge(&withdrawal_registry(), /*now*/ 21)
                .is_ok()
        );
    }

    #[test]
    fn art_07_withdrawal_advance_blocks_recovered_publication() {
        let mut transaction = prepared();
        if let Err(error) =
            transaction.record_payload_durable(digest("payload"), /*encoded_bytes*/ 7)
        {
            panic!("payload durability failed: {error}");
        }

        let registry = registry_with_candidate(Digest32::ZERO);
        let mut withdrawal = withdrawal_registry();
        if let Err(error) = withdrawal.append(DatasetWithdrawalNoticeV1 {
            notice_id: id("withdraw-after-admission"),
            dataset_digest: digest("dataset-a"),
            source_tombstone_digest: digest("dataset-a-tombstone"),
            authority_id: id("dataset-authority"),
            credential_chain_digest: digest("withdrawal-credential"),
            signing_key_digest: digest("withdrawal-key"),
            authority_epoch: 2,
            issued_at: 21,
        }) {
            panic!("withdrawal fixture failed: {error}");
        }

        assert!(matches!(
            transaction.record_registry_durable(
                &registry,
                snapshot_receipt(&registry),
                &withdrawal,
                /*now*/ 21,
            ),
            Err(ArtifactPublicationError::Admission(
                ArtifactAdmissionError::WithdrawalHeadChanged
            ))
        ));
        assert_eq!(
            transaction.phase(),
            ArtifactPublicationPhaseV1::PayloadDurable
        );
    }

    #[test]
    fn art_07_registry_projection_cannot_swap_payload_or_identity() {
        let mut transaction = prepared();
        if let Err(error) =
            transaction.record_payload_durable(digest("payload"), /*encoded_bytes*/ 7)
        {
            panic!("payload durability failed: {error}");
        }
        let mut registry = ArtifactRegistry::new();
        if let Err(error) = registry.append(ArtifactEvent::Register {
            event_id: id("register-wrong"),
            manifest: ArtifactManifest {
                content_digest: digest("wrong-payload"),
                ..crate::published_manifest::project_published_manifest_v2(
                    &transaction.intent().admission.validated_manifest,
                )
            },
        }) {
            panic!("wrong registry fixture append failed: {error}");
        }
        assert_eq!(
            transaction.record_registry_durable(
                &registry,
                snapshot_receipt(&registry),
                &withdrawal_registry(),
                /*now*/ 20,
            ),
            Err(ArtifactPublicationError::RegistryProjectionMismatch)
        );
    }
}

#[cfg(test)]
#[path = "publication_tests.rs"]
mod original_publication_tests;
