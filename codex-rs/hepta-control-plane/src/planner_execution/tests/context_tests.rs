use super::*;
use pretty_assertions::assert_eq;

#[derive(Clone, Copy)]
enum ContextField {
    Revocations,
    Policy,
    Executor,
}

fn changed_context(field: ContextField) -> CurrentExecutionContextV1 {
    let mut context = current_context(/*observed_at_micros*/ 1_200);
    match field {
        ContextField::Revocations => context.revocation_frontier_digest = digest("new-revocations"),
        ContextField::Policy => context.authority_policy_digest = digest("new-authority-policy"),
        ContextField::Executor => {
            context.executor_generation_digest = digest("new-executor-generation")
        }
    }
    context
}

fn check_context_drift(field: ContextField, changed_read: usize) {
    let root = TempRoot::new("context-drift");
    let (receipt, requests) = request_set(/*payloads*/ 1);
    let mut store = open_store_with_decision(&root, &receipt);
    let mut coordinator = PlannerExecutionCoordinatorV1::new(
        &mut store,
        GrantAuthority::default(),
        FixtureExecutor::new(vec![]),
        FixtureReconciler {
            calls: 0,
            disposition: ReconciliationDispositionV1::Succeeded,
        },
    );
    let mut reads = 0;
    let result = coordinator.execute_request_set_with_context(&requests, || {
        reads += 1;
        Ok(if reads >= changed_read {
            changed_context(field)
        } else {
            current_context(/*observed_at_micros*/ 1_200)
        })
    });
    assert!(
        matches!(result, Err(PlannerExecutionError::ExecutionContextChanged)),
        "{result:?}"
    );
    let (authority, executor, reconciler) = coordinator.into_ports();
    assert_eq!(
        (authority.calls, executor.calls, reconciler.calls),
        (usize::from(changed_read > 3), 0, 0)
    );
    if changed_read == 5 {
        let grant = must(store.evidence_bodies())
            .find(|body| body.kind().is_grant())
            .expect("grant persisted before the final observation");
        assert_eq!(grant.kind(), PlannerBodyKindV1::AuthorityGrantV2);
        assert_eq!(
            must(archived_grant_context(
                grant.kind(),
                grant.bytes(),
                &requests.requests()[0],
                grant.semantic_digest()
            )),
            ExecutionContextEvidenceV1::Bound(
                current_context(/*observed_at_micros*/ 1_200).binding()
            )
        );
    }
}

struct ContextAuthority {
    calls: usize,
    evidence: ExecutionContextEvidenceV1,
}
impl IndependentPlannerAuthorityV1 for ContextAuthority {
    fn authorize(
        &mut self,
        request: &GrantRequestV1,
        request_digest: Digest32,
        _: u64,
    ) -> Result<IndependentAuthorityDecisionV1, String> {
        self.calls += 1;
        let mut grant = signed_grant(request, request_digest);
        grant.execution_context = self.evidence;
        grant.grant_digest = authority_grant_digest(&grant);
        Ok(IndependentAuthorityDecisionV1::Granted(grant))
    }
}
fn check_grant_context(evidence: ExecutionContextEvidenceV1) {
    let root = TempRoot::new("grant-context");
    let (receipt, requests) = request_set(/*payloads*/ 1);
    let mut store = open_store_with_decision(&root, &receipt);
    let mut coordinator = PlannerExecutionCoordinatorV1::new(
        &mut store,
        ContextAuthority { calls: 0, evidence },
        FixtureExecutor::new(vec![]),
        FixtureReconciler {
            calls: 0,
            disposition: ReconciliationDispositionV1::Succeeded,
        },
    );
    let result = coordinator.execute_request_set_with_context(&requests, || {
        Ok(current_context(/*observed_at_micros*/ 1_200))
    });
    assert!(
        matches!(result, Err(PlannerExecutionError::GrantBindingMismatch)),
        "{result:?}"
    );
    let (authority, executor, reconciler) = coordinator.into_ports();
    assert_eq!(
        (authority.calls, executor.calls, reconciler.calls),
        (1, 0, 0)
    );
}

