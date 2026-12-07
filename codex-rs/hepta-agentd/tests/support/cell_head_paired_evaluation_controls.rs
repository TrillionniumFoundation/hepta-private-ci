use super::*;
use pair::Control;

pub async fn purposes() -> TestResult {
    let mut c = aggregate_fixture::create("paired-evaluation-purposes").await?;
    let request = pair::request(&c, CellHeadEvaluationPhaseV1::ExecutePanel);
    let (leases, baseline) = pair::issue(
        &c,
        &request,
        ["pair-candidate-a", "pair-candidate-b", "pair-baseline-a"],
    )?;
    let missing = CellHeadBaselineEvaluationLeaseV1::new(id("missing-baseline-purpose"), 1)?;
    pair::refused(
        &c,
        &request,
        [&leases[0], &leases[1]],
        &missing,
        "candidate-grants-alone",
    )
    .await?;
    let candidate_as_baseline = CellHeadBaselineEvaluationLeaseV1::new(id("pair-candidate-a"), 1)?;
    pair::refused(
        &c,
        &request,
        [&leases[0], &leases[1]],
        &candidate_as_baseline,
        "candidate-purpose-is-not-baseline",
    )
    .await?;
    let parent_as_baseline = CellHeadBaselineEvaluationLeaseV1::new(id("aggregate-parent-a"), 1)?;
    pair::refused(
        &c,
        &request,
        [&leases[0], &leases[1]],
        &parent_as_baseline,
        "parentuse-is-not-baseline",
    )
    .await?;
    for (index, label) in [
        "baseline-wrong-work",
        "baseline-wrong-phase",
        "baseline-changed-budget",
    ]
    .into_iter()
    .enumerate()
    {
        let mut wrong = request.clone();
        match index {
            0 => wrong.phase_work_digest = d("different-predeclared-pair-member-work"),
            1 => wrong.phase = CellHeadEvaluationPhaseV1::PreparePanel,
            _ => wrong.budget.maximum_content_bytes += 1,
        }
        pair::refused(&c, &wrong, [&leases[0], &leases[1]], &baseline, label).await?;
    }
    let executed = pair::clean(
        pair::read(
            &mut c,
            &request,
            [&leases[0], &leases[1]],
            &baseline,
            "exact-pair-execute",
            Control::Plain,
        )
        .await?,
    )?;
    assert_eq!(executed.len(), 3);
    let prepare = pair::request(&c, CellHeadEvaluationPhaseV1::PreparePanel);
    let (prepared, baseline_prepare) = pair::issue(
        &c,
        &prepare,
        ["pair-prepare-a", "pair-prepare-b", "pair-baseline-prepare"],
    )?;
    let prepared_result = pair::clean(
        pair::read(
            &mut c,
            &prepare,
            [&prepared[0], &prepared[1]],
            &baseline_prepare,
            "exact-pair-prepare",
            Control::Plain,
        )
        .await?,
    )?;
    assert_eq!(
        prepared_result
            .iter()
            .map(|(a, b)| (&a.outcome, &b.outcome))
            .collect::<Vec<_>>(),
        executed
            .iter()
            .map(|(a, b)| (&a.outcome, &b.outcome))
            .collect::<Vec<_>>()
    );
    pair::refused(
        &c,
        &request,
        [&leases[0], &leases[1]],
        &baseline_prepare,
        "baseline-prepare-cannot-execute",
    )
    .await?;
    save(
        &c.root,
        "pair-summary.json",
        &json!({"actual_original_owners":2,"independent_model_grants":3,
        "numerical_model_attempts":executed.len()*2+prepared_result.len()*2,
        "current_owner_reentry_for_baseline":false,"evaluation_data_purpose":false,
        "chain_prepare_or_grade":false,"independent_evaluation":false,"pouw":false,"settlement":false}),
    )?;
    evaluation::close(c).await
}

