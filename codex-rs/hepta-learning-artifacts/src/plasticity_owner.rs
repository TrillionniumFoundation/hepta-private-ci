//! Durable-boundary owner for one Plasticity candidate artifact.
//!
//! The Plasticity adapter produces a proposal only.  This module is the next
//! owner in the chain: it materializes the exact candidate bytes in the
//! create-only CAS, appends the candidate manifest under a registry-head
//! fence, and records independent retain/quarantine/rollback dispositions.
//! It deliberately does not select, activate, or route a candidate.  A
//! retained candidate remains in the registry's `Candidate` state until an
//! independently authenticated selector records activation elsewhere.
//!
//! ArtifactRegistry and this owner are in-memory projections. The CAS writer
//! supplies the file receipt; no atomic transaction spans that write and the
//! registry assignment, and this module supplies no durable registry recovery.
//! Caller identities and evidence digests are structural bindings, not proof of
//! independent observers, measured effects, signed CURRENT, or product authority.
//! The host owns the exclusive lease and private directory requirements.

use std::error::Error;
use std::fmt;
use std::path::Path;

use codex_hepta_cell_roles::CellRoleMetricProfileV1;
use codex_hepta_cell_roles::CellRoleMetricReceiptV1;
use codex_hepta_cell_roles::PlasticityCandidateQualificationReceiptV1;
use codex_hepta_cell_roles::ROLE_METRIC_DECISION_SCHEMA_V1;
use codex_hepta_cell_roles::RoleMetricAcceptancePolicyV1;
use codex_hepta_cell_roles::RoleMetricDecisionDispositionV1;
use codex_hepta_cell_roles::RoleMetricDecisionReceiptV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ArtifactCasOwnerV1;
use crate::ArtifactEvent;
use crate::ArtifactManifest;
use crate::ArtifactRegistry;
use crate::ArtifactRegistryError;
use crate::ProductionOwnerError;
use crate::StateChange;

pub const PLASTICITY_CANDIDATE_OWNER_SCHEMA_V1: &str =
    "hepta.learning.plasticity-candidate-owner.v1";

/// Lifecycle of a materialized Plasticity candidate. Retained records supplied
/// evaluator evidence locally; it is not authentication, activation, promotion,
/// or a durable publication of registry eligibility.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PlasticityCandidatePhaseV1 {
    Prepared,
    Materialized,
    Retained,
    Quarantined,
    RolledBack,
}

impl PlasticityCandidatePhaseV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::Prepared => 0,
            Self::Materialized => 1,
            Self::Retained => 2,
            Self::Quarantined => 3,
            Self::RolledBack => 4,
        }
    }
}

