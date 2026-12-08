//! Exact content recovery from the full source stored by the native owner.
//! No signature, CURRENT, Replay, fitting or adoption permission is inferred.
use super::*;

impl FrozenSoftwareFeaturesV1 {
    pub(crate) fn from_original_source(source:&[u8],basis:&FrozenSoftwareFeatureBasisV1) -> Result<Self> {
        if source.len()>1024*1024 { return Err("original frozen feature source exceeds bound".into()); }
        let mut cursor=source.strip_prefix(b"hepta.agentd.complete-frozen-software-feature-source.v1")
            .ok_or("original feature-only source profile required; legacy predictions are distinct")?;
        let mut frames=Vec::new();
        for _ in 0..7 {
            let length=usize::try_from(u64::from_le_bytes(cursor.get(..8).ok_or("original feature frame header missing")?.try_into()?))?;
            cursor=&cursor[8..];
            frames.push(cursor.get(..length).ok_or("original feature frame incomplete")?);cursor=&cursor[length..];
        }
        if !cursor.is_empty() || frames[0]!=basis.original_bytes() || frames[6].len()!=16 {
            return Err("original full feature basis, framing or elapsed cost differs".into());
        }
        let request:SoftwareInferenceRequestV1=serde_json::from_slice(frames[1])?;
        let plan:Value=serde_json::from_slice(frames[4])?;
        let assets_digest=require_digest(plan["assets_sha256"].as_str().ok_or("original assets commitment absent")?)?;
        let value=Self::from_completed_process(request,basis.clone(),FrozenFeatureProcessSourceV1 {
            response:frames[2],operations:frames[3],plan:frames[4],implementation_manifest:frames[5],assets_digest,
            process_elapsed_nanos:u128::from_le_bytes(frames[6].try_into()?),
        })?;
        if value.source_bytes()!=source {return Err("original complete feature source did not reproduce byte for byte".into());}
        Ok(value)
    }
}
