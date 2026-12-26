//! Explicit checkpointed objective publication.
//!
//! These types bind the opt-in checkpointed RunStart store. They do not replace
//! the existing default objective publication API, its conflict-replay contract,
//! retained-file history or Initial Root observations. The caller chooses the
//! separate checkpointed owner and remains responsible for current final use.
//!
//! Product composition boundary for authenticated objective compilation and
//! destination-owner run-start publication.
//!
//! The intelligence facade never opens or owns the durable file. It invokes the
//! sealed learning-ledger owner port only after objective admission and
//! deterministic compilation have completed. A successful return therefore
//! proves that the immutable run-start snapshot was durably appended; it grants
//! no effect, model, tool, provider, activation, promotion or release authority.

use std::error::Error;
use std::fmt;

use codex_hepta_learning_ledger::checkpointed_run_start::RunStartAdmissionBindingV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartAdmissionProofV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartAppendReceipt;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartAuthenticationV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartConflictRecordV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartJournal;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartRecordV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartSnapshotV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartStoreError;
use codex_hepta_objective::CompileDisposition;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionError;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveAdmissionReceiptV1;
use codex_hepta_objective::ObjectiveCompileReceipt;
use codex_hepta_objective::ObjectiveConflictReceipt;
use codex_hepta_objective::ObjectiveFunctionV1Error;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;
use codex_hepta_objective::ValidatedAdmissionProfileV1;
use codex_hepta_objective::canonical_native_objective_conflict_bytes_v1;
use codex_hepta_objective::canonical_native_objective_semantic_bytes_v1;
use codex_hepta_objective::compile_authoritative_objective_v1;
use codex_hepta_objective::encode_proof_bearing_objective_function_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ObjectiveRunBindingsV1 {
    pub authentication: RunStartAuthenticationV1,
    pub run_id: StableId,
    pub runtime_body_digest: Digest32,
    pub preference_state_digest: Digest32,
    pub model_tuple_digest: Digest32,
    pub prompt_registry_digest: Digest32,
    pub artifact_set_digest: Digest32,
    pub authority_epoch: u64,
    pub generation: u64,
    pub fence_digest: Digest32,
    /// Exact predecessor retained by the caller for idempotent replay.
    pub expected_run_start_head: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PublishedObjectiveRunV1 {
    pub admission: ObjectiveAdmissionReceiptV1,
    pub objective: ObjectiveCompileReceipt,
    pub run_start: RunStartSnapshotV1,
    pub publication: RunStartAppendReceipt,
    pub objective_function_v1_digest: Digest32,
    /// Proof binding source envelope, frozen profile, authenticated admission
    /// context, compiler contract and admitted native source identity.
    pub objective_admission_proof_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Debug)]
pub enum ObjectiveRunError {
    Admission(ObjectiveAdmissionError),
    Conflict {
        conflict: ObjectiveConflictReceipt,
        publication: RunStartAppendReceipt,
    },
    DeadlineMissing,
    Protocol(ObjectiveFunctionV1Error),
    RunStart(RunStartStoreError),
}

impl fmt::Display for ObjectiveRunError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for ObjectiveRunError {}
impl From<ObjectiveAdmissionError> for ObjectiveRunError {
    fn from(error: ObjectiveAdmissionError) -> Self {
        Self::Admission(error)
    }
}
impl From<ObjectiveFunctionV1Error> for ObjectiveRunError {
    fn from(error: ObjectiveFunctionV1Error) -> Self {
        Self::Protocol(error)
    }
}
impl From<RunStartStoreError> for ObjectiveRunError {
    fn from(error: RunStartStoreError) -> Self {
        Self::RunStart(error)
    }
}

/// Authenticate, compile and durably publish one immutable objective/run-start
/// pair through the destination owner's sealed journal.
///
/// An `ExplicitAbstain` objective is still a valid immutable run start. Runtime
/// consumers may terminate immediately, but the objective is not discarded or
/// silently replaced by a different goal.
pub fn compile_and_publish_objective_run_v1(
    envelope: &ObjectiveSourceEnvelopeV1,
    profile: &ObjectiveAdmissionProfileV1,
    context: &ObjectiveAdmissionContextV1,
    bindings: ObjectiveRunBindingsV1,
    journal: &mut dyn RunStartJournal,
) -> Result<PublishedObjectiveRunV1, ObjectiveRunError> {
    let validated_profile = ValidatedAdmissionProfileV1::from_profile(profile)?;
    compile_and_publish_validated_objective_run_v1(
        envelope,
        &validated_profile,
        context,
        bindings,
        journal,
    )
}

