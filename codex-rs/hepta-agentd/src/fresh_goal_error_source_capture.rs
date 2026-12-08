//! Full immutable originals from an already owner-issued session. These bytes
//! are provenance for a new attempt, never a serialized current permission.
use super::*;
use super::source_originals::SourceSessionOriginalsV2;
use crate::registered_software_outcome::fresh::IssuedReadoutSourceSessionV2;
use std::collections::BTreeMap;

impl IssuedReadoutSourceSessionV2<'_, '_> {
    pub(crate) fn capture_originals(&self) -> Result<BTreeMap<String,Vec<u8>>> {
        self.session.check_current()?;
        let prepared=&self.session.prepared;
        let terminal=prepared.journal.read_original("ORIGINAL-RETURN.json",1024*1024)?;
        let pins=ReadoutSourceSessionRecoveryPinsV2 {session_id:prepared.session.clone(),
            signed_intent_sha256:Digest32::of_bytes(prepared.payload()),original_return_sha256:Digest32::of_bytes(&terminal)};
        // These internally computed hashes do not authenticate a new session.
        // This method already requires the opaque actual-issued object, and
        // compares the complete readback to its original signature and uses.
        let originals=SourceSessionOriginalsV2::read(&prepared.journal,&pins)?;
        let signed=originals.signature.original(&prepared.session,prepared.payload())?;
        if signed.signing_bytes()!=self.session.original.signing_bytes() || signed.signature!=self.session.original.signature
            || originals.raw["PREPARED.json"]!=prepared.payload() || originals.raw["ORIGINAL-RETURN.json"]!=terminal
            || originals.grants.len()!=self.uses.len() || self.uses.len()!=prepared.requests.len()
            || originals.terminal["original_model_sha256"]!=prepared.provenance.model.to_string()
            || originals.terminal["original_native_dataset_sha256"]!=prepared.provenance.freeze.receipt().snapshot.dataset_digest.to_string() {
            return Err("complete session originals differ from this actual issued source use".into());
        }
        for (index,(returned,usage)) in originals.grants.iter().zip(&self.uses).enumerate() {
            let expected=serde_json::json!({"policy_id":usage.policy_id().as_str(),"policy_revision":usage.policy_revision(),
                "owner":usage.owner_id().as_str(),"consumer":usage.consumer().agent_id().as_str(),"workspace":usage.consumer().workspace_sha256().as_str(),
                "expires_at_unix_seconds":usage.expires_at_unix_seconds(),"memory":usage.memory()});
            if returned["operation_sha256"]!=successor_operation(prepared.payload(),&self.session.original,index)?.as_str()
                || returned["original_return"]!=expected {
                return Err("original policy return differs from the actual issued session".into());
            }
        }
        let mut raw=originals.raw;
        match originals.prepared["schema"].as_str() {
            Some("hepta.fresh-readout.Replay-successor-intent.v2")=>{},
            Some("hepta.fresh-readout.Replay-successor-intent.v3")=> {
                let entries=originals.prepared["predecessor_complete_originals"].as_array().ok_or("complete predecessor originals absent")?;
                if !(5..=20).contains(&entries.len()) {return Err("bounded exact predecessor originals required".into());}
                for entry in entries {
                    super::source_originals::exact_keys(entry,&["name","bytes","sha256"])?;
                    let name=format!("PREDECESSOR-{}",entry["name"].as_str().ok_or("predecessor file name absent")?);
                    let bytes=prepared.journal.read_original(&name,1024*1024)?;
                    if entry["bytes"].as_u64()!=Some(bytes.len() as u64) || entry["sha256"]!=Digest32::of_bytes(&bytes).to_string()
                        || raw.insert(name,bytes).is_some() {return Err("complete original predecessor bytes differ or repeat".into());}
                }
            }
            _=>return Err("unsupported actual-issued source-session intent profile".into()),
        }
        if raw.values().map(Vec::len).sum::<usize>()>16*1024*1024 {return Err("complete session provenance exceeds bound".into());}
        self.session.check_current()?;Ok(raw)
    }
}
