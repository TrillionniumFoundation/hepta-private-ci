//! Actual same-owner admission. Historical H/A returns never become a U token.
use super::*;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_memory::{RetainedReplayCommitV1,RetainedReplayRecordV1,RetainedReplayRequestV1};
use std::collections::BTreeSet;

#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(tag="profile",rename_all="snake_case",deny_unknown_fields)]
pub(crate) enum RetainedReplayCustodyV1 {
    HistoricalStorageOnly,
    IndependentAvailability {custody_sha256:Sha256Digest},
}
#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct RetainedReplayPlanV1 {
    pub(super) schema:String,pub(super) operation_key:String,pub(super) owner_id:AgentId,
    pub(super) owner_binding_sha256:Sha256Digest,pub(super) owner_lease_sha256:Sha256Digest,pub(super) original_cut:CognitiveRecoveryAnchor,
    pub(super) sources:Vec<(Sha256Digest,u64,Sha256Digest)>,
    pub(super) prepared_at_unix_ms:u64,pub(super) retain_until_unix_seconds:i64,
    pub(crate) custody:RetainedReplayCustodyV1,
}
impl RetainedReplayPlanV1 {
    pub(crate) fn retain_until_unix_seconds(&self) -> i64 {self.retain_until_unix_seconds}
}

pub(crate) struct RetainedReplayBoundaryV1<T> {
    pub(crate) returned:Result<T>,pub(crate) witnesses:[VerifiedUseTokenWitnessV1;2],
    pub(crate) source_postcheck:Result<()>,pub(crate) authority_postcheck:Result<[VerifiedUseTokenWitnessV1;2]>,
}

pub(crate) struct RetainedReplayHostAttemptV1 {
    operation:Sha256Digest,plan:RetainedReplayPlanV1,admission:[VerifiedUseTokenWitnessV1;2],
    admission_result:Result<()>,current_publication_witnesses:Option<[VerifiedUseTokenWitnessV1;2]>,
    authorization_record:Result<Vec<u8>>,storage:Result<RetainedReplayCommitV1>,
    current_publication:Result<MemoryCurrentCutFrontierV1>,authority_postcheck:Result<[VerifiedUseTokenWitnessV1;2]>,elapsed_nanos:u128,
}
impl RetainedReplayHostAttemptV1 {
    /// A historical successful receipt only. Future uses need their own U/live entry.
    pub(crate) fn checked(&self) -> Result<&RetainedReplayRecordV1> {
        match &self.storage {
            Ok(storage) if storage.commit.is_ok() && storage.original_source_postcheck.is_ok()
                && self.admission_result.is_ok() && self.current_publication.is_ok() && self.authority_postcheck.is_ok()=>Ok(&storage.prepared),
            _=>Err(E::Fenced("retention original report retained; current use not granted")),
        }
    }
    pub(crate) fn report(&self) -> serde_json::Value {
        let storage=match &self.storage {
            Ok(value)=>serde_json::json!({"prepared_availability":value.prepared.availability(),"complete_history":value.prepared.history(),
                "sql_commit_error":value.commit.as_ref().err().map(ToString::to_string),
                "original_source_postcheck_error":value.original_source_postcheck.as_ref().err().map(ToString::to_string)}),
            Err(error)=>serde_json::json!({"pre_commit_or_unknown_error":error.to_string()}),
        };
        serde_json::json!({"schema":"hepta.host.retained-replay-attempt.v1","operation":self.operation,"plan":self.plan,
            "admission":self.admission,"complete_authorization_record":self.authorization_record.as_ref().ok(),"storage":storage,
            "authorization_record_error":self.authorization_record.as_ref().err().map(ToString::to_string),
            "admission_error":self.admission_result.as_ref().err().map(ToString::to_string),
            "current_publication_witnesses":self.current_publication_witnesses,
            "current_publication":self.current_publication.as_ref().ok(),
            "current_publication_error":self.current_publication.as_ref().err().map(ToString::to_string),
            "authority_postcheck":self.authority_postcheck.as_ref().ok(),
            "authority_postcheck_error":self.authority_postcheck.as_ref().err().map(ToString::to_string),"elapsed_nanos":self.elapsed_nanos,
            "current_use_granted":false,"model_update":false,"native_goal_error_labels":0,"cross_root_continuation":"HOLD"})
    }
}

