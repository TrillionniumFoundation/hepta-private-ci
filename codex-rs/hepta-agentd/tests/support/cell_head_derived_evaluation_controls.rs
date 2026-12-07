//! Execute original-owner purpose, current-source, Artifact and deadline controls.
use super::*;
use codex_hepta_memory::CognitiveAccess;
use evaluation::Control;

pub async fn purposes() -> TestResult {
    let mut c = aggregate_fixture::create("evaluation-purposes").await?;
    let request = evaluation::request(&c, CellHeadEvaluationPhaseV1::ExecutePanel);
    let absent = CellHeadEvaluationLeaseV1::new(id("absent-evaluation-purpose"), 1)?;
    evaluation::refused(
        &c,
        &c.origin,
        &request,
        evaluation::owners(&c, [&absent, &absent]),
        "missing-both",
    )
    .await?;
    let old = [
        CellHeadEvaluationLeaseV1::new(id("aggregate-parent-a"), 1)?,
        CellHeadEvaluationLeaseV1::new(id("aggregate-parent-b"), 1)?,
    ];
    evaluation::refused(
        &c,
        &c.origin,
        &request,
        evaluation::owners(&c, [&old[0], &old[1]]),
        "parentuse-is-not-evaluation",
    )
    .await?;
    let leases = evaluation::issue(&c, &request, ["evaluation-a", "evaluation-b"])?;
    for (label, selected) in [
        (
            "missing-inherited",
            evaluation::owners(&c, [&absent, &leases[1]]),
        ),
        (
            "missing-fresh",
            evaluation::owners(&c, [&leases[0], &absent]),
        ),
    ] {
        evaluation::refused(&c, &c.origin, &request, selected, label).await?;
    }
    let model = c
        .fresh
        .admin
        .read_lease(memory::MODEL_LEASE)?
        .ok_or("original ModelUpdate")?
        .lease;
    successor::issue(
        &c.fresh.admin,
        c.fresh.clock.as_ref(),
        "fresh-model-purpose",
        model.binding,
        120_000,
    )?;
    let model = CellHeadEvaluationLeaseV1::new(id("fresh-model-purpose"), 1)?;
    evaluation::refused(
        &c,
        &c.origin,
        &request,
        evaluation::owners(&c, [&leases[0], &model]),
        "modelupdate-is-not-evaluation",
    )
    .await?;
    for (index, label) in [
        "wrong-plan",
        "wrong-phase",
        "wrong-work",
        "wrong-head",
        "extended-budget",
    ]
    .into_iter()
    .enumerate()
    {
        let mut wrong = request.clone();
        match index {
            0 => wrong.evaluation_attempt_digest = d("another-complete-slot-plan"),
            1 => wrong.phase = CellHeadEvaluationPhaseV1::PreparePanel,
            2 => wrong.phase_work_digest = d("changed-actual-prepared-slot-or-panel"),
            3 => wrong.required_current_head = d("different-artifact-current"),
            _ => wrong.budget.maximum_elapsed_micros += 1,
        }
        evaluation::refused(
            &c,
            &c.origin,
            &wrong,
            evaluation::owners(&c, [&leases[0], &leases[1]]),
            label,
        )
        .await?;
    }
    let swapped = [
        CellHeadEvaluationOwnerV1 {
            owner: &c.fresh.memory,
            lease: &leases[0],
        },
        CellHeadEvaluationOwnerV1 {
            owner: &c.memory.memory,
            lease: &leases[1],
        },
    ];
    evaluation::refused(
        &c,
        &c.origin,
        &request,
        swapped,
        "same-name-wrong-actual-owners",
    )
    .await?;
    let mut encoded = serde_json::to_value(&c.origin)?;
    let a = encoded["descriptor"]["inherited"]["sources"].clone();
    let b = encoded["descriptor"]["fresh"]["sources"].clone();
    encoded["descriptor"]["inherited"]["sources"] = b;
    encoded["descriptor"]["fresh"]["sources"] = a;
    let changed = serde_json::from_value(encoded)?;
    evaluation::refused(
        &c,
        &changed,
        &request,
        evaluation::owners(&c, [&leases[0], &leases[1]]),
        "changed-complete-origin",
    )
    .await?;

    let executed = evaluation::clean(
        evaluation::read(
            &mut c,
            &request,
            [&leases[0], &leases[1]],
            "exact-execute",
            Control::Plain,
        )
        .await?,
    )?;
    assert!(!executed.is_empty());
    let wrong = evaluation::checked(
        evaluation::read(
            &mut c,
            &request,
            [&leases[0], &leases[1]],
            "artifact-wrong-phase",
            Control::WrongReadPhase,
        )
        .await?,
    )?;
    assert!(wrong.is_err());
    assert!(!c.root.join("artifact-wrong-phase-numerical.json").exists());

    let prepare = evaluation::request(&c, CellHeadEvaluationPhaseV1::PreparePanel);
    let prepared_leases = evaluation::issue(&c, &prepare, ["prepare-a", "prepare-b"])?;
    let prepared = evaluation::clean(
        evaluation::read(
            &mut c,
            &prepare,
            [&prepared_leases[0], &prepared_leases[1]],
            "exact-prepare",
            Control::Plain,
        )
        .await?,
    )?;
    assert_eq!(
        prepared.iter().map(|v| &v.outcome).collect::<Vec<_>>(),
        executed.iter().map(|v| &v.outcome).collect::<Vec<_>>()
    );
    evaluation::refused(
        &c,
        &c.origin,
        &request,
        evaluation::owners(&c, [&prepared_leases[0], &prepared_leases[1]]),
        "prepare-cannot-authorize-execute",
    )
    .await?;

    // Another registry may have the same name and a byte-identical public lease.
    // The selected real host owner still consults its own actual registry.
    let copied = evaluation::issue(&c, &request, ["copy-evaluation-a", "copy-evaluation-b"])?;
    let original = c
        .memory
        .admin
        .read_lease("copy-evaluation-a")?
        .ok_or("actual original lease")?
        .lease;
    let description = serde_json::to_vec(&original)?;
    write_new(&c.root.join("copied-public-lease.json"), &description)?;
    let copied_lease: AuthorityLease = serde_json::from_slice(&description)?;
    let fake = AuthorityLeaseRegistry::open_state_dir_with_clock(
        &c.root.join("same-name-other-registry"),
        c.memory.admin.owner_id().into(),
        AuthorityLeaseFrontier::for_empty_epoch(1)?,
        c.memory.clock.clone(),
    )?;
    fake.put_lease(copied_lease, 0)?;
    c.memory.admin.revoke("copy-evaluation-a", 1, [73; 32])?;
    let fake_verifier = fake.verifier();
    let token = fake_verifier.verify_use("copy-evaluation-a", 1, &original.binding)?;
    fake_verifier.with_verified_use(token, &original.binding, || ())?;
    evaluation::refused(
        &c,
        &c.origin,
        &request,
        evaluation::owners(&c, [&copied[0], &copied[1]]),
        "copied-lease-wrong-registry",
    )
    .await?;

    let mut tiny = request.clone();
    tiny.budget.maximum_elapsed_micros = 1;
    let tiny_leases = evaluation::issue(&c, &tiny, ["tiny-evaluation-a", "tiny-evaluation-b"])?;
    evaluation::refused(
        &c,
        &c.origin,
        &tiny,
        evaluation::owners(&c, [&tiny_leases[0], &tiny_leases[1]]),
        "whole-entry-tiny-deadline",
    )
    .await?;
    save(
        &c.root,
        "evaluation-summary.json",
        &json!({
            "actual_original_domains":2,"actual_fits":2,"original_publications":3,
            "evaluation_numerical_rows":executed.len()+prepared.len(),
            "source_lease_copy_and_same_name_are_not_authority":true,
            "evaluation_data_purpose":false,"independent_evaluation":false,
            "chain_prepare_or_grade":false,"pouw":false,"settlement":false,
        }),
    )?;
    evaluation::close(c).await
}