/// Receipt emitted after the CAS write and in-memory registry assignment.
/// The CAS receipt carries the writer signature. This receipt binds that write
/// to the candidate manifest and registry fence; it does not prove that the
/// registry, this owner, or both stores were persisted atomically.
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

    fn validate(&self) -> Result<(), PlasticityCandidateOwnerErrorV1> {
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

/// Receipt for a supplied evaluator disposition. Retain changes this owner
/// phase; quarantine appends an in-memory registry event. Neither operation
/// persists a registry, activates a route, or changes the selected artifact.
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

    fn validate(&self) -> Result<(), PlasticityCandidateOwnerErrorV1> {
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

/// Receipt of an in-memory eligibility check: the predecessor is eligible and
/// the quarantined candidate is not. No runtime restore, disk rollback,
/// power-loss recovery, or no-resurrection evidence is produced.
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

    fn validate(&self) -> Result<(), PlasticityCandidateOwnerErrorV1> {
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

/// Candidate-specific owner that joins CAS materialization and an in-memory
/// registry under an expected-head comparison. Cloning does not acquire a lease.
#[derive(Clone, Debug)]
pub struct PlasticityCandidateOwnerV1 {
    operation_id: StableId,
    producer_id: StableId,
    evaluator_id: StableId,
    manifest: ArtifactManifest,
    predecessor_registry_head_digest: Digest32,
    phase: PlasticityCandidatePhaseV1,
    materialization: Option<PlasticityCandidateMaterializationReceiptV1>,
    disposition: Option<PlasticityCandidateDispositionReceiptV1>,
    rollback: Option<PlasticityCandidateRollbackReceiptV1>,
}

impl PlasticityCandidateOwnerV1 {
    pub fn begin(
        operation_id: StableId,
        producer_id: StableId,
        evaluator_id: StableId,
        manifest: ArtifactManifest,
        predecessor_registry_head_digest: Digest32,
    ) -> Result<Self, PlasticityCandidateOwnerErrorV1> {
        if operation_id.as_str().is_empty()
            || producer_id.as_str().is_empty()
            || evaluator_id.as_str().is_empty()
            || producer_id == evaluator_id
            || manifest.producer_id != producer_id
            || predecessor_registry_head_digest.is_zero()
            || manifest.predecessor_id.is_none()
            || manifest.content_digest.is_zero()
            || manifest.encoded_size_bytes == 0
        {
            return Err(if manifest.producer_id != producer_id {
                PlasticityCandidateOwnerErrorV1::ProducerMismatch
            } else {
                PlasticityCandidateOwnerErrorV1::InvalidManifest
            });
        }
        Ok(Self {
            operation_id,
            producer_id,
            evaluator_id,
            manifest,
            predecessor_registry_head_digest,
            phase: PlasticityCandidatePhaseV1::Prepared,
            materialization: None,
            disposition: None,
            rollback: None,
        })
    }

    #[must_use]
    pub const fn phase(&self) -> PlasticityCandidatePhaseV1 {
        self.phase
    }

    #[must_use]
    pub fn manifest(&self) -> &ArtifactManifest {
        &self.manifest
    }

    #[must_use]
    pub fn materialization(&self) -> Option<&PlasticityCandidateMaterializationReceiptV1> {
        self.materialization.as_ref()
    }

    /// Register and write the exact candidate bytes.  Registry mutation is
    /// staged on a clone, so a failed payload write leaves the caller's registry
    /// untouched. A successful write records its signed receipt and the staged
    /// registry locally. Failure can leave a CAS file requiring reconciliation;
    /// Prepared is not proof of filesystem absence or a completed rollback.
    #[allow(clippy::too_many_arguments)]
    pub fn materialize(
        &mut self,
        registry: &mut ArtifactRegistry,
        cas_owner: &ArtifactCasOwnerV1,
        root: impl AsRef<Path>,
        relative: impl AsRef<Path>,
        payload: &[u8],
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<PlasticityCandidateMaterializationReceiptV1, PlasticityCandidateOwnerErrorV1> {
        if self.phase != PlasticityCandidatePhaseV1::Prepared {
            return Err(PlasticityCandidateOwnerErrorV1::InvalidPhase(self.phase));
        }
        if registry.snapshot().head_digest != self.predecessor_registry_head_digest {
            return Err(PlasticityCandidateOwnerErrorV1::RegistryHeadMismatch);
        }
        let predecessor_id = self
            .manifest
            .predecessor_id
            .clone()
            .ok_or(PlasticityCandidateOwnerErrorV1::InvalidManifest)?;
        if registry.manifest(&predecessor_id).is_none() || !registry.is_eligible(&predecessor_id) {
            return Err(PlasticityCandidateOwnerErrorV1::CandidateUnavailable);
        }
        let mut staged = registry.clone();
        let event_id = self.event_id("register")?;
        staged.append(ArtifactEvent::Register {
            event_id,
            manifest: self.manifest.clone(),
        })?;
        let write = cas_owner.write_candidate(
            self.operation_id.clone(),
            root,
            relative,
            &staged,
            &self.manifest.artifact_id,
            payload,
            host_evidence_digest,
            observer_evidence_digest,
        )?;
        if write.artifact_digest != self.manifest.content_digest
            || write.encoded_size_bytes != self.manifest.encoded_size_bytes
        {
            return Err(PlasticityCandidateOwnerErrorV1::ReceiptBinding);
        }
        let registry_head_digest = staged.snapshot().head_digest;
        let mut receipt = PlasticityCandidateMaterializationReceiptV1 {
            schema: PLASTICITY_CANDIDATE_OWNER_SCHEMA_V1,
            operation_id: self.operation_id.clone(),
            candidate_id: self.manifest.artifact_id.clone(),
            predecessor_id,
            predecessor_registry_head_digest: self.predecessor_registry_head_digest,
            registry_head_digest,
            manifest_digest: digest_manifest(&self.manifest),
            artifact_digest: self.manifest.content_digest,
            encoded_size_bytes: self.manifest.encoded_size_bytes,
            write_receipt_digest: write.content_digest(),
            phase: PlasticityCandidatePhaseV1::Materialized,
            receipt_digest: Digest32::ZERO,
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.validate()?;
        *registry = staged;
        self.materialization = Some(receipt.clone());
        self.phase = PlasticityCandidatePhaseV1::Materialized;
        Ok(receipt)
    }

    /// Record a non-empty evidence digest under the supplied evaluator identity.
    /// This checks structural identity separation; it does not authenticate an
    /// observer or evaluate a policy. No registry event or activation is emitted.
    pub fn retain(
        &mut self,
        registry: &ArtifactRegistry,
        evaluator_id: StableId,
        evidence_digest: Digest32,
    ) -> Result<PlasticityCandidateDispositionReceiptV1, PlasticityCandidateOwnerErrorV1> {
        self.disposition(
            registry,
            evaluator_id,
            evidence_digest,
            PlasticityCandidatePhaseV1::Retained,
        )
    }

    /// Check supplied qualification and decision bindings against the actual
    /// materialization receipt. This method has no policy/metric inputs and
    /// cannot recompute thresholds or authenticate evidence. Use retain_with_policy
    /// to additionally replay the current typed policy. Both remain local and
    /// authority-free; a supplied Pass is not production qualification.
    pub fn retain_evaluated(
        &mut self,
        registry: &ArtifactRegistry,
        qualification: &PlasticityCandidateQualificationReceiptV1,
        decision: &RoleMetricDecisionReceiptV1,
    ) -> Result<PlasticityCandidateDispositionReceiptV1, PlasticityCandidateOwnerErrorV1> {
        self.validate_evaluation_binding(
            registry,
            qualification,
            decision,
            /*require_pass*/ true,
        )?;
        self.retain(
            registry,
            self.evaluator_id.clone(),
            qualification.qualification_digest,
        )
    }

    /// Quarantine the candidate with an append-only registry event. The
    /// predecessor remains untouched and is the only rollback target.
    pub fn quarantine(
        &mut self,
        registry: &mut ArtifactRegistry,
        evaluator_id: StableId,
        evidence_digest: Digest32,
    ) -> Result<PlasticityCandidateDispositionReceiptV1, PlasticityCandidateOwnerErrorV1> {
        self.validate_disposition_inputs(registry, &evaluator_id, evidence_digest)?;
        let mut staged = registry.clone();
        let event_id = self.event_id("quarantine")?;
        staged.append(ArtifactEvent::Quarantine(StateChange {
            event_id,
            artifact_id: self.manifest.artifact_id.clone(),
            evaluator_id: evaluator_id.clone(),
            reason_digest: evidence_digest,
        }))?;
        let receipt = self.make_disposition_receipt(
            evaluator_id,
            evidence_digest,
            PlasticityCandidatePhaseV1::Quarantined,
            staged.snapshot().head_digest,
        )?;
        *registry = staged;
        self.disposition = Some(receipt.clone());
        self.phase = PlasticityCandidatePhaseV1::Quarantined;
        Ok(receipt)
    }

    /// Structurally bind the supplied decision before in-memory quarantine.
    /// This conservative disposition may also quarantine a supplied Pass; it
    /// does not authenticate evidence or replay policy without the full inputs.
    pub fn quarantine_evaluated(
        &mut self,
        registry: &mut ArtifactRegistry,
        qualification: &PlasticityCandidateQualificationReceiptV1,
        decision: &RoleMetricDecisionReceiptV1,
    ) -> Result<PlasticityCandidateDispositionReceiptV1, PlasticityCandidateOwnerErrorV1> {
        self.validate_evaluation_binding(
            registry,
            qualification,
            decision,
            /*require_pass*/ false,
        )?;
        self.quarantine(
            registry,
            self.evaluator_id.clone(),
            qualification.qualification_digest,
        )
    }

    /// Replay the exact current policy, profile and metric receipt before the
    /// local retain disposition. The observations and observer independence
    /// still require separate host evidence; this never grants authority.
    pub fn retain_with_policy(
        &mut self,
        registry: &ArtifactRegistry,
        qualification: &PlasticityCandidateQualificationReceiptV1,
        decision: &RoleMetricDecisionReceiptV1,
        policy: &RoleMetricAcceptancePolicyV1,
        profile: &CellRoleMetricProfileV1,
        metrics: &CellRoleMetricReceiptV1,
    ) -> Result<PlasticityCandidateDispositionReceiptV1, PlasticityCandidateOwnerErrorV1> {
        decision
            .validate_against(policy, profile, metrics)
            .map_err(|_| PlasticityCandidateOwnerErrorV1::MetricDecisionBinding)?;
        if metrics.evaluator_id != self.evaluator_id
            || profile.no_change_baseline_digest != qualification.no_change_baseline_digest
            || profile.future_window_digest != qualification.future_window_digest
        {
            return Err(PlasticityCandidateOwnerErrorV1::QualificationBinding);
        }
        self.retain_evaluated(registry, qualification, decision)
    }

    /// Replay the same typed policy inputs before an in-memory quarantine.
    pub fn quarantine_with_policy(
        &mut self,
        registry: &mut ArtifactRegistry,
        qualification: &PlasticityCandidateQualificationReceiptV1,
        decision: &RoleMetricDecisionReceiptV1,
        policy: &RoleMetricAcceptancePolicyV1,
        profile: &CellRoleMetricProfileV1,
        metrics: &CellRoleMetricReceiptV1,
    ) -> Result<PlasticityCandidateDispositionReceiptV1, PlasticityCandidateOwnerErrorV1> {
        decision
            .validate_against(policy, profile, metrics)
            .map_err(|_| PlasticityCandidateOwnerErrorV1::MetricDecisionBinding)?;
        if metrics.evaluator_id != self.evaluator_id
            || profile.no_change_baseline_digest != qualification.no_change_baseline_digest
            || profile.future_window_digest != qualification.future_window_digest
        {
            return Err(PlasticityCandidateOwnerErrorV1::QualificationBinding);
        }
        self.quarantine_evaluated(registry, qualification, decision)
    }

    pub fn rollback(
        &mut self,
        registry: &ArtifactRegistry,
    ) -> Result<PlasticityCandidateRollbackReceiptV1, PlasticityCandidateOwnerErrorV1> {
        if self.phase != PlasticityCandidatePhaseV1::Quarantined {
            return Err(PlasticityCandidateOwnerErrorV1::InvalidPhase(self.phase));
        }
        let predecessor_id = self
            .manifest
            .predecessor_id
            .clone()
            .ok_or(PlasticityCandidateOwnerErrorV1::InvalidManifest)?;
        if !registry.is_eligible(&predecessor_id)
            || registry.is_eligible(&self.manifest.artifact_id)
        {
            return Err(PlasticityCandidateOwnerErrorV1::CandidateUnavailable);
        }
        let mut receipt = PlasticityCandidateRollbackReceiptV1 {
            schema: PLASTICITY_CANDIDATE_OWNER_SCHEMA_V1,
            operation_id: self.operation_id.clone(),
            candidate_id: self.manifest.artifact_id.clone(),
            predecessor_id,
            quarantined_registry_head_digest: registry.snapshot().head_digest,
            rollback_predecessor_registry_head_digest: self.predecessor_registry_head_digest,
            rollback_verified: true,
            receipt_digest: Digest32::ZERO,
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.validate()?;
        self.rollback = Some(receipt.clone());
        self.phase = PlasticityCandidatePhaseV1::RolledBack;
        Ok(receipt)
    }

    fn event_id(&self, phase: &str) -> Result<StableId, PlasticityCandidateOwnerErrorV1> {
        let legacy = format!(
            "{}:{phase}:{}",
            self.operation_id.as_str(),
            self.manifest.artifact_id.as_str()
        );
        if let Ok(id) = StableId::new(legacy) {
            return Ok(id);
        }
        // Preserve every valid legacy ID; only overlong composites use this
        // framed namespace, disjoint from the legacy colon-separated form.
        let mut bytes = b"hepta.plasticity.registry-event.v2".to_vec();
        push_id(&mut bytes, &self.operation_id);
        push_id(&mut bytes, &self.manifest.artifact_id);
        bytes.extend_from_slice(&(phase.len() as u64).to_be_bytes());
        bytes.extend_from_slice(phase.as_bytes());
        bytes.extend_from_slice(digest_manifest(&self.manifest).as_array());
        let digest = Digest32::of_bytes(&bytes);
        StableId::new(format!("plasticity-event.{digest}"))
            .map_err(|_| PlasticityCandidateOwnerErrorV1::InvalidManifest)
    }

    fn disposition(
        &mut self,
        registry: &ArtifactRegistry,
        evaluator_id: StableId,
        evidence_digest: Digest32,
        disposition: PlasticityCandidatePhaseV1,
    ) -> Result<PlasticityCandidateDispositionReceiptV1, PlasticityCandidateOwnerErrorV1> {
        self.validate_disposition_inputs(registry, &evaluator_id, evidence_digest)?;
        let receipt = self.make_disposition_receipt(
            evaluator_id,
            evidence_digest,
            disposition,
            registry.snapshot().head_digest,
        )?;
        self.disposition = Some(receipt.clone());
        self.phase = disposition;
        Ok(receipt)
    }

    fn validate_disposition_inputs(
        &self,
        registry: &ArtifactRegistry,
        evaluator_id: &StableId,
        evidence_digest: Digest32,
    ) -> Result<(), PlasticityCandidateOwnerErrorV1> {
        if evaluator_id == &self.producer_id {
            return Err(PlasticityCandidateOwnerErrorV1::EvaluatorIsProducer);
        }
        if evaluator_id != &self.evaluator_id {
            return Err(PlasticityCandidateOwnerErrorV1::EvaluatorMismatch);
        }
        if !matches!(
            self.phase,
            PlasticityCandidatePhaseV1::Materialized | PlasticityCandidatePhaseV1::Retained
        ) {
            return Err(PlasticityCandidateOwnerErrorV1::InvalidPhase(self.phase));
        }
        if evidence_digest.is_zero()
            || registry.manifest(&self.manifest.artifact_id) != Some(&self.manifest)
            || !registry.is_eligible(&self.manifest.artifact_id)
        {
            return Err(PlasticityCandidateOwnerErrorV1::CandidateUnavailable);
        }
        Ok(())
    }

    fn make_disposition_receipt(
        &self,
        evaluator_id: StableId,
        evidence_digest: Digest32,
        disposition: PlasticityCandidatePhaseV1,
        registry_head_digest: Digest32,
    ) -> Result<PlasticityCandidateDispositionReceiptV1, PlasticityCandidateOwnerErrorV1> {
        let mut receipt = PlasticityCandidateDispositionReceiptV1 {
            schema: PLASTICITY_CANDIDATE_OWNER_SCHEMA_V1,
            operation_id: self.operation_id.clone(),
            candidate_id: self.manifest.artifact_id.clone(),
            predecessor_id: self
                .manifest
                .predecessor_id
                .clone()
                .ok_or(PlasticityCandidateOwnerErrorV1::InvalidManifest)?,
            evaluator_id,
            producer_id: self.producer_id.clone(),
            candidate_artifact_digest: self.manifest.content_digest,
            evidence_digest,
            predecessor_registry_head_digest: self.predecessor_registry_head_digest,
            registry_head_digest,
            disposition,
            receipt_digest: Digest32::ZERO,
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.validate()?;
        Ok(receipt)
    }

    fn validate_evaluation_binding(
        &self,
        registry: &ArtifactRegistry,
        qualification: &PlasticityCandidateQualificationReceiptV1,
        decision: &RoleMetricDecisionReceiptV1,
        require_pass: bool,
    ) -> Result<(), PlasticityCandidateOwnerErrorV1> {
        codex_hepta_cell_roles::verify_plasticity_candidate_qualification_v1(qualification)
            .map_err(|_| PlasticityCandidateOwnerErrorV1::QualificationBinding)?;
        let materialization = self
            .materialization
            .as_ref()
            .ok_or(PlasticityCandidateOwnerErrorV1::CandidateUnavailable)?;
        materialization.validate()?;
        if qualification.candidate_id != self.manifest.artifact_id
            || qualification.candidate_snapshot_digest != self.manifest.content_digest
            || qualification.candidate_generation != self.manifest.generation
            || qualification.proposer_id != self.producer_id
            || qualification.evaluator_id != self.evaluator_id
            || qualification.candidate_artifact_receipt_digest != materialization.receipt_digest
        {
            return Err(PlasticityCandidateOwnerErrorV1::QualificationBinding);
        }
        let predecessor_id = self
            .manifest
            .predecessor_id
            .as_ref()
            .ok_or(PlasticityCandidateOwnerErrorV1::InvalidManifest)?;
        let predecessor = registry
            .manifest(predecessor_id)
            .ok_or(PlasticityCandidateOwnerErrorV1::CandidateUnavailable)?;
        if qualification.rollback_predecessor_digest != predecessor.content_digest
            || qualification.selected_snapshot_digest != predecessor.content_digest
            || qualification.baseline_generation != predecessor.generation
            || [
                qualification.trust_region_digest,
                qualification.no_change_baseline_digest,
                qualification.retention_receipt_digest,
                qualification.forgetting_receipt_digest,
                qualification.rollback_receipt_digest,
                qualification.resource_receipt_digest,
                qualification.future_window_digest,
                qualification.metric_profile_digest,
                qualification.metric_receipt_digest,
            ]
            .iter()
            .any(|digest| digest.is_zero())
        {
            return Err(PlasticityCandidateOwnerErrorV1::QualificationBinding);
        }
        if decision.schema != ROLE_METRIC_DECISION_SCHEMA_V1
            || decision.cell_id != qualification.cell_id
            || decision.policy_digest.is_zero()
            || decision.decision_digest.is_zero()
            || decision.decision_digest != decision.content_digest()
            || (decision.disposition == RoleMetricDecisionDispositionV1::Pass
                && (!decision.failed_metrics.is_empty()
                    || !decision.insufficient_metrics.is_empty()))
            || decision.metric_receipt_digest != qualification.metric_receipt_digest
            || decision.profile_digest != qualification.metric_profile_digest
            || decision.generation != qualification.candidate_generation
            || decision.role != codex_hepta_types::CellRoleV1::Plasticity
            || decision.authority.grants_any()
        {
            return Err(PlasticityCandidateOwnerErrorV1::MetricDecisionBinding);
        }
        if require_pass && decision.disposition != RoleMetricDecisionDispositionV1::Pass {
            return Err(PlasticityCandidateOwnerErrorV1::MetricDecisionNotPass);
        }
        Ok(())
    }
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(&(value.as_str().len() as u64).to_be_bytes());
    bytes.extend_from_slice(value.as_str().as_bytes());
}

fn digest_manifest(value: &ArtifactManifest) -> Digest32 {
    let mut bytes = b"hepta.learning.plasticity-manifest.v1".to_vec();
    push_id(&mut bytes, &value.artifact_id);
    bytes.push(value.kind.tag());
    bytes.extend_from_slice(&value.generation.get().to_be_bytes());
    match &value.predecessor_id {
        Some(predecessor) => {
            bytes.push(1);
            push_id(&mut bytes, predecessor);
        }
        None => bytes.push(0),
    }
    for digest in [
        value.content_digest,
        value.objective_digest,
        value.support_digest,
        value.compatibility_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    push_id(&mut bytes, &value.producer_id);
    bytes.extend_from_slice(&value.encoded_size_bytes.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
#[path = "plasticity_owner_tests.rs"]
mod tests;
