//! Admission-only validation of an already-published checkpointed objective.
//!
//! This owner-local value retains the publication proof. It neither compiles
//! hard constraints again nor grants admission, publication or effect authority.
//! Live AuthBus trust, runtime generation, deadline and retained-owner checks
//! remain the responsibility of the calling host.

use codex_hepta_learning_ledger::checkpointed_run_start::DurableRunStartJournal;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartAdmissionBindingV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartRecordV1;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;
use codex_hepta_objective::ValidatedAdmissionProfileV1;
use codex_hepta_objective::admit_validated_objective_v1;
use codex_hepta_objective::decode_objective_function_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::authbus_trust::invalid;

/// Constructed only from a validated durable record, never from a wire claim.
pub(crate) struct ObjectivePublicationValidationV1 {
    run_id: StableId,
    admission: RunStartAdmissionBindingV1,
    objective_digest: Digest32,
    objective_revision: u64,
    allowed_action_ids: Vec<StableId>,
}

/// Integrity evidence only. In particular, this receipt conveys no authority.
pub(crate) struct ObjectivePublicationReceiptV1 {
    pub(crate) output_digest: Digest32,
    pub(crate) authority: AuthorityPosture,
}

impl ObjectivePublicationValidationV1 {
    pub(crate) fn from_checkpointed_run_start(
        record: &RunStartRecordV1,
    ) -> Result<Self, AgentdError> {
        DurableRunStartJournal::run_record_digest(record)
            .map_err(|_| invalid("checkpointed objective publication record"))?;
        let proof = record
            .admission
            .objective_admission_proof
            .as_ref()
            .ok_or_else(|| invalid("checkpointed objective publication proof"))?;
        let protocol = decode_objective_function_v1(&record.objective_function_v1_bytes)
            .map_err(|_| invalid("checkpointed objective publication protocol"))?;
        if record.disposition != RunStartObjectiveDispositionV1::Compiled
            || record.admission.authority.grants_any()
            || proof.profile_digest() != record.admission.profile_digest
            || proof.admitted_source_digest() != record.admission.admitted_source_digest
        {
            return Err(invalid("checkpointed objective publication binding"));
        }
        Ok(Self {
            run_id: record.snapshot.run_id.clone(),
            admission: record.admission.clone(),
            objective_digest: record.snapshot.objective_digest,
            objective_revision: protocol.revision(),
            allowed_action_ids: protocol.allowed_action_ids().to_vec(),
        })
    }

    /// The exact action set of the strictly decoded durable publication.
    /// Reading it does not re-admit a source or grant dispatch authority.
    pub(crate) fn allowed_action_ids(&self) -> &[StableId] {
        &self.allowed_action_ids
    }

    pub(crate) fn validate_admission(
        &self,
        envelope: &ObjectiveSourceEnvelopeV1,
        profile: &ValidatedAdmissionProfileV1,
        context: &ObjectiveAdmissionContextV1,
        run_id: &StableId,
        objective_digest: Digest32,
    ) -> Result<ObjectivePublicationReceiptV1, AgentdError> {
        // This call revalidates this invocation's authenticated source and
        // current admission. It does not solve the already-compiled hard
        // problem, append another publication or manufacture effect authority.
        let admitted = admit_validated_objective_v1(envelope, profile, context)
            .map_err(|_| invalid("checkpointed objective publication admission"))?;
        let historical = self
            .admission
            .objective_admission_proof
            .as_ref()
            .ok_or_else(|| invalid("checkpointed objective publication proof"))?;
        let current = admitted.proof();
        if admitted.receipt().authority.grants_any()
            || self.admission.profile_id != profile.profile().profile_id
            || self.admission.profile_revision != profile.reuse_key().profile_revision
            || self.admission.profile_digest != profile.profile_digest()
            || &self.run_id != run_id
            || self.objective_revision != context.revision.get()
            || self.objective_digest != objective_digest
            || historical.source_envelope_digest() != current.source_envelope_digest()
            || historical.profile_digest() != current.profile_digest()
            || historical.compiler_contract_digest() != current.compiler_contract_digest()
            || historical.admitted_source_digest() != current.admitted_source_digest()
            || self.admission.admitted_source_digest != current.admitted_source_digest()
        {
            return Err(invalid(
                "checkpointed objective publication admission binding",
            ));
        }
        Ok(ObjectivePublicationReceiptV1 {
            output_digest: self.objective_digest,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
