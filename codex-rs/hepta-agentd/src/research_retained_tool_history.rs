//! Explicit ordinary Tool retention custody, distinct from raw Memory writes.
//! The independent floor records a real earlier admission; it never is a U.
use super::*;
use crate::cognitive_current_cut_host::{RetainedReplayBoundaryV1,RetainedReplayCustodyV1,RetainedReplayPlanV1};
use crate::HostCurrentCutMemoryErrorV1 as HostError;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseReadV1;
use codex_hepta_memory::{RetainedReplayPinV1,SharedExperienceUseV1};
use std::os::unix::fs::MetadataExt;

const MAX_REPORT:usize=8*1024*1024;
#[path="research_retained_availability.rs"]
mod availability;
pub(crate) use availability::RetainedToolAvailabilityEntryV1;
#[path="research_retained_use.rs"]
mod retained_use;
#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
struct Identity {
    schema:String,directory:String,namespace:ResearchLearningNamespacePinV1,
    plan:RetainedReplayPlanV1,retention_lease:AuthorityLease,
}
#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(tag="phase",rename_all="snake_case",deny_unknown_fields)]
enum Phase {
    Prepared,
    Pending {witnesses:[VerifiedUseTokenWitnessV1;2]},
    Available {pin:RetainedReplayPinV1,host_report_sha256:Sha256Digest,host_report_bytes:u64,witnesses:[VerifiedUseTokenWitnessV1;2]},
}
#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
struct Floor {schema:String,identity_sha256:Sha256Digest,sequence:u64,phase:Phase}
impl Floor {
    fn validate(&self) -> Result<()> {
        let sequence=match self.phase {Phase::Prepared=>0,Phase::Pending {..}=>1,Phase::Available {..}=>2};
        if self.schema!="hepta.research.retention-availability-floor.v1" || self.sequence!=sequence {
            return Err("retention phase/sequence differs; no automatic repair".into());
        }Ok(())
    }
}

pub(crate) struct ResearchRetainedToolHistoryV1 {
    identity:Identity,observed:Floor,floor:FileAuthorityFrontierStoreV1<Floor>,data:File,_custody:File,
}
pub(crate) struct CapturedRetainedToolPreparationV1 {
    original_lease:std::result::Result<AuthorityLeaseReadV1,String>,
    completed:std::result::Result<ResearchRetainedToolHistoryV1,String>,
}
impl CapturedRetainedToolPreparationV1 {
    pub(crate) fn into_parts(self) -> (Result<ResearchRetainedToolHistoryV1>,serde_json::Value) {
        let report=serde_json::json!({"schema":"hepta.research.retained-tool-preparation-return.v1",
            "original_lease_return":self.original_lease.as_ref().ok(),"original_lease_error":self.original_lease.as_ref().err(),
            "completion_error":self.completed.as_ref().err(),"current_use_granted":false});
        (self.completed.map_err(Into::into),report)
    }
}

fn digest(bytes:&[u8]) -> Sha256Digest {Sha256Digest::for_bytes(bytes)}
fn custody_digest(directory:&File,namespace:&ResearchLearningNamespacePinV1,scope:&str) -> Result<Sha256Digest> {
    let meta=directory.metadata()?;
    if !meta.is_dir() || meta.mode()&0o077!=0 {return Err("private actual retention custody descriptor required".into());}
    Ok(digest(&serde_json::to_vec(&("hepta.research.retained-tool-custody.v1",namespace,scope,meta.dev(),meta.ino(),meta.uid(),meta.mode()&0o777))?))
}
fn owner_id(identity_sha:&Sha256Digest) -> String {format!("retention:{}",identity_sha.as_str())}
fn namespace_time(namespace:&ResearchLearningNamespaceV1,witnesses:&[VerifiedUseTokenWitnessV1;2]) -> std::result::Result<(),HostError> {
    let now=witnesses[0].verified_at_unix_ms;
    if now!=witnesses[1].verified_at_unix_ms || now<namespace.identity.issued_at_unix_ms || now>=namespace.identity.expires_at_unix_ms {
        return Err(HostError::Invalid("original retention namespace time window ended"));
    }Ok(())
}
fn boundary_report<T:Serialize>(value:&RetainedReplayBoundaryV1<T>) -> serde_json::Value {
    serde_json::json!({"returned":value.returned.as_ref().ok(),"return_error":value.returned.as_ref().err().map(ToString::to_string),
        "witnesses":value.witnesses,"source_postcheck_error":value.source_postcheck.as_ref().err().map(ToString::to_string),
        "authority_postcheck":value.authority_postcheck.as_ref().ok(),"authority_postcheck_error":value.authority_postcheck.as_ref().err().map(ToString::to_string)})
}
fn archive(data:&File,name:&str,value:&serde_json::Value) -> Result<(Sha256Digest,u64)> {
    let raw=serde_json::to_vec(value)?;
    if raw.len()>MAX_REPORT {return Err("retention original report exceeds frozen bound".into());}
    files::write_new(data,name,&raw)?;
    if files::read(data,name,MAX_REPORT)?!=raw {return Err("retention original report readback differs".into());}
    Ok((digest(&raw),u64::try_from(raw.len())?))
}

