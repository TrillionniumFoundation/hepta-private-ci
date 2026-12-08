//! Complete historical state-byte links, never restored live authority.
//! Caller-owned bytes/committed hashes cannot create a Dataset or native grant.
use crate::SemanticPredictionResultV1 as Result;
use crate::event_memory_process::CapturedEventMemoryUpdateV1;
use crate::learning_process_profile::LearningProcessProfileV1;
use crate::policy_tool_state_codec::{self as codec,PolicyToolStateIdentityV1};
use crate::policy_tool_state_completed::result_data;
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use crate::source_memory_raw::RawObject;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::{VerifiedUseAuthorityRefV1,VerifiedUseBoundaryV1,VerifiedUseTokenWitnessV1};
use codex_hepta_types::Digest32;
use serde_json::{Value,json};
use std::collections::{BTreeMap,BTreeSet};

#[path="policy_tool_original_grant_cut.rs"]
mod original_grants;
pub(crate) use original_grants::ToolOriginalGrantCutV1;

/// Historical content only. Actual publication must supply typed material and
/// current independent owners; cold use must also load every real pinned parent.
pub(crate) struct OriginalToolStateTransitionV1 {
    proof:Vec<u8>,prior:Vec<u8>,payload:Vec<u8>,dataset:Digest32,prior_pin:Value,prior_lineage:Option<String>,
    original_sources:Vec<Value>,batched:bool,
}
impl OriginalToolStateTransitionV1 {
    pub(crate) fn original_proof(&self) -> &[u8] {&self.proof}
    pub(crate) fn prior_payload(&self) -> &[u8] {&self.prior}
    pub(crate) fn payload(&self) -> &[u8] {&self.payload}
    pub(crate) fn dataset_digest(&self) -> Digest32 {self.dataset}
    pub(crate) fn prior_pin(&self) -> &Value {&self.prior_pin}
    pub(crate) fn into_original_grant_cut(self) -> Result<ToolOriginalGrantCutV1> {
        let prior=self.prior_spec()?.manifest;
        let lineage=self.prior_lineage.ok_or("original source obligations require the original complete predecessor descriptor")?;
        Ok(ToolOriginalGrantCutV1::from_decoded(&self.proof,self.dataset,&self.prior,&self.payload,prior,self.original_sources,self.batched,lineage.into_bytes()))
    }
    pub(crate) fn require_complete_prior_lineage(&self,lineage:&crate::policy_tool_artifact_lineage::ToolArtifactLineageV1) -> Result<()> {
        if self.prior_lineage.as_deref().map(str::as_bytes)!=Some(lineage.descriptor_bytes()) {
            return Err("ordinary Tool continuation requires its exact complete original V2 ancestor descriptor".into());
        }Ok(())
    }
    /// Descriptive historical pin only. The real current owner must verify its
    /// complete stored snapshot and prefix before it can be used for cold join.
    pub(crate) fn prior_spec(&self) -> Result<codex_hepta_learning_artifacts::PinnedCandidateSpec> {
        use codex_hepta_learning_artifacts::{ArtifactKind,ArtifactManifest,PinnedCandidateSpec,RegistrySnapshotReceipt};
        use codex_hepta_types::{Generation,StableId};
        codec::fields(&self.prior_pin,"manifest registry")?;
        let m=&self.prior_pin["manifest"];let r=&self.prior_pin["registry"];
        codec::fields(m,"artifact_id compatibility_digest content_digest encoded_size_bytes generation kind objective_digest predecessor_id producer_id support_digest")?;
        codec::fields(r,"binding encoded_bytes file_digest head_digest records")?;
        if m["kind"]!="policy" {return Err("original Tool prior must remain a Policy".into());}
        let predecessor_id=if m["predecessor_id"].is_null() {None} else {Some(StableId::new(codec::text(&m["predecessor_id"])?)?)};
        Ok(PinnedCandidateSpec {registry_receipt:RegistrySnapshotReceipt {binding:codec::text(&r["binding"])?.parse()?,
            head_digest:codec::text(&r["head_digest"])?.parse()?,file_digest:codec::text(&r["file_digest"])?.parse()?,
            records:usize::try_from(codec::count(&r["records"])?)?,encoded_bytes:usize::try_from(codec::count(&r["encoded_bytes"])?)?},
            manifest:ArtifactManifest {artifact_id:StableId::new(codec::text(&m["artifact_id"])?)?,kind:ArtifactKind::Policy,
                generation:Generation::new(codec::count(&m["generation"])?)?,predecessor_id,
                content_digest:codec::text(&m["content_digest"])?.parse()?,objective_digest:codec::text(&m["objective_digest"])?.parse()?,
                support_digest:codec::text(&m["support_digest"])?.parse()?,producer_id:StableId::new(codec::text(&m["producer_id"])?)?,
                compatibility_digest:codec::text(&m["compatibility_digest"])?.parse()?,encoded_size_bytes:codec::count(&m["encoded_size_bytes"])?}})
    }

