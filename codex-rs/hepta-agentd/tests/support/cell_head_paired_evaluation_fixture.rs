//! Same actual A/B owners, plus A's independent baseline Evaluation purpose.
use super::*;
use aggregate_fixture::Created;

pub fn request(c: &Created, phase: CellHeadEvaluationPhaseV1) -> CellHeadEvaluationUseRequestV1 {
    let mut value = evaluation::request(c, phase);
    value.evaluation_attempt_digest = d("authored-predeclared-gen2-gen3-pair-plan");
    value.phase_work_digest = d("authored-pair-input-not-chain-prepare-completion");
    value.budget.maximum_elapsed_micros = 30_000_000;
    value
}

pub fn issue(
    c: &Created,
    request: &CellHeadEvaluationUseRequestV1,
    names: [&str; 3],
) -> TestResult<(
    [CellHeadEvaluationLeaseV1; 2],
    CellHeadBaselineEvaluationLeaseV1,
)> {
    let bindings = cell_head_paired_evaluation_bindings_v1(&c.preview, request)?;
    successor::issue(
        &c.memory.admin,
        c.memory.clock.as_ref(),
        names[0],
        bindings.candidate[0].clone(),
        120_000,
    )?;
    successor::issue(
        &c.fresh.admin,
        c.fresh.clock.as_ref(),
        names[1],
        bindings.candidate[1].clone(),
        120_000,
    )?;
    successor::issue(
        &c.memory.admin,
        c.memory.clock.as_ref(),
        names[2],
        bindings.baseline,
        120_000,
    )?;
    Ok((
        [
            CellHeadEvaluationLeaseV1::new(id(names[0]), 1)?,
            CellHeadEvaluationLeaseV1::new(id(names[1]), 1)?,
        ],
        CellHeadBaselineEvaluationLeaseV1::new(id(names[2]), 1)?,
    ))
}

#[derive(Clone, Copy)]
pub enum Control {
    Plain,
    RevokeBaseline,
    DelayAfter,
    DelayAdmission,
    WrongJournal,
    WrongAck,
    WrongPins,
    WrongGenesis,
}
pub type Numerical = TestResult<Vec<(CellActionHeadAttemptV1, CellActionHeadAttemptV1)>>;
pub type Candidate = CellHeadEvaluationAttemptV1<Numerical>;
pub type Baseline = CellHeadBaselineEvaluationAttemptV1<TestResult<Candidate>>;
pub type ReadResult = CellHeadPairedEvaluationOutcomeV1<TestResult<Baseline>>;

pub fn boundary<T>(
    root: &Path,
    label: &str,
    result: &CellHeadPairedEvaluationOutcomeV1<T>,
) -> TestResult {
    evaluation::boundary(root, label, &result.candidate)?;
    save(
        root,
        &format!("{label}-pair-boundary.json"),
        &json!({
            "baseline_postcheck":format!("{:?}",result.baseline_postcheck),
            "single_original_ab_borrow":true,"evaluation_data_purpose":false,
            "independent_evaluation":false,"chain_prepare_or_grade":false,
            "pouw":false,"settlement":false,
        }),
    )?;
    Ok(())
}

pub async fn refused(
    c: &Created,
    request: &CellHeadEvaluationUseRequestV1,
    leases: [&CellHeadEvaluationLeaseV1; 2],
    baseline: &CellHeadBaselineEvaluationLeaseV1,
    label: &str,
) -> TestResult {
    let result = with_current_cell_head_paired_evaluation_v1(
        &c.origin,
        request,
        evaluation::owners(c, leases),
        baseline,
        |_| panic!("unapproved pair consumer entered"),
    )
    .await;
    let error = match result {
        Err(error) => error,
        Ok(value) => {
            boundary(&c.root, label, &value)?;
            assert!(!value.candidate.callback_entered);
            value
                .candidate
                .outcome
                .err()
                .ok_or("unexpected pair callback")?
        }
    };
    save(
        &c.root,
        &format!("{label}-pair-refusal.json"),
        &json!({"actual_error":format!("{error:?}"),"consumer_entered":false}),
    )?;
    Ok(())
}