impl ResearchLearningNamespaceV1 {
    /// Genuinely new independent control files; missing old files never take
    /// this route. This is an explicit administrator action, not a raw source write.
    pub(crate) async fn prepare_retained_tool_history_v1(&self,memory:&ResearchToolStateMemoryV1,expected:&[SharedExperienceUseV1],
        operation_key:&str,retain_until_unix_seconds:i64) -> Result<CapturedRetainedToolPreparationV1> {
        self.check_current()?;
        if memory.namespace_pin()!=self.pin() || operation_key.is_empty() || operation_key.len()>80
            || !operation_key.bytes().all(|b|b.is_ascii_alphanumeric() || b"_-".contains(&b)) {
            return Err("retention requires the original ordinary Tool owner and bounded new name".into());
        }
        let directory=format!("retained-{operation_key}");
        let data=files::create_directory(&memory.0._data,&directory)?;
        let custody=files::create_directory(&memory.0._custody,&directory)?;
        let mut plan=memory.memory.prepare_retention_plan_v1(expected,operation_key.into(),retain_until_unix_seconds).await?;
        plan.custody=RetainedReplayCustodyV1::IndependentAvailability {custody_sha256:custody_digest(&custody,self.pin(),memory.parameter_scope())?};
        let binding=memory.memory.retained_replay_binding_v1(&plan)?;
        let plan_sha=digest(&serde_json::to_vec(&plan)?);
        let retention_lease=AuthorityLease {schema_version:1,lease_id:format!("retention:{}",plan_sha.as_str()),authority_epoch:1,revision:1,
            binding,issued_at_unix_ms:self.clock.now_unix_ms()?,
            expires_at_unix_ms:u64::try_from(plan.retain_until_unix_seconds())?.checked_mul(1000).ok_or("retention expiry overflow")?};
        let identity=Identity {schema:"hepta.research.retained-tool-history.v1".into(),directory,namespace:self.pin().clone(),plan,retention_lease};
        let raw=serde_json::to_vec(&identity)?;
        if raw.len()>16*1024 {return Err("complete retention identity exceeds frozen bound".into());}
        files::write_new(&data,"IDENTITY.json",&raw)?;
        // The complete candidate is durable before the actual admin mutation.
        // Once put_lease returns, every later failure retains that original.
        let original_lease=memory.admin.put_lease(identity.retention_lease.clone(),/*expected_revision*/0).map_err(|e|e.to_string());
        let completed=(|| -> Result<ResearchRetainedToolHistoryV1> {
            let bytes=serde_json::to_vec(&serde_json::json!({"original_return":original_lease.as_ref().ok(),"original_error":original_lease.as_ref().err()}))?;
            files::write_new(&data,"LEASE-RETURN.json",&bytes)?;
            let actual=original_lease.as_ref().map_err(|e|e.to_string())?;
            if actual.lease!=identity.retention_lease {return Err("actual retention lease differs from the frozen candidate".into());}
            self.check_current()?;
            let observed=Floor {schema:"hepta.research.retention-availability-floor.v1".into(),identity_sha256:digest(&raw),sequence:0,phase:Phase::Prepared};
            let floor=FileAuthorityFrontierStoreV1::create(custody.try_clone()?,owner_id(&observed.identity_sha256),observed.clone())?;
            Ok(ResearchRetainedToolHistoryV1 {identity,observed,floor,data,_custody:custody})
        })().map_err(|e|e.to_string());
        Ok(CapturedRetainedToolPreparationV1 {original_lease,completed})
    }

