//! A closed FinalUse issuer for the new learned research profile. One exact
//! acknowledged action can create one issuer and one signing attempt. This is
//! independent from source/ModelUse admission at the actual dispatch boundary.
use super::*;
use codex_hepta_contracts::{FinalUseAuthority,FinalUseFrontier,FinalUseGrant,FinalUseRevocations,SignedFinalUseGrant};
use ed25519_dalek::{Signer,SigningKey};
use std::collections::BTreeSet;
use std::io::Read;
use std::os::fd::AsRawFd;

#[cfg(target_os="linux")]
#[path="research_readout_program_claim.rs"]
mod claim;
#[cfg(target_os="linux")]
pub(crate) use claim::ClaimedResearchReadoutProgramV1;

/// Constructed only by this closed module inside the actual FinalUse dispatch
/// callback. The witness is an audit value; it cannot construct this entry.
pub(crate) struct ResearchProgramDispatchEntryV1<'a> {
    binding:&'a codex_hepta_contracts::FinalUseBinding,witness:&'a codex_hepta_contracts::VerifiedUseTokenWitnessV1,
}
impl ResearchProgramDispatchEntryV1<'_> {
    pub(crate) fn require_binding(&self,binding:&codex_hepta_contracts::FinalUseBinding) -> Result<()> {
        if self.binding!=binding {return Err("held worker differs from the actual dispatch entry".into());}Ok(())
    }
    pub(crate) fn witness(&self) -> &codex_hepta_contracts::VerifiedUseTokenWitnessV1 {self.witness}
}

pub(crate) struct ResearchLearnedEffectIssuerV1 {
    namespace:Arc<ResearchLearningNamespaceV1>,action:Arc<PreparedResearchReadoutActionV1>,
    authority:FinalUseAuthority,key:SigningKey,signer:String,
    roots:roots::Roots,data:File,custody:File,enrollment:Vec<u8>,
}

/// Audit-only original, captured immediately after the root signature returns.
/// It cannot open an issuer, replace a partial journal or dispatch an effect.
pub(crate) struct OriginalEffectEnrollmentV1 {body:Vec<u8>,signature:[u8;64]}
impl OriginalEffectEnrollmentV1 {
    fn encode(&self) -> Result<Vec<u8>> {
        Ok(serde_json::to_vec(&serde_json::json!({"original_body_utf8":std::str::from_utf8(&self.body)?,
            "original_body_sha256":Digest32::of_bytes(&self.body).to_string(),"root_signature":self.signature.to_vec()}))?)
    }
    pub(crate) fn report(&self) -> serde_json::Value {serde_json::json!({
        "schema":"hepta.original-research-learned-effect-enrollment-signature.v1",
        "original_body_bytes":self.body,"root_signature":self.signature.to_vec(),
        "original_body_sha256":Digest32::of_bytes(&self.body).to_string(),"authority":false
    })}
}
fn capture_root_enrollment(key:&SigningKey,body:Vec<u8>,captured:&mut Option<OriginalEffectEnrollmentV1>) -> Result<Vec<u8>> {
    if captured.is_some() {return Err("original root enrollment already signed; no replacement".into());}
    let mut signing=b"hepta.research-learned-program-effect-root-enrollment.v1\0".to_vec();signing.extend_from_slice(&body);
    let signature=key.sign(&signing).to_bytes();
    // No fallible work occurs between the actual sign and this outer capture.
    *captured=Some(OriginalEffectEnrollmentV1 {body,signature});
    captured.as_ref().ok_or("original enrollment absent")?.encode()
}

struct OriginalSignedEffect {
    original:SignedFinalUseGrant,archive:Result<()>,
}
impl OriginalSignedEffect {
    /// Signing bytes are validated before signing. Once key.sign returns,
    /// every subsequent error is stored beside the complete original value.
    fn sign(key:&SigningKey,grant:FinalUseGrant,custody:&File) -> Result<Self> {
        let bytes=grant.signing_bytes()?;
        let original=SignedFinalUseGrant {signature:key.sign(&bytes).to_bytes().to_vec(),grant};
        let archive=(|| -> Result<()> {
            files::write_new(custody,"GRANT.json",&serde_json::to_vec(&original)?)?;Ok(())
        })();
        Ok(Self {original,archive})
    }
}

