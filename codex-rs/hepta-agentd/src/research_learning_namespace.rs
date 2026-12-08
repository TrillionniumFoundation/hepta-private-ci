//! Explicit new research enrollment using the existing root-activated Ledger,
//! host-anchored clock and independently retained witness. No production scope
//! is adopted, and application role separation is not OS or science isolation.
use crate::{IntuitionPolicyLearningSink,SemanticPredictionResultV1 as Result};
use codex_hepta_contracts::{AuthorityClock,AuthorityFrontierStore,FileAuthorityFrontierStoreV1,HostAnchoredAuthorityClockV1,HostAuthorityClockPolicyV1};
use codex_hepta_learning_ledger::{DurableLedger,LedgerRecovery,LedgerWitnessStore,LedgerWriter};
use codex_hepta_types::Digest32;
use serde::{Deserialize,Serialize};
use std::fs::File;
use std::path::{Path,PathBuf};
use std::sync::Arc;

#[path="research_learning_identity.rs"]
mod identity;
#[path="research_learning_files.rs"]
mod files;
#[path="research_learning_roots.rs"]
mod roots;

#[derive(Clone,Debug)]
pub struct ResearchLearningPathsV1 { pub data_directory:PathBuf,pub custody_directory:PathBuf }
pub struct NewResearchLearningNamespaceV1 {
    pub paths:ResearchLearningPathsV1,
    pub namespace:String,
    pub purpose_digest:Digest32,
    pub objective_digest:Digest32,
    pub authority_lifetime_ms:u64,
    pub clock_policy:HostAuthorityClockPolicyV1,
}
/// Independently retained output of explicit initialization. Reopen requires
/// this complete external pin; it is never inferred from the candidate data.
#[derive(Clone,Debug,Eq,PartialEq,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchLearningNamespacePinV1 {
    pub schema:String,
    pub namespace:String,
    pub root_public_key:[u8;32],
    pub identity_sha256:String,
    pub ledger_binding_sha256:String,
    pub root_digest:String,
    pub distribution_digest:String,
    pub generation:u64,
}
pub struct ResearchLearningNamespaceV1 {
    paths:ResearchLearningPathsV1,
    identity:identity::Identity,
    pin:ResearchLearningNamespacePinV1,
    trust:FileAuthorityFrontierStoreV1<ResearchLearningNamespacePinV1>,
    clock:Arc<HostAnchoredAuthorityClockV1>,
    learning:Arc<IntuitionPolicyLearningSink>,
    roots:roots::Roots,
    _data:File,
    _custody:File,
}
impl ResearchLearningNamespaceV1 {
    /// Create only absent roots for an explicitly named research purpose.
    /// Partial initialization remains on disk and is never reset or retried.
    pub fn create(config:NewResearchLearningNamespaceV1) -> Result<Self> {
        files::validate_paths(&config.paths)?;
        if !config.namespace.starts_with("research:") || !(10..=80).contains(&config.namespace.len())
            || config.namespace.bytes().any(|b|!b.is_ascii_alphanumeric() && !b"-_:".contains(&b))
            || config.purpose_digest.is_zero() || config.objective_digest.is_zero()
            || !(60_000..=3_600_000).contains(&config.authority_lifetime_ms) {
            return Err("new bounded research namespace and explicit nonzero purpose/objective required".into());
        }
        let data=files::create_root(&config.paths.data_directory)?;
        let custody=files::create_root(&config.paths.custody_directory)?;
        let clock_owner=format!("{}:authority-clock",config.namespace);
        let floor=FileAuthorityFrontierStoreV1::create(files::create_directory(&custody,"clock-floor")?,clock_owner.clone(),/*initial*/0_u64)?;
        let clock=Arc::new(HostAnchoredAuthorityClockV1::from_host(clock_owner,config.clock_policy,Arc::new(floor))?);
        let root=files::new_key(&custody,"root")?;
        let scope=Digest32::of_bytes(&serde_json::to_vec(&("hepta.new-research-learning-scope.v1",&config.namespace,
            config.purpose_digest.to_string(),config.objective_digest.to_string(),&config.paths.data_directory,&config.paths.custody_directory,root.verifying_key().to_bytes()))?);
        let now=clock.now_unix_ms()?;
        let expires=now.checked_add(config.authority_lifetime_ms).ok_or("research credential expiry overflow")?;
        let mut identity=identity::Identity::new(config.namespace,config.purpose_digest,config.objective_digest,scope,now,expires,&root);
        for label in ["generator","observer","evaluator"] {
            identity.enroll(label,&files::new_key(&custody,label)?,&root)?;
            files::create_directory(&custody,&format!("{label}-journal"))?;
        }
        identity.sign_distribution(&root)?;
        let activated=identity.activate(root.verifying_key().to_bytes(),clock.now_unix_ms()?)?;
        let bytes=serde_json::to_vec(&identity)?;
        let identity_sha=Digest32::of_bytes(&bytes);
        let binding=Digest32::of_bytes(&serde_json::to_vec(&("hepta.new-research-learning-ledger.v1",scope.to_string(),identity_sha.to_string()))?);
        let pin=ResearchLearningNamespacePinV1 { schema:"hepta.research-learning-external-pin.v1".into(),namespace:identity.namespace.clone(),
            root_public_key:root.verifying_key().to_bytes(),identity_sha256:identity_sha.to_string(),ledger_binding_sha256:binding.to_string(),
            root_digest:activated.root_digest().to_string(),distribution_digest:activated.distribution_digest().to_string(),generation:activated.generation() };
        files::write_new(&data,"IDENTITY.json",&bytes)?;
        let trust=FileAuthorityFrontierStoreV1::create(files::create_directory(&custody,"trust-floor")?,format!("{}:learning-trust",pin.namespace),pin.clone())?;
        let ledger_dir=files::create_directory(&data,"ledger")?;
        let witness_dir=files::create_directory(&custody,"ledger-witness")?;
        let ledger=DurableLedger::create(files::create_file(&ledger_dir,"events.v1")?,binding,/*max_records*/8192)?;
        let witness=LedgerWitnessStore::create(files::create_file(&witness_dir,"witness.v1")?,binding)?;
        let writer=LedgerWriter::from_durable(ledger,witness,activated,&ledger_dir,&witness_dir)?;
        files::write_new(&custody,"INITIAL-PUBLIC-PIN.json",&serde_json::to_vec(&pin)?)?;
        let roots=roots::Roots::new(&config.paths,&data,&custody)?;
        let value=Self { paths:config.paths,identity,pin,trust,clock,learning:Arc::new(IntuitionPolicyLearningSink::new(writer)),roots,_data:data,_custody:custody };
        value.check_current()?; Ok(value)
    }

