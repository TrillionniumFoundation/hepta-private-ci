//! Explicit new research FinalUse issuer. Only a separately acknowledged exact
//! fixed-program Decision can yield one durable, nonrenewable effect grant.
use super::*;
use crate::{AgentdError,AgentdFinalUseGrantProvider,FileRegisteredVerificationGeneratorV1,FrozenSoftwareFeaturesV1,
    RegisteredSoftwareActionRequestV1,RegisteredVerificationGeneratorV1,RegisteredVerificationPlanV1};
use codex_hepta_contracts::{FinalUseAuthority,FinalUseBinding,FinalUseFrontier,FinalUseGrant,FinalUseRevocations,SignedFinalUseGrant};
use codex_hepta_learning_ledger::{HistoricalAppendStateV1,LearningEvidenceRoleV1,LedgerEvent,ProductionDecisionV2,decision_signing_payload_v2};
use ed25519_dalek::{Signer,SigningKey};
use std::collections::BTreeSet;
use std::io::Read;
use std::sync::Mutex;

enum GrantState { Ready, Uncertain, Original(SignedFinalUseGrant) }
struct Issuer {
    namespace:Arc<ResearchLearningNamespaceV1>,plan:Arc<RegisteredVerificationPlanV1>,
    generator:Arc<FileRegisteredVerificationGeneratorV1>,decision:ProductionDecisionV2,
    key:SigningKey,signer:String,paths:ResearchLearningPathsV1,roots:roots::Roots,data:File,custody:File,
    state:Mutex<GrantState>,authority:FinalUseAuthority,
}
impl Issuer {
    fn current(&self) -> Result<()> {
        self.namespace.check_current()?;
        self.roots.current()
    }
    fn expected_binding(&self) -> Result<FinalUseBinding> {
        self.current()?;
        let original=self.generator.original_evidence()?;
        let now=self.namespace.clock.now_unix_ms()?;
        let event=self.namespace.learning.try_with_writer(|writer| -> Result<Digest32> {
            writer.verifier().verify(LearningEvidenceRoleV1::Generator,&original,&decision_signing_payload_v2(&self.decision)?,now)?;
            writer.verify_active_decision_binding(&self.decision.record_id,&self.decision.episode_id)?;
            let snapshot=writer.snapshot()?;
            let record=snapshot.records().iter().find(|r|matches!(&r.event,LedgerEvent::AuthenticatedDecisionV2(value) if value.record_id==self.decision.record_id))
                .ok_or("actual fixed Decision absent from its original writer")?;
            let history=writer.historical_decision_receipt(record.predecessor_chain_digest,&self.decision,&original)?
                .ok_or("original fixed Decision acknowledgement absent")?;
            if history.state!=HistoricalAppendStateV1::WitnessAcknowledged { return Err("effect needs the independent original Decision acknowledgement".into()); }
            Ok(history.append.event_digest)
        })??;
        let public=self.plan.request().candidates.iter().find(|c|c.candidate_id=="program.left").ok_or("fixed public left program absent")?;
        let payload=Digest32::of_bytes(&crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(&public.view)?)?);
        let request=RegisteredSoftwareActionRequestV1 {schema:"hepta.registered-software-action.v1".into(),run_id:self.plan.intent.run_id.clone(),
            action_id:self.decision.record_id.to_string(),episode_id:self.plan.intent.episode_id.clone(),candidate_id:"program.left".into(),
            public_evidence_sha256:payload.to_string(),policy_receipt_sha256:event.to_string()};
        self.current()?;
        Ok(FinalUseBinding {subject_id:self.plan.intent.subject.to_string(),destination_id:format!("registered-pure-software:{}",self.plan.intent.workload),
            request_sha256:Digest32::of_bytes(&crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(request)?)?).into_array(),
            scope_sha256:self.plan.basis().effect_scope().into_array(),payload_sha256:payload.into_array()})
    }
    fn issue(&self,binding:&FinalUseBinding) -> Result<SignedFinalUseGrant> {
        if self.expected_binding()?!=*binding { return Err("research effect issuer refused a substituted task, program, source or Decision".into()); }
        if self.authority.revocation_head()?.authority_epoch!=1 { return Err("original effect epoch changed; no reissue".into()); }
        let intent=serde_json::to_vec(&("hepta.new-research-fixed-program-effect.v1",&self.namespace.pin,self.plan.digest.to_string(),binding))?;
        let mut state=self.state.lock().map_err(|_|"research effect issuer state poisoned")?;
        match &*state {
            GrantState::Uncertain=>return Err("original effect issuance is uncertain; reconcile only".into()),
            GrantState::Original(value)=> {
                if files::read(&self.custody,"INTENT.json",32*1024)?!=intent
                    || files::read(&self.custody,"GRANT.json",32*1024)?!=serde_json::to_vec(value)? {
                    return Err("original durable effect grant changed; reconcile only".into());
                }
                self.current()?; return Ok(value.clone());
            }
            GrantState::Ready=>{}
        }
        *state=GrantState::Uncertain;
        files::write_new(&self.custody,"INTENT.json",&intent)?;
        let now=self.namespace.clock.now_unix_ms()?;
        let expires=now.checked_add(60_000).ok_or("effect expiry overflow")?.min(self.namespace.identity.expires_at_unix_ms)
            .min(self.generator.original_evidence()?.expires_at);
        if expires<=now { return Err("original effect or Generator authority expired; no renewal".into()); }
        let mut nonce=[0_u8;32];File::open("/dev/urandom")?.read_exact(&mut nonce)?;
        let grant=FinalUseGrant {schema_version:1,signer_id:self.signer.clone(),authority_epoch:1,
            grant_id:format!("research-program:{}",Digest32::of_bytes(&nonce)),nonce,binding:binding.clone(),not_before_unix_ms:now,expires_at_unix_ms:expires};
        let value=SignedFinalUseGrant {signature:self.key.sign(&grant.signing_bytes()?).to_bytes().to_vec(),grant};
        files::write_new(&self.custody,"GRANT.json",&serde_json::to_vec(&value)?)?;
        self.current()?;
        *state=GrantState::Original(value.clone()); Ok(value)
    }
}
impl AgentdFinalUseGrantProvider for Issuer {
    fn signed_grant(&self,binding:&FinalUseBinding) -> std::result::Result<SignedFinalUseGrant,AgentdError> {
        self.issue(binding).map_err(|error|AgentdError::Invalid(format!("research fixed program effect: {error}")))
    }
}