pub(crate) struct ResearchLearnedEffectGrantAttemptV1 {
    issuer:ResearchLearnedEffectIssuerV1,original:Option<OriginalSignedEffect>,
    issue:Result<()>,postcheck:Result<()>,completion:Result<()>,report:serde_json::Value,
}
impl ResearchLearnedEffectGrantAttemptV1 {
    pub(crate) fn report(&self) -> &serde_json::Value {&self.report}
    /// This preserves signed historical bytes even if archive/current checks
    /// failed. Possession does not bypass claim or the live source consumer.
    pub(crate) fn original_signed_grant(&self) -> Option<&SignedFinalUseGrant> {
        self.original.as_ref().map(|value|&value.original)
    }
    pub(crate) fn checked_original(&self) -> Result<&SignedFinalUseGrant> {
        self.issue.as_ref().map_err(|error|format!("original effect issue refused: {error}"))?;
        self.postcheck.as_ref().map_err(|error|format!("original effect postcheck refused: {error}"))?;
        self.completion.as_ref().map_err(|error|format!("original effect completion unavailable: {error}"))?;
        let value=self.original.as_ref().ok_or("original effect signature absent")?;
        value.archive.as_ref().map_err(|error|format!("original effect archive unavailable: {error}"))?;
        Ok(&value.original)
    }
    pub(crate) fn authority(&self) -> &FinalUseAuthority {&self.issuer.authority}
    pub(crate) fn action(&self) -> &Arc<PreparedResearchReadoutActionV1> {&self.issuer.action}
    /// Outside any learning-writer or FinalUse dispatch lock. The actual
    /// dispatch still enters current sources and verifies all original times.
    pub(crate) fn require_preclaim_current(&self) -> Result<()> {
        self.checked_original()?;self.issuer.current()
    }
}

impl ResearchLearningNamespaceV1 {
    pub(crate) fn create_learned_program_effect(self:&Arc<Self>,action:Arc<PreparedResearchReadoutActionV1>,
        captured:&mut Option<OriginalEffectEnrollmentV1>)
        -> Result<ResearchLearnedEffectIssuerV1> {
        self.check_current()?;action.require_namespace(self)?;
        self.learning.try_with_writer(|writer| -> Result<()> {
            action.require_current_decision(writer)?;
            action.require_dispatch_time(writer,self.clock.now_unix_ms()?)
        })??;
        let directory=format!("learned-program-effect-{}",action.decision_event());
        let paths=ResearchLearningPathsV1 {data_directory:self.paths.data_directory.join(&directory),custody_directory:self.paths.custody_directory.join(&directory)};
        // A partial directory remains uncertain. No open/retry path creates a
        // replacement key, nonce, grant or authority epoch for this action.
        let data=files::create_directory(&self._data,&directory)?;
        let custody=files::create_directory(&self._custody,&directory)?;
        let roots=roots::Roots::new(&paths,&data,&custody)?;
        let key=files::new_key(&custody,"issuer")?;
        let signer=format!("research-learned-program:{}",action.decision_event());
        let head=FinalUseRevocations {authority_epoch:1,revision:1,revoked_grant_ids:BTreeSet::new()};
        let frontier=FileAuthorityFrontierStoreV1::create(files::create_directory(&custody,"frontier")?,
            signer.clone(),FinalUseFrontier::for_initial_head(&head)?)?;
        let body=serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-learned-program-effect-root-enrollment.v1","namespace":self.pin,
            "original_decision_event_sha256":action.decision_event().to_string(),"exact_binding":action.binding(),
            "signer_id":signer,"public_key":key.verifying_key().to_bytes().to_vec(),"authority_epoch":1,"initial_revision":1,
            "data_root":paths.data_directory,"custody_root":paths.custody_directory,
            "maximum_original_expiry_unix_ms":action.maximum_effect_expiry(),
            "issuer_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_decision_effect.rs")).to_string(),
            "qualification":false,"adoption":"NO_ADOPTION"}))?;
        let root_file=files::open_file(&self._custody,"root.seed")?;
        let root_key=codex_hepta_supervisor::load_signing_key_from_fd(root_file.as_raw_fd())?;
        if root_key.verifying_key().to_bytes()!=self.pin.root_public_key {return Err("effect issuer root differs from independent namespace pin".into());}
        let enrollment=capture_root_enrollment(&root_key,body,captured)?;
        files::write_new(&data,"ROOT-ENROLLMENT.json",&enrollment)?;
        files::write_new(&custody,"ROOT-ENROLLMENT.json",&enrollment)?;
        let authority=FinalUseAuthority::open_state_dir_with_trust(&paths.data_directory.join("state"),signer.clone(),
            key.verifying_key().to_bytes(),head,self.clock.clone(),Arc::new(frontier))?;
        let value=ResearchLearnedEffectIssuerV1 {namespace:self.clone(),action,authority,key,signer,roots,data,custody,enrollment};
        value.current()?;Ok(value)
    }
}