pub async fn postchecks(deadline: bool) -> TestResult {
    let case = if deadline {
        "evaluation-deadline"
    } else {
        "evaluation-revocation-after-compute"
    };
    let mut c = aggregate_fixture::create(case).await?;
    let mut request = evaluation::request(&c, CellHeadEvaluationPhaseV1::ExecutePanel);
    if deadline {
        request.budget.maximum_elapsed_micros = 10_000_000;
    }
    let leases = evaluation::issue(&c, &request, ["evaluation-post-a", "evaluation-post-b"])?;
    let control = if deadline {
        Control::DelayAfter
    } else {
        Control::RevokeInherited("evaluation-post-a")
    };
    let value = evaluation::read(
        &mut c,
        &request,
        [&leases[0], &leases[1]],
        "entered-computation",
        control,
    )
    .await?;
    assert!(value.callback_entered);
    if deadline {
        assert!(value.current_postchecks.iter().all(Result::is_err));
        assert!(value.authority_postchecks.iter().all(Result::is_ok));
    } else {
        assert!(value.authority_postchecks[0].is_err());
        assert!(value.authority_postchecks[1].is_ok());
    }
    let attempt = value.outcome??;
    assert!(attempt.source_postcheck.is_err());
    attempt.artifact_postcheck?;
    let numerical = attempt.outcome?;
    assert!(!numerical.is_empty());
    assert!(c.root.join("entered-computation-numerical.json").is_file());
    assert!(
        numerical
            .iter()
            .all(|v| v.cost.head_attempts == 1 && v.outcome.is_ok())
    );
    if deadline {
        let admission = evaluation::read(
            &mut c,
            &request,
            [&leases[0], &leases[1]],
            "elapsed-admission",
            Control::DelayAdmission,
        )
        .await?;
        assert!(admission.callback_entered);
        assert!(admission.outcome?.is_err());
        assert!(c.root.join("elapsed-admission-admission.json").exists());
        assert!(!c.root.join("elapsed-admission-numerical.json").exists());
    } else {
        evaluation::refused(
            &c,
            &c.origin,
            &request,
            evaluation::owners(&c, [&leases[0], &leases[1]]),
            "revoked-next-entry",
        )
        .await?;
    }
    save(
        &c.root,
        "evaluation-summary.json",
        &json!({
            "already_computed_rows_retained":numerical.len(),"postcheck_refuses_further_qualification":true,
            "refit":false,"evaluation_data_purpose":false,"independent_evaluation":false,
            "chain_prepare_or_grade":false,"pouw":false,"settlement":false,
        }),
    )?;
    evaluation::close(c).await
}