/// Product entrypoint for a process-generation-frozen validated profile.
///
/// Static profile validation and indexes are reused. The supplied admission
/// context is still authenticated and checked for source identity, freshness,
/// deadline and exact profile binding on every invocation. The destination
/// journal remains the only durable run-start owner.
pub fn compile_and_publish_validated_objective_run_v1(
    envelope: &ObjectiveSourceEnvelopeV1,
    profile: &ValidatedAdmissionProfileV1,
    context: &ObjectiveAdmissionContextV1,
    bindings: ObjectiveRunBindingsV1,
    journal: &mut dyn RunStartJournal,
) -> Result<PublishedObjectiveRunV1, ObjectiveRunError> {
    let proof_bearing = compile_authoritative_objective_v1(envelope, profile, context)?;
    let protocol = if proof_bearing.outcome().compile_result.is_ok() {
        Some(encode_proof_bearing_objective_function_v1(
            &proof_bearing,
            envelope,
            profile,
        )?)
    } else {
        None
    };
    let (outcome, admission_proof) = proof_bearing.into_parts();
    let receipt = outcome.receipt;
    let deadline_unix_micros = receipt
        .deadline_unix_micros
        .ok_or(ObjectiveRunError::DeadlineMissing)?;
    let admission = RunStartAdmissionBindingV1 {
        profile_id: receipt.profile_id.clone(),
        profile_revision: receipt.profile_revision.get(),
        profile_digest: receipt.profile_digest,
        supplied_source_digest: receipt.supplied_source_digest,
        intent_digest: receipt.intent_digest,
        admitted_source_digest: receipt.admitted_source_digest,
        objective_admission_proof: Some(RunStartAdmissionProofV1::from_canonical_bytes(
            &admission_proof.canonical_bytes(),
            admission_proof.proof_digest(),
        )?),
        observed_at_unix_micros: receipt.observed_at_unix_micros,
        deadline_unix_micros,
        authority: receipt.authority,
    };
    let objective = match outcome.compile_result {
        Ok(objective) => objective,
        Err(conflict) => {
            let conflict_receipt_bytes = canonical_native_objective_conflict_bytes_v1(&conflict);
            if Digest32::of_bytes(&conflict_receipt_bytes) != conflict.conflict_digest {
                return Err(ObjectiveRunError::RunStart(
                    RunStartStoreError::ObjectiveDigestMismatch,
                ));
            }
            let publication = journal.append_objective_conflict(
                bindings.expected_run_start_head,
                RunStartConflictRecordV1 {
                    authentication: bindings.authentication.clone(),
                    admission,
                    run_id: bindings.run_id.clone(),
                    runtime_body_digest: bindings.runtime_body_digest,
                    conflict_digest: conflict.conflict_digest,
                    conflict_receipt_bytes,
                },
            )?;
            return Err(ObjectiveRunError::Conflict {
                conflict,
                publication,
            });
        }
    };
    let objective_semantic_bytes =
        canonical_native_objective_semantic_bytes_v1(&objective.objective);
    if Digest32::of_bytes(&objective_semantic_bytes) != objective.objective.semantic_digest {
        return Err(ObjectiveRunError::RunStart(
            RunStartStoreError::ObjectiveDigestMismatch,
        ));
    }
    let objective_function_v1 = protocol.ok_or(ObjectiveFunctionV1Error::ProjectionMismatch(
        "compiled objective requires a proof-bound protocol artifact",
    ))?;
    if objective_function_v1.native_semantic_digest() != objective.objective.semantic_digest {
        return Err(ObjectiveRunError::Protocol(
            ObjectiveFunctionV1Error::ProjectionMismatch("native semantic identity"),
        ));
    }
    let run_start = RunStartSnapshotV1 {
        run_id: bindings.run_id,
        objective_digest: objective.objective.semantic_digest,
        hard_constraint_digest: objective.objective.hard_constraint_digest,
        preference_state_digest: bindings.preference_state_digest,
        model_tuple_digest: bindings.model_tuple_digest,
        prompt_registry_digest: bindings.prompt_registry_digest,
        artifact_set_digest: bindings.artifact_set_digest,
        authority_epoch: bindings.authority_epoch,
        generation: bindings.generation,
        fence_digest: bindings.fence_digest,
    };
    let disposition = match objective.disposition {
        CompileDisposition::Compiled => RunStartObjectiveDispositionV1::Compiled,
        CompileDisposition::ExplicitAbstain => RunStartObjectiveDispositionV1::ExplicitAbstain,
    };
    let publication = journal.append_run_start(
        bindings.expected_run_start_head,
        RunStartRecordV1 {
            authentication: bindings.authentication,
            admission,
            disposition,
            snapshot: run_start.clone(),
            runtime_body_digest: bindings.runtime_body_digest,
            objective_semantic_bytes,
            objective_function_v1_digest: objective_function_v1.protocol_digest(),
            objective_function_v1_bytes: objective_function_v1.canonical_bytes().to_vec(),
        },
    )?;
    debug_assert!(matches!(
        objective.disposition,
        CompileDisposition::Compiled | CompileDisposition::ExplicitAbstain
    ));
    Ok(PublishedObjectiveRunV1 {
        admission: receipt,
        objective,
        run_start,
        publication,
        objective_function_v1_digest: objective_function_v1.protocol_digest(),
        objective_admission_proof_digest: admission_proof.proof_digest(),
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "checkpointed_objective_run_tests.rs"]
mod tests;
