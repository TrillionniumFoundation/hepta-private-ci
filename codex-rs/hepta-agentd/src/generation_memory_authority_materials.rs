//! One actual attempt's authority reader and explicit issuer phase.
//! This supplies no classifier, calibrated value policy or model admission.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::OnceLock;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_extension_api::ModelProviderPolicyError;
use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextAdmissionSnapshotV2;
use codex_hepta_context_compiler::ContextAdmissionVerifierV2;
use codex_hepta_context_compiler::ContextCompilationRequestV2;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::ContextRoleV2;
use codex_hepta_context_compiler::ExactTokenizerIdentityV2;
use codex_hepta_context_compiler::GenerationTokenizerSelectionV1;
use codex_hepta_context_compiler::VerifiedAdmissionSnapshotV2;
use codex_hepta_context_compiler::verify_admission_snapshot_v2;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdGenerationMemoryMaterialOwnerV1;
use crate::AgentdInitialMemorySourceV1;
use crate::AgentdMemoryContextAdmissionV1;
use crate::AgentdMemoryPhysicalMaterialsV1;
use crate::AgentdMemoryRankPredictionsV1;
use crate::AgentdOwnedMemoryCandidatesV1;

use super::AgentdAuthorityAdmissionReaderV1;
use super::invalid;
use super::issue_context_admission_record_v1;

/// The policy's exact plan before issuance. It cannot supply a snapshot.
pub struct AgentdUnissuedMemoryMaterialsV1<O> {
    pub request: ContextCompilationRequestV2,
    /// Retained complete request cap from the original selected owners.
    pub maximum_final_request_tokens: u64,
    pub admissions: Vec<AgentdMemoryContextAdmissionV1>,
    pub observation: O,
}

/// All three methods are read-only. The implementation must retain the actual
/// model/classification/calibrated-value owners; this module provides none.
pub trait AgentdAuthorityMemoryPolicyV1: Send + Sync {
    type Observation: Send + Sync;

    fn require_current_generation_selection(
        &self,
        configuration: &HostedModelConfigurationObservationV1,
        selection: &GenerationTokenizerSelectionV1,
        profile: &ContextModelProfileV2,
    ) -> Result<(), AgentdError>;

    /// Admission IDs must be stable for the original run, actual attempt and
    /// exact item. New templates/restarts still rely on the original writer's
    /// CAS0 and Core recovery; this in-memory claim set does not span them.
    fn unissued_materials(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        request: &EphemeralModelInputContext<'_>,
        identity: &ExactTokenizerIdentityV2,
        verifier: Digest32,
    ) -> Result<AgentdUnissuedMemoryMaterialsV1<Self::Observation>, AgentdError>;

    /// Check this retained plan against the exact original owner generations.
    /// Do not regenerate values, mint permissions or replace the plan.
    fn require_current_materials(
        &self,
        materials: &AgentdUnissuedMemoryMaterialsV1<Self::Observation>,
    ) -> Result<(), AgentdError>;
}

/// Each prepared instance has one fresh reader, one plan and one issue slot.
/// The bounded claim set belongs only to this template lifecycle; failures never
/// release claims. It is not durable or cross-template replay protection.
/// The template never verifies content. Only the explicit issue method upgrades
/// the original writer for mutation; verifier/material reads never write.
pub struct AgentdAuthorityGenerationMaterialsV1<P: AgentdAuthorityMemoryPolicyV1> {
    source: AgentdInitialMemorySourceV1,
    issuer: Weak<AuthorityLeaseRegistry>,
    policy: Arc<P>,
    epoch: u64,
    scope: Digest32,
    domain: Digest32,
    publication: Digest32,
    attempt_capacity: u16,
    attempts: Arc<Mutex<BTreeMap<(StableId, String, u64), HostedModelConfigurationObservationV1>>>,
    attempt: Option<(
        StableId,
        HostedModelConfigurationObservationV1,
        GenerationTokenizerSelectionV1,
        ContextModelProfileV2,
    )>,
    reader: AgentdAuthorityAdmissionReaderV1,
    started: AtomicBool,
    issued: AtomicBool,
    plan: OnceLock<AgentdUnissuedMemoryMaterialsV1<P::Observation>>,
}

fn configuration_error(error: ModelProviderPolicyError) -> AgentdError {
    invalid(format!("{}: {}", error.reason_code(), error.detail()))
}