pub async fn policy(fresh: bool) -> TestResult {
    let mut c = aggregate_fixture::create(if fresh {
        "evaluation-fresh-policy"
    } else {
        "evaluation-inherited-policy"
    })
    .await?;
    let prepare = evaluation::request(&c, CellHeadEvaluationPhaseV1::PreparePanel);
    let prepare_leases = evaluation::issue(
        &c,
        &prepare,
        ["prepare-before-veto-a", "prepare-before-veto-b"],
    )?;
    evaluation::clean(
        evaluation::read(
            &mut c,
            &prepare,
            [&prepare_leases[0], &prepare_leases[1]],
            "prepare-before-veto",
            Control::Plain,
        )
        .await?,
    )?;
    let request = evaluation::request(&c, CellHeadEvaluationPhaseV1::ExecutePanel);
    let leases = evaluation::issue(
        &c,
        &request,
        ["execute-after-veto-a", "execute-after-veto-b"],
    )?;
    let (target, other) = if fresh {
        (&c.fresh, &c.memory)
    } else {
        (&c.memory, &c.fresh)
    };
    let other_before = other.memory.current_anchor().await?;
    target
        .memory
        .revoke_shared_experience(
            &CognitiveAccess::agent_private(target.memory.owner_agent_id().clone()),
            &target.uses[0],
        )
        .await?;
    let bindings = cell_head_evaluation_use_bindings_v1(&c.preview, &request)?;
    for (index, m) in [&c.memory, &c.fresh].into_iter().enumerate() {
        let name = if index == 0 {
            "execute-after-veto-a"
        } else {
            "execute-after-veto-b"
        };
        m.admin.verifier().verify_use(name, 1, &bindings[index])?;
    }
    evaluation::refused(
        &c,
        &c.origin,
        &request,
        evaluation::owners(&c, [&leases[0], &leases[1]]),
        "original-policy-vetoes-execute",
    )
    .await?;
    assert_eq!(other.memory.current_anchor().await?, other_before);
    save(
        &c.root,
        "evaluation-summary.json",
        &json!({
            "vetoed_domain":if fresh{"B"}else{"A"},"derived_model_leases_still_active":true,
            "prepare_lease_not_reused_for_execute":true,"other_current_unchanged":true,
            "evaluation_data_purpose":false,"independent_evaluation":false,
            "chain_prepare_or_grade":false,"pouw":false,"settlement":false,
        }),
    )?;
    evaluation::close(c).await
}