    pub(crate) fn decode(proof:&[u8],committed_proof:Digest32,prior:&[u8],payload:&[u8],
        config:&PolicyToolStateProcessConfigV1,identity:&PolicyToolStateIdentityV1) -> Result<Self> {
        if !(1..=64*1024*1024).contains(&proof.len()) || Digest32::of_bytes(proof)!=committed_proof {
            return Err("complete original proof differs from the committed Artifact lineage digest".into());
        }
        let raw=RawObject::parse(proof)?;
        raw.fields("schema profile original_dataset_utf8 original_request_utf8 original_preparation_utf8 original_terminal_utf8 original_stdout_utf8 original_stderr_bytes original_model_admitted_utf8 actual_model_lease original_capture prior_artifact_sha256 result_artifact_sha256 historical_tool_execution_custody native_dataset_v3 independent_goal_error_labels independent_science_n adoption_status")?;
        if raw.text("schema")?!="hepta.actual-tool-state-update-original-proof.v1" || raw.text("profile")?!="hepta.native-conditional-tool-state-artifact.v1"
            || raw.text("adoption_status")?!="NO_ADOPTION" {return Err("registered historical Tool proof required".into());}
        for name in ["historical_tool_execution_custody","native_dataset_v3"] {raw.require_literal(name,"false")?;}
        for name in ["independent_goal_error_labels","independent_science_n"] {raw.require_literal(name,"0")?;}
        let value:Value=serde_json::from_slice(proof)?;
        if serde_json::to_vec(&value)?!=proof {return Err("complete canonical original proof required".into());}
        let original=CapturedEventMemoryUpdateV1 {request:raw.text("original_request_utf8")?.into_bytes(),
            stdout:raw.text("original_stdout_utf8")?.into_bytes(),stderr:serde_json::from_str(raw.raw("original_stderr_bytes")?)?,
            terminal:raw.text("original_terminal_utf8")?.into_bytes(),preparation:raw.text("original_preparation_utf8")?.into_bytes()};
        let terminal=original.check_transport_profile(config.common(),LearningProcessProfileV1::ToolState)?;
        let request:Value=serde_json::from_slice(&original.request)?;
        if request["expected_identity"]!=*identity.value() || request["mode"]=="restore"
            || codec::canonical_line(&request["prior_artifact"])?!=prior || prior==payload
            || raw.digest("prior_artifact_sha256")?!=Digest32::of_bytes(prior)
            || raw.digest("result_artifact_sha256")?!=Digest32::of_bytes(payload)
            || terminal.exit_code!=Some(0) || terminal.signal.is_some() || terminal.refusal.is_some()
            || terminal.input_bytes_sent!=original.request.len() as u64+65 {
            return Err("new successful complete state transition and exact numerical predecessor required".into());
        }
        let completed=result_data(&original.request,&original.stdout)?;
        if completed.artifact()!=payload {return Err("original child output differs from the complete published payload".into());}
        let response:RawObject=serde_json::from_slice(&original.stdout)?;
        let wall:f64=serde_json::from_str(response.raw("wall_seconds")?)?;
        if wall>terminal.process_elapsed_nanos as f64/1e9+1e-6 {return Err("original partial wall timer exceeds its transport".into());}
        let descriptor=raw.text("original_dataset_utf8")?;
        let dataset=Digest32::of_bytes(descriptor.as_bytes());
        let proposal=check_descriptor(&descriptor,&request,prior,identity)?;
        let capture:RawObject=serde_json::from_str(raw.raw("original_capture")?)?;
        capture.fields("schema dataset_sha256 request_sha256 process_sha256 capture_error actual_elapsed_nanos scope_cost postchecks independent_goal_error_labels independent_science_n adoption retry_authorized")?;
        capture.require_literal("capture_error","null")?;capture.require_literal("retry_authorized","false")?;
        for name in ["independent_goal_error_labels","independent_science_n"] {capture.require_literal(name,"0")?;}
        if capture.text("schema")?!="hepta.captured-tool-state-model-update.v1" || capture.text("adoption")?!="NO_ADOPTION"
            || capture.digest("dataset_sha256")?!=dataset || capture.digest("request_sha256")?!=completed.request_digest()
            || capture.digest("process_sha256")?!=crate::policy_tool_state_update::original_bytes_digest(&original)
            || u128::from(capture.count("actual_elapsed_nanos")?)<terminal.process_elapsed_nanos {
            return Err("original native capture differs from complete process and Dataset bytes".into());
        }
        let checks:RawObject=serde_json::from_str(capture.raw("postchecks")?)?;
        checks.fields("model roles dataset artifact memory")?;
        for name in ["model","roles","dataset","artifact","memory"] {
            let check:RawObject=serde_json::from_str(checks.raw(name)?)?;check.fields("status")?;
            if check.text("status")?!="PASSED" {return Err("failed historical postcheck cannot become a candidate".into());}
        }
        let lease:AuthorityLease=serde_json::from_str(raw.raw("actual_model_lease")?)?;lease.validate()?;
        let admission:RawObject=serde_json::from_str(&raw.text("original_model_admitted_utf8")?)?;
        admission.fields("schema request_sha256 dataset_sha256 model_lease_sha256 verified_dispatch_witness unknown_until_original_terminal adoption_status")?;
        admission.require_literal("unknown_until_original_terminal","true")?;
        let scope=Digest32::of_bytes(&serde_json::to_vec(&json!(["hepta.conditional-tool-state-model-update-scope.v1",identity.parameter_scope(),dataset.to_string()]))?);
        let owners=codec::array(&proposal["sources"],256)?.iter().map(|v|Ok(codec::text(&v["owner"])?.to_owned())).collect::<Result<BTreeSet<_>>>()?;
        if owners!=BTreeSet::from([lease.binding.principal_id.clone()]) || lease.revision!=1
            || lease.binding.operation_class!="cell.conditional-tool-state.update.v1" || lease.binding.destination_id!="hepta.agentd.conditional-tool-state-research-candidate.v1"
            || lease.binding.payload_sha256!=completed.request_digest().into_array() || lease.binding.scope_sha256!=scope.into_array()
            || admission.text("schema")?!="hepta.conditional-tool-state-update-admitted.v1" || admission.text("adoption_status")?!="NO_ADOPTION"
            || admission.digest("request_sha256")?!=completed.request_digest() || admission.digest("dataset_sha256")?!=dataset
            || admission.digest("model_lease_sha256")?!=Digest32::of_bytes(&serde_json::to_vec(&lease)?) {
            return Err("historical ModelUpdate body does not bind this exact state transition".into());
        }
        let witness:VerifiedUseTokenWitnessV1=serde_json::from_str(admission.raw("verified_dispatch_witness")?)?;witness.validate()?;
        let mut binding_bytes=b"hepta.kernel.authority.verified-use-binding.authority-lease.v1\0".to_vec();
        binding_bytes.extend_from_slice(&serde_json::to_vec(&lease.binding)?);
        let reference=match &witness.authority_ref {VerifiedUseAuthorityRefV1::AuthorityLease(v)=>v,VerifiedUseAuthorityRefV1::FinalUse(_)=>return Err("original ModelUpdate lease witness required".into())};
        if witness.boundary!=VerifiedUseBoundaryV1::DispatchEntry || witness.authority_epoch!=lease.authority_epoch
            || witness.verified_at_unix_ms<lease.issued_at_unix_ms || witness.verified_at_unix_ms>=lease.expires_at_unix_ms
            || reference.lease_id!=lease.lease_id || reference.lease_revision!=lease.revision
            || reference.binding_sha256!=Digest32::of_bytes(&binding_bytes).into_array() {
            return Err("historical dispatch witness differs from its complete original lease".into());
        }
        let prior_lineage=proposal.get("complete_artifact_lineage_utf8").map(codec::text).transpose()?.map(str::to_owned);
        let original_sources=codec::array(&proposal["sources"],16)?.to_vec();
        let batched=proposal["schema"]=="hepta.conditional-tool-state-dataset-proposal.v3";
        let result=Self {proof:proof.to_vec(),prior:prior.to_vec(),payload:payload.to_vec(),dataset,prior_pin:proposal["immutable_artifact_pin"].clone(),prior_lineage,original_sources,batched};
        result.prior_spec()?;Ok(result)
    }
}

