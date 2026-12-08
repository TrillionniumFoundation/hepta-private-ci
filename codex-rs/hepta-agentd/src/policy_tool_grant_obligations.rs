//! Closed exact-grant persistence for explicitly batch-born Tool lineages.
//! No grant renewal, repacking of legacy parents, or body-equality authority.
use crate::SemanticPredictionResultV1 as Result;
use crate::policy_tool_state_history::ToolOriginalGrantCutV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use serde_json::Value;
use std::collections::BTreeSet;

pub(super) enum ToolGrantObligationsV1 {
    AuthoredRoot,ManifestOnly,Complete {rows:BTreeSet<Vec<u8>>,batched:bool},
}
impl ToolGrantObligationsV1 {
    pub(super) fn unbound(generations:usize) -> Self {
        if generations==1 {Self::AuthoredRoot} else {Self::ManifestOnly}
    }
    pub(super) fn from_complete(nodes:&[ValidatedArtifactManifestV2],cuts:&[ToolOriginalGrantCutV1],scope:&str) -> Result<Self> {
        if nodes.is_empty() || cuts.len()!=nodes.len()-1 {return Err("one original grant cut per complete derived Tool generation required".into());}
        let mut result=Self::AuthoredRoot;
        for (index,(pair,cut)) in nodes.windows(2).zip(cuts).enumerate() {
            cut.require_complete_node(&pair[0],&pair[1],&super::manifest_descriptor(scope,&nodes[..index+1])?)?;
            let (sources,batched)=cut.sources();result=result.advance(sources,batched)?;
        }Ok(result)
    }
    fn advance(self,sources:&[Value],batched:bool) -> Result<Self> {
        let rows=exact_rows(sources)?;
        match self {
            Self::AuthoredRoot=>Ok(Self::Complete {rows,batched}),
            Self::Complete {rows:prior,batched:previous} if previous==batched=>{
                if !prior.is_subset(&rows) {return Err("derived Tool update omitted or replaced an inherited original grant".into());}
                Ok(Self::Complete {rows,batched})
            }
            _=>Err("legacy source reauthorization or batch-to-single conversion has no supported Tool grant contract".into()),
        }
    }
    pub(super) fn require_current_rows(&self,current:&[Value],batched:bool) -> Result<()> {
        match self {
            Self::AuthoredRoot=>Ok(()),
            Self::Complete {rows,batched:previous}=>{
                if *previous!=batched || !rows.is_subset(&exact_rows(current)?) {
                    return Err("current Tool Memory cut omits an exact inherited grant or its complete source identity".into());
                }Ok(())
            }
            Self::ManifestOnly=>Err("derived Tool use requires complete original source/grant ancestry".into()),
        }
    }
    /// Exact historical lookup pins only. No current-use value is constructed.
    pub(super) fn original_rows(&self) -> Result<(Vec<Value>,bool)> {
        match self {
            Self::Complete {rows,batched}=>Ok((rows.iter().map(|raw|serde_json::from_slice(raw))
                .collect::<std::result::Result<Vec<_>,_>>()?,*batched)),
            Self::AuthoredRoot|Self::ManifestOnly=>Err("complete derived Tool original grant history required for cold source lookup".into()),
        }
    }
}
fn exact_rows(rows:&[Value]) -> Result<BTreeSet<Vec<u8>>> {
    if !(1..=16).contains(&rows.len()) {return Err("one to sixteen exact original Replay grant rows required".into());}
    let values=rows.iter().map(serde_json::to_vec).collect::<std::result::Result<BTreeSet<_>,_>>()?;
    if values.len()!=rows.len() {return Err("duplicate grant rows cannot create source obligations".into());}Ok(values)
}

#[cfg(test)]
#[path="policy_tool_grant_obligations_tests.rs"]
mod tests;
