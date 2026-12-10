use super::*;

#[test]
fn evidence_identity_is_idempotent_and_conflicts_do_not_append() {
    let root = TempRoot::new("evidence-identity");
    let (envelope, requests) = request_set(/*payloads*/ 1);
    let mut store = open_store_with_decision(&root, &envelope);
    let request = &requests.requests()[0];
    let identity = grant_request_digest(request);
    let body = canonical_grant_request_body(request);
    must(store.record_evidence(
        PlannerBodyKindV1::AuthorityRequest,
        identity,
        envelope.receipt_digest(),
        &body,
    ));
    let records = store.records().to_vec();
    must(store.record_evidence(
        PlannerBodyKindV1::AuthorityRequest,
        identity,
        envelope.receipt_digest(),
        &body,
    ));
    for (semantic, content) in [
        (identity, b"different request".as_slice()),
        (envelope.receipt_digest(), body.as_slice()),
    ] {
        assert!(matches!(
            store.record_evidence(
                PlannerBodyKindV1::AuthorityRequest,
                semantic,
                envelope.receipt_digest(),
                content,
            ),
            Err(PlannerStoreError::IdentityConflict)
        ));
    }
    assert_eq!(store.records(), records.as_slice());
}

#[test]
fn a_grant_cannot_skip_its_durable_request_parent() {
    let root = TempRoot::new("wrong-parent-kind");
    let (envelope, _) = request_set(/*payloads*/ 1);
    let mut store = open_store_with_decision(&root, &envelope);
    let records = store.records().to_vec();
    for kind in [
        PlannerBodyKindV1::AuthorityGrant,
        PlannerBodyKindV1::AuthorityGrantV2,
    ] {
        assert!(matches!(
            store.record_evidence(
                kind,
                digest("grant"),
                envelope.receipt_digest(),
                b"owner signed body",
            ),
            Err(PlannerStoreError::InvalidTransition)
        ));
    }
    assert_eq!(store.records(), records.as_slice());
}

#[test]
fn authenticated_observation_cannot_rebind_an_execution_chain_to_another_decision() {
    let source_root = TempRoot::new("chain-source");
    let (envelope, requests) = request_set(/*payloads*/ 1);
    let mut source = open_store_with_decision(&source_root, &envelope);
    let request = &requests.requests()[0];
    must(source.record_evidence(
        PlannerBodyKindV1::AuthorityRequest,
        grant_request_digest(request),
        envelope.receipt_digest(),
        &canonical_grant_request_body(request),
    ));
    let observed = source
        .records()
        .last()
        .expect("request observation")
        .clone();
    let target_root = TempRoot::new("chain-target");
    let mut target = open_store_with_decision(&target_root, &envelope);
    let (other_envelope, _) = request_set(/*payloads*/ 2);
    assert_ne!(envelope.receipt_digest(), other_envelope.receipt_digest());
    must(target.record_decision(digest("other-decision"), &other_envelope));
    must(target.record_owner_observation(
        observed.identity(),
        other_envelope.receipt_digest(),
        observed.body(),
    ));
    let mut coordinator = PlannerExecutionCoordinatorV1::new(
        &mut target,
        GrantAuthority::default(),
        FixtureExecutor::new(vec![]),
        FixtureReconciler {
            calls: 0,
            disposition: ReconciliationDispositionV1::Failed,
        },
    );
    assert!(matches!(
        coordinator.execute_request_set_with_context(&requests, || Ok(current_context(
            /*observed_at_micros*/ 1_200
        ))),
        Err(PlannerExecutionError::Store(
            PlannerStoreError::InvalidTransition
        ))
    ));
    let (authority, executor, reconciler) = coordinator.into_ports();
    assert_eq!(
        (authority.calls, executor.calls, reconciler.calls),
        (0, 0, 0)
    );
}

#[test]
fn revoked_decision_is_rejected_before_any_owner_port_call() {
    let root = TempRoot::new("revoked-decision");
    let (envelope, requests) = request_set(/*payloads*/ 1);
    let mut store = open_store_with_decision(&root, &envelope);
    must(store.revoke_plan(digest("revocation"), envelope.receipt_digest()));
    let mut coordinator = PlannerExecutionCoordinatorV1::new(
        &mut store,
        GrantAuthority::default(),
        FixtureExecutor::new(vec![]),
        FixtureReconciler {
            calls: 0,
            disposition: ReconciliationDispositionV1::Failed,
        },
    );
    assert!(matches!(
        coordinator.execute_request_set_with_context(&requests, || Ok(current_context(
            /*observed_at_micros*/ 1_200
        ))),
        Err(PlannerExecutionError::DecisionRevoked)
    ));
    let (authority, executor, reconciler) = coordinator.into_ports();
    assert_eq!(
        (authority.calls, executor.calls, reconciler.calls),
        (0, 0, 0)
    );
}