impl<P: AgentdAuthorityMemoryPolicyV1> AgentdAuthorityGenerationMaterialsV1<P> {
    pub fn new(
        source: &AgentdInitialMemorySourceV1,
        issuer: &Arc<AuthorityLeaseRegistry>,
        policy: Arc<P>,
        epoch: u64,
        scope: Digest32,
        domain: Digest32,
        attempt_capacity: u16,
    ) -> Result<Arc<Self>, AgentdError> {
        if attempt_capacity == 0 {
            return Err(invalid("an explicit finite attempt capacity is required"));
        }
        let publication = source.current_admission_publication_digest()?;
        Ok(Arc::new(Self {
            source: source.clone(),
            issuer: Arc::downgrade(issuer),
            policy,
            epoch,
            scope,
            domain,
            publication,
            attempt_capacity,
            attempts: Arc::new(Mutex::new(BTreeMap::new())),
            attempt: None,
            reader: AgentdAuthorityAdmissionReaderV1::for_source(
                issuer.verifier(),
                epoch,
                source,
                scope,
                domain,
            )?,
            started: AtomicBool::new(false),
            issued: AtomicBool::new(false),
            plan: OnceLock::new(),
        }))
    }

    fn require_source(&self) -> Result<(), AgentdError> {
        if self.source.current_admission_publication_digest()? != self.publication {
            return Err(invalid("the original signed run publication changed"));
        }
        Ok(())
    }

    fn require_attempt(&self, request: &EphemeralModelInputContext<'_>) -> Result<(), AgentdError> {
        let (attempt, configuration, _, _) = self
            .attempt
            .as_ref()
            .ok_or_else(|| invalid("authority material template has no actual attempt"))?;
        if attempt.as_str() != request.attempt_id {
            return Err(invalid(
                "authority materials belong to another physical attempt",
            ));
        }
        let actual = request
            .turn_store
            .get::<HostedModelConfigurationObservationV1>()
            .ok_or_else(|| invalid("actual model configuration is absent"))?;
        configuration
            .require_same_observation(&actual)
            .map_err(configuration_error)?;
        configuration
            .revalidate_for_request(
                request.provider_id,
                request.model,
                Some(request.request_kind),
            )
            .map_err(configuration_error)?;
        self.require_source()?;
        Ok(())
    }

    fn current_plan(
        &self,
    ) -> Result<&AgentdUnissuedMemoryMaterialsV1<P::Observation>, AgentdError> {
        let (_, configuration, _, _) = self
            .attempt
            .as_ref()
            .ok_or_else(|| invalid("authority material template cannot verify content"))?;
        configuration.revalidate().map_err(configuration_error)?;
        self.require_source()?;
        if self.issuer.upgrade().is_none() {
            return Err(invalid("original authority writer retired"));
        }
        let plan = self
            .plan
            .get()
            .ok_or_else(|| invalid("no retained material plan"))?;
        self.policy.require_current_materials(plan)?;
        configuration.revalidate().map_err(configuration_error)?;
        self.require_source()?;
        Ok(plan)
    }

    fn validate_plan(
        &self,
        plan: &AgentdUnissuedMemoryMaterialsV1<P::Observation>,
        memory: &AgentdOwnedMemoryCandidatesV1,
        request: &EphemeralModelInputContext<'_>,
        identity: &ExactTokenizerIdentityV2,
    ) -> Result<(), AgentdError> {
        self.require_attempt(request)?;
        let observed = memory.observation();
        let deadline = self.source.admission_deadline_for_memory(memory)?;
        let objective: Digest32 = observed.input.objective_digest.parse().map_err(invalid)?;
        let source: Digest32 = observed.candidate_receipt_digest.parse().map_err(invalid)?;
        let (_, _, _, profile) = self
            .attempt
            .as_ref()
            .ok_or_else(|| invalid("unprepared material owner"))?;
        if observed.candidates.is_empty()
            || plan.admissions.len() != observed.candidates.len()
            || !plan.request.candidates.is_empty()
            || plan.request.objective_digest != objective
            || plan.request.scope_digest != self.scope
            || plan.request.authority_domain_digest != self.domain
            || plan.request.admission_verifier_digest != self.verifier_digest()
            || &plan.request.model_profile != profile
            || plan.maximum_final_request_tokens == 0
            || plan.maximum_final_request_tokens > profile.maximum_context_tokens
            || profile.tokenizer_digest != identity.identity_digest()
            || identity.provider_id() != request.provider_id
            || identity.model() != request.model
        {
            return Err(invalid(
                "policy plan differs from the actual attempt, Memory or profile",
            ));
        }
        profile.validate().map_err(invalid)?;
        let mut ids = BTreeSet::new();
        for (row, item) in plan.admissions.iter().zip(&observed.candidates) {
            let record = &row.admission;
            record.validate_shape().map_err(invalid)?;
            let content = Digest32::of_bytes(item.content.as_bytes());
            if !ids.insert(record.admission_id.clone())
                || record.contains_secret
                || record.item_id.as_str() != item.memory_id.as_str()
                || record.role != ContextRoleV2::UntrustedEvidence
                || record.content_digest != content
                || content.to_string() != item.content_sha256
                || record.source_digest != source
                || record.generation_vector_digest != plan.request.generation_vector_digest
                || record.scope_digest != self.scope
                || record.authority_domain_digest != self.domain
                || record.expires_unix_ms > deadline
                || row.expected_value < FixedQ32::ZERO
                || row.expected_value > FixedQ32::ONE
            {
                return Err(invalid(
                    "policy admission differs from the exact original Memory record",
                ));
            }
        }
        self.policy.require_current_materials(plan)?;
        self.require_attempt(request)
    }