fn run_head(
    model: &CurrentCellHeadEvaluationV1<'_>,
    label: &str,
) -> TestResult<Vec<CellActionHeadAttemptV1>> {
    let mut head = FrozenCellActionHeadV1::from_activation_identity_bytes(
        &model.artifact().to_bytes()?,
        model.binding().spec.clone(),
    )?;
    assert_eq!(head.binding(), model.binding());
    let rows: numeric::Frozen = serde_json::from_slice(FRESH)?;
    let mut attempts = Vec::new();
    for (index, row) in rows.rows.iter().enumerate() {
        let input = CellActionHeadRequestV1 {
            request_id: id(&format!("{label}-{index}")),
            binding_digest: head.binding().binding_digest,
            source_cell_id: id("authored-input-no-data-purpose-grant"),
            source_evidence_digest: Digest32::of_bytes(FRESH),
            source_profile_digest: head.binding().spec.source_profile_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&row.input_q24),
            input_q24: row.input_q24.clone(),
        };
        attempts.push(head.execute(&input));
    }
    Ok(attempts)
}

pub async fn read(
    c: &mut Created,
    request: &CellHeadEvaluationUseRequestV1,
    leases: [&CellHeadEvaluationLeaseV1; 2],
    baseline: &CellHeadBaselineEvaluationLeaseV1,
    label: &str,
    control: Control,
) -> TestResult<ReadResult> {
    let mut original = aggregate_fixture::reopen_training(
        &c.root,
        "new-single-fit-original-journal",
        c.publisher.parent.manifest.objective_class_digest,
    )?;
    let started = std::time::Instant::now();
    let expire = || {
        std::thread::sleep(
            std::time::Duration::from_micros(request.budget.maximum_elapsed_micros)
                .saturating_sub(started.elapsed())
                + std::time::Duration::from_millis(100),
        )
    };
    let owners = [
        CellHeadEvaluationOwnerV1 {
            owner: &c.memory.memory,
            lease: leases[0],
        },
        CellHeadEvaluationOwnerV1 {
            owner: &c.fresh.memory,
            lease: leases[1],
        },
    ];
    let value = with_current_cell_head_paired_evaluation_v1(&c.origin, request, owners, baseline,
        |entry| -> TestResult<Baseline> {
            let mut pins = c.comparator_pins.clone();
            if matches!(control, Control::WrongPins) { pins.artifact_id = id("different-gen2-publication-id"); }
            let mut genesis = c.baseline.clone();
            if matches!(control, Control::WrongGenesis) { genesis.payload[0] ^= 1; }
            let completed = if matches!(control, Control::WrongJournal) {
                CompletedCellHeadBaselineEvaluationV1::read_completed(&mut c.training.journal,
                    &c.training.request, pins, entry, &c.owner, &genesis, c.memory.clock.as_ref())?
            } else {
                CompletedCellHeadBaselineEvaluationV1::read_completed(&mut original.journal,
                    &original.request, pins, entry, &c.owner, &genesis, c.memory.clock.as_ref())?
            };
            let mut publication = c.comparator_publication.clone();
            if matches!(control, Control::WrongAck) { publication.operation_id = id("unacknowledged-gen2-operation"); }
            let published = completed.read_current_publication(entry, &c.owner, &publication, c.memory.clock.as_ref())?;
            let now = c.memory.clock.now_unix_ms()? / 1000;
            let manifest = &publication.admission.validated_manifest.manifest;
            let snapshot = File::open(c.publisher.snapshot_path(&c.owner, now)?)?;
            let payload = File::open(c.publisher.root.join("payloads").join(format!("{}-{}.bin", manifest.artifact_id, manifest.bytes_digest)))?;
            let mut comparator = published.load_shadow(entry, &c.owner, snapshot, payload, c.memory.clock.as_ref())?;
            let completed = CompletedCellHeadEvaluationV1::read_completed(&mut c.training.journal,
                &c.training.request, c.pins.clone(), entry.candidate(), &c.owner, &c.baseline, c.memory.clock.as_ref())?;
            let published = completed.read_current_publication(entry.candidate(), &c.owner, &c.publication, c.memory.clock.as_ref())?;
            let manifest = &c.publication.admission.validated_manifest.manifest;
            let snapshot = File::open(c.publisher.snapshot_path(&c.owner, c.memory.clock.now_unix_ms()? / 1000)?)?;
            let payload = File::open(c.publisher.root.join("payloads").join(format!("{}-{}.bin", manifest.artifact_id, manifest.bytes_digest)))?;
            let mut candidate = published.load_shadow(entry.candidate(), &c.owner, snapshot, payload, c.memory.clock.as_ref())?;
            let selected = |binding: &CellActionHeadBindingV1| CellHeadEvaluationReadRequestV1 {
                artifact_digest:binding.spec.artifact_digest, binding_digest:binding.binding_digest,
                evaluation_attempt_digest:request.evaluation_attempt_digest, phase:request.phase,
                phase_work_digest:request.phase_work_digest,
            };
            let comparator_read = selected(comparator.binding());
            let candidate_read = selected(candidate.binding());
            Ok(comparator.with_evaluation(entry, &c.owner, c.memory.clock.as_ref(), &comparator_read,
                |admission| {
                    save(&c.root, &format!("{label}-baseline-admission.json"), &json!({"actual":format!("{admission:?}"),"fsync_before_numerical":true}))?;
                    if matches!(control, Control::DelayAdmission) { expire(); }
                    Ok(())
                },
                |model| -> TestResult<Candidate> {
                    assert_eq!(model.artifact().to_bytes()?, c.comparator_publication.payload);
                    Ok(candidate.with_evaluation(entry.candidate(), &c.owner, c.memory.clock.as_ref(), &candidate_read,
                        |admission| { save(&c.root, &format!("{label}-candidate-admission.json"), &json!({"actual":format!("{admission:?}"),"fsync_before_numerical":true}))?; Ok(()) },
                        |child| -> Numerical {
                            assert_eq!(child.artifact().to_bytes()?, c.candidate);
                            entry.check_current()?;
                            let parent_attempts = run_head(&model, "baseline")?;
                            let child_attempts = run_head(&child, "candidate")?;
                            assert_eq!(parent_attempts.len(), child_attempts.len());
                            let rows: Vec<_> = parent_attempts.into_iter().zip(child_attempts).collect();
                            save(&c.root, &format!("{label}-pair-numerical.json"), &json!({
                                "rows":rows.iter().map(|(a,b)|json!({"baseline":format!("{a:?}"),"candidate":format!("{b:?}"),
                                    "baseline_head_attempts":a.cost.head_attempts,"candidate_head_attempts":b.cost.head_attempts,
                                    "baseline_elapsed_nanos":a.cost.elapsed_nanos.to_string(),"candidate_elapsed_nanos":b.cost.elapsed_nanos.to_string()})).collect::<Vec<_>>(),
                                "new_fits":0,"new_publications":0,"provider_calls":0,"evaluation_data_purpose":false,
                            }))?;
                            for (a,b) in &rows { for attempt in [a,b] { assert!(attempt.outcome.is_ok());
                                assert_eq!(attempt.cost.head_attempts,1);assert_eq!(attempt.authority,AuthorityPosture::DENY_ALL); } }
                            if matches!(control, Control::RevokeBaseline) { c.memory.admin.revoke("pair-baseline-post",1,[69;32])?; }
                            if matches!(control, Control::DelayAfter) { expire(); }
                            Ok(rows)
                        })?)
                })?)
        }).await?;
    boundary(&c.root, label, &value)?;
    if let Ok(Ok(base)) = &value.candidate.outcome {
        save(
            &c.root,
            &format!("{label}-baseline-model-boundary.json"),
            &json!({"source":format!("{:?}",base.source_postcheck),"artifact":format!("{:?}",base.artifact_postcheck),"elapsed_nanos":base.elapsed_nanos.to_string()}),
        )?;
        if let Ok(child) = &base.outcome {
            save(
                &c.root,
                &format!("{label}-candidate-model-boundary.json"),
                &json!({"source":format!("{:?}",child.source_postcheck),"artifact":format!("{:?}",child.artifact_postcheck),"elapsed_nanos":child.elapsed_nanos.to_string()}),
            )?;
        }
    }
    Ok(value)
}

pub fn clean(value: ReadResult) -> Numerical {
    value.baseline_postcheck?;
    let baseline = evaluation::checked(value.candidate)??;
    baseline.source_postcheck?;
    baseline.artifact_postcheck?;
    assert_eq!(baseline.authority, AuthorityPosture::DENY_ALL);
    assert!(!baseline.candidate_adopted);
    let candidate = baseline.outcome?;
    candidate.source_postcheck?;
    candidate.artifact_postcheck?;
    assert_eq!(candidate.authority, AuthorityPosture::DENY_ALL);
    assert!(!candidate.candidate_adopted);
    candidate.outcome
}