    pub(crate) async fn open_retained_tool_history_v1(&self,memory:&ResearchToolStateMemoryV1,operation_key:&str) -> Result<ResearchRetainedToolHistoryV1> {
        self.check_current()?;
        if operation_key.is_empty() || operation_key.len()>80 || !operation_key.bytes().all(|b|b.is_ascii_alphanumeric() || b"_-".contains(&b)) {
            return Err("exact original retention name required".into());
        }
        let directory=format!("retained-{operation_key}");let data=files::open_directory(&memory.0._data,&directory)?;
        let custody=files::open_directory(&memory.0._custody,&directory)?;
        let raw=files::read(&data,"IDENTITY.json",16*1024)?;let identity:Identity=serde_json::from_slice(&raw)?;
        if identity.schema!="hepta.research.retained-tool-history.v1" || identity.directory!=directory || serde_json::to_vec(&identity)?!=raw {
            return Err("original retention identity differs".into());
        }
        let floor=FileAuthorityFrontierStoreV1::open(custody.try_clone()?,owner_id(&digest(&raw)))?;
        let observed=floor.load(&owner_id(&digest(&raw)))?;
        observed.validate()?;
        if observed.identity_sha256!=digest(&raw) || !matches!(observed.phase,Phase::Available {..}) {
            return Err("retention is not an acknowledged Available floor; no automatic resume".into());
        }
        let result=ResearchRetainedToolHistoryV1 {identity,observed,floor,data,_custody:custody};
        result.check_control(self,memory).await?;Ok(result)
    }
}

impl ResearchRetainedToolHistoryV1 {
    /// Historical bytes only: neither this pin nor an Available phase grants U.
    pub(crate) fn historical_pin(&self) -> Result<&RetainedReplayPinV1> {
        match &self.observed.phase {Phase::Available {pin,..}=>Ok(pin),_=>Err("retention has no Available historical pin".into())}
    }
    /// A point observation of real control state, never a source-use token.
    pub(crate) async fn check_control(&self,namespace:&ResearchLearningNamespaceV1,memory:&ResearchToolStateMemoryV1) -> Result<()> {
        self.check_control_files(namespace,memory)?;
        memory.memory.current_anchor().await?;
        self.check_control_permission(namespace,memory)
    }
    fn check_control_files(&self,namespace:&ResearchLearningNamespaceV1,memory:&ResearchToolStateMemoryV1) -> Result<()> {
        namespace.check_current()?;
        self.observed.validate()?;
        if self.identity.namespace!=*namespace.pin() || memory.namespace_pin()!=namespace.pin()
            || self.identity.plan.custody!= (RetainedReplayCustodyV1::IndependentAvailability {
                custody_sha256:custody_digest(&self._custody,namespace.pin(),memory.parameter_scope())?}) {
            return Err("retention owner/root/custody changed; no continuation bridge".into());
        }
        let raw=files::read(&self.data,"IDENTITY.json",16*1024)?;
        if digest(&raw)!=self.observed.identity_sha256 || raw!=serde_json::to_vec(&self.identity)?
            || self.floor.load(&owner_id(&self.observed.identity_sha256))?!=self.observed {
            return Err("retention independent floor or complete identity changed".into());
        }
        if let Phase::Available {host_report_sha256,host_report_bytes,..}=&self.observed.phase {
            let report=files::read(&self.data,"HOST-RETURN.json",MAX_REPORT)?;
            if report.len() as u64!=*host_report_bytes || digest(&report)!=*host_report_sha256 {return Err("complete original retention return changed".into());}
        }
        Ok(())
    }
    fn check_control_permission(&self,namespace:&ResearchLearningNamespaceV1,memory:&ResearchToolStateMemoryV1) -> Result<()> {
        let binding=memory.memory.retained_replay_binding_v1(&self.identity.plan)?;
        let verifier=memory.admin.verifier();let lease=&self.identity.retention_lease;
        let token=verifier.verify_use(&lease.lease_id,lease.revision,&binding)?;
        if token.lease()!=lease {return Err("original explicit retention permission was replaced".into());}
        verifier.with_verified_use(token,&binding,||())?;namespace.check_current()?;Ok(())
    }

