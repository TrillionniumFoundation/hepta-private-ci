//! Original A/B registries and current Artifact reads; authored evaluation rows.
use super::*;
use aggregate_fixture::Created;

pub fn request(c: &Created, phase: CellHeadEvaluationPhaseV1) -> CellHeadEvaluationUseRequestV1 {
    CellHeadEvaluationUseRequestV1 {
        consumer_agent: c.memory.consumer.agent_id().clone(),
        consumer_workspace: c.memory.consumer.workspace_sha256().clone(),
        evaluation_attempt_digest: Digest32::of_parts(&[b"authored-complete-slot-plan", FRESH]),
        phase,
        // A fixed test work identity, explicitly not a Chain prepare receipt.
        phase_work_digest: d("authored-phase-no-chain-prepare-or-grade-assertion"),
        required_current_head: c.request.required_current_head,
        budget: CellHeadEvaluationBudgetV1 {
            maximum_content_bytes: 4 * 1_048_576,
            maximum_elapsed_micros: 10_000_000,
        },
    }
}

pub fn issue(
    c: &Created,
    request: &CellHeadEvaluationUseRequestV1,
    names: [&str; 2],
) -> TestResult<[CellHeadEvaluationLeaseV1; 2]> {
    let bindings = cell_head_evaluation_use_bindings_v1(&c.preview, request)?;
    for (index, m) in [&c.memory, &c.fresh].into_iter().enumerate() {
        successor::issue(
            &m.admin,
            m.clock.as_ref(),
            names[index],
            bindings[index].clone(),
            120_000,
        )?;
    }
    Ok([
        CellHeadEvaluationLeaseV1::new(id(names[0]), 1)?,
        CellHeadEvaluationLeaseV1::new(id(names[1]), 1)?,
    ])
}

pub fn owners<'a>(
    c: &'a Created,
    leases: [&'a CellHeadEvaluationLeaseV1; 2],
) -> [CellHeadEvaluationOwnerV1<'a>; 2] {
    [
        CellHeadEvaluationOwnerV1 {
            owner: &c.memory.memory,
            lease: leases[0],
        },
        CellHeadEvaluationOwnerV1 {
            owner: &c.fresh.memory,
            lease: leases[1],
        },
    ]
}