#[test]
fn revocation_context_drift_before_authority_has_no_port_calls() {
    check_context_drift(ContextField::Revocations, /*changed_read*/ 3);
}

#[test]
fn revocation_context_drift_after_grant_fsync_prevents_dispatch() {
    check_context_drift(ContextField::Revocations, /*changed_read*/ 5);
}

#[test]
fn grant_revocation_context_mismatch_prevents_dispatch() {
    check_grant_context(ExecutionContextEvidenceV1::Bound(
        changed_context(ContextField::Revocations).binding(),
    ));
}

#[test]
fn policy_context_drift_before_authority_has_no_port_calls() {
    check_context_drift(ContextField::Policy, /*changed_read*/ 3);
}

#[test]
fn policy_context_drift_after_grant_fsync_prevents_dispatch() {
    check_context_drift(ContextField::Policy, /*changed_read*/ 5);
}

#[test]
fn grant_policy_context_mismatch_prevents_dispatch() {
    check_grant_context(ExecutionContextEvidenceV1::Bound(
        changed_context(ContextField::Policy).binding(),
    ));
}

#[test]
fn executor_context_drift_before_authority_has_no_port_calls() {
    check_context_drift(ContextField::Executor, /*changed_read*/ 3);
}

#[test]
fn executor_context_drift_after_grant_fsync_prevents_dispatch() {
    check_context_drift(ContextField::Executor, /*changed_read*/ 5);
}

#[test]
fn grant_executor_context_mismatch_prevents_dispatch() {
    check_grant_context(ExecutionContextEvidenceV1::Bound(
        changed_context(ContextField::Executor).binding(),
    ));
}

#[test]
fn legacy_unqualified_grant_cannot_authorize_an_effect() {
    check_grant_context(ExecutionContextEvidenceV1::LegacyUnqualified);
}

struct WrongGenerationExecutor {
    calls: usize,
}
impl PlannerEffectExecutorV1 for WrongGenerationExecutor {
    fn execute(
        &mut self,
        request: &GrantRequestV1,
        grant: &VerifiedExecutionGrantV1,
        _: u64,
    ) -> Result<SignedTerminalObservationV1, String> {
        self.calls += 1;
        let mut observed = terminal(
            request,
            grant,
            TerminalDispositionV1::Succeeded,
            "wrong generation receipt",
        );
        observed.executor_generation_digest = digest("different-executor-generation");
        observed.terminal_digest = terminal_observation_digest(&observed);
        Ok(observed)
    }
}
#[test]
fn terminal_from_another_executor_generation_is_not_recorded_as_success() {
    let root = TempRoot::new("terminal-context");
    let (receipt, requests) = request_set(/*payloads*/ 1);
    let mut store = open_store_with_decision(&root, &receipt);
    let mut coordinator = PlannerExecutionCoordinatorV1::new(
        &mut store,
        GrantAuthority::default(),
        WrongGenerationExecutor { calls: 0 },
        FixtureReconciler {
            calls: 0,
            disposition: ReconciliationDispositionV1::Succeeded,
        },
    );
    let result = coordinator.execute_request_set_with_context(&requests, || {
        Ok(current_context(/*observed_at_micros*/ 1_200))
    });
    assert!(
        matches!(result, Err(PlannerExecutionError::TerminalBindingMismatch)),
        "{result:?}"
    );
    let (authority, executor, reconciler) = coordinator.into_ports();
    assert_eq!(
        (authority.calls, executor.calls, reconciler.calls),
        (1, 1, 0)
    );
    assert_eq!(
        must(store.evidence_bodies())
            .filter(|body| body.kind() == PlannerBodyKindV1::TerminalReceipt)
            .count(),
        0
    );
}
#[test]
fn time_only_execution_entry_points_require_live_context() {
    for clock_api in [false, true] {
        let root = TempRoot::new("legacy-time-api");
        let (receipt, requests) = request_set(/*payloads*/ 1);
        let mut store = open_store_with_decision(&root, &receipt);
        let mut coordinator = PlannerExecutionCoordinatorV1::new(
            &mut store,
            GrantAuthority::default(),
            FixtureExecutor::new(vec![]),
            FixtureReconciler {
                calls: 0,
                disposition: ReconciliationDispositionV1::Succeeded,
            },
        );
        let result = if clock_api {
            coordinator.execute_request_set_with_clock(&requests, || Ok(1_200))
        } else {
            coordinator.execute_request_set(&requests, /*_now_micros*/ 1_200)
        };
        assert!(
            matches!(result, Err(PlannerExecutionError::ExecutionContextRequired)),
            "{result:?}"
        );
        let (authority, executor, reconciler) = coordinator.into_ports();
        assert_eq!(
            (authority.calls, executor.calls, reconciler.calls),
            (0, 0, 0)
        );
    }
}
#[test]
fn missing_current_binding_is_rejected_before_authority() {
    let root = TempRoot::new("zero-context");
    let (receipt, requests) = request_set(/*payloads*/ 1);
    let mut store = open_store_with_decision(&root, &receipt);
    let mut coordinator = PlannerExecutionCoordinatorV1::new(
        &mut store,
        GrantAuthority::default(),
        FixtureExecutor::new(vec![]),
        FixtureReconciler {
            calls: 0,
            disposition: ReconciliationDispositionV1::Succeeded,
        },
    );
    let result = coordinator.execute_request_set_with_context(&requests, || {
        let mut context = current_context(/*observed_at_micros*/ 1_200);
        context.authority_policy_digest = Digest32::ZERO;
        Ok(context)
    });
    assert!(
        matches!(result, Err(PlannerExecutionError::InvalidExecutionContext)),
        "{result:?}"
    );
    let (authority, executor, reconciler) = coordinator.into_ports();
    assert_eq!(
        (authority.calls, executor.calls, reconciler.calls),
        (0, 0, 0)
    );
}

