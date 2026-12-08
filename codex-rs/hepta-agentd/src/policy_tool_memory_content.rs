//! Closed public-only Memory content. A batch is one atomic grant/revocation
//! unit, never a new exposure identity or evidence of historical execution.
use crate::PolicyEligibleToolExposureV2;
use crate::SemanticPredictionResultV1 as Result;
use crate::policy_tool_state_codec as codec;
use codex_hepta_types::Digest32;
use serde_json::{Value,json};
use std::collections::BTreeSet;

pub(crate) const CONTENT_PROFILE:&str="hepta.single-or-batched-tool-exposure-content.v1";
const BATCH:&str="hepta.public-tool-exposure-memory-batch.v1";
const MAX_BYTES:usize=64*1024;

#[path="policy_tool_memory_citations.rs"]
mod citations;
pub(crate) use citations::check_original_citations;

/// Private fields prevent a caller from declaring that arbitrary Memory text
/// has been checked. This is a data codec, not a current source capability.
pub(crate) struct PolicyToolMemoryContentV1 {
    bytes:Vec<u8>,bodies:Vec<PolicyEligibleToolExposureV2>,batched:bool,
}
impl PolicyToolMemoryContentV1 {
    pub(crate) fn original_bytes(&self) -> &[u8] {&self.bytes}
    pub(crate) fn bodies(&self) -> &[PolicyEligibleToolExposureV2] {&self.bodies}
    pub(crate) fn is_batch(&self) -> bool {self.batched}

    /// Order is original caller order, retained in the complete wrapper. Every
    /// body's original source/request/context identity remains inside its bytes.
    pub(crate) fn batch(bodies:&[PolicyEligibleToolExposureV2]) -> Result<Self> {
        if !(1..=32).contains(&bodies.len()) {return Err("one to thirty-two complete public bodies per batch required".into());}
        let value=json!({"schema":BATCH,"bodies":bodies.iter().map(|body|Ok(json!({
            "body_sha256":body.digest().to_string(),"body_utf8":std::str::from_utf8(body.original_bytes())?
        }))).collect::<Result<Vec<Value>>>()?});
        let raw=codec::canonical_line(&value)?;
        Self::decode(&raw,Digest32::of_bytes(&raw),true)
    }

    pub(crate) fn decode(raw:&[u8],expected:Digest32,allow_batch:bool) -> Result<Self> {
        if !(1..=MAX_BYTES).contains(&raw.len()) || Digest32::of_bytes(raw)!=expected {
            return Err("complete bounded original Memory content and digest required".into());
        }
        let value:Value=serde_json::from_slice(raw)?;
        if value["schema"]!=BATCH {
            let body=PolicyEligibleToolExposureV2::from_original_bytes(raw,expected)?;
            return Ok(Self {bytes:raw.to_vec(),bodies:vec![body],batched:false});
        }
        if !allow_batch {return Err("older Tool proposal cannot reinterpret a batch as an original single body".into());}
        codec::fields(&value,"schema bodies")?;
        if codec::canonical_line(&value)?!=raw {return Err("unambiguous canonical complete batch bytes required".into());}
        let rows=codec::array(&value["bodies"],32)?;
        if rows.is_empty() {return Err("empty Memory batch is not an exposure source".into());}
        let mut seen=BTreeSet::new();let mut bodies=Vec::with_capacity(rows.len());
        for row in rows {
            codec::fields(row,"body_sha256 body_utf8")?;
            let raw=codec::text(&row["body_utf8"])?.as_bytes();
            let digest=Digest32::of_bytes(raw);
            if codec::text(&row["body_sha256"])?!=digest.to_string() || !seen.insert(digest) {
                return Err("batch body digest differs or a complete body is duplicated".into());
            }
            // This exact parser only accepts one original V2 exposure, thereby
            // rejecting nested batches, private fields and altered body bytes.
            bodies.push(PolicyEligibleToolExposureV2::from_original_bytes(raw,digest)?);
        }
        Ok(Self {bytes:raw.to_vec(),bodies,batched:true})
    }
}

#[cfg(test)]
#[path="policy_tool_memory_content_tests.rs"]
mod tests;
