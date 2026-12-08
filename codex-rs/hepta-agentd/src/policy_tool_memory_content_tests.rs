//! Original public bytes and deliberate read-only data mutations. No owner,
//! signer, child, tool, historical operation or scientific sample is executed.
use super::*;
use pretty_assertions::assert_eq;

const PUBLIC:&[u8]=include_bytes!("../tests/fixtures/policy_tool_exposure_v2/public-originals.json");
fn originals() -> Result<Vec<PolicyEligibleToolExposureV2>> {
    let value:Value=serde_json::from_slice(PUBLIC)?;
    value["entries"].as_array().ok_or("full original public entries")?.iter().map(|entry| {
        let raw=codec::text(&entry["body_utf8"])?.as_bytes();
        PolicyEligibleToolExposureV2::from_original_bytes(raw,Digest32::of_bytes(raw))
    }).collect()
}
fn decode(raw:&[u8]) -> Result<PolicyToolMemoryContentV1> {
    PolicyToolMemoryContentV1::decode(raw,Digest32::of_bytes(raw),true)
}

#[test]
fn fourteen_original_identities_and_order_survive_one_explicit_public_memory_body() -> Result<()> {
    let bodies=originals()?;assert_eq!(bodies.len(),14);
    let batch=PolicyToolMemoryContentV1::batch(&bodies)?;assert!(batch.is_batch());
    assert!(batch.original_bytes().len()<=64*1024);
    for (original,restored) in bodies.iter().zip(batch.bodies()) {
        assert_eq!(restored.original_bytes(),original.original_bytes());
        assert_eq!((restored.digest(),restored.source_id(),restored.request_id()),
            (original.digest(),original.source_id(),original.request_id()));
        let single=PolicyToolMemoryContentV1::decode(original.original_bytes(),original.digest(),false)?;
        assert!(!single.is_batch());assert_eq!(single.original_bytes(),original.original_bytes());
    }
    let original_rows=bodies.iter().map(|body|body.original_bytes().to_vec()).collect::<Vec<_>>();
    let restored_rows=batch.bodies().iter().map(|body|body.original_bytes().to_vec()).collect::<Vec<_>>();
    assert_eq!(super::super::public_material(&original_rows,&[])?,super::super::public_material(&restored_rows,&[])?);
    assert!(PolicyToolMemoryContentV1::decode(batch.original_bytes(),Digest32::of_bytes(batch.original_bytes()),false).is_err());
    Ok(())
}

#[test]
fn duplicate_nested_empty_oversized_and_ambiguous_batches_are_rejected() -> Result<()> {
    let bodies=originals()?;let batch=PolicyToolMemoryContentV1::batch(&bodies[..2])?;
    let original:Value=serde_json::from_slice(batch.original_bytes())?;
    let mut duplicate=original.clone();let repeated=duplicate["bodies"][0].clone();
    duplicate["bodies"].as_array_mut().unwrap().push(repeated);
    assert!(decode(&codec::canonical_line(&duplicate)?).is_err());
    let mut nested=original.clone();nested["bodies"][0]=json!({"body_utf8":std::str::from_utf8(batch.original_bytes())?,
        "body_sha256":Digest32::of_bytes(batch.original_bytes()).to_string()});
    assert!(decode(&codec::canonical_line(&nested)?).is_err());
    for rows in [json!([]),json!(vec![original["bodies"][0].clone();33])] {
        assert!(decode(&codec::canonical_line(&json!({"schema":BATCH,"bodies":rows}))?).is_err());
    }
    assert!(decode(&vec![b' ';64*1024+1]).is_err());
    let ambiguous=format!("{{\"schema\":\"{BATCH}\",\"schema\":\"{BATCH}\",\"bodies\":{}}}\n",original["bodies"]);
    assert!(decode(ambiguous.as_bytes()).is_err());
    let mut private=original.clone();private["owner_commitment"]=json!("private owner bytes");
    assert!(decode(&codec::canonical_line(&private)?).is_err());
    let mut changed=original;changed["bodies"][0]["body_sha256"]=json!("f".repeat(64));
    assert!(decode(&codec::canonical_line(&changed)?).is_err());
    Ok(())
}

#[test]
fn unknown_and_conflicting_source_variants_are_retained_without_coalescing_identity() -> Result<()> {
    let mut bodies=originals()?;let mut altered:Value=serde_json::from_slice(bodies[0].original_bytes())?;
    altered["observation"]["outcome"]["staged_value"]=json!(999);
    let raw=codec::canonical_line(&altered)?;
    bodies.push(PolicyEligibleToolExposureV2::from_original_bytes(&raw,Digest32::of_bytes(&raw))?);
    altered["observation"]=json!({"outcome":{"reason":"process_failure","status":"UNKNOWN"},"resolution":"unresolved"});
    let raw=codec::canonical_line(&altered)?;
    bodies.push(PolicyEligibleToolExposureV2::from_original_bytes(&raw,Digest32::of_bytes(&raw))?);
    let batch=PolicyToolMemoryContentV1::batch(&bodies)?;
    assert_eq!(batch.bodies().len(),16);
    assert_eq!(batch.bodies()[0].source_id(),batch.bodies()[14].source_id());
    assert_eq!(batch.bodies()[0].source_id(),batch.bodies()[15].source_id());
    assert_ne!(batch.bodies()[0].digest(),batch.bodies()[14].digest());
    assert!(matches!(batch.bodies()[15].observation(),crate::PolicyToolObservationV2::Unknown {..}));
    Ok(())
}
