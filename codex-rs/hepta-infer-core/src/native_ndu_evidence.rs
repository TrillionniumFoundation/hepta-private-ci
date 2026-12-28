//! Complete Native NDU evidence in the existing control journal and writer lock.
//! A synced record is an evaluation fact, never a grant, model output or completion.

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::DurableInferenceControl;
use super::Error;
use super::Event;
use super::JOURNAL_PREFIX;
use super::NativeJournal;
use super::NativeReservationState;
use super::NativeRunRecord;

pub const MAX_NATIVE_NDU_EVIDENCE_BYTES_V1: usize = 512 * 1024;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeNduFinalUseEvidenceV1 {
    pub native_request_id: String,
    pub owner_record_digest: String,
    /// Exact bounded JSON containing current inputs and full numeric receipt.
    /// The selected host producer validates its schema and numeric semantics.
    pub evidence_json: String,
    pub evidence_digest: String,
}

pub fn native_ndu_record_digest_v1(record: &NativeRunRecord) -> Result<Digest32, Error> {
    let bytes = serde_json::to_vec(record)
        .map_err(|_| Error::CorruptJournal("native NDU owner record encode"))?;
    Ok(Digest32::of_parts(&[
        b"hepta.native-ndu.owner-record.v1\0",
        &bytes,
    ]))
}

impl DurableInferenceControl {
    /// Sync exactly once after durable dispatch and fresh numeric evaluation,
    /// before the original VerifiedUseToken.enter / physical effect. This does
    /// not alter the native record/revision or the local pre-effect abort token.
    pub fn record_native_ndu_final_use(
        &mut self,
        request_id: &str,
        evidence_json: String,
    ) -> Result<NativeNduFinalUseEvidenceV1, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if self.file.metadata()?.permissions().mode() & 0o077 != 0 {
                return Err(Error::InvalidIdentity(
                    "native NDU journal must be owner-only",
                ));
            }
        }
        if let Some(saved) = self.native.ndu_final_use.get(request_id) {
            return if saved.evidence.evidence_json == evidence_json {
                Ok(saved.evidence.clone())
            } else {
                Err(Error::Conflict)
            };
        }
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        require_dispatch(record)?;
        let mut evidence = NativeNduFinalUseEvidenceV1 {
            native_request_id: request_id.to_owned(),
            owner_record_digest: native_ndu_record_digest_v1(record)?.to_string(),
            evidence_json,
            evidence_digest: String::new(),
        };
        validate_body(&evidence)?;
        evidence.evidence_digest = evidence_digest(&evidence).to_string();
        let event = Event::NduFinalUseEvidence {
            evidence: evidence.clone(),
        };
        let mut next = self.native.clone();
        next.apply(event.clone())?;
        let json = serde_json::to_string(&event)
            .map_err(|_| Error::CorruptJournal("native NDU event encode"))?;
        let encoded = format!("{JOURNAL_PREFIX}{json}\n");
        // Original capture/candidate/feature reserves AND native dispatch/output
        // headroom remain owned. No new journal, signer or resource grant.
        let reserved = next
            .required_headroom_bytes()?
            .max(super::COMPACTION_HEADROOM_BYTES);
        if !self.native_append_fits(&encoded, reserved)? {
            return Err(Error::CapacityExceeded);
        }
        // The original append performs write_all/flush/sync_all and poisons
        // this SAME owner on any uncertain persistence failure.
        self.append_with_native_reserve(&encoded, reserved)?;
        self.native = next;
        Ok(evidence)
    }

    /// Historical data only. Reopening or copying it cannot re-enter FinalUse.
    pub fn native_ndu_final_use(
        &self,
        request_id: &str,
    ) -> Result<Option<&NativeNduFinalUseEvidenceV1>, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        Ok(self
            .native
            .ndu_final_use
            .get(request_id)
            .map(|saved| &saved.evidence))
    }
}

impl NativeJournal {
    pub(super) fn apply_ndu_final_use(
        &mut self,
        evidence: NativeNduFinalUseEvidenceV1,
    ) -> Result<(), Error> {
        let record = self
            .records
            .get(&evidence.native_request_id)
            .ok_or(Error::RequestNotFound)?;
        require_dispatch(record)?;
        validate_body(&evidence)?;
        if evidence.owner_record_digest != native_ndu_record_digest_v1(record)?.to_string()
            || evidence.evidence_digest != evidence_digest(&evidence).to_string()
            || self.ndu_final_use.contains_key(&evidence.native_request_id)
        {
            return Err(Error::Conflict);
        }
        let saved = CheckpointNduEvidence {
            owner_record: record.clone(),
            evidence,
        };
        self.ndu_final_use
            .insert(saved.evidence.native_request_id.clone(), saved);
        Ok(())
    }
}

pub(super) fn require_dispatch(record: &NativeRunRecord) -> Result<(), Error> {
    if record.state != NativeReservationState::Dispatching
        || record.turn_id.is_some()
        || record.observation.is_some()
        || record.cancel_requested
        || record.pre_dispatch_stop.is_some()
        || record.dispatch_rejection.is_some()
        || record.dispatch.as_ref().is_none_or(|d| {
            d.codex_request_digest.is_none()
                || d.codex_payload_digest.is_none()
                || d.codex_deadline_ms.is_none()
                || d.codex_authority_epoch.is_none()
                || d.codex_revocation_revision.is_none()
                || d.codex_revocation_head_sha256.is_none()
                || d.codex_authority_witness_sha256.is_none()
        })
    {
        return Err(Error::InvalidTransition);
    }
    Ok(())
}

pub(super) fn validate_body(evidence: &NativeNduFinalUseEvidenceV1) -> Result<(), Error> {
    if evidence.evidence_json.is_empty()
        || evidence.evidence_json.len() > MAX_NATIVE_NDU_EVIDENCE_BYTES_V1
    {
        return Err(Error::CapacityExceeded);
    }
    let body: serde_json::Value = serde_json::from_str(&evidence.evidence_json)
        .map_err(|_| Error::CorruptJournal("native NDU evidence JSON"))?;
    if body.get("schema").and_then(serde_json::Value::as_str)
        != Some("hepta.native-generation.ndu-final-use.v1")
        || body
            .get("native_request_id")
            .and_then(serde_json::Value::as_str)
            != Some(evidence.native_request_id.as_str())
        || body
            .get("owner_record_digest")
            .and_then(serde_json::Value::as_str)
            != Some(evidence.owner_record_digest.as_str())
    {
        return Err(Error::Conflict);
    }
    Ok(())
}

pub(super) fn evidence_digest(evidence: &NativeNduFinalUseEvidenceV1) -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.native-ndu.numeric-evidence.v1\0",
        evidence.native_request_id.as_bytes(),
        evidence.owner_record_digest.as_bytes(),
        evidence.evidence_json.as_bytes(),
    ])
}

// Retain the exact Dispatching owner cut with its evidence. A later checkpoint
// may contain a Running/Released record, so the original evidence cannot be
// validated by replacing that cut with the record's newer revision.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct CheckpointNduEvidence {
    pub(super) owner_record: NativeRunRecord,
    pub(super) evidence: NativeNduFinalUseEvidenceV1,
}

#[cfg(test)]
#[path = "native_ndu_evidence_tests.rs"]
mod tests;
