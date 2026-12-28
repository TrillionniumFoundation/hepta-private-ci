//! Exact original durable RunStart lineage for canonical preparation.
//!
//! These values bind existing facts; they authenticate no caller and grant no
//! authority. State still revalidates the original admission and live owners
//! before work, after waits, and before publication.
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_intelligence::IntelligenceHostEnvelopeV1;
use codex_hepta_learning_ledger::RunStartAdmissionBindingV1;
use codex_hepta_learning_ledger::RunStartAuthenticationV1;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_learning_ledger::RunStartSnapshotV1;
use codex_hepta_types::Digest32;

use crate::AgentRunError;
use crate::AgentdIntelligenceProductError as Error;

const RECORD_BINDING_DOMAIN: &[u8] = b"hepta.agentd.intelligence-original-run-start.v1\0";
const DECISION_SNAPSHOT_DOMAIN: &[u8] = b"hepta.agentd.intelligence-decision-snapshot.v1\0";
// The durable owner bounds each retained objective byte block at 256 KiB.
const MAX_OBJECTIVE_BLOCK_BYTES: usize = 256 * 1024;

/// Signing identity for the ObjectiveStart product route.
///
/// An independent Generator must sign the resulting original Decision payload.
/// This function never changes an existing signature, authenticates a RunStart,
/// or replaces the canonical snapshot's configuration digest. Standalone policy
/// APIs retain their explicit caller-supplied snapshot identity.
pub fn agentd_intelligence_decision_snapshot_digest_v1(
    record: &RunStartRecordV1,
    canonical_snapshot_digest: Digest32,
) -> Result<Digest32, Error> {
    if canonical_snapshot_digest.is_zero() {
        return Err(Error::Run(AgentRunError::InvalidDigest(
            "canonical snapshot",
        )));
    }
    let original = RunStartProvenance::from_record(record)?;
    let mut bytes = DECISION_SNAPSHOT_DOMAIN.to_vec();
    bytes.extend_from_slice(canonical_snapshot_digest.as_array());
    bytes.extend_from_slice(original.binding_digest.as_array());
    Ok(Digest32::of_bytes(&bytes))
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct RunStartProvenance {
    binding_digest: Digest32,
    projection: crate::RunSnapshot,
    observed_at_unix_micros: u64,
    deadline_unix_micros: u64,
    #[cfg(any(unix, test))]
    checkpointed_binding: Option<Digest32>,
}

impl RunStartProvenance {
    #[cfg(any(unix, test))]
    pub(crate) fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }

    pub(crate) fn from_record(record: &RunStartRecordV1) -> Result<Self, Error> {
        let projection =
            crate::lane_b_runtime::revalidated_run_start_snapshot(record).map_err(Error::Run)?;
        if record.objective_semantic_bytes.len() > MAX_OBJECTIVE_BLOCK_BYTES
            || record.objective_function_v1_bytes.len() > MAX_OBJECTIVE_BLOCK_BYTES
            || record.admission.deadline_unix_micros <= record.admission.observed_at_unix_micros
        {
            return Err(Error::Run(AgentRunError::InvalidRunStart(
                "bounded original record and deadline",
            )));
        }
        Ok(Self {
            binding_digest: original_record_digest(record),
            projection,
            observed_at_unix_micros: record.admission.observed_at_unix_micros,
            deadline_unix_micros: execution_deadline(record),
            #[cfg(any(unix, test))]
            checkpointed_binding: None,
        })
    }

    pub(crate) fn remaining_budget_at(
        &self,
        now_micros: u64,
        requested_micros: u64,
    ) -> Result<u64, Error> {
        self.require_live_at(now_micros)?;
        if requested_micros == 0 {
            return Err(Error::TimedOut);
        }
        Ok(requested_micros.min(self.deadline_unix_micros - now_micros))
    }

    pub(crate) fn require_live_at(&self, now_micros: u64) -> Result<(), Error> {
        require_live_deadline(
            self.observed_at_unix_micros,
            self.deadline_unix_micros,
            now_micros,
        )
    }

    pub(crate) fn runtime_snapshot(&self) -> crate::AgentRunSnapshot {
        let snapshot = &self.projection;
        crate::AgentRunSnapshot {
            run_id: snapshot.run_id.clone(),
            request_digest: snapshot.request_digest.clone(),
            objective_digest: snapshot.objective_digest.clone(),
            body_digest: snapshot.body_digest.clone(),
            artifact_set_digest: snapshot.artifact_set_digest.clone(),
            authority_epoch: snapshot.authority_epoch,
            generation: snapshot.generation,
            fence_digest: snapshot.fence_digest.clone(),
            deadline_ms: snapshot.deadline_ms,
        }
    }

    pub(crate) fn context_attachment(
        &self,
        envelope: &IntelligenceHostEnvelopeV1,
    ) -> crate::AgentContextAttachment {
        let snapshot = &self.projection;
        crate::AgentContextAttachment {
            run_id: snapshot.run_id.clone(),
            request_digest: snapshot.request_digest.clone(),
            objective_digest: snapshot.objective_digest.clone(),
            body_digest: snapshot.body_digest.clone(),
            artifact_set_digest: snapshot.artifact_set_digest.clone(),
            authority_epoch: snapshot.authority_epoch,
            generation: snapshot.generation,
            fence_digest: snapshot.fence_digest.clone(),
            deadline_ms: snapshot.deadline_ms,
            context_digest: envelope.context_receipt_digest.to_string(),
            compilation_receipt_digest: envelope.envelope_digest.to_string(),
        }
    }
}

