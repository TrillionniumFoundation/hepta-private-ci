//! Complete original public bodies, authored metadata counterexamples. These
//! rows are data tests, not fabricated original native signatures or grants.
use super::*;
use crate::PolicyEligibleToolExposureV2;
use codex_hepta_types::Digest32;
use serde_json::json;

fn fixture() -> Result<(PolicyToolMemoryContentV1,Value)> {
    let public:Value=serde_json::from_slice(include_bytes!("../tests/fixtures/policy_tool_exposure_v2/public-originals.json"))?;
    let bodies=public["entries"].as_array().ok_or("original public bodies")?.iter().take(2).map(|v| {
        let raw=codec::text(&v["body_utf8"])?.as_bytes();PolicyEligibleToolExposureV2::from_original_bytes(raw,Digest32::of_bytes(raw))
    }).collect::<Result<Vec<_>>>()?;
    let content=PolicyToolMemoryContentV1::batch(&bodies)?;let mut originals=Vec::new();let mut ids=Vec::new();
    for (index,body) in bodies.iter().enumerate() {
        let id=OriginalId {source_id:format!("source:v1:{}",Digest32::of_bytes(format!("authored-citation-{index}").as_bytes())),revision:1};
        ids.push(serde_json::to_value(&id)?);
        originals.push(serde_json::to_string(&(id,OriginalScope::AgentPrivate,"file_observation",body.digest().to_string(),body.original_bytes().len() as u64,0i64))?);
    }
    let mut source=json!({"memory":{"scope":{"scope":"agent_private"},"citations":ids},"original_citation_metadata_utf8":originals});
    rehash(&mut source)?;Ok((content,source))
}
fn rehash(source:&mut Value) -> Result<()> {
    let mut hash=Sha256::new();let mut frame=|raw:&[u8]| {hash.update((raw.len() as u64).to_be_bytes());hash.update(raw);};
    frame(b"hepta.shared-replay.citations.v1");
    for raw in source["original_citation_metadata_utf8"].as_array().ok_or("authored metadata")? {frame(codec::text(raw)?.as_bytes());}
    source["citations_sha256"]=json!(format!("{:x}",hash.finalize()));Ok(())
}

#[test]
fn exact_ordered_metadata_requires_each_full_body_and_original_citation_commitment() -> Result<()> {
    let (content,source)=fixture()?;check_original_citations(&source,&content)?;
    let mut reordered=source.clone();reordered["original_citation_metadata_utf8"].as_array_mut().unwrap().swap(0,1);
    rehash(&mut reordered)?;assert!(check_original_citations(&reordered,&content).is_err());
    let mut absent=source.clone();absent["memory"]["citations"].as_array_mut().unwrap().pop();
    assert!(check_original_citations(&absent,&content).is_err());
    let mut forged=source;forged["citations_sha256"]=json!("0".repeat(64));
    assert!(check_original_citations(&forged,&content).is_err());Ok(())
}

#[test]
fn rehashed_metadata_cannot_replace_member_hash_length_kind_scope_or_citation_identity() -> Result<()> {
    let (content,source)=fixture()?;
    for (index,replacement) in [(0,json!({"source_id":format!("source:v1:{}","a".repeat(64)),"revision":1})),
        (1,json!({"scope":"workspace_private","workspace_sha256":"b".repeat(64)})),
        (2,json!("assistant_conclusion")),(3,json!("c".repeat(64))),(4,json!(0))] {
        let mut mutated=source.clone();let mut tuple:Value=serde_json::from_str(codec::text(&mutated["original_citation_metadata_utf8"][0])?)?;
        tuple[index]=replacement;mutated["original_citation_metadata_utf8"][0]=json!(serde_json::to_string(&tuple)?);
        rehash(&mut mutated)?;assert!(check_original_citations(&mutated,&content).is_err(),"metadata field {index}");
    }
    Ok(())
}
