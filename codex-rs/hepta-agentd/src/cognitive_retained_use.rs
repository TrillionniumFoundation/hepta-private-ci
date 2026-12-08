//! Short original-body U through actual A custody, Host, SQL and Registry.
use super::*;
use crate::research_learning_namespace::RetainedToolAvailabilityEntryV1;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_memory::{RetainedReplayConsumerEntryV1,RetainedReplayPinV1,RetainedReplaySourceV1};

#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct RetainedReplayUsePlanV1 {
    pub(super) schema:String,pub(super) request_key:String,pub(super) retention_plan_sha256:Sha256Digest,
    pub(super) availability_pin:RetainedReplayPinV1,pub(super) availability_identity_sha256:Sha256Digest,
    pub(super) availability_floor_sha256:Sha256Digest,pub(super) retention_lease_sha256:Sha256Digest,
    pub(super) prepared_at_unix_ms:u64,pub(crate) expires_at_unix_ms:u64,
    pub(super) maximum_content_bytes:u64,pub(super) maximum_elapsed_micros:u64,
}
/// This borrowed entry exists only while the actual Host, SQL and three-role
/// Registry fences are held. No Clone, decoder, public constructor or worker.
pub(crate) struct HostRetainedReplayUseEntryV1<'a> {
    sources:&'a [RetainedReplaySourceV1],current_time:&'a dyn Fn()->Result<u64>,
}
impl HostRetainedReplayUseEntryV1<'_> {
    /// Exact original Memory bodies plus citation commitments, without H audit.
    pub(crate) fn sources(&self) -> &[RetainedReplaySourceV1] {self.sources}
    pub(crate) fn current_unix_milliseconds(&self) -> Result<u64> {(self.current_time)()}
}
pub(crate) struct RetainedReplayReadReturnV1<T> {outcome:T,entered_at_unix_ms:u64,time_postcheck:Result<u64>}
pub(crate) struct HostRetainedReplayUseOutcomeV1<T> {
    plan:RetainedReplayUsePlanV1,dispatch:Result<(Result<RetainedReplayReadReturnV1<T>>,[VerifiedUseTokenWitnessV1;3])>,
    source_postcheck:Result<()>,transaction_release:Result<()>,owner_postcheck:Result<()>,availability_postcheck:Result<()>,elapsed_nanos:u128,
}
impl<T:Serialize> HostRetainedReplayUseOutcomeV1<T> {
    pub(crate) fn report(&self) -> serde_json::Value {
        let dispatch=match &self.dispatch {
            Ok((result,witnesses))=>match result {
                Ok(original)=>serde_json::json!({"witnesses":witnesses,"original_return":original.outcome,"entered_at_unix_ms":original.entered_at_unix_ms,
                    "time_postcheck":original.time_postcheck.as_ref().ok(),"time_postcheck_error":original.time_postcheck.as_ref().err().map(ToString::to_string)}),
                Err(error)=>serde_json::json!({"witnesses":witnesses,"pre_consumer_error":error.to_string()}),
            },
            Err(error)=>serde_json::json!({"pre_dispatch_error":error.to_string()}),
        };
        serde_json::json!({"schema":"hepta.host.retained-source-use-return.v1","plan":self.plan,"dispatch":dispatch,
            "source_postcheck_error":self.source_postcheck.as_ref().err().map(ToString::to_string),
            "transaction_release_error":self.transaction_release.as_ref().err().map(ToString::to_string),
            "owner_postcheck_error":self.owner_postcheck.as_ref().err().map(ToString::to_string),
            "availability_postcheck_error":self.availability_postcheck.as_ref().err().map(ToString::to_string),"elapsed_nanos":self.elapsed_nanos,
            "future_use_granted":false,"model_update":false,"act_authority":false,"native_goal_error_labels":0})
    }
    /// The returned value is a historical read result, never a future U.
    pub(crate) fn checked(&self) -> Result<&T> {
        match &self.dispatch {
            Ok((Ok(value),_)) if value.time_postcheck.is_ok() && self.source_postcheck.is_ok() && self.transaction_release.is_ok()
                && self.owner_postcheck.is_ok() && self.availability_postcheck.is_ok()=>Ok(&value.outcome),
            _=>Err(E::Fenced("original retained U return kept; subsequent use is not authorized")),
        }
    }
}
fn seconds(now:u64) -> Result<i64> {i64::try_from(now/1000).map_err(|_|E::Invalid("retained U clock overflow"))}
fn external(error:impl std::fmt::Display) -> E {E::Authority(error.to_string())}

