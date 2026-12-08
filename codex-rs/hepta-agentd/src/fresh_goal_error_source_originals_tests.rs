//! Descriptive archive parser fixtures only. The explicit synthetic signature
//! below cannot pass the actual owner recovery verifier or confer any grant.
use super::*;
use pretty_assertions::assert_eq;

fn fixture() -> Result<BTreeMap<String,Vec<u8>>> {
    let payload=serde_json::to_vec(&serde_json::json!({"fixture":"authored unadmitted parser bytes"}))?;
    let digest=Digest32::of_bytes(&payload).to_string();let id="source-session:parser-only";
    let sign=serde_json::json!({"schema":"hepta.readout-source-session.signature-return.v2","session_id":id,
        "evidence_id":"unadmitted-synthetic-signature","principal_id":"unadmitted-evaluator","role":"Evaluator",
        "trust_digest":digest,"scope_digest":digest,"objective_digest":digest,"authority_epoch":1,
        "issued_at_original_unix_ms":1,"expires_at_original_unix_ms":1000,"payload_digest":digest,"signature":vec![7;64],
        "current_error":null,"preparation_elapsed_nanos":1});
    let grant=serde_json::json!({"operation_sha256":digest,"dispatch":"SUBMITTED","original_return":{"fixture":"not an actual grant"},
        "return_error":null,"cut_completion_error":null,"authority_postcheck_error":null,"elapsed_nanos":1});
    let terminal=serde_json::json!({"schema":"hepta.readout-source-session.original-return.v2","session_id":id,
        "original_evidence_id":"unadmitted-synthetic-signature","signed_intent_sha256":digest,"original_signature":vec![7;64],
        "original_model_sha256":digest,"original_native_dataset_sha256":digest,"grant_returns":[{"returned":grant,"archive_error":null}],
        "completed_grants":1,"expected_grants":1,"batch_error":null,"elapsed_nanos":1,
        "scope":"new bounded Replay only; every use rechecks current owners","training_steps":0,"selection":false,"adoption":"NO_ADOPTION"});
    Ok(BTreeMap::from([
        ("PREPARED.json".into(),payload),
        ("REQUESTED.json".into(),serde_json::to_vec(&serde_json::json!({"schema":"hepta.readout-source-session-reservation.v2",
            "session_id":id,"initial_parent_observation":{"fixture":"no actual parent"},"status":"PENDING; existing session is never silently reissued"}))?),
        ("SIGNED-RETURN.json".into(),serde_json::to_vec(&sign)?),
        ("GRANT-00.json".into(),serde_json::to_vec(&grant)?),
        ("ORIGINAL-RETURN.json".into(),serde_json::to_vec(&terminal)?),
    ]))
}
fn read(raw:&BTreeMap<String,Vec<u8>>) -> Result<SourceSessionOriginalsV2> {
    let pins=ReadoutSourceSessionRecoveryPinsV2 {session_id:StableId::new("source-session:parser-only")?,
        signed_intent_sha256:Digest32::of_bytes(raw.get("PREPARED.json").ok_or("test prepared absent")?),
        original_return_sha256:Digest32::of_bytes(raw.get("ORIGINAL-RETURN.json").ok_or("test terminal absent")?)};
    SourceSessionOriginalsV2::read_with(&pins,|name,_|raw.get(name).cloned().ok_or_else(||"original record missing".into()))
}

#[test]
fn complete_descriptive_originals_keep_bytes_and_reject_missing_or_rehashed_failed_grant() -> Result<()> {
    let raw=fixture()?;let decoded=read(&raw)?;
    assert_eq!(decoded.raw,raw);
    let mut missing=raw.clone();missing.remove("GRANT-00.json");
    assert_eq!(read(&missing).err().ok_or("missing original accepted")?.to_string(),"original record missing");
    for field in ["return_error","cut_completion_error","authority_postcheck_error"] {
        let mut changed=raw.clone();let mut grant:Value=serde_json::from_slice(&changed["GRANT-00.json"])?;
        grant[field]=serde_json::json!("actual failure must remain unavailable");
        changed.insert("GRANT-00.json".into(),serde_json::to_vec(&grant)?);
        let mut terminal:Value=serde_json::from_slice(&changed["ORIGINAL-RETURN.json"])?;
        terminal["grant_returns"][0]["returned"]=grant;
        changed.insert("ORIGINAL-RETURN.json".into(),serde_json::to_vec(&terminal)?);
        // read() deliberately recomputes every descriptive outer pin.
        assert_eq!(read(&changed).err().ok_or("rehashed failure accepted")?.to_string(),
            "actual original grant or its cut/authority/archive completion is unavailable");
    }Ok(())
}

#[test]
fn rehashed_signature_link_and_duplicate_json_cannot_change_original_session() -> Result<()> {
    let raw=fixture()?;let mut changed=raw.clone();
    let mut terminal:Value=serde_json::from_slice(&changed["ORIGINAL-RETURN.json"])?;
    terminal["original_signature"][0]=serde_json::json!(8);
    changed.insert("ORIGINAL-RETURN.json".into(),serde_json::to_vec(&terminal)?);
    assert_eq!(read(&changed).err().ok_or("different original signature accepted")?.to_string(),
        "original signature and complete batch return do not join");
    let mut duplicate=raw;duplicate.insert("PREPARED.json".into(),br#"{"fixture":"first","fixture":"second"}"#.to_vec());
    assert_eq!(read(&duplicate).err().ok_or("ambiguous original JSON accepted")?.to_string(),
        "original native session JSON is not exact compact roundtrip; duplicate/ambiguous fields refused");
    Ok(())
}
