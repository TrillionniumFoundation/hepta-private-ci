//! Complete owner metadata from an actual Replay source. This is descriptive
//! material, never a grant constructor or a replacement for its live scope.
use crate::SemanticPredictionResultV1 as Result;
use codex_hepta_memory::{SharedExperiencePurposeV1,SharedReplaySourceEvidenceV1};
use serde_json::{Value,json};

pub(crate) fn original_source_row(source:&SharedReplaySourceEvidenceV1,include_citations:bool) -> Result<Value> {
    let usage=source.usage();
    let SharedExperiencePurposeV1::Replay {artifact_consumer,..}=usage.purpose()
        else {return Err("original Tool source requires actual Replay purpose".into());};
    let mut row=json!({"owner":usage.owner_id().as_str(),"policy_id":usage.policy_id().as_str(),
        "policy_revision":usage.policy_revision(),"consumer":usage.consumer().agent_id().as_str(),
        "consumer_workspace":usage.consumer().workspace_sha256().as_str(),
        "artifact_consumer":artifact_consumer.as_str(),"expires_at_unix_seconds":usage.expires_at_unix_seconds(),
        "source_support_sha256":usage.source_support_digest().as_str(),"citations_sha256":source.citations_digest().as_str(),
        "memory":usage.memory()});
    if include_citations {
        row["original_citation_metadata_utf8"]=json!(source.original_citation_metadata_bytes().iter()
            .map(|raw|std::str::from_utf8(raw).map(str::to_owned)).collect::<std::result::Result<Vec<_>,_>>()?);
    }Ok(row)
}
