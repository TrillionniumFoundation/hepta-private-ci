//! Bounded actual preparations and original independent issuer calls.
use super::*;

pub fn selection(m: &memory::Memory) -> CellHeadCurrentReplayRequestV1<'_> {
    CellHeadCurrentReplayRequestV1 {
        owner: &m.memory,
        target: &m.target,
        rows: &m.rows,
        expected: &m.uses,
    }
}
pub fn issue(
    registry: &AuthorityLeaseRegistry,
    clock: &dyn AuthorityClock,
    name: &str,
    binding: AuthorityLeaseBinding,
    lifetime: u64,
) -> TestResult {
    let at = clock.now_unix_ms()?;
    registry.put_lease(
        AuthorityLease {
            schema_version: 1,
            lease_id: name.into(),
            authority_epoch: registry.frontier()?.authority_epoch,
            revision: 1,
            binding,
            issued_at_unix_ms: at,
            expires_at_unix_ms: at + lifetime,
        },
        0,
    )?;
    Ok(())
}
pub fn pair<T>(
    root: &Path,
    name: &str,
    value: CellHeadDerivedReplayPairOutcomeV1<T>,
) -> TestResult<T> {
    save(
        root,
        &format!("{name}-pair.json"),
        &json!({
            "callback_entered": value.callback_entered, "callback_error": value.outcome.as_ref().err().map(ToString::to_string),
            "authority_postcheck": format!("{:?}",value.authority_postcheck),
            "derived_current_postcheck": format!("{:?}",value.derived_current_postcheck),
            "owner_current_postchecks": format!("{:?}",value.owner_current_postchecks),
            "origin_metadata_postcheck": format!("{:?}",value.origin_metadata_postcheck),
            "replay_postcheck": format!("{:?}",value.replay_postcheck),
            "release_postcheck": format!("{:?}",value.release_postcheck),
        }),
    )?;
    assert!(value.callback_entered);
    value
        .authority_postcheck
        .ok_or("missing actual authority postcheck")??;
    value
        .derived_current_postcheck
        .ok_or("missing derived Current postcheck")??;
    for result in value.owner_current_postchecks {
        result?;
    }
    value.origin_metadata_postcheck?;
    value.replay_postcheck?;
    value.release_postcheck?;
    Ok(value.outcome?)
}
pub fn preparation<T>(
    root: &Path,
    name: &str,
    value: CellHeadParentPreparationAttemptV1<T>,
) -> TestResult<T> {
    save(
        root,
        &format!("{name}-artifact.json"),
        &json!({
            "source_postcheck": format!("{:?}",value.source_postcheck),
            "artifact_postcheck": format!("{:?}",value.artifact_postcheck),
            "elapsed_nanos": value.elapsed_nanos.to_string(),
            "authority": format!("{:?}",value.authority), "candidate_adopted": value.candidate_adopted,
        }),
    )?;
    value.source_postcheck?;
    value.artifact_postcheck?;
    Ok(value.outcome)
}
pub fn parent<T>(
    root: &Path,
    name: &str,
    value: CellHeadDerivedParentAttemptV1<T>,
) -> TestResult<T> {
    save(
        root,
        &format!("{name}-artifact.json"),
        &json!({
            "source_postcheck": format!("{:?}",value.source_postcheck),
            "artifact_postcheck": format!("{:?}",value.artifact_postcheck),
            "elapsed_nanos": value.elapsed_nanos.to_string(),
            "authority": format!("{:?}",value.authority), "candidate_adopted": value.candidate_adopted,
        }),
    )?;
    value.source_postcheck?;
    value.artifact_postcheck?;
    Ok(value.outcome)
}
pub fn prep_read(
    f: &fixture::Fixture,
    request: &CellHeadParentPreparationRequestV1,
) -> CellHeadParentPreparationReadRequestV1 {
    CellHeadParentPreparationReadRequestV1 {
        artifact_digest: f.shadow.binding().spec.artifact_digest,
        binding_digest: f.shadow.binding().binding_digest,
        preparation_digest: request.preparation_digest,
    }
}
pub fn prep_admission(
    root: &Path,
    label: &str,
    admission: &CellHeadParentPreparationAdmissionV1,
) -> Result<(), CellHeadPublicationErrorV1> {
    save(
        root,
        &format!("{label}-admission.json"),
        &json!({"actual":format!("{admission:?}"),"fsync_before_callback":true}),
    )?;
    Ok(())
}
pub fn parent_admission(
    root: &Path,
    label: &str,
    admission: &CellHeadParentUseAdmissionV1,
) -> Result<(), CellHeadPublicationErrorV1> {
    save(
        root,
        &format!("{label}-admission.json"),
        &json!({"actual":format!("{admission:?}"),"fsync_before_callback":true}),
    )?;
    Ok(())
}

