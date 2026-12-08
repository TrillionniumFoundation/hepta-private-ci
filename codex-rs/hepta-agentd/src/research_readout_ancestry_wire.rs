//! Full original readout manifest wire, never a CURRENT or use capability.
use super::*;

#[derive(Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
struct Chain {schema:String,nodes:Vec<Node>}
#[derive(Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
struct Node {manifest_utf8:String,manifest_sha256:String,full_manifest_digest:String}

pub(crate) fn encode_readout_manifest_chain_v1(nodes:&[ValidatedArtifactManifestV2]) -> Result<Vec<u8>> {
    if !(2..=33).contains(&nodes.len()) {return Err("bounded full readout ancestor chain required".into());}
    let nodes=nodes.iter().map(|node| -> Result<Node> {
        if validate_artifact_manifest_v2(node.manifest.clone(),node.manifest.created_at)?!=*node {return Err("full original readout manifest digest differs".into());}
        let bytes=manifest::encode(&node.manifest)?;
        Ok(Node {manifest_sha256:Digest32::of_bytes(&bytes).to_string(),manifest_utf8:String::from_utf8(bytes)?,full_manifest_digest:node.manifest_digest.to_string()})
    }).collect::<Result<Vec<_>>>()?;
    Ok(serde_json::to_vec(&Chain {schema:"hepta.readout.full-original-manifest-chain.v1".into(),nodes})?)
}
pub(crate) fn decode_readout_manifest_chain_v1(bytes:&[u8]) -> Result<Vec<ValidatedArtifactManifestV2>> {
    if bytes.len()>4*1024*1024 {return Err("bounded original readout ancestry bytes required".into());}
    let chain:Chain=serde_json::from_slice(bytes)?;
    if chain.schema!="hepta.readout.full-original-manifest-chain.v1" || !(2..=33).contains(&chain.nodes.len())
        || serde_json::to_vec(&chain)?!=bytes {return Err("exact complete original readout chain wire required".into());}
    let nodes=chain.nodes.iter().map(|original| -> Result<_> {
        let raw=original.manifest_utf8.as_bytes();let v:serde_json::Value=serde_json::from_slice(raw)?;
        let created=v["created_at"].as_u64().ok_or("original manifest time absent")?;
        let node=manifest::decode(raw,created)?;
        if original.manifest_sha256!=Digest32::of_bytes(raw).to_string() || original.full_manifest_digest!=node.manifest_digest.to_string() {
            return Err("complete original manifest bytes or semantic digest differ".into());
        }Ok(node)
    }).collect::<Result<Vec<_>>>()?;
    if encode_readout_manifest_chain_v1(&nodes)?!=bytes {return Err("original manifest chain canonical bytes differ".into());}Ok(nodes)
}
