//! Exact original owner metadata -> member byte identities, without exposing
//! citation text. This data join never recreates an actual Replay capability.
use super::PolicyToolMemoryContentV1;
use crate::SemanticPredictionResultV1 as Result;
use crate::policy_tool_state_codec as codec;
use serde::{Deserialize,Serialize};
use serde_json::Value;
use sha2::{Digest,Sha256};
use std::collections::BTreeSet;

#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
struct OriginalId {source_id:String,revision:u64}
#[derive(Deserialize,Serialize)]
#[serde(tag="scope",rename_all="snake_case",deny_unknown_fields)]
enum OriginalScope {AgentPrivate,WorkspacePrivate {workspace_sha256:String}}
type OriginalMetadata=(OriginalId,OriginalScope,String,String,u64,i64);

pub(crate) fn check_original_citations(source:&Value,content:&PolicyToolMemoryContentV1) -> Result<()> {
    let memory=&source["memory"];
    let references=codec::array(&memory["citations"],32)?;
    let originals=codec::array(&source["original_citation_metadata_utf8"],32)?;
    if originals.len()!=content.bodies().len() || references.len()!=originals.len() {
        return Err("every ordered Tool body requires its own exact original citation".into());
    }
    let mut hash=Sha256::new();
    let mut ids=BTreeSet::new();
    let mut frame=|raw:&[u8]| {hash.update((raw.len() as u64).to_be_bytes());hash.update(raw);};
    frame(b"hepta.shared-replay.citations.v1");
    for ((raw,reference),body) in originals.iter().zip(references).zip(content.bodies()) {
        let raw=codec::text(raw)?;
        if raw.len()>4096 {return Err("bounded original citation metadata required".into());}
        let typed:OriginalMetadata=serde_json::from_str(raw)?;
        if serde_json::to_vec(&typed)?!=raw.as_bytes() {
            return Err("exact original unambiguous citation metadata encoding required".into());
        }
        let source_digest=typed.0.source_id.strip_prefix("source:v1:").ok_or("original source identity required")?;
        crate::cell_semantic_wire::require_digest(source_digest)?;
        if typed.0.revision!=1 || !ids.insert(typed.0.source_id) {
            return Err("distinct original immutable SourceDraft citations required".into());
        }
        let values:Value=serde_json::from_str(raw)?;
        let tuple=codec::array(&values,6)?;
        if tuple.len()!=6 {return Err("complete original six-part citation metadata required".into());}
        codec::fields(&tuple[0],"source_id revision")?;
        if tuple[0]!=*reference || tuple[1]!=memory["scope"] || tuple[2]!="file_observation"
            || tuple[3]!=body.digest().to_string() || tuple[4].as_u64()!=Some(body.original_bytes().len() as u64)
            || tuple[5].as_i64().is_none() {
            return Err("original SourceDraft citation does not match the exact ordered public member".into());
        }
        frame(raw.as_bytes());
    }
    if source["citations_sha256"]!=format!("{:x}",hash.finalize()) {
        return Err("ordered original citation metadata differs from the actual Replay commitment".into());
    }
    Ok(())
}

#[cfg(test)]
#[path="policy_tool_memory_citations_tests.rs"]
mod tests;