pub async fn prepare_actual(
    f: &mut fixture::Fixture,
    request: &CellHeadParentPreparationRequestV1,
    lease: &CellHeadParentPreparationLeaseV1,
    fresh: &memory::Memory,
    next: &numeric::Numerical,
    training: &mut Option<memory::Training>,
    label: &str,
) -> TestResult<CellHeadPreparedSuccessorV1> {
    let read = prep_read(f, request);
    let began = std::time::Instant::now();
    let result = with_current_cell_head_preparation_replay_v1(
        &f.memory.memory,
        &f.origin,
        request,
        lease,
        selection(fresh),
        |pair| {
            f.shadow.prepare_successor(
                pair,
                &f.owner,
                f.memory.clock.as_ref(),
                &read,
                |value| prep_admission(&f.root, label, value),
                |parent| {
                    if parent.artifact() != &next.parent || parent.binding() != &next.binding {
                        return Err(CellHeadTrainingErrorV1::ContextMismatch);
                    }
                    let learner = next
                        .learner()
                        .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?;
                    let mut work = next
                        .request(&learner)
                        .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?;
                    work.proposal_id = id("separate-derived-source-generation-three");
                    if training.is_none() {
                        let witness = FileAnchorWitnessStore::open(
                            new_file(&fresh.root.join("independent-control-domain/fit.witness"))
                                .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?,
                            JournalScope {
                                scope_digest: d("prepared-successor-original-journal"),
                                objective_digest: next
                                    .frozen
                                    .objective_class_digest
                                    .parse()
                                    .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?,
                            },
                            Generation::new(1)
                                .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?,
                            2,
                        )
                        .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?;
                        let journal = CellHeadSourceSetTrainingJournalV1::open(
                            new_file(&fresh.root.join("fit.journal"))
                                .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?,
                            witness,
                            CellHeadSourceSetTrainingOwnerBindingV1 {
                                budget: CellHeadSourceSetTrainingBudgetV1 {
                                    maximum_material_bytes: 1_048_576,
                                    maximum_frame_payload_bytes: 4 * 1_048_576,
                                },
                                training_owner_id: id(memory::PRODUCER),
                                attempt_id: work.proposal_id.clone(),
                                sources: pair.fresh().source_grants().to_vec(),
                                update_owner_id: id(memory::ADMIN),
                                update_authorization_id: id(memory::MODEL_LEASE),
                            },
                        )?;
                        *training = Some(memory::Training {
                            journal,
                            request: work.clone(),
                        });
                    }
                    let current = training
                        .as_mut()
                        .ok_or(CellHeadTrainingErrorV1::InvalidInput)?;
                    if current.request != work {
                        return Err(CellHeadTrainingErrorV1::ContextMismatch);
                    }
                    current.journal.preview(&learner, &work, parent.binding())
                },
            )
        },
    )
    .await?;
    save(
        &f.root,
        &format!("{label}-timing.json"),
        &json!({"pair_total_nanos":began.elapsed().as_nanos().to_string(),"nested_not_additive":true}),
    )?;
    let prepared = preparation(&f.root, label, pair(&f.root, label, result)??)??;
    save(
        &f.root,
        &format!("{label}-actual-work.json"),
        &json!({
            "actual_strict_preview_digest": prepared.preview().digest().to_string(),
            "preparation_intent": prepared.preparation_intent().to_string(),
            "preparation_lease_digest": prepared.preparation_lease_digest().to_string(),
            "parent_binding": prepared.preview().inputs().binding.binding_digest.to_string(),
            "fresh_source_grants": prepared.preview().owners().sources.len(),
            "fit_attempted":false, "permission_issued":false,
        }),
    )?;
    Ok(prepared)
}
