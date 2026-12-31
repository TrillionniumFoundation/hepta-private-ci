use super::*;

/// Receipt emitted after candidate bytes and the candidate registry event are
/// both durable.  The CAS receipt carries the writer signature; this receipt
/// binds that signed write to the candidate manifest and fenced predecessor.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PlasticityCandidateMaterializationReceiptV1 {
    pub schema: &'static str,
    pub operation_id: StableId,
    pub candidate_id: StableId,
    pub predecessor_id: StableId,
    pub predecessor_registry_head_digest: Digest32,
    pub registry_head_digest: Digest32,
    pub manifest_digest: Digest32,
    pub artifact_digest: Digest32,
    pub encoded_size_bytes: u64,
    pub write_receipt_digest: Digest32,
    pub phase: PlasticityCandidatePhaseV1,
    pub receipt_digest: Digest32,
}

impl PlasticityCandidateMaterializationReceiptV1 {
    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = Vec::from(self.schema.as_bytes());
        push_id(&mut bytes, &self.operation_id);
        push_id(&mut bytes, &self.candidate_id);
        push_id(&mut bytes, &self.predecessor_id);
        for digest in [
            self.predecessor_registry_head_digest,
            self.registry_head_digest,
            self.manifest_digest,
            self.artifact_digest,
            self.write_receipt_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.encoded_size_bytes.to_be_bytes());
        bytes.push(self.phase.tag());
        Digest32::of_bytes(&bytes)
    }

    pub(super) fn validate(&self) -> Result<(), PlasticityCandidateOwnerErrorV1> {
        if self.schema != PLASTICITY_CANDIDATE_OWNER_SCHEMA_V1
            || self.receipt_digest != self.content_digest()
            || self.phase != PlasticityCandidatePhaseV1::Materialized
        {
            return Err(PlasticityCandidateOwnerErrorV1::ReceiptBinding);
        }
        for (label, digest) in [
            (
                "predecessor registry head",
                self.predecessor_registry_head_digest,
            ),
            ("registry head", self.registry_head_digest),
            ("manifest", self.manifest_digest),
            ("artifact", self.artifact_digest),
            ("write receipt", self.write_receipt_digest),
        ] {
            if digest.is_zero() {
                return Err(PlasticityCandidateOwnerErrorV1::EmptyDigest(label));
            }
        }
        if self.operation_id.as_str().is_empty()
            || self.candidate_id.as_str().is_empty()
            || self.predecessor_id.as_str().is_empty()
            || self.encoded_size_bytes == 0
        {
            return Err(PlasticityCandidateOwnerErrorV1::ReceiptBinding);
        }
        Ok(())
    }
}

/// Receipt for an independent evaluator disposition.  Retain changes only
/// this owner phase; quarantine appends a durable registry event.  Neither
/// operation activates a route or changes the selected artifact.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PlasticityCandidateDispositionReceiptV1 {
    pub schema: &'static str,
    pub operation_id: StableId,
    pub candidate_id: StableId,
    pub predecessor_id: StableId,
    pub evaluator_id: StableId,
    pub producer_id: StableId,
    pub candidate_artifact_digest: Digest32,
    pub evidence_digest: Digest32,
    pub predecessor_registry_head_digest: Digest32,
    pub registry_head_digest: Digest32,
    pub disposition: PlasticityCandidatePhaseV1,
    pub receipt_digest: Digest32,
}

impl PlasticityCandidateDispositionReceiptV1 {
    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = Vec::from(self.schema.as_bytes());
        for id in [
            &self.operation_id,
            &self.candidate_id,
            &self.predecessor_id,
            &self.evaluator_id,
            &self.producer_id,
        ] {
            push_id(&mut bytes, id);
        }
        for digest in [
            self.candidate_artifact_digest,
            self.evidence_digest,
            self.predecessor_registry_head_digest,
            self.registry_head_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.push(self.disposition.tag());
        Digest32::of_bytes(&bytes)
    }

    pub(super) fn validate(&self) -> Result<(), PlasticityCandidateOwnerErrorV1> {
        if self.schema != PLASTICITY_CANDIDATE_OWNER_SCHEMA_V1
            || self.receipt_digest != self.content_digest()
            || !matches!(
                self.disposition,
                PlasticityCandidatePhaseV1::Retained | PlasticityCandidatePhaseV1::Quarantined
            )
            || self.evaluator_id == self.producer_id
        {
            return Err(PlasticityCandidateOwnerErrorV1::ReceiptBinding);
        }
        for (label, digest) in [
            ("candidate artifact", self.candidate_artifact_digest),
            ("evidence", self.evidence_digest),
            (
                "predecessor registry head",
                self.predecessor_registry_head_digest,
            ),
            ("registry head", self.registry_head_digest),
        ] {
            if digest.is_zero() {
                return Err(PlasticityCandidateOwnerErrorV1::EmptyDigest(label));
            }
        }
        Ok(())
    }
}

/// Receipt proving that the immutable predecessor remains the rollback target
/// after a quarantined candidate is removed from eligibility.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PlasticityCandidateRollbackReceiptV1 {
    pub schema: &'static str,
    pub operation_id: StableId,
    pub candidate_id: StableId,
    pub predecessor_id: StableId,
    pub quarantined_registry_head_digest: Digest32,
    pub rollback_predecessor_registry_head_digest: Digest32,
    pub rollback_verified: bool,
    pub receipt_digest: Digest32,
}

impl PlasticityCandidateRollbackReceiptV1 {
    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = Vec::from(self.schema.as_bytes());
        push_id(&mut bytes, &self.operation_id);
        push_id(&mut bytes, &self.candidate_id);
        push_id(&mut bytes, &self.predecessor_id);
        bytes.extend_from_slice(self.quarantined_registry_head_digest.as_array());
        bytes.extend_from_slice(self.rollback_predecessor_registry_head_digest.as_array());
        bytes.push(u8::from(self.rollback_verified));
        Digest32::of_bytes(&bytes)
    }

    pub(super) fn validate(&self) -> Result<(), PlasticityCandidateOwnerErrorV1> {
        if self.schema != PLASTICITY_CANDIDATE_OWNER_SCHEMA_V1
            || self.receipt_digest != self.content_digest()
            || !self.rollback_verified
            || self.operation_id.as_str().is_empty()
            || self.candidate_id.as_str().is_empty()
            || self.predecessor_id.as_str().is_empty()
            || self.quarantined_registry_head_digest.is_zero()
            || self.rollback_predecessor_registry_head_digest.is_zero()
        {
            return Err(PlasticityCandidateOwnerErrorV1::ReceiptBinding);
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum PlasticityCandidateOwnerErrorV1 {
    Registry(ArtifactRegistryError),
    Production(ProductionOwnerError),
    InvalidManifest,
    RegistryHeadMismatch,
    InvalidPhase(PlasticityCandidatePhaseV1),
    EmptyDigest(&'static str),
    ProducerMismatch,
    EvaluatorIsProducer,
    EvaluatorMismatch,
    CandidateUnavailable,
    QualificationBinding,
    MetricDecisionBinding,
    MetricDecisionNotPass,
    ReceiptBinding,
}

impl fmt::Display for PlasticityCandidateOwnerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for PlasticityCandidateOwnerErrorV1 {}

impl From<ArtifactRegistryError> for PlasticityCandidateOwnerErrorV1 {
    fn from(error: ArtifactRegistryError) -> Self {
        Self::Registry(error)
    }
}

impl From<ProductionOwnerError> for PlasticityCandidateOwnerErrorV1 {
    fn from(error: ProductionOwnerError) -> Self {
        Self::Production(error)
    }
}
