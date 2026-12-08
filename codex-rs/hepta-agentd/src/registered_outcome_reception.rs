//! Bounded reception of original native program feedback. This consumes no
//! Replay grant, freezes no Dataset, and cannot update or adopt a model.
use super::*;
use crate::RegisteredSoftwareActionRequestV1;
use codex_hepta_memory::SourceCitationRecord;
use std::fs::File;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;

#[path = "registered_outcome_reception_join.rs"]
mod join;

/// One receiver using the original Outcome owner. A daemon bootstrap supplies
/// existing owners; constructing this receiver creates no signer or lease.
pub struct RegisteredProgramReceptionOwnerV1 {
    owner: Arc<RegisteredSoftwareOutcomeOwnerV1>,
    run_id: String,
    directory: PathBuf,
}

#[derive(serde::Serialize)]
#[serde(tag = "status", rename_all = "snake_case")]
pub(crate) enum RegisteredProgramReceptionReceiptV1 {
    NoBinaryOutcome {
        semantic_source: SourceRevisionId,
        outcome_source: SourceRevisionId,
        authority: &'static str,
    },
    OriginalReceived {
        bundle_sha256: String,
        request_sha256: String,
        relation_sha256: String,
        original_outcome_event_sha256: String,
        original_outcome_chain_sha256: String,
        encoded_bytes: usize,
        source_postcheck_error: Option<String>,
        elapsed_nanos: u128,
        authority: &'static str,
    },
}

impl RegisteredProgramReceptionOwnerV1 {
    pub fn new(
        owner: Arc<RegisteredSoftwareOutcomeOwnerV1>,
        run_id: String,
        directory: PathBuf,
    ) -> SemanticPredictionResultV1<Self> {
        if !crate::cell_semantic_wire::identifier(&run_id)
            || !directory.is_absolute()
            || directory.exists()
            || !directory.parent().is_some_and(std::path::Path::is_dir)
        {
            return Err("native feedback requires one host-selected run and absent absolute reception directory".into());
        }
        Ok(Self {
            owner,
            run_id,
            directory,
        })
    }

    pub(crate) fn require_original_owner(
        &self,
        owner: &Arc<RegisteredSoftwareOutcomeOwnerV1>,
    ) -> SemanticPredictionResultV1<()> {
        if !Arc::ptr_eq(&self.owner, owner) {
            return Err("native feedback belongs to another original Outcome owner".into());
        }
        Ok(())
    }

    /// Called after the actual Observer/ledger acknowledgement. The archive is
    /// descriptive reception of complete originals, never a current-use grant.
    /// An existing or partial directory is reconcile-only, not a retry ticket.
    pub(crate) async fn consume_original(
        &self,
        request: &RegisteredSoftwareActionRequestV1,
        receipt: &RegisteredSoftwareOutcomeReceiptV1,
    ) -> SemanticPredictionResultV1<RegisteredProgramReceptionReceiptV1> {
        let started = std::time::Instant::now();
        if request.run_id != self.run_id {
            return Err("native feedback reception belongs to another configured run".into());
        }
        let Some(original) = &receipt.feedback_memory else {
            if receipt.append.is_some() {
                return Err("acknowledged Outcome lost its original feedback route".into());
            }
            // UNKNOWN remains in the original source owner. No binary target,
            // signed Outcome, suite result or zero-risk value is invented.
            return Ok(RegisteredProgramReceptionReceiptV1::NoBinaryOutcome {
                semantic_source: receipt.semantic_source.clone(),
                outcome_source: receipt.outcome_source.clone(),
                authority: "descriptive-original-source-only; NO_ADOPTION",
            });
        };
        let (index, sources) = self
            .owner
            .memory
            .read_memory_citation_bundle(&self.owner.access, &original.id.memory_id)
            .await?;
        if &index != original {
            return Err("original feedback Memory revision changed or was withdrawn".into());
        }
        let authentication = join::authenticate(&self.owner, request, receipt, &index, &sources)?;
        let request_bytes =
            crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(request)?)?;
        let index_bytes = serde_json::to_vec(&index)?;
        let mut bytes = b"hepta.agentd.native-program-feedback-reception.v1\0".to_vec();
        for body in [&request_bytes, &index_bytes, &authentication] {
            frame(&mut bytes, body)?;
        }
        for source in &sources {
            let metadata = serde_json::to_vec(&serde_json::json!({
                "id":source.id,"scope":source.scope,"kind":source.kind,
                "content_sha256":source.content_sha256,"observed_at_unix_seconds":source.observed_at_unix_seconds,
            }))?;
            frame(&mut bytes, &metadata)?;
            frame(&mut bytes, &source.content)?;
        }
        std::fs::create_dir(&self.directory)?;
        std::fs::set_permissions(&self.directory, std::fs::Permissions::from_mode(0o700))?;
        File::open(self.directory.parent().ok_or("native reception parent")?)?.sync_all()?;
        crate::cell_semantic_process::write_new(&self.directory.join("ORIGINAL.bundle"), &bytes)?;
        File::open(&self.directory)?.sync_all()?;
        let source_postcheck: SemanticPredictionResultV1<()> = async {
            let (current, current_sources) = self
                .owner
                .memory
                .read_memory_citation_bundle(&self.owner.access, &original.id.memory_id)
                .await?;
            if current != index || current_sources != sources {
                return Err("original current Memory changed after native reception".into());
            }
            join::authenticate(&self.owner, request, receipt, &current, &current_sources)
                .map(|_| ())
        }
        .await;
        let append = receipt
            .append
            .as_ref()
            .ok_or("original Outcome append absent")?;
        let result = RegisteredProgramReceptionReceiptV1::OriginalReceived {
            bundle_sha256: Digest32::of_bytes(&bytes).to_string(),
            request_sha256: Digest32::of_bytes(&request_bytes).to_string(),
            relation_sha256: receipt.relation_digest.to_string(),
            original_outcome_event_sha256: append.event_digest.to_string(),
            original_outcome_chain_sha256: append.chain_digest.to_string(),
            encoded_bytes: bytes.len(),
            source_postcheck_error: source_postcheck.err().map(|error| error.to_string()),
            elapsed_nanos: started.elapsed().as_nanos(),
            authority: "original-reception-only; no Dataset, Replay, ModelUpdate or adoption",
        };
        crate::cell_semantic_process::write_new(
            &self.directory.join("RECEPTION.json"),
            &serde_json::to_vec(&result)?,
        )?;
        File::open(&self.directory)?.sync_all()?;
        Ok(result)
    }
}

fn frame(output: &mut Vec<u8>, bytes: &[u8]) -> SemanticPredictionResultV1<()> {
    if output
        .len()
        .checked_add(8)
        .and_then(|n| n.checked_add(bytes.len()))
        .is_none_or(|n| n > 4 * 1024 * 1024)
    {
        return Err("complete native reception exceeds four MiB".into());
    }
    output.extend_from_slice(&u64::try_from(bytes.len())?.to_le_bytes());
    output.extend_from_slice(bytes);
    Ok(())
}