#[test]
fn recovery_keeps_the_historical_grant_context_after_owner_changes() {
    let root = TempRoot::new("historical-context");
    let (receipt, requests) = request_set(/*payloads*/ 1);
    {
        let mut store = open_store_with_decision(&root, &receipt);
        let mut coordinator = PlannerExecutionCoordinatorV1::new(
            &mut store,
            GrantAuthority::default(),
            LostExecutor,
            FixtureReconciler {
                calls: 0,
                disposition: ReconciliationDispositionV1::Succeeded,
            },
        );
        let batch = must(coordinator.execute_request_set_with_context(&requests, || {
            Ok(current_context(/*observed_at_micros*/ 1_200))
        }));
        assert!(matches!(
            batch.outcomes.as_slice(),
            [PlannerRequestOutcomeV1::Indeterminate(_)]
        ));
    }
    let mut store = root.open();
    let mut coordinator = PlannerExecutionCoordinatorV1::new(
        &mut store,
        GrantAuthority::default(),
        FixtureExecutor::new(vec![]),
        FixtureReconciler {
            calls: 0,
            disposition: ReconciliationDispositionV1::Succeeded,
        },
    );
    let pending = must(coordinator.discover_reconciliation_candidates()).remove(/*index*/ 0);
    assert_eq!(
        pending.execution_context,
        ExecutionContextEvidenceV1::Bound(current_context(/*observed_at_micros*/ 1_200).binding())
    );
    let mut forged = pending.clone();
    forged.execution_context =
        ExecutionContextEvidenceV1::Bound(changed_context(ContextField::Policy).binding());
    assert!(matches!(
        coordinator.reconcile(&forged, pending.expires_at_micros + 1),
        Err(PlannerExecutionError::ReconciliationBindingMismatch)
    ));
    assert!(matches!(
        coordinator.execute_request_set_with_context(&requests, || Ok(changed_context(
            ContextField::Policy
        ))),
        Err(PlannerExecutionError::RecoveryRequired { .. })
    ));
    assert_eq!(
        must(coordinator.reconcile(&pending, pending.expires_at_micros + 1)).disposition,
        ReconciliationDispositionV1::Succeeded
    );
    let (authority, executor, reconciler) = coordinator.into_ports();
    assert_eq!(
        (authority.calls, executor.calls, reconciler.calls),
        (0, 0, 1)
    );
}
#[test]
fn legacy_archived_grants_remain_read_only_after_reopen() {
    check_legacy_grant_recovery(b"legacy opaque owner body");
}
#[test]
fn legacy_opaque_grant_prefix_is_not_a_new_encoding() {
    check_legacy_grant_recovery(GRANT_RECORD_PREFIX);
}
fn check_legacy_grant_recovery(legacy_body: &[u8]) {
    let root = TempRoot::new("legacy-grant-recovery");
    let (receipt, requests) = request_set(/*payloads*/ 1);
    let request = &requests.requests()[0];
    let request_digest = grant_request_digest(request);
    {
        let mut store = open_store_with_decision(&root, &receipt);
        must(store.record_evidence(
            PlannerBodyKindV1::AuthorityRequest,
            request_digest,
            receipt.receipt_digest(),
            &canonical_grant_request_body(request),
        ));
        let mut grant = signed_grant(request, request_digest);
        grant.execution_context = ExecutionContextEvidenceV1::LegacyUnqualified;
        grant.canonical_body = legacy_body.to_vec();
        grant.grant_digest = authority_grant_digest(&grant);
        must(store.record_evidence(
            PlannerBodyKindV1::AuthorityGrant,
            grant.grant_digest,
            request_digest,
            &grant.canonical_body,
        ));
    }
    let mut store = root.open();
    let mut coordinator = PlannerExecutionCoordinatorV1::new(
        &mut store,
        GrantAuthority::default(),
        FixtureExecutor::new(vec![]),
        FixtureReconciler {
            calls: 0,
            disposition: ReconciliationDispositionV1::Succeeded,
        },
    );
    let pending = must(coordinator.discover_reconciliation_candidates()).remove(/*index*/ 0);
    assert_eq!(
        pending.execution_context,
        ExecutionContextEvidenceV1::LegacyUnqualified
    );
    assert!(matches!(
        coordinator.execute_request_set_with_context(&requests, || Ok(current_context(
            /*observed_at_micros*/ 1_200
        ))),
        Err(PlannerExecutionError::RecoveryRequired { .. })
    ));
    assert_eq!(
        must(coordinator.reconcile(&pending, pending.expires_at_micros + 1)).disposition,
        ReconciliationDispositionV1::Succeeded
    );
    let (authority, executor, reconciler) = coordinator.into_ports();
    assert_eq!(
        (authority.calls, executor.calls, reconciler.calls),
        (0, 0, 1)
    );
}
#[test]
fn versioned_grant_recovery_rejects_truncation_and_binding_substitution() {
    let (_, requests) = request_set(/*payloads*/ 1);
    let request = &requests.requests()[0];
    let grant = signed_grant(request, grant_request_digest(request));
    let bytes = canonical_grant_record_body(&grant);
    assert_eq!(
        must(archived_grant_context(
            PlannerBodyKindV1::AuthorityGrantV2,
            &bytes,
            request,
            grant.grant_digest
        )),
        grant.execution_context
    );
    for end in 0..bytes.len() {
        assert!(
            archived_grant_context(
                PlannerBodyKindV1::AuthorityGrantV2,
                &bytes[..end],
                request,
                grant.grant_digest
            )
            .is_err(),
            "truncation at {end}"
        );
    }
    for index in 0..GRANT_RECORD_PREFIX.len() {
        let mut damaged = bytes.clone();
        damaged[index] ^= 1;
        assert!(
            archived_grant_context(
                PlannerBodyKindV1::AuthorityGrantV2,
                &damaged,
                request,
                grant.grant_digest
            )
            .is_err(),
            "damaged version at {index}"
        );
    }
    let mut wrong = grant.clone();
    wrong.execution_context =
        ExecutionContextEvidenceV1::Bound(changed_context(ContextField::Executor).binding());
    assert!(
        archived_grant_context(
            PlannerBodyKindV1::AuthorityGrantV2,
            &canonical_grant_record_body(&wrong),
            request,
            grant.grant_digest
        )
        .is_err()
    );
}