impl ResearchLearningNamespaceV1 {
    /// Only a new task directory is initialized. Existing or partial effect
    /// state never gets a new nonce, key, genesis or authority lifetime.
    pub(crate) fn create_fixed_program_effect(self:&Arc<Self>,plan:Arc<RegisteredVerificationPlanV1>,features:&FrozenSoftwareFeaturesV1,
        generator:Arc<FileRegisteredVerificationGeneratorV1>) -> Result<(FinalUseAuthority,Arc<dyn AgentdFinalUseGrantProvider>)> {
        self.check_current()?; plan.require_features(features)?;
        if generator.principal().principal_id!=self.identity.principal_id("generator")? || plan.intent.objective.to_string()!=self.identity.objective_sha256 {
            return Err("effect issuer requires this exact enrolled research Generator/objective".into());
        }
        let decision=crate::registered_fixed_decision::original_fixed_decision(&plan,features.source_digest(),&generator.principal())?;
        let directory=format!("program-effect-{}",plan.digest);
        let paths=ResearchLearningPathsV1 {data_directory:self.paths.data_directory.join(&directory),custody_directory:self.paths.custody_directory.join(&directory)};
        let data=files::create_directory(&self._data,&directory)?;
        let custody=files::create_directory(&self._custody,&directory)?;
        let roots=roots::Roots::new(&paths,&data,&custody)?;
        let key=files::new_key(&custody,"issuer")?;
        let signer=format!("research-program:{}",plan.digest);
        let head=FinalUseRevocations {authority_epoch:1,revision:1,revoked_grant_ids:BTreeSet::new()};
        let frontier=FileAuthorityFrontierStoreV1::create(files::create_directory(&custody,"frontier")?,signer.clone(),FinalUseFrontier::for_initial_head(&head)?)?;
        let public=serde_json::to_vec(&serde_json::json!({"schema":"hepta.new-research-fixed-effect-public-trust.v1","namespace":self.pin,
            "signer_id":signer,"public_key":key.verifying_key().to_bytes().to_vec(),"controller_plan_sha256":plan.digest.to_string(),
            "feature_source_sha256":features.source_digest().to_string(),"authority_epoch":1,"initial_revision":1,"adoption":"NONE"}))?;
        files::write_new(&data,"PUBLIC.json",&public)?;files::write_new(&custody,"PUBLIC.json",&public)?;
        let authority=FinalUseAuthority::open_state_dir_with_trust(&paths.data_directory.join("state"),signer.clone(),key.verifying_key().to_bytes(),head,
            self.clock.clone(),Arc::new(frontier))?;
        let issuer=Issuer {namespace:self.clone(),plan,generator,decision,key,signer,paths,roots,data,custody,state:Mutex::new(GrantState::Ready),authority:authority.clone()};
        issuer.current()?;
        Ok((authority,Arc::new(issuer)))
    }
}