impl HostCurrentCutMemoryV1 {
    fn retained_join(&self,a:&RetainedToolAvailabilityEntryV1<'_>,source:&RetainedReplayConsumerEntryV1) -> Result<()> {
        if source.record().sources().iter().map(|s|s.identity().clone()).collect::<Vec<_>>()!=a.plan().sources {
            return Err(E::Invalid("retained U complete original sources differ from admitted plan"));
        }
        for original in source.record().sources() {self.check_purpose(original.consumer(),original.purpose())?;}Ok(())
    }
    pub(crate) fn retained_source_use_binding_v1(&self,a:&RetainedToolAvailabilityEntryV1<'_>,plan:&RetainedReplayUsePlanV1) -> Result<AuthorityLeaseBinding> {
        a.require_host(self)?;self.authority.retained_use_binding_v1(a,plan)
    }
    pub(crate) async fn prepare_retained_source_use_v1(&self,access:&CognitiveAccess,a:&RetainedToolAvailabilityEntryV1<'_>,
        request_key:String,lifetime_ms:u64,budget:SharedReplayConsumerBudgetV1) -> Result<RetainedReplayUsePlanV1> {
        self.check_access(access)?;a.require_host(self)?;a.check_without_host().map_err(external)?;
        if !(1..=30_000).contains(&lifetime_ms) {return Err(E::Invalid("short retained U maximum is 30 seconds"));}
        let mut current=self.current.lock().await;self.require_current(&mut current)?;
        let result=self.store.with_retained_replay_history_v1(access,a.pin(),budget,|source| {
            self.retained_join(a,source)?;a.check_without_host().map_err(external)?;self.require_current_frontier(&mut current)?;
            let retention_lease=a.retention_lease();let authority=self.authority.retention_authority_v1(a.plan(),&retention_lease.lease_id,retention_lease.revision)?;
            let retention_plan_sha256=hash(a.plan())?;let availability_floor_sha256=a.floor_sha256().map_err(external)?;
            let retention_lease_sha256=hash(retention_lease)?;
            let (plan,_)=authority.dispatch(&self.authority,|witnesses| {
                let now=witnesses[0].verified_at_unix_ms;
                if witnesses[1].verified_at_unix_ms!=now {return Err(E::Invalid("retained preparation clock mismatch"));}
                source.recheck_time_at(seconds(now)?)?;a.recheck_time(now)?;self.authority.recheck_immutable_time(now)?;
                Ok(RetainedReplayUsePlanV1 {schema:"hepta.host.retained-source-use-plan.v1".into(),request_key,
                    retention_plan_sha256,availability_pin:a.pin().clone(),availability_identity_sha256:a.identity_sha256().clone(),
                    availability_floor_sha256,retention_lease_sha256,prepared_at_unix_ms:now,
                    expires_at_unix_ms:now.checked_add(lifetime_ms).ok_or(E::Invalid("short U expiry overflow"))?,
                    maximum_content_bytes:budget.maximum_content_bytes,maximum_elapsed_micros:budget.maximum_elapsed_micros})
            })?;plan
        }).await?;
        let plan=result.outcome?;result.source_postcheck?;result.transaction_release?;
        self.require_current(&mut current)?;a.check_without_host().map_err(external)?;
        self.authority.retained_use_binding_v1(a,&plan)?;Ok(plan)
    }
    /// One bounded local read; no training/effect callback belongs here. Source
    /// selection and complete authority I/O finish before the shared Registry
    /// fence. Inside it only actual protected time, immutable checks and the
    /// already selected local consumer run; never reenter any held owner.
    pub(crate) async fn with_retained_source_use_v1<T>(&self,access:&CognitiveAccess,a:&RetainedToolAvailabilityEntryV1<'_>,
        plan:&RetainedReplayUsePlanV1,lease_id:&str,revision:u64,consume:impl FnOnce(&HostRetainedReplayUseEntryV1<'_>)->T)
        -> Result<HostRetainedReplayUseOutcomeV1<T>> {
        let started=std::time::Instant::now();self.check_access(access)?;a.require_host(self)?;a.check_without_host().map_err(external)?;
        let mut current=self.current.lock().await;self.require_current(&mut current)?;
        let authority=self.authority.retained_use_authority_v1(a,plan,lease_id,revision)?;
        let result=self.store.with_retained_replay_history_v1(access,a.pin(),SharedReplayConsumerBudgetV1 {
            maximum_content_bytes:plan.maximum_content_bytes,maximum_elapsed_micros:plan.maximum_elapsed_micros},|source| {
            self.retained_join(a,source)?;a.check_without_host().map_err(external)?;self.require_current_frontier(&mut current)?;
            authority.dispatch(&self.authority,|witnesses| {
                let now=witnesses[0].verified_at_unix_ms;
                if witnesses.iter().any(|w|w.verified_at_unix_ms!=now) {return Err(E::Invalid("retained U clock mismatch"));}
                source.recheck_time_at(seconds(now)?)?;a.recheck_time(now)?;self.authority.recheck_immutable_time(now)?;
                let time=|| {let fresh=self.authority.fresh_immutable_time()?;authority.recheck_time(fresh)?;
                    a.recheck_time(fresh)?;source.recheck_time_at(seconds(fresh)?)?;Ok(fresh)};
                let entry=HostRetainedReplayUseEntryV1 {sources:source.record().sources(),current_time:&time};
                let entered_at_unix_ms=entry.current_unix_milliseconds()?;
                let outcome=consume(&entry);let time_postcheck=entry.current_unix_milliseconds();
                Ok(RetainedReplayReadReturnV1 {outcome,entered_at_unix_ms,time_postcheck})
            })
        }).await?;
        let owner_postcheck=self.require_current(&mut current);
        let availability_postcheck=a.check_without_host().map_err(external);
        Ok(HostRetainedReplayUseOutcomeV1 {plan:plan.clone(),dispatch:result.outcome,
            source_postcheck:result.source_postcheck.map_err(E::Memory),transaction_release:result.transaction_release.map_err(E::Memory),
            owner_postcheck,availability_postcheck,elapsed_nanos:started.elapsed().as_nanos()})
    }
}