    fn require_issued(&self) -> Result<(), AgentdError> {
        if !self.issued.load(Ordering::Acquire) {
            return Err(invalid("the explicit issuer phase did not complete"));
        }
        self.current_plan().map(|_| ())
    }
}

impl<P: AgentdAuthorityMemoryPolicyV1> AgentdGenerationMemoryMaterialOwnerV1
    for AgentdAuthorityGenerationMaterialsV1<P>
{
    fn for_physical_attempt(
        self: Arc<Self>,
        attempt: &StableId,
        configuration: &HostedModelConfigurationObservationV1,
        selection: &GenerationTokenizerSelectionV1,
        profile: &ContextModelProfileV2,
    ) -> Result<Arc<Self>, AgentdError> {
        if self.attempt.is_some() {
            return Err(invalid(
                "a prepared material owner cannot adopt another attempt",
            ));
        }
        self.require_current_generation_selection(configuration, selection, profile)?;
        {
            let mut claims = self.attempts.lock().map_err(invalid)?;
            if claims.len() >= usize::from(self.attempt_capacity)
                || claims.keys().any(|(previous, _, _)| previous == attempt)
            {
                return Err(invalid(
                    "actual attempt already claimed or original capacity exhausted",
                ));
            }
            claims.insert(
                (
                    attempt.clone(),
                    self.publication.to_string(),
                    configuration.incarnation(),
                ),
                configuration.clone(),
            );
        }
        let issuer = self
            .issuer
            .upgrade()
            .ok_or_else(|| invalid("original authority writer retired"))?;
        let prepared = Self {
            source: self.source.clone(),
            issuer: self.issuer.clone(),
            policy: Arc::clone(&self.policy),
            epoch: self.epoch,
            scope: self.scope,
            domain: self.domain,
            publication: self.publication,
            attempt_capacity: self.attempt_capacity,
            attempts: Arc::clone(&self.attempts),
            attempt: Some((
                attempt.clone(),
                configuration.clone(),
                selection.clone(),
                profile.clone(),
            )),
            reader: AgentdAuthorityAdmissionReaderV1::for_source(
                issuer.verifier(),
                self.epoch,
                &self.source,
                self.scope,
                self.domain,
            )?,
            started: AtomicBool::new(false),
            issued: AtomicBool::new(false),
            plan: OnceLock::new(),
        };
        if prepared.verifier_digest() != self.verifier_digest() {
            return Err(invalid(
                "original authority identity changed during preparation",
            ));
        }
        prepared.require_current_generation_selection(configuration, selection, profile)?;
        Ok(Arc::new(prepared))
    }

    fn require_current_generation_selection(
        &self,
        configuration: &HostedModelConfigurationObservationV1,
        selection: &GenerationTokenizerSelectionV1,
        profile: &ContextModelProfileV2,
    ) -> Result<(), AgentdError> {
        configuration.revalidate().map_err(configuration_error)?;
        self.require_source()?;
        if self.issuer.upgrade().is_none() {
            return Err(invalid("original authority writer retired"));
        }
        if let Some((_, original, selected, original_profile)) = &self.attempt {
            original
                .require_same_observation(configuration)
                .map_err(configuration_error)?;
            if selected.provider_id != selection.provider_id
                || selected.model != selection.model
                || selected.revision != selection.revision
                || selected.manifest_sha256 != selection.manifest_sha256
                || selected.counting_profile_sha256 != selection.counting_profile_sha256
                || original_profile != profile
            {
                return Err(invalid("prepared material selection or profile changed"));
            }
        }
        self.policy
            .require_current_generation_selection(configuration, selection, profile)?;
        configuration.revalidate().map_err(configuration_error)?;
        self.require_source()?;
        Ok(())
    }

    fn issue_for_physical_attempt(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        request: &EphemeralModelInputContext<'_>,
        identity: &ExactTokenizerIdentityV2,
    ) -> Result<(), AgentdError> {
        self.require_attempt(request)?;
        if self.started.swap(true, Ordering::AcqRel) {
            return Err(invalid(
                "this actual attempt already consumed its issuer slot",
            ));
        }
        if predictions.original_observation() != memory.observation() {
            return Err(invalid(
                "rank predictions name another original Memory read",
            ));
        }
        let plan = self.policy.unissued_materials(
            memory,
            predictions,
            request,
            identity,
            self.verifier_digest(),
        )?;
        self.validate_plan(&plan, memory, request, identity)?;
        let id = Digest32::of_bytes(request.attempt_id.as_bytes());
        let initial = StableId::new(format!("memory-admission-initial:{id}")).map_err(invalid)?;
        let successor =
            StableId::new(format!("memory-admission-successor:{id}")).map_err(invalid)?;
        self.plan
            .set(plan)
            .map_err(|_| invalid("another caller retained the material plan"))?;
        let plan = self.current_plan()?;
        let issuer = self
            .issuer
            .upgrade()
            .ok_or_else(|| invalid("original authority writer retired"))?;
        let principal = self.source.require_admission_memory(memory)?;
        // A failed or partial phase stays consumed. No callback retries a write,
        // replaces an existing lease or rolls back another owner's transition.
        for row in &plan.admissions {
            self.require_attempt(request)?;
            self.current_plan()?;
            issue_context_admission_record_v1(
                &issuer,
                principal.to_string(),
                self.epoch,
                &row.admission,
            )?;
            self.require_attempt(request)?;
            self.current_plan()?;
        }
        self.reader.bind_memory(
            memory,
            plan.admissions
                .iter()
                .map(|row| row.admission.clone())
                .collect(),
            initial,
            successor,
        )?;
        self.reader.initial_snapshot()?;
        self.require_attempt(request)?;
        self.current_plan()?;
        self.issued.store(true, Ordering::Release);
        Ok(())
    }

    fn compilation_materials(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        request: &EphemeralModelInputContext<'_>,
        identity: &ExactTokenizerIdentityV2,
    ) -> Result<AgentdMemoryPhysicalMaterialsV1, AgentdError> {
        self.require_issued()?;
        if predictions.original_observation() != memory.observation() {
            return Err(invalid(
                "rank predictions name another original Memory read",
            ));
        }
        let plan = self.current_plan()?;
        self.validate_plan(plan, memory, request, identity)?;
        let snapshot =
            verify_admission_snapshot_v2(self.reader.initial_snapshot()?, self).map_err(invalid)?;
        let result = AgentdMemoryPhysicalMaterialsV1 {
            request: plan.request.clone(),
            maximum_final_request_tokens: plan.maximum_final_request_tokens,
            admissions: plan
                .admissions
                .iter()
                .map(|row| AgentdMemoryContextAdmissionV1 {
                    admission: row.admission.clone(),
                    expected_value: row.expected_value,
                })
                .collect(),
            snapshot,
            provider_tokenizer_identity: identity.clone(),
        };
        self.require_attempt(request)?;
        self.require_issued()?;
        Ok(result)
    }

    fn current_admission_successor(
        &self,
        predecessor: &VerifiedAdmissionSnapshotV2,
    ) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
        self.require_issued()?;
        let successor = self.reader.current_successor(predecessor)?;
        self.require_issued()?;
        Ok(successor)
    }
}

impl<P: AgentdAuthorityMemoryPolicyV1> ContextAdmissionVerifierV2
    for AgentdAuthorityGenerationMaterialsV1<P>
{
    fn verifier_digest(&self) -> Digest32 {
        self.reader.verifier_digest()
    }

    fn verify_record(&self, record: &ContextAdmissionRecordV2) -> bool {
        self.require_issued().is_ok()
            && self.reader.verify_record(record)
            && self.require_issued().is_ok()
    }

    fn verify_snapshot(&self, snapshot: &ContextAdmissionSnapshotV2) -> bool {
        self.require_issued().is_ok()
            && self.reader.verify_snapshot(snapshot)
            && self.require_issued().is_ok()
    }
}