    /// Reopen the original clock/trust floors and independent acknowledged
    /// witness. Missing authority is refusal, never new genesis or renewal.
    pub fn open(paths:ResearchLearningPathsV1,expected:ResearchLearningNamespacePinV1,policy:HostAuthorityClockPolicyV1) -> Result<Self> {
        files::validate_paths(&paths)?;
        if expected.schema!="hepta.research-learning-external-pin.v1" || expected.generation!=1 { return Err("explicit original research external pin required".into()); }
        let data=files::open_root(&paths.data_directory)?;
        let custody=files::open_root(&paths.custody_directory)?;
        let trust=FileAuthorityFrontierStoreV1::open(files::open_directory(&custody,"trust-floor")?,format!("{}:learning-trust",expected.namespace))?;
        if trust.load(&format!("{}:learning-trust",expected.namespace))?!=expected { return Err("independent original trust floor differs from the host pin".into()); }
        let bytes=files::read(&data,"IDENTITY.json",64*1024)?;
        if Digest32::of_bytes(&bytes).to_string()!=expected.identity_sha256 { return Err("original root enrollment bytes changed".into()); }
        let identity:identity::Identity=serde_json::from_slice(&bytes)?;
        if identity.namespace!=expected.namespace { return Err("research namespace differs from external pin".into()); }
        let scope=Digest32::of_bytes(&serde_json::to_vec(&("hepta.new-research-learning-scope.v1",&identity.namespace,
            &identity.purpose_sha256,&identity.objective_sha256,&paths.data_directory,&paths.custody_directory,expected.root_public_key))?);
        let binding=Digest32::of_bytes(&serde_json::to_vec(&("hepta.new-research-learning-ledger.v1",scope.to_string(),expected.identity_sha256.clone()))?);
        if scope.to_string()!=identity.scope_sha256 || binding.to_string()!=expected.ledger_binding_sha256 {
            return Err("original namespace paths/purpose and independently pinned ledger binding differ".into());
        }
        let clock_owner=format!("{}:authority-clock",expected.namespace);
        let floor=FileAuthorityFrontierStoreV1::open(files::open_directory(&custody,"clock-floor")?,clock_owner.clone())?;
        let clock=Arc::new(HostAnchoredAuthorityClockV1::from_host(clock_owner,policy,Arc::new(floor))?);
        let activated=identity.activate(expected.root_public_key,clock.now_unix_ms()?)?;
        if (activated.root_digest().to_string(),activated.distribution_digest().to_string(),activated.generation())
            !=(expected.root_digest.clone(),expected.distribution_digest.clone(),expected.generation) { return Err("actual root-activated trust differs from original retained floor".into()); }
        let ledger_dir=files::open_directory(&data,"ledger")?;
        let witness_dir=files::open_directory(&custody,"ledger-witness")?;
        let witness=LedgerWitnessStore::recover(files::open_file(&witness_dir,"witness.v1")?,binding)?;
        let frontier=witness.frontier()?;
        // The original independently recovered empty witness has no record to
        // acknowledge. Never replace a missing witness with a new empty one.
        let recovery=if frontier==codex_hepta_learning_ledger::LedgerWitnessFrontier::empty() {
            LedgerRecovery::Unacknowledged
        } else { LedgerRecovery::Acknowledged(frontier.anchor) };
        let ledger=DurableLedger::recover(files::open_file(&ledger_dir,"events.v1")?,binding,/*max_records*/8192,recovery)?;
        let writer=LedgerWriter::from_durable(ledger,witness,activated,&ledger_dir,&witness_dir)?;
        let roots=roots::Roots::new(&paths,&data,&custody)?;
        let value=Self { paths,identity,pin:expected,trust,clock,learning:Arc::new(IntuitionPolicyLearningSink::new(writer)),roots,_data:data,_custody:custody };
        value.check_current()?; Ok(value)
    }
    fn check_current(&self) -> Result<()> {
        self.roots.current(&self.paths,&self._data,&self._custody)?;
        if self.trust.load(&format!("{}:learning-trust",self.pin.namespace))?!=self.pin { return Err("original trust floor changed; explicit re-enrollment required".into()); }
        self.learning.try_with_writer(|writer| -> Result<()> {
            if (writer.trust_distribution_digest().to_string(),writer.trust_generation())!=(self.pin.distribution_digest.clone(),self.pin.generation) {
                return Err("actual learning writer trust changed from this research enrollment".into());
            }
            writer.verifier().require_current(self.clock.now_unix_ms()?)?; Ok(())
        })??;
        self.roots.current(&self.paths,&self._data,&self._custody)
    }
    pub fn pin(&self) -> &ResearchLearningNamespacePinV1 { &self.pin }
    pub fn clock(&self) -> Arc<HostAnchoredAuthorityClockV1> { self.clock.clone() }
    pub fn learning(&self) -> Result<Arc<IntuitionPolicyLearningSink>> { self.check_current()?; Ok(self.learning.clone()) }

}

#[cfg(test)]
#[path="research_learning_namespace_tests.rs"]
mod tests;