impl ResearchLearnedEffectIssuerV1 {
    fn current(&self) -> Result<()> {
        self.namespace.check_current()?;self.roots.current()?;self.action.require_namespace(&self.namespace)?;
        if files::read(&self.data,"ROOT-ENROLLMENT.json",128*1024)?!=self.enrollment
            || files::read(&self.custody,"ROOT-ENROLLMENT.json",128*1024)?!=self.enrollment {
            return Err("original effect enrollment bytes changed".into());
        }
        if self.authority.revocation_head()?!= (FinalUseRevocations {authority_epoch:1,revision:1,revoked_grant_ids:BTreeSet::new()}) {
            return Err("original effect authority head changed; no reissue".into());
        }
        self.namespace.learning.try_with_writer(|writer| -> Result<()> {
            self.action.require_current_decision(writer)?;
            self.action.require_dispatch_time(writer,self.namespace.clock.now_unix_ms()?)
        })??;
        self.roots.current()
    }

    /// Consume this non-Clone issuer. Even an incomplete entropy read, signed
    /// archive failure or postcheck failure cannot enter a second attempt.
    pub(crate) fn issue_once(self) -> ResearchLearnedEffectGrantAttemptV1 {
        let started=std::time::Instant::now();let mut original=None;
        let mut nonce=[0_u8;32];let mut nonce_len=0;let mut nonce_calls=0;
        let issue=(|| -> Result<()> {
            self.current()?;
            files::write_new(&self.custody,"INTENT.json",&serde_json::to_vec(&serde_json::json!({
                "schema":"hepta.research-learned-effect-issue-intent.v1","enrollment_sha256":Digest32::of_bytes(&self.enrollment).to_string(),
                "exact_binding":self.action.binding(),"original_decision_event_sha256":self.action.decision_event().to_string(),
                "status":"PENDING; no automatic nonce retry or signature replacement"}))?)?;
            let mut random=File::open("/dev/urandom")?;
            while nonce_len<nonce.len() && nonce_calls<8 {
                nonce_calls+=1;
                match random.read(&mut nonce[nonce_len..]) {
                    Ok(0)=>return Err("original effect nonce read returned EOF".into()),
                    Ok(length)=>nonce_len+=length,
                    Err(error) if error.kind()==std::io::ErrorKind::Interrupted=>{},
                    Err(error)=>return Err(error.into()),
                }
            }
            if nonce_len!=32 || nonce==[0;32] {return Err("original effect nonce incomplete or invalid; no retry".into());}
            self.current()?;
            let now=self.namespace.clock.now_unix_ms()?;
            let expires=now.checked_add(60_000).ok_or("effect time overflow")?.min(self.action.maximum_effect_expiry());
            if expires<=now {return Err("original learned effect sources expired; no renewal".into());}
            let grant=FinalUseGrant {schema_version:1,signer_id:self.signer.clone(),authority_epoch:1,
                grant_id:format!("research-learned-program:{}",Digest32::of_bytes(&nonce)),nonce,
                binding:self.action.binding().clone(),not_before_unix_ms:now,expires_at_unix_ms:expires};
            original=Some(OriginalSignedEffect::sign(&self.key,grant,&self.custody)?);Ok(())
        })();
        let postcheck=self.current();
        let mut report=serde_json::json!({"schema":"hepta.original-research-learned-effect-issue.v1",
            "enrollment_sha256":Digest32::of_bytes(&self.enrollment).to_string(),"original_nonce_bytes":&nonce[..nonce_len],
            "original_nonce_read_calls":nonce_calls,"original_signed_grant":original.as_ref().map(|value|&value.original),
            "original_grant_archive_error":original.as_ref().and_then(|value|value.archive.as_ref().err()).map(ToString::to_string),
            "original_issue_error":issue.as_ref().err().map(ToString::to_string),"namespace_decision_effect_postcheck_error":postcheck.as_ref().err().map(ToString::to_string),
            "elapsed_before_completion_archive_nanos":started.elapsed().as_nanos(),"actual_claims":0,"actual_dispatches":0,
            "nonce_kind":"FinalUse anti-replay nonce, not a second behavior draw","qualification":false,"adoption":"NO_ADOPTION"});
        let completion=(|| -> Result<()> {files::write_new(&self.custody,"RETURN.json",&serde_json::to_vec(&report)?)?;Ok(())})();
        report["completion_archive_error"]=serde_json::json!(completion.as_ref().err().map(ToString::to_string));
        report["actual_total_elapsed_nanos"]=serde_json::json!(started.elapsed().as_nanos());
        ResearchLearnedEffectGrantAttemptV1 {issuer:self,original,issue,postcheck,completion,report}
    }
}

#[cfg(test)]
#[path="research_readout_decision_effect_tests.rs"]
mod tests;