#[test]
fn revocation_still_allows_read_only_reconciliation_of_prior_effect() {
    let root = TempRoot::new("revoked-reconciliation");
    let (envelope, requests) = request_set(/*payloads*/ 1);
    let mut store = open_store_with_decision(&root, &envelope);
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
    let [PlannerRequestOutcomeV1::Indeterminate(pending)] = batch.outcomes.as_slice() else {
        panic!("lost acknowledgement must remain indeterminate");
    };
    must(
        coordinator
            .store
            .revoke_plan(digest("revocation"), envelope.receipt_digest()),
    );
    let result = must(coordinator.reconcile(pending, pending.expires_at_micros + 1));
    assert_eq!(result.disposition, ReconciliationDispositionV1::Succeeded);
    let (_, _, reconciler) = coordinator.into_ports();
    assert_eq!(reconciler.calls, 1);
}

#[test]
fn recovery_inventory_refuses_an_unavailable_current_anchor() {
    let root = TempRoot::new("anchor-freshness");
    let (envelope, requests) = request_set(/*payloads*/ 1);
    let mut store = open_store_with_decision(&root, &envelope);
    let mut coordinator = PlannerExecutionCoordinatorV1::new(
        &mut store,
        GrantAuthority::default(),
        FixtureExecutor::new(vec![TerminalDispositionV1::Succeeded]),
        FixtureReconciler {
            calls: 0,
            disposition: ReconciliationDispositionV1::Succeeded,
        },
    );
    assert!(
        must(
            coordinator.execute_request_set_with_context(&requests, || Ok(current_context(
                /*observed_at_micros*/ 1_200
            )))
        )
        .complete
    );
    *root.1.0.lock().expect("fixture anchor") = None;
    assert!(matches!(
        coordinator.discover_reconciliation_candidates(),
        Err(PlannerExecutionError::Store(_))
    ));
    let (authority, executor, reconciler) = coordinator.into_ports();
    assert_eq!(
        (authority.calls, executor.calls, reconciler.calls),
        (1, 1, 0)
    );
}

#[test]
fn reconciliation_cannot_hide_a_durable_effect_grant() {
    let root = TempRoot::new("pending-stage-downgrade");
    let (envelope, requests) = request_set(/*payloads*/ 1);
    let mut store = open_store_with_decision(&root, &envelope);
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
    let [PlannerRequestOutcomeV1::Indeterminate(pending)] = batch.outcomes.as_slice() else {
        panic!("lost acknowledgement must remain indeterminate");
    };
    let mut downgraded = pending.clone();
    downgraded.stage = IndeterminateStageV1::Authority;
    downgraded.grant_digest = None;
    downgraded.observation_digest = pending.request_digest;
    assert!(matches!(
        coordinator.reconcile(&downgraded, pending.expires_at_micros + 1),
        Err(PlannerExecutionError::ReconciliationBindingMismatch)
    ));
    let (_, _, reconciler) = coordinator.into_ports();
    assert_eq!(reconciler.calls, 0);
}

#[test]
fn reconciliation_rejects_ambiguous_durable_grants() {
    let root = TempRoot::new("ambiguous-grant");
    let (envelope, requests) = request_set(/*payloads*/ 1);
    let mut store = open_store_with_decision(&root, &envelope);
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
    let [PlannerRequestOutcomeV1::Indeterminate(pending)] = batch.outcomes.as_slice() else {
        panic!("lost acknowledgement must remain indeterminate");
    };
    must(coordinator.store.record_evidence(
        PlannerBodyKindV1::AuthorityGrant,
        digest("second-owner-grant"),
        pending.request_digest,
        b"different archived grant body",
    ));
    assert!(matches!(
        coordinator.reconcile(pending, pending.expires_at_micros + 1),
        Err(PlannerExecutionError::ReconciliationBindingMismatch)
    ));
    let (_, _, reconciler) = coordinator.into_ports();
    assert_eq!(reconciler.calls, 0);
}

#[test]
fn lost_anchor_at_dispatch_time_prevents_the_external_effect() {
    let root = TempRoot::new("dispatch-anchor");
    let (envelope, requests) = request_set(/*payloads*/ 1);
    let mut store = open_store_with_decision(&root, &envelope);
    let mut coordinator = PlannerExecutionCoordinatorV1::new(
        &mut store,
        GrantAuthority::default(),
        FixtureExecutor::new(vec![TerminalDispositionV1::Succeeded]),
        FixtureReconciler {
            calls: 0,
            disposition: ReconciliationDispositionV1::Succeeded,
        },
    );
    let mut clock_reads = 0;
    let result = coordinator.execute_request_set_with_context(&requests, || {
        clock_reads += 1;
        if clock_reads == 5 {
            // The durable grant exists, but the current anchor disappears
            // exactly when the coordinator obtains its final dispatch time.
            *root.1.0.lock().expect("fixture anchor") = None;
        }
        Ok(current_context(/*observed_at_micros*/ 1_200))
    });
    assert!(matches!(result, Err(PlannerExecutionError::Store(_))));
    assert_eq!(clock_reads, 5);
    let (authority, executor, reconciler) = coordinator.into_ports();
    assert_eq!(
        (authority.calls, executor.calls, reconciler.calls),
        (1, 0, 0)
    );
}
