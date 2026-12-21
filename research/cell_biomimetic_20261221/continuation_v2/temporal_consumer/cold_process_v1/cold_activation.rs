//! Open only the retained authority state and external frontier. No genesis,
//! put_lease, selector construction or signing call exists in this cold path.
use super::*;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_contracts::{AuthorityClock, AuthorityTrustError, FileAuthorityFrontierStoreV1};
use wire::require;

pub(super) fn restore(root: &Path, export: &WarmExport) -> PipelineResult<AuthorityLeaseRegistry> {
    let clock: Arc<dyn AuthorityClock> = Arc::new(selection::Clock);
    let frontier = FileAuthorityFrontierStoreV1::open(File::open(root.join("activation-frontier"))?,
        "temporal-local-administrator".into())?;
    let registry = AuthorityLeaseRegistry::open_state_dir_with_trust(&root.join("activation-state"),
        "temporal-local-administrator".into(), clock, Arc::new(frontier))?;
    require(registry.frontier()? == export.activation_frontier
        && registry.read_lease("temporal-selected-model-use")?.ok_or("original activation absent")?.lease == export.activation_lease,
        "same original activation frontier and lease")?;
    Ok(registry)
}

pub(super) fn missing_frontier(root: &Path) -> PipelineResult {
    let (export, seal) = process_seal::load(root)?;
    let target = root.join("missing-frontier-copy");
    std::fs::create_dir(&target)?;
    private_dir(&target)?;
    archive(&root.join("activation-state"), &target.join("activation-state"))?;
    archive(&root.join("activation-frontier"), &target.join("activation-frontier"))?;
    let original = target.join("activation-frontier/authority-frontier.v1");
    let saved = target.join("REMOVED_FROM_COPY.authority-frontier.v1");
    require(wire::bytes(&original)? == wire::bytes(&root.join("activation-frontier/authority-frontier.v1"))?, "exact copied original frontier")?;
    std::fs::rename(&original, &saved)?;
    let refused = match restore(&target, &export) {
        Ok(_) => return Err("missing original activation frontier was accepted".into()),
        Err(error) => {
            require(matches!(error.downcast_ref::<AuthorityTrustError>(), Some(AuthorityTrustError::Unavailable)),
                "missing frontier rejected at the actual external-frontier open")?;
            error.to_string()
        }
    };
    require(!original.exists(), "cold open did not recreate missing frontier")?;
    let protected = process_seal::protected_after(&seal)?;
    wire::write(&target, "REFUSAL_RESULT.json", &serde_json::json!({
        "scope":"separate-process-activation-copy-only","pid":std::process::id(),"warm_pid":export.warm_pid,
        "missing_frontier_refused":true,"error":refused,"removed_copy_bytes_retained":saved,
        "original_protection":protected,"source_restores":0,"paired_head_evaluations":0,"task_scorer_calls":0,
        "training_entries":0,"artifact_publications":0,"new_selector_signatures":0,"activation_lease_issues":0,
    }))?;
    Ok(())
}