pub async fn refused(
    c: &Created,
    origin: &CellHeadSourceAuthorityOriginV1,
    request: &CellHeadEvaluationUseRequestV1,
    selected: [CellHeadEvaluationOwnerV1<'_>; 2],
    label: &str,
) -> TestResult {
    let result = with_current_cell_head_evaluation_v1(origin, request, selected, |_| {
        panic!("refused Evaluation entered numerical consumer")
    })
    .await;
    let error = match result {
        Err(error) => error,
        Ok(value) => {
            boundary(&c.root, label, &value)?;
            assert!(!value.callback_entered);
            value.outcome.err().ok_or("unapproved Evaluation entered")?
        }
    };
    save(
        &c.root,
        &format!("{label}-refusal.json"),
        &json!({"actual_error":format!("{error:?}"),"callback_entered":false}),
    )?;
    Ok(())
}

pub fn boundary<T>(
    root: &Path,
    label: &str,
    result: &CellHeadEvaluationOutcomeV1<T>,
) -> TestResult {
    save(
        root,
        &format!("{label}-evaluation-boundary.json"),
        &json!({
            "callback_entered":result.callback_entered,
            "entry_outcome_error":result.outcome.as_ref().err().map(ToString::to_string),
            "authority_postchecks":format!("{:?}",result.authority_postchecks),
            "current_postchecks":format!("{:?}",result.current_postchecks),
            "metadata_postchecks":format!("{:?}",result.metadata_postchecks),
            "release_postcheck":format!("{:?}",result.release_postcheck),
            "whole_entry_elapsed_nanos":result.elapsed_nanos.to_string(),
            "derived_model_evaluation":true,"evaluation_data_purpose":false,
            "independent_evaluation":false,"chain_prepare_or_grade":false,
            "adoption":false,"pouw":false,"settlement":false,
        }),
    )?;
    Ok(())
}

pub fn checked<T>(value: CellHeadEvaluationOutcomeV1<T>) -> TestResult<T> {
    assert!(value.callback_entered);
    for check in value.authority_postchecks {
        check?;
    }
    for check in value.current_postchecks {
        check?;
    }
    for check in value.metadata_postchecks {
        check?;
    }
    value.release_postcheck?;
    Ok(value.outcome?)
}

#[derive(Clone, Copy)]
pub enum Control {
    Plain,
    RevokeInherited(&'static str),
    DelayAfter,
    DelayAdmission,
    WrongReadPhase,
}

pub type NumericalResult = TestResult<Vec<CellActionHeadAttemptV1>>;
pub type ReadResult =
    CellHeadEvaluationOutcomeV1<TestResult<CellHeadEvaluationAttemptV1<NumericalResult>>>;

pub async fn read(
    c: &mut Created,
    request: &CellHeadEvaluationUseRequestV1,
    leases: [&CellHeadEvaluationLeaseV1; 2],
    label: &str,
    control: Control,
) -> TestResult<ReadResult> {
    let selected = [
        CellHeadEvaluationOwnerV1 {
            owner: &c.memory.memory,
            lease: leases[0],
        },
        CellHeadEvaluationOwnerV1 {
            owner: &c.fresh.memory,
            lease: leases[1],
        },
    ];
    let read_started = std::time::Instant::now();
    let expire_window = || {
        let remaining = std::time::Duration::from_micros(request.budget.maximum_elapsed_micros)
            .saturating_sub(read_started.elapsed());
        std::thread::sleep(remaining + std::time::Duration::from_millis(100));
    };
    let value = with_current_cell_head_evaluation_v1(&c.origin, request, selected,
        |entry| -> TestResult<_> {
            let completed = CompletedCellHeadEvaluationV1::read_completed(
                &mut c.training.journal, &c.training.request, c.pins.clone(), entry,
                &c.owner, &c.baseline, c.memory.clock.as_ref(),
            )?;
            let published = completed.read_current_publication(
                entry, &c.owner, &c.publication, c.memory.clock.as_ref(),
            )?;
            let now = c.memory.clock.now_unix_ms()? / 1000;
            let manifest = &c.publication.admission.validated_manifest.manifest;
            let snapshot = File::open(c.publisher.snapshot_path(&c.owner, now)?)?;
            let payload = File::open(c.publisher.root.join("payloads").join(format!(
                "{}-{}.bin",manifest.artifact_id,manifest.bytes_digest)))?;
            let mut shadow = published.load_shadow(entry, &c.owner, snapshot, payload, c.memory.clock.as_ref())?;
            let read = CellHeadEvaluationReadRequestV1 {
                artifact_digest:shadow.binding().spec.artifact_digest,
                binding_digest:shadow.binding().binding_digest,
                evaluation_attempt_digest:request.evaluation_attempt_digest,
                phase:if matches!(control,Control::WrongReadPhase) {
                    CellHeadEvaluationPhaseV1::PreparePanel
                } else { request.phase },
                phase_work_digest:request.phase_work_digest,
            };
            Ok(shadow.with_evaluation(entry, &c.owner, c.memory.clock.as_ref(), &read,
                |admission| {
                    save(&c.root, &format!("{label}-admission.json"),
                        &json!({"actual":format!("{admission:?}"),"fsync_before_numerical":true}))?;
                    if matches!(control,Control::DelayAdmission) {
                        expire_window();
                    }
                    Ok(())
                },
                |model| -> NumericalResult {
                    let bytes=model.artifact().to_bytes()?;
                    assert_eq!(bytes,c.candidate);
                    let mut head=FrozenCellActionHeadV1::from_activation_identity_bytes(
                        &bytes,model.binding().spec.clone())?;
                    assert_eq!(head.binding(),model.binding());
                    let rows:numeric::Frozen=serde_json::from_slice(FRESH)?;
                    let mut attempts=Vec::new();
                    for (index,row) in rows.rows.iter().enumerate() {
                        let input=CellActionHeadRequestV1 {
                            request_id:id(&format!("derived-evaluation-{index}")),
                            binding_digest:head.binding().binding_digest,
                            source_cell_id:id("authored-evaluation-input-not-data-purpose-grant"),
                            source_evidence_digest:Digest32::of_bytes(FRESH),
                            source_profile_digest:head.binding().spec.source_profile_digest,
                            input_digest:canonical_shared_encoder_input_digest_v1(&row.input_q24),
                            input_q24:row.input_q24.clone(),
                        };
                        attempts.push(head.execute(&input));
                    }
                    save(&c.root,&format!("{label}-numerical.json"),&json!({
                        "attempts":attempts.iter().map(|a|json!({
                            "actual":format!("{a:?}"),"encoder_attempts":a.cost.encoder_owner_attempts,
                            "head_attempts":a.cost.head_attempts,"elapsed_nanos":a.cost.elapsed_nanos.to_string()
                        })).collect::<Vec<_>>(),
                        "evaluation_data_purpose":false,"independent_evaluation":false,
                        "new_fits":0,"publications":0,"provider_calls":0,
                    }))?;
                    for attempt in &attempts {
                        assert!(attempt.outcome.is_ok());
                        assert_eq!(attempt.cost.encoder_owner_attempts,1);
                        assert_eq!(attempt.cost.head_attempts,1);
                        assert_eq!(attempt.authority,AuthorityPosture::DENY_ALL);
                    }
                    match control {
                        Control::RevokeInherited(name) => { c.memory.admin.revoke(name,1,[42;32])?; }
                        Control::DelayAfter => expire_window(),
                        _ => {}
                    }
                    Ok(attempts)
                })?)
        }).await?;
    boundary(&c.root, label, &value)?;
    if let Ok(Ok(attempt)) = &value.outcome {
        save(
            &c.root,
            &format!("{label}-artifact-boundary.json"),
            &json!({
                "source_postcheck":format!("{:?}",attempt.source_postcheck),
                "artifact_postcheck":format!("{:?}",attempt.artifact_postcheck),
                "elapsed_nanos":attempt.elapsed_nanos.to_string(),
                "authority":format!("{:?}",attempt.authority),"candidate_adopted":attempt.candidate_adopted,
            }),
        )?;
    }
    Ok(value)
}

pub fn clean(value: ReadResult) -> TestResult<Vec<CellActionHeadAttemptV1>> {
    let attempt = checked(value)??;
    attempt.source_postcheck?;
    attempt.artifact_postcheck?;
    assert_eq!(attempt.authority, AuthorityPosture::DENY_ALL);
    assert!(!attempt.candidate_adopted);
    attempt.outcome
}

pub async fn close(c: Created) -> TestResult {
    assert_eq!(std::fs::read(c.root.join("fit.journal"))?, c.old_journal);
    assert_eq!(
        std::fs::read(c.root.join("independent-control-domain/fit.witness"))?,
        c.old_witness
    );
    c.memory.memory.close().await;
    c.fresh.memory.close().await;
    Ok(())
}