pub async fn artifact(child: bool) -> TestResult {
    let mut c = aggregate_fixture::create(if child {
        "evaluation-child-withdrawal"
    } else {
        "evaluation-baseline-withdrawal"
    })
    .await?;
    let request = evaluation::request(&c, CellHeadEvaluationPhaseV1::ExecutePanel);
    let leases = evaluation::issue(
        &c,
        &request,
        ["artifact-evaluation-a", "artifact-evaluation-b"],
    )?;
    evaluation::clean(
        evaluation::read(
            &mut c,
            &request,
            [&leases[0], &leases[1]],
            "clean-before-artifact-veto",
            Control::Plain,
        )
        .await?,
    )?;
    let before = [
        c.memory.memory.current_anchor().await?,
        c.fresh.memory.current_anchor().await?,
    ];
    let now = c.memory.clock.now_unix_ms()? / 1000;
    if child {
        let dataset = c
            .publication
            .admission
            .validated_manifest
            .manifest
            .source_dataset_digests
            .iter()
            .find(|digest| {
                !c.pins
                    .predecessor_closure
                    .iter()
                    .any(|ancestor| ancestor.manifest.source_dataset_digests.contains(digest))
            })
            .copied()
            .ok_or("no actual child-only source dataset")?;
        let mut next = c.owner.withdrawal_registry().clone();
        next.append(DatasetWithdrawalNoticeV1 {
            notice_id: id("withdraw-evaluation-child-source"),
            dataset_digest: dataset,
            source_tombstone_digest: d("authored-child-source-withdrawal"),
            authority_id: id("synthetic-dataset-controller"),
            credential_chain_digest: d("explicit-test-controller-installation"),
            signing_key_digest: c.publisher.config.writer_lease.signing_key_digest,
            authority_epoch: 1,
            issued_at: now,
        })?;
        let receipt = write_dataset_withdrawal_snapshot_beneath(
            &c.publisher.root,
            "withdrawal.snapshot",
            &next,
            c.publisher.config.storage_binding,
        )?;
        save(
            &c.root,
            "child-withdrawal-receipt.json",
            &json!({"actual":format!("{receipt:?}")}),
        )?;
        c.owner.install_withdrawal_frontier(next)?;
    } else {
        c.publisher.withdraw_parent(&mut c.owner, now)?;
    }
    let denied = evaluation::checked(
        evaluation::read(
            &mut c,
            &request,
            [&leases[0], &leases[1]],
            "withdrawn-artifact",
            Control::Plain,
        )
        .await?,
    )?;
    assert!(denied.is_err());
    save(
        &c.root,
        "withdrawn-artifact-refusal.json",
        &json!({"actual":format!("{:?}",denied.as_ref().err()),"numerical_entered":false}),
    )?;
    assert!(!c.root.join("withdrawn-artifact-numerical.json").exists());
    assert_eq!(
        [
            c.memory.memory.current_anchor().await?,
            c.fresh.memory.current_anchor().await?
        ],
        before
    );
    evaluation::close(c).await
}