pub(crate) fn wall_clock_micros() -> Result<u64, Error> {
    let micros = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| Error::Clock)?
        .as_micros();
    u64::try_from(micros).map_err(|_| Error::Clock)
}

// Keep the admitted projection and its digest exact. A shorter authentication
// lifetime can only reduce execution time. An expiry outside the representable
// microsecond range is later than any valid admission deadline.
fn execution_deadline(record: &RunStartRecordV1) -> u64 {
    record
        .admission
        .deadline_unix_micros
        .min(record.authentication.expires_at_ms.saturating_mul(1_000))
}

pub(crate) fn require_original_run_start_time(record: &RunStartRecordV1) -> Result<u64, Error> {
    let now = wall_clock_micros()?;
    require_live_deadline(
        record.admission.observed_at_unix_micros,
        execution_deadline(record),
        now,
    )?;
    Ok(now)
}

fn require_live_deadline(observed: u64, deadline: u64, now: u64) -> Result<(), Error> {
    if now < observed {
        return Err(Error::Clock);
    }
    if now >= deadline {
        return Err(Error::TimedOut);
    }
    Ok(())
}

fn frame(bytes: &mut Vec<u8>, value: &[u8]) {
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}

fn original_record_digest(record: &RunStartRecordV1) -> Digest32 {
    // Exhaustive destructuring makes new record fields an explicit binding
    // review, instead of silently omitting future durable-owner provenance.
    let RunStartRecordV1 {
        authentication,
        admission,
        disposition,
        snapshot,
        runtime_body_digest,
        objective_semantic_bytes,
        objective_function_v1_digest,
        objective_function_v1_bytes,
    } = record;
    let RunStartAuthenticationV1 {
        issuer_id,
        key_epoch,
        message_id,
        sequence,
        expires_at_ms,
        scope_digest,
        signed_body_digest,
        signature,
    } = authentication;
    let RunStartAdmissionBindingV1 {
        profile_id,
        profile_revision,
        profile_digest,
        supplied_source_digest,
        intent_digest,
        admitted_source_digest,
        observed_at_unix_micros,
        deadline_unix_micros,
        authority,
    } = admission;
    let RunStartSnapshotV1 {
        run_id,
        objective_digest,
        hard_constraint_digest,
        preference_state_digest,
        model_tuple_digest,
        prompt_registry_digest,
        artifact_set_digest,
        authority_epoch,
        generation,
        fence_digest,
    } = snapshot;
    let mut bytes = RECORD_BINDING_DOMAIN.to_vec();
    frame(&mut bytes, issuer_id.as_str().as_bytes());
    bytes.extend_from_slice(&key_epoch.to_be_bytes());
    frame(&mut bytes, message_id.as_str().as_bytes());
    bytes.extend_from_slice(&sequence.to_be_bytes());
    bytes.extend_from_slice(&expires_at_ms.to_be_bytes());
    bytes.extend_from_slice(scope_digest.as_array());
    bytes.extend_from_slice(signed_body_digest.as_array());
    bytes.extend_from_slice(signature);
    frame(&mut bytes, profile_id.as_str().as_bytes());
    bytes.extend_from_slice(&profile_revision.to_be_bytes());
    bytes.extend_from_slice(profile_digest.as_array());
    bytes.extend_from_slice(supplied_source_digest.as_array());
    bytes.extend_from_slice(intent_digest.as_array());
    bytes.extend_from_slice(admitted_source_digest.as_array());
    bytes.extend_from_slice(&observed_at_unix_micros.to_be_bytes());
    bytes.extend_from_slice(&deadline_unix_micros.to_be_bytes());
    bytes.push(authority.flags().wire_mask());
    bytes.push(match disposition {
        RunStartObjectiveDispositionV1::Compiled => 0,
        RunStartObjectiveDispositionV1::ExplicitAbstain => 1,
    });
    frame(&mut bytes, run_id.as_str().as_bytes());
    for digest in [
        objective_digest,
        hard_constraint_digest,
        preference_state_digest,
        model_tuple_digest,
        prompt_registry_digest,
        artifact_set_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&authority_epoch.to_be_bytes());
    bytes.extend_from_slice(&generation.to_be_bytes());
    bytes.extend_from_slice(fence_digest.as_array());
    bytes.extend_from_slice(runtime_body_digest.as_array());
    bytes.extend_from_slice(&(objective_semantic_bytes.len() as u64).to_be_bytes());
    bytes.extend_from_slice(Digest32::of_bytes(objective_semantic_bytes).as_array());
    bytes.extend_from_slice(objective_function_v1_digest.as_array());
    bytes.extend_from_slice(&(objective_function_v1_bytes.len() as u64).to_be_bytes());
    bytes.extend_from_slice(Digest32::of_bytes(objective_function_v1_bytes).as_array());
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
#[path = "intelligence_run_start_tests.rs"]
mod tests;

#[cfg(any(unix, test))]
#[path = "intelligence_checkpointed_run_start.rs"]
mod checkpointed;