fn check_descriptor(raw:&str,request:&Value,prior:&[u8],identity:&PolicyToolStateIdentityV1) -> Result<Value> {
    if raw.len()>32*1024*1024 {return Err("bounded complete Tool descriptor required".into());}
    let d:Value=serde_json::from_str(raw)?;
    codec::fields(&d,"schema target parameter_scope complete_identity complete_proposal_utf8 observation_payload_utf8 original_observation freeze_payload_utf8 original_evaluator source_origin native_execution_custody native_dataset_v3 independent_goal_error_labels independent_science_n model_update_authority adoption")?;
    if serde_json::to_vec(&d)?!=raw.as_bytes() || d["schema"]!="hepta.original-signed-tool-state-dataset.v1"
        || d["target"]!="conditional_state_function_constraint" || d["complete_identity"]!=*identity.value()
        || d["parameter_scope"]!=identity.parameter_scope() || d["adoption"]!="NO_ADOPTION"
        || d["source_origin"]!="native-received-content-bound-external-unanchored" {return Err("exact complete historical Tool descriptor required".into());}
    for name in ["native_execution_custody","native_dataset_v3","model_update_authority"] {if d[name]!=false {return Err("descriptor elevated its authority".into());}}
    for name in ["independent_goal_error_labels","independent_science_n"] {if d[name]!=0 {return Err("descriptor invented independent outcomes".into());}}
    let proposal_raw=codec::text(&d["complete_proposal_utf8"])?;let p:Value=serde_json::from_str(proposal_raw)?;
    let proposal_fields="schema target parameter_scope complete_public_inputs_utf8 public_inputs_sha256 immutable_artifact_pin sources source_origin native_execution_custody native_dataset_v3 independent_goal_error_labels independent_science_n adoption_status statement_scope";
    match codec::text(&p["schema"])? {
        "hepta.conditional-tool-state-dataset-proposal.v1"=>codec::fields(&p,proposal_fields)?,
        "hepta.conditional-tool-state-dataset-proposal.v2"=>{
            codec::fields(&p,&format!("{proposal_fields} complete_artifact_lineage_utf8"))?;
            codec::text(&p["complete_artifact_lineage_utf8"])?;
        }
        "hepta.conditional-tool-state-dataset-proposal.v3"=>{
            codec::fields(&p,&format!("{proposal_fields} complete_artifact_lineage_utf8 source_content_profile replay_grant_count source_body_copies unique_source_bodies"))?;
            codec::text(&p["complete_artifact_lineage_utf8"])?;
        }
        _=>return Err("registered historical Tool proposal version required".into()),
    }
    if serde_json::to_vec(&p)?!=proposal_raw.as_bytes() || p["source_origin"]!="content-bound-external-unanchored"
        || p["native_execution_custody"]!=false || p["native_dataset_v3"]!=false || p["independent_goal_error_labels"]!=0
        || p["independent_science_n"]!=0 || p["adoption_status"]!="NO_ADOPTION" {return Err("proposal changed its historical authority scope".into());}
    let public_raw=codec::text(&p["complete_public_inputs_utf8"])?;let public:Value=serde_json::from_str(public_raw)?;
    codec::fields(&public,"schema sources stage_windows")?;
    let actual_bodies=memory_public_sources(&p)?;
    let public_bodies=codec::array(&public["sources"],256)?.iter().map(|v| {
        codec::fields(v,"body_sha256 body_utf8")?;
        Ok((codec::text(&v["body_sha256"])?.to_owned(),codec::text(&v["body_utf8"])?.as_bytes().to_vec()))
    }).collect::<Result<BTreeMap<_,_>>>()?;
    if actual_bodies!=public_bodies || public_bodies.len()!=codec::array(&public["sources"],256)?.len() {
        return Err("complete original Memory bodies differ from the exact public input set".into());
    }
    let pin=&p["immutable_artifact_pin"]["manifest"];
    if p["parameter_scope"]!=identity.parameter_scope() || p["target"]!="conditional_state_function_constraint"
        || public["schema"]!="hepta.conditional-tool-state-public-inputs.v1" || public["sources"]!=request["sources"] || public["stage_windows"]!=request["stage_windows"]
        || p["public_inputs_sha256"]!=Digest32::of_bytes(public_raw.as_bytes()).to_string() || pin["kind"]!="policy"
        || pin["content_digest"]!=Digest32::of_bytes(prior).to_string() || pin["encoded_size_bytes"].as_u64()!=Some(prior.len() as u64) {
        return Err("historical Dataset omitted or changed full public input or prior payload".into());
    }
    let observed_raw=codec::text(&d["observation_payload_utf8"])?;let observed:Value=serde_json::from_str(observed_raw)?;
    let freeze_raw=codec::text(&d["freeze_payload_utf8"])?;let frozen:Value=serde_json::from_str(freeze_raw)?;
    codec::fields(&observed,"schema target parameter_scope complete_identity complete_proposal_bytes complete_proposal_sha256 public_inputs_sha256 prior_payload_sha256 historical_execution_custody independent_goal_error_labels statement")?;
    codec::fields(&frozen,"schema parameter_scope complete_proposal_sha256 original_observation_payload_utf8 original_observation native_dataset_v3 independent_science_n adoption")?;
    if observed["schema"]!="hepta.actual-current-tool-state-source-observation.v1" || observed["historical_execution_custody"]!=false
        || observed["independent_goal_error_labels"]!=0 || observed["target"]!="conditional_state_function_constraint"
        || frozen["schema"]!="hepta.actual-current-tool-state-freeze.v1" || frozen["native_dataset_v3"]!=false
        || frozen["independent_science_n"]!=0 || frozen["adoption"]!="NO_ADOPTION" {return Err("historical role statement changed its domain".into());}
    for (name,role) in [("original_observation","observer"),("original_evaluator","evaluator")] {
        let record=&d[name];codec::fields(record,"schema principal_id role distribution objective_digest scope_digest trust_digest authority_epoch evidence_id generation issued_at expires_at payload_digest signature")?;
        if record["schema"]!="hepta.file-custody-original-learning-signature.v1" || record["role"]!=role
            || codec::array(&record["signature"],64)?.len()!=64 || record["signature"].as_array().ok_or("original signature bytes")?.iter().any(|b|b.as_u64().is_none_or(|v|v>255)) {
            return Err("complete original role signature wire required".into());
        }
    }
    if observed["complete_identity"]!=*identity.value() || observed["parameter_scope"]!=identity.parameter_scope()
        || observed["complete_proposal_bytes"].as_u64()!=Some(proposal_raw.len() as u64)
        || observed["complete_proposal_sha256"]!=Digest32::of_bytes(proposal_raw.as_bytes()).to_string()
        || observed["public_inputs_sha256"]!=p["public_inputs_sha256"] || observed["prior_payload_sha256"]!=Digest32::of_bytes(prior).to_string()
        || frozen["complete_proposal_sha256"]!=observed["complete_proposal_sha256"] || frozen["parameter_scope"]!=identity.parameter_scope()
        || frozen["original_observation_payload_utf8"]!=observed_raw || frozen["original_observation"]!=d["original_observation"]
        || d["original_observation"]["payload_digest"]!=Digest32::of_bytes(observed_raw.as_bytes()).to_string()
        || d["original_evaluator"]["payload_digest"]!=Digest32::of_bytes(freeze_raw.as_bytes()).to_string() {
        return Err("complete historical role payloads do not bind their recorded source and Dataset".into());
    }
    // Full original signatures stay in proof. This data codec does not verify
    // current role trust or issue an opaque FrozenToolStateDatasetEntryV1.
    Ok(p)
}