pub async fn postchecks(deadline: bool) -> TestResult {
    let mut c = aggregate_fixture::create(if deadline {
        "paired-evaluation-deadline"
    } else {
        "paired-evaluation-baseline-revocation"
    })
    .await?;
    let request = pair::request(&c, CellHeadEvaluationPhaseV1::ExecutePanel);
    let (leases, baseline) = pair::issue(
        &c,
        &request,
        [
            "pair-candidate-post-a",
            "pair-candidate-post-b",
            "pair-baseline-post",
        ],
    )?;
    let control = if deadline {
        Control::DelayAfter
    } else {
        Control::RevokeBaseline
    };
    let value = pair::read(
        &mut c,
        &request,
        [&leases[0], &leases[1]],
        &baseline,
        "computed-pair",
        control,
    )
    .await?;
    assert!(value.candidate.callback_entered);
    assert!(
        value
            .candidate
            .authority_postchecks
            .iter()
            .all(Result::is_ok)
    );
    if deadline {
        assert!(value.baseline_postcheck.is_ok());
        assert!(
            value
                .candidate
                .current_postchecks
                .iter()
                .all(Result::is_err)
        );
    } else {
        assert!(value.baseline_postcheck.is_err());
    }
    let parent = value.candidate.outcome??;
    assert!(parent.source_postcheck.is_err());
    parent.artifact_postcheck?;
    let child = parent.outcome?;
    assert!(child.source_postcheck.is_err());
    child.artifact_postcheck?;
    let rows = child.outcome?;
    assert_eq!(rows.len(), 3);
    assert!(c.root.join("computed-pair-pair-numerical.json").is_file());
    if !deadline {
        let bindings = cell_head_paired_evaluation_bindings_v1(&c.preview, &request)?;
        c.memory
            .admin
            .verifier()
            .verify_use("pair-candidate-post-a", 1, &bindings.candidate[0])?;
        c.fresh
            .admin
            .verifier()
            .verify_use("pair-candidate-post-b", 1, &bindings.candidate[1])?;
        pair::refused(
            &c,
            &request,
            [&leases[0], &leases[1]],
            &baseline,
            "baseline-revoked-next-entry",
        )
        .await?;
    }
    save(
        &c.root,
        "pair-summary.json",
        &json!({"already_computed_model_attempts_retained":rows.len()*2,
        "qualification_refused":true,"candidate_grants_still_valid":true,"evaluation_data_purpose":false,
        "chain_prepare_or_grade":false,"pouw":false,"settlement":false}),
    )?;
    evaluation::close(c).await
}

pub async fn recovery() -> TestResult {
    let mut c = aggregate_fixture::create("paired-evaluation-original-gen2-recovery").await?;
    let request = pair::request(&c, CellHeadEvaluationPhaseV1::ExecutePanel);
    let (leases, baseline) = pair::issue(
        &c,
        &request,
        [
            "pair-recovery-a",
            "pair-recovery-b",
            "pair-baseline-recovery",
        ],
    )?;
    for (label, control) in [
        ("wrong-original-journal", Control::WrongJournal),
        ("wrong-original-ack", Control::WrongAck),
        ("wrong-original-pins", Control::WrongPins),
        ("wrong-original-genesis", Control::WrongGenesis),
    ] {
        let value = pair::read(
            &mut c,
            &request,
            [&leases[0], &leases[1]],
            &baseline,
            label,
            control,
        )
        .await?;
        value.baseline_postcheck?;
        let refused = evaluation::checked(value.candidate)?;
        let error = match refused {
            Err(error) => error,
            Ok(_) => return Err("wrong baseline recovery accepted".into()),
        };
        save(
            &c.root,
            &format!("{label}-actual-recovery-refusal.json"),
            &json!({"error":error.to_string(),"numerical_entered":false}),
        )?;
        assert!(!c.root.join(format!("{label}-pair-numerical.json")).exists());
    }
    let recovered = pair::clean(
        pair::read(
            &mut c,
            &request,
            [&leases[0], &leases[1]],
            &baseline,
            "exact-original-gen2-gen3",
            Control::Plain,
        )
        .await?,
    )?;
    assert_eq!(recovered.len(), 3);
    evaluation::close(c).await
}

pub async fn admission_deadline() -> TestResult {
    let mut c = aggregate_fixture::create("paired-evaluation-admission-deadline").await?;
    let request = pair::request(&c, CellHeadEvaluationPhaseV1::ExecutePanel);
    let (leases, baseline) = pair::issue(
        &c,
        &request,
        [
            "pair-admission-a",
            "pair-admission-b",
            "pair-admission-baseline",
        ],
    )?;
    let admission = pair::read(
        &mut c,
        &request,
        [&leases[0], &leases[1]],
        &baseline,
        "elapsed-pair-admission",
        Control::DelayAdmission,
    )
    .await?;
    assert!(admission.candidate.callback_entered);
    assert!(
        admission
            .candidate
            .authority_postchecks
            .iter()
            .all(Result::is_ok)
    );
    assert!(admission.baseline_postcheck.is_ok());
    assert!(
        admission
            .candidate
            .current_postchecks
            .iter()
            .all(Result::is_err)
    );
    assert!(admission.candidate.outcome?.is_err());
    assert!(
        c.root
            .join("elapsed-pair-admission-baseline-admission.json")
            .is_file()
    );
    assert!(
        !c.root
            .join("elapsed-pair-admission-pair-numerical.json")
            .exists()
    );
    save(
        &c.root,
        "pair-summary.json",
        &json!({"admission_persisted":true,"numerical_entered":false,
        "actual_whole_entry_deadline_micros":request.budget.maximum_elapsed_micros,
        "qualification_refused":true,"evaluation_data_purpose":false,"chain_prepare_or_grade":false,
        "pouw":false,"settlement":false}),
    )?;
    evaluation::close(c).await
}