fn source_identity(usage:&SharedExperienceUseV1) -> Result<(Sha256Digest,u64,Sha256Digest)> {
    Ok(usage.retention_identity_v1()?)
}
fn source_time(expected:&[SharedExperienceUseV1],protected_unix_ms:u64) -> Result<()> {
    // Original source windows are integer seconds: [from*1000, end*1000).
    // Flooring this actual protected clock preserves exactly those boundaries.
    let now=i64::try_from(protected_unix_ms/1000).map_err(|_|E::Invalid("source clock overflow"))?;
    for usage in expected {usage.revalidate_time_window(now)?;}Ok(())
}
fn source_time_at_pair(expected:&[SharedExperienceUseV1],pair:&[VerifiedUseTokenWitnessV1;2]) -> Result<()> {
    if pair[0].verified_at_unix_ms!=pair[1].verified_at_unix_ms {return Err(E::Invalid("retention pair clock mismatch"));}
    source_time(expected,pair[0].verified_at_unix_ms)
}
impl HostCurrentCutMemoryV1 {
    /// Read and pin actual current sources before the administrator decides on
    /// the NEW exact binding. This plan itself is serializable data, not a lease.
    pub(crate) async fn prepare_retention_plan_v1(&self,expected:&[SharedExperienceUseV1],operation_key:String,
        retain_until_unix_seconds:i64) -> Result<RetainedReplayPlanV1> {
        if expected.is_empty() || expected.len()>16 {return Err(E::Invalid("retention original grant count"));}
        let mut guard=self.current.lock().await;self.require_current(&mut guard)?;
        let mut ids=BTreeSet::new();let mut sources=Vec::with_capacity(expected.len());
        for usage in expected {
            self.check_purpose(usage.consumer(),usage.purpose())?;
            if usage.owner_id()!=self.owner_agent_id() || !ids.insert(usage.policy_id()) {return Err(E::Invalid("retention owner/duplicate source"));}
            self.store.revalidate_shared_experience(usage).await?;sources.push(source_identity(usage)?);
        }
        self.require_current(&mut guard)?;
        let plan=RetainedReplayPlanV1 {schema:"hepta.host.retained-replay-plan.v1".into(),operation_key,owner_id:self.owner_agent_id().clone(),
            owner_binding_sha256:self.authority.binding_digest()?,owner_lease_sha256:self.authority.retention_owner_lease_sha256()?,
            original_cut:guard.value.anchor()?.clone(),sources,
            prepared_at_unix_ms:self.authority.current_unix_milliseconds()?,retain_until_unix_seconds,
            custody:RetainedReplayCustodyV1::HistoricalStorageOnly};
        self.authority.retention_binding_v1(&plan)?;
        source_time(expected,self.authority.current_unix_milliseconds()?)?;Ok(plan)
    }
    pub(crate) fn retained_replay_binding_v1(&self,plan:&RetainedReplayPlanV1) -> Result<AuthorityLeaseBinding> {
        self.authority.retention_binding_v1(plan)
    }
    /// Only a bounded local retention floor CAS belongs in this callback. Hold
    /// the actual Host writer exclusion, then both actual Registry grants; no
    /// source/Registry reentry or arbitrary worker is allowed inside the fence.
    pub(crate) async fn retained_replay_boundary_v1<T>(&self,access:&CognitiveAccess,expected:&[SharedExperienceUseV1],
        plan:&RetainedReplayPlanV1,lease_id:&str,revision:u64,
        boundary:impl FnOnce(&[VerifiedUseTokenWitnessV1;2])->Result<T>) -> Result<RetainedReplayBoundaryV1<T>> {
        self.check_access(access)?;
        let mut guard=self.current.lock().await;self.require_current(&mut guard)?;
        if expected.is_empty() || expected.len()>16 || expected.iter().map(source_identity).collect::<Result<Vec<_>>>()?!=plan.sources {
            return Err(E::Invalid("retention floor requires the complete original source identities"));
        }
        for usage in expected {self.check_purpose(usage.consumer(),usage.purpose())?;self.store.revalidate_shared_experience(usage).await?;}
        self.require_current(&mut guard)?;
        let authority=self.authority.retention_authority_v1(plan,lease_id,revision)?;
        let (returned,witnesses)=authority.dispatch(&self.authority,|witnesses| {
            source_time_at_pair(expected,witnesses)?;boundary(witnesses)
        })?;
        let source_postcheck=self.require_current(&mut guard);
        let authority_postcheck=authority.dispatch(&self.authority,|witnesses|source_time_at_pair(expected,witnesses))
            .and_then(|(result,witnesses)|result.map(|()|witnesses));
        Ok(RetainedReplayBoundaryV1 {returned,witnesses,source_postcheck,authority_postcheck})
    }
    /// The caller durably journals its exact plan/lease before calling. No retry
    /// or Pending reconciliation is implicit. Full original returns survive all
    /// later source, clock, authority, hash and CURRENT publication failures.
    pub(crate) async fn retain_replay_history_v1(&self,access:&CognitiveAccess,expected:&[SharedExperienceUseV1],
        plan:&RetainedReplayPlanV1,lease_id:&str,revision:u64) -> Result<RetainedReplayHostAttemptV1> {
        let started=std::time::Instant::now();self.check_access(access)?;
        let mut guard=self.current.lock().await;self.require_current(&mut guard)?;
        if expected.is_empty() || expected.len()>16 || guard.value.anchor()?!=&plan.original_cut
            || expected.iter().map(source_identity).collect::<Result<Vec<_>>>()?!=plan.sources {
            return Err(E::Invalid("retention exact original CURRENT/plan differs"));
        }
        for usage in expected {self.check_purpose(usage.consumer(),usage.purpose())?;self.store.revalidate_shared_experience(usage).await?;}
        self.require_current(&mut guard)?;
        let authority=self.authority.retention_authority_v1(plan,lease_id,revision)?;
        let operation=hash(&("hepta.host.retain-current-replay.v1",plan,lease_id,revision))?;
        let pending=guard.value.next(CutPhase::Pending {previous:guard.value.anchor()?.clone(),operation:operation.clone()})?;
        let (admitted,admission)=authority.dispatch(&self.authority,|witnesses| {
            source_time_at_pair(expected,witnesses)?;guard.failed=true;
            self.frontier.compare_and_set(&self.authority.scope().cut_owner_id,&guard.value,&pending)?;Ok(())
        })?;
        if let Err(error)=admitted {
            drop(guard);
            let authorization_record=authority.record(plan,&admission);
            let authority_postcheck=authority.dispatch(&self.authority,|_|Ok(())).and_then(|(result,witnesses)|result.map(|()|witnesses));
            return Ok(RetainedReplayHostAttemptV1 {operation,plan:plan.clone(),admission,admission_result:Err(error),
                current_publication_witnesses:None,authorization_record,storage:Err(E::Fenced("SQL was not submitted after failed Pending admission")),
                current_publication:Err(E::Fenced("Pending admission failed or is uncertain; reconcile original intent")),
                authority_postcheck,elapsed_nanos:started.elapsed().as_nanos()});
        }
        guard.value=pending;guard.failed=false;
        let authorization_record=authority.record(plan,&admission);
        let storage=match &authorization_record {
            Ok(bytes)=> {
                let request=RetainedReplayRequestV1 {operation_key:plan.operation_key.clone(),authorization_record:bytes.clone(),
                    retain_until_unix_seconds:plan.retain_until_unix_seconds};
                self.store.retain_current_replay_history_v1(access,expected,&request).await.map_err(E::from)
            }
            Err(_)=>Err(E::Fenced("complete authorization encoding failed; original error retained")),
        };
        let mut current_publication_witnesses=None;
        let current_publication=if storage.as_ref().is_ok_and(|result|result.commit.is_ok() && result.original_source_postcheck.is_ok()) {
            let result=async {
                let anchor=self.store.recovery_anchor().await?;
                let current=guard.value.next(CutPhase::Current {anchor})?;
                let (published,witnesses)=authority.dispatch(&self.authority,|witnesses| {
                    // Same Host mutex excludes mutations, and the completed SQL
                    // transaction changed only new H/A. Check original expiry
                    // again after the full recovery hash, at the actual CAS.
                    source_time_at_pair(expected,witnesses)?;guard.failed=true;
                    self.frontier.compare_and_set(&self.authority.scope().cut_owner_id,&guard.value,&current)?;Ok(())
                })?;
                current_publication_witnesses=Some(witnesses);
                published?;guard.value=current.clone();guard.failed=false;Ok::<_,E>(current)
            }.await;result
        } else {Err(E::Fenced("retention SQL/current-source did not complete; original Pending retained"))};
        drop(guard);
        let authority_postcheck=authority.dispatch(&self.authority,|_|Ok(())).and_then(|(result,witnesses)|result.map(|()|witnesses));
        Ok(RetainedReplayHostAttemptV1 {operation,plan:plan.clone(),admission,admission_result:Ok(()),current_publication_witnesses,
            authorization_record,storage,current_publication,
            authority_postcheck,elapsed_nanos:started.elapsed().as_nanos()})
    }
}
