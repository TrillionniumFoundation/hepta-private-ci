// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Observation-only authentication for the separately versioned weight join.
//! This child of hia_provider can validate a retained report without exposing
//! a constructor for authenticated evidence or calling an execution entry.
use super::*;
use std::sync::Arc;
use crate::mcp::runtime::hia_release_owner::{self, OwnerLock};

/// Deliberately not Deserialize or publicly constructible. A caller-provided
/// digest, JSON receipt or `verified: true` cannot construct this capability.
pub(crate) struct AuthenticatedEvaluation {
    result: Value,
    arguments: Value,
    binding: Value,
    // Keep the original lock through evidence admission. No second flock on
    // the same owner, publication, terminal-lease consumption or execution.
    _lock: Arc<OwnerLock>,
}

impl AuthenticatedEvaluation {
    pub(crate) fn result(&self) -> &Value { &self.result }
    pub(crate) fn arguments(&self) -> &Value { &self.arguments }
    pub(crate) fn binding(&self) -> &Value { &self.binding }
}

fn require_complete_evaluation(response: &Value) -> Result<()> {
    let result = &response["result"];
    if response["status"] != "completed"
        || result["report_complete"] != true
        || result["planned_workload_complete"] != true
        || result["termination_confirmed"] != true
        || result["adopted"] != false
        || !matches!(result["outcome"].as_str(), Some("improved" | "unchanged" | "regressed"))
    {
        bail!("retained HIA evaluation is not a complete, terminated observation; no weight admission");
    }
    Ok(())
}

/// Observe exactly one existing owner. Absence or uncertainty is a refusal,
/// never permission to execute, allocate, adopt, repair or consume a lease.
pub(crate) async fn observe_existing_evaluation(arguments: &Value) -> Result<AuthenticatedEvaluation> {
    if canonical(arguments)?.len() > 64 * 1024 {
        bail!("original HIA evaluation arguments exceed the explicit 64 KiB join bound");
    }
    let config = runtime_config()?;
    let key = mutation_owner_key("hia_evaluate", arguments)?
        .context("weight join requires the original HIA evaluation request_key")?;
    let lock = hia_release_owner::acquire(&key, false).await?
        .context("original HIA owner is absent; no new dispatch authorized")?;
    let owner = lock.read().await?
        .context("original HIA owner is incomplete; no new dispatch authorized")?;
    let contract = owner.observe_retained("hia_evaluate", arguments, &config)?;
    let raw = crate::native::observe_request(owner.prepared.params.clone()).await?
        .context("original HIA native job is absent; historical execution remains unknown")?;
    let raw: Value = serde_json::from_str(&raw).context("invalid original native observation")?;
    if raw["job"]["id"] != owner.job_id {
        bail!("original HIA owner and native job identity differ");
    }
    // This helper authenticates the original native request, complete stdout,
    // successful exit, report profile/code/catalog and result references.
    let response = observe_prepared_with_contract(contract, owner.prepared.clone(), raw).await?;
    require_complete_evaluation(&response)?;
    let retained = {
        let held = lock.clone();
        let expected = owner.clone();
        tokio::task::spawn_blocking(move || held.retained_sha256(&expected))
            .await.context("original HIA owner byte authentication unavailable")??
    };
    let binding = json!({
        "schema":"hepta.weight.retained-hia-owner.v1",
        "owner_key":key,
        "owner_sha256":retained,
        "job_id":owner.job_id,
        "host":owner.prepared.params.host,
        "native_request_digest":crate::mcp::runtime::jobs::request_digest(&owner.prepared.params)?,
        "worker_request_sha256":owner.prepared.worker.request_sha256,
        "profile_sha256":owner.prepared.worker.profile_sha256,
        "transport_arguments_sha256":sha256(&canonical(arguments)?),
        "response_sha256":sha256(&canonical(&response)?),
        "installation":{
            "catalog_sha256":owner.prepared.profile.catalog_sha256,
            "worker_sha256":owner.prepared.profile.worker_sha256,
            "backend_sha256":owner.prepared.profile.backend_sha256
        },
        "native_helpers_sha256":owner.prepared.profile.native_helpers_sha256,
        "observation_only":true,
        "new_dispatch_authorized":false,
        "terminal_lease_consumed":false
    });
    Ok(AuthenticatedEvaluation {
        result: response["result"].clone(), arguments: arguments.clone(), binding, _lock: lock
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn retained_join_requires_complete_terminated_result() {
        let base = json!({"status":"completed","result":{
            "report_complete":true,"planned_workload_complete":true,
            "termination_confirmed":true,"adopted":false,"outcome":"unchanged"}});
        assert!(require_complete_evaluation(&base).is_ok());
        for field in ["report_complete", "planned_workload_complete", "termination_confirmed"] {
            let mut changed = base.clone(); changed["result"][field] = json!(false);
            assert!(require_complete_evaluation(&changed).is_err());
        }
        for status in ["accepted", "unknown", "rejected"] {
            let mut changed = base.clone(); changed["status"] = json!(status);
            assert!(require_complete_evaluation(&changed).is_err());
        }
        for outcome in ["incorrect", "budget_exceeded", "cancelled", "inconclusive"] {
            let mut changed = base.clone(); changed["result"]["outcome"] = json!(outcome);
            assert!(require_complete_evaluation(&changed).is_err());
        }
    }
}