    pub(crate) async fn retain(&mut self,namespace:&ResearchLearningNamespaceV1,memory:&ResearchToolStateMemoryV1,
        expected:&[SharedExperienceUseV1]) -> Result<serde_json::Value> {
        self.check_control(namespace,memory).await?;
        if !matches!(self.observed.phase,Phase::Prepared) {return Err("retention is one-shot; Pending/Available never restarts".into());}
        let mut pending=self.observed.clone();pending.sequence=pending.sequence.checked_add(1).ok_or("retention sequence exhausted")?;
        let original_pending=memory.memory.retained_replay_boundary_v1(&memory.access,expected,&self.identity.plan,
            &self.identity.retention_lease.lease_id,self.identity.retention_lease.revision,|witnesses| {
                namespace_time(namespace,witnesses)?;pending.phase=Phase::Pending {witnesses:witnesses.clone()};
                self.floor.compare_and_set(&owner_id(&self.observed.identity_sha256),&self.observed,&pending)?;Ok(pending.clone())
            }).await?;
        let pending_report=boundary_report(&original_pending);
        if let Ok(ack)=&original_pending.returned {self.observed=ack.clone();}
        let pending_archive=archive(&self.data,"PENDING-RETURN.json",&pending_report);
        if original_pending.returned.is_err() || original_pending.source_postcheck.is_err() || original_pending.authority_postcheck.is_err() || pending_archive.is_err() {
            return Ok(serde_json::json!({"schema":"hepta.research.retained-tool-return.v1","pending":pending_report,
                "pending_archive_error":pending_archive.err().map(|e|e.to_string()),"host_submitted":false,"completed_retention":false,"current_use_granted":false}));
        }
        let host=memory.memory.retain_replay_history_v1(&memory.access,expected,&self.identity.plan,
            &self.identity.retention_lease.lease_id,self.identity.retention_lease.revision).await;
        let report=match &host {Ok(capture)=>capture.report(),Err(error)=>serde_json::json!({"original_host_error":error.to_string()})};
        // Encoding, readback and hashing errors retain the original host result.
        let archived=archive(&self.data,"HOST-RETURN.json",&report);
        // All potentially large report I/O precedes the final availability gate.
        let prepared=(|| -> Result<_> {
            let (report_sha,report_bytes)=archived.as_ref().map_err(|e|e.to_string())?;namespace.check_current()?;
            let capture=host.as_ref().map_err(|e|e.to_string())?;
            let pin=capture.checked()?.pin()?;
            let mut available=self.observed.clone();available.sequence=available.sequence.checked_add(1).ok_or("retention sequence exhausted")?;
            Ok((available,pin,report_sha.clone(),*report_bytes))
        })();
        let publication=match prepared {
            Ok((mut available,pin,host_report_sha256,host_report_bytes))=>memory.memory.retained_replay_boundary_v1(&memory.access,expected,&self.identity.plan,
                &self.identity.retention_lease.lease_id,self.identity.retention_lease.revision,|witnesses| {
                    namespace_time(namespace,witnesses)?;
                    available.phase=Phase::Available {pin,host_report_sha256,host_report_bytes,witnesses:witnesses.clone()};
                    self.floor.compare_and_set(&owner_id(&self.observed.identity_sha256),&self.observed,&available)?;Ok(available.clone())
                }).await.map_err(|e|e.to_string()),
            Err(error)=>Err(error.to_string()),
        };
        if let Ok(value)=&publication {if let Ok(ack)=&value.returned {self.observed=ack.clone();}}
        let publication_report=match &publication {Ok(value)=>boundary_report(value),Err(error)=>serde_json::json!({"pre_entry_error":error})};
        let publication_archive=archive(&self.data,"AVAILABILITY-RETURN.json",&publication_report);
        let namespace_postcheck=namespace.check_current();
        let completed=host.as_ref().is_ok_and(|value|value.checked().is_ok()) && archived.is_ok() && publication_archive.is_ok()
            && publication.as_ref().is_ok_and(|value|value.returned.is_ok() && value.source_postcheck.is_ok() && value.authority_postcheck.is_ok())
            && namespace_postcheck.is_ok();
        Ok(serde_json::json!({"schema":"hepta.research.retained-tool-return.v1","pending":pending_report,"host":report,
            "host_archive_error":archived.err().map(|e|e.to_string()),"availability":publication_report,
            "availability_archive_error":publication_archive.err().map(|e|e.to_string()),
            "namespace_postcheck_error":namespace_postcheck.err().map(|e|e.to_string()),"completed_retention":completed,"current_use_granted":false}))
    }
}