fn memory_public_sources(proposal:&Value) -> Result<BTreeMap<String,Vec<u8>>> {
    use crate::policy_tool_state_dataset::memory_content::{CONTENT_PROFILE,PolicyToolMemoryContentV1};
    let mut bodies=BTreeMap::new();let sources=codec::array(&proposal["sources"],256)?;
    if sources.is_empty() {return Err("complete historical Memory source rows required".into());}
    let allow_batch=proposal["schema"]=="hepta.conditional-tool-state-dataset-proposal.v3";
    let mut copies=0usize;let mut batched=false;
    for source in sources {
        let fields="owner policy_id policy_revision consumer consumer_workspace artifact_consumer expires_at_unix_seconds source_support_sha256 citations_sha256 memory";
        if allow_batch {codec::fields(source,&format!("{fields} original_citation_metadata_utf8"))?;}
        else {codec::fields(source,fields)?;}
        let memory=&source["memory"];
        codec::fields(memory,"id scope content content_sha256 verification lifecycle valid_from_unix_seconds valid_to_unix_seconds citations supersedes_revision")?;
        let raw=codec::text(&memory["content"])?.as_bytes();let digest=Digest32::of_bytes(raw);
        if memory["content_sha256"]!=digest.to_string() {return Err("original Memory content differs from its retained digest".into());}
        let content=PolicyToolMemoryContentV1::decode(raw,digest,allow_batch)?;
        if allow_batch {crate::policy_tool_state_dataset::memory_content::check_original_citations(source,&content)?;}
        copies+=content.bodies().len();batched |= content.is_batch();
        if copies>256 {return Err("bounded complete public body copies required".into());}
        for body in content.bodies() {
            let raw=body.original_bytes();
            if bodies.insert(body.digest().to_string(),raw.to_vec()).is_some_and(|previous|previous!=raw) {
                return Err("different original public bytes cannot share one content digest".into());
            }
        }
    }
    if allow_batch && (!batched || sources.len()>16 || proposal["source_content_profile"]!=CONTENT_PROFILE
        || proposal["replay_grant_count"].as_u64()!=Some(sources.len() as u64)
        || proposal["source_body_copies"].as_u64()!=Some(copies as u64)
        || proposal["unique_source_bodies"].as_u64()!=Some(bodies.len() as u64)) {
        return Err("complete V3 grant/body accounting differs from original Memory content".into());
    }
    // Multiple granted Memory identities may refer to one complete body. Full
    // metadata remains in proof; deduplication creates no new observation credit.
    Ok(bodies)
}

#[cfg(test)]
#[path="policy_tool_state_history_tests.rs"]
mod tests;
