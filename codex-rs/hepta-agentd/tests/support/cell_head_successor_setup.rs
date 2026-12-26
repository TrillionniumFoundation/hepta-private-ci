//! Test setup moved verbatim after qualification for a bounded review file.
use super::*;

pub struct Ready {
    pub f: fixture::Fixture,
    pub prep_request: CellHeadParentPreparationRequestV1,
    pub preparation: CellHeadParentPreparationLeaseV1,
    pub fresh: memory::Memory,
    pub next: numeric::Numerical,
    pub training: Option<memory::Training>,
    pub prepared: CellHeadPreparedSuccessorV1,
}

pub async fn new() -> TestResult<Ready> {
    new_case("prepared-successor").await
}

pub async fn new_case(case: &str) -> TestResult<Ready> {
    new_case_with_window(case, 60).await
}

/// Test-only original B lifetime fixed before any B fit.
pub async fn new_case_with_window(case: &str, window: i64) -> TestResult<Ready> {
    let mut f = fixture::Fixture::new(case).await?;
    f.expire_original().await?;
    let current = f.issue("reauthorization-current-parent", 120_000)?;
    let observed = f
        .memory
        .memory
        .preview_parent_reauthorization(
            &f.origin,
            &f.request,
            &current,
            memory::replay_budget(),
            |entry| {
                f.shadow
                    .observe_parent_reauthorization(entry, &f.owner, f.memory.clock.as_ref())
                    .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)
            },
        )
        .await?;
    save(
        &f.root,
        "reauthorization-observation.json",
        &json!({
            "authority":format!("{:?}",observed.authority_postcheck),
            "current":format!("{:?}",observed.current_postcheck),
            "metadata":format!("{:?}",observed.metadata_postcheck),
            "new_lease_issued_inside_callback":false,
        }),
    )?;
    observed.authority_postcheck?;
    observed.current_postcheck?;
    observed.metadata_postcheck?;
    let observed = observed.outcome?;
    let prep_request = CellHeadParentPreparationRequestV1 {
        consumer_agent: f.memory.consumer.agent_id().clone(),
        consumer_workspace: f.memory.consumer.workspace_sha256().clone(),
        preparation_digest: Digest32::of_parts(&[
            b"explicit-authored-successor-preparation-v1",
            FRESH,
        ]),
        required_current_head: f.request.required_current_head,
        budget: memory::replay_budget(),
    };
    successor::issue(
        &f.memory.admin,
        f.memory.clock.as_ref(),
        "actual-parent-preparation",
        cell_head_parent_preparation_binding_v1(&observed, &prep_request)?,
        120_000,
    )?;
    let preparation = CellHeadParentPreparationLeaseV1::new(id("actual-parent-preparation"), 1)?;
    let wrong_purpose =
        CellHeadParentPreparationLeaseV1::new(id("reauthorization-current-parent"), 1)?;
    let refused = f
        .memory
        .memory
        .with_parent_preparation::<()>(&f.origin, &prep_request, &wrong_purpose, |_| {
            panic!("ParentUse cannot authorize Prepare")
        })
        .await;
    assert!(matches!(
        refused,
        Err(HostCurrentCutMemoryErrorV1::Authority(_))
    ));
    save(
        &f.root,
        "wrong-prepare-purpose.json",
        &json!({"error":format!("{:?}",refused.err()),"callback_entered":false}),
    )?;
    let fake_parent = CellHeadParentUseLeaseV1::new(id("actual-parent-preparation"), 1)?;
    let refused = f
        .memory
        .memory
        .with_parent_use::<()>(
            &f.origin,
            &f.request,
            &fake_parent,
            memory::replay_budget(),
            |_| panic!("Prepare cannot authorize ParentUse"),
        )
        .await;
    assert!(matches!(
        refused,
        Err(HostCurrentCutMemoryErrorV1::Authority(_))
    ));
    save(
        &f.root,
        "prepare-is-not-parentuse.json",
        &json!({"error":format!("{:?}",refused.err()),"callback_entered":false}),
    )?;
    let mut wrong_bounds = prep_request.clone();
    wrong_bounds.budget.maximum_content_bytes += 1;
    let refused = f
        .memory
        .memory
        .with_parent_preparation::<()>(&f.origin, &wrong_bounds, &preparation, |_| {
            panic!("changed preparation budget entered")
        })
        .await;
    assert!(matches!(
        refused,
        Err(HostCurrentCutMemoryErrorV1::Authority(_))
    ));
    save(
        &f.root,
        "changed-prepare-bounds.json",
        &json!({"error":format!("{:?}",refused.err())}),
    )?;
    let read = successor::prep_read(&f, &prep_request);
    let data = f
        .memory
        .memory
        .with_parent_preparation(&f.origin, &prep_request, &preparation, |entry| {
            f.shadow.with_parent_preparation(
                entry,
                &f.owner,
                f.memory.clock.as_ref(),
                &read,
                |v| successor::prep_admission(&f.root, "encode-fresh", v),
                |parent| -> TestResult<_> {
                    let next = numeric::Numerical::from_authored(
                        &parent.artifact().to_bytes()?,
                        FRESH,
                        "derived-parent-generation-three",
                        "new-derived-source-row",
                    )?;
                    let rows = next.learner()?.source_rows_view(&next.binding)?;
                    let target = CellHeadMemoryReplayTargetV1::new(
                        &next.parent,
                        &next.binding,
                        &next.data.scope,
                    )?;
                    Ok((next, rows, target))
                },
            )
        })
        .await?;
    save(
        &f.root,
        "encode-fresh-source.json",
        &json!({"authority":format!("{:?}",data.authority_postcheck),
        "current":format!("{:?}",data.current_postcheck),"metadata":format!("{:?}",data.metadata_postcheck)}),
    )?;
    data.authority_postcheck?;
    data.current_postcheck?;
    data.metadata_postcheck?;
    let (next, rows, target) = successor::preparation(&f.root, "encode-fresh", data.outcome?)??;
    let fresh_root = f.root.join("fresh");
    private_dir(&fresh_root)?;
    let fresh =
        memory::Memory::from_rows_with_window(&fresh_root, target, rows, FRESH, window).await?;
    assert_ne!(
        f.memory.target.purpose(&f.memory.consumer)?,
        fresh.target.purpose(&fresh.consumer)?
    );
    let duplicate = with_current_cell_head_preparation_replay_v1(
        &f.memory.memory,
        &f.origin,
        &prep_request,
        &preparation,
        successor::selection(&f.memory),
        |_| panic!("duplicate actual DB entered"),
    )
    .await;
    assert!(matches!(
        duplicate,
        Err(HostCurrentCutMemoryErrorV1::Invalid(_))
    ));
    save(
        &f.root,
        "duplicate-database.json",
        &json!({"error":format!("{:?}",duplicate.err())}),
    )?;
    let mut training = None;
    let prepared = successor::prepare_actual(
        &mut f,
        &prep_request,
        &preparation,
        &fresh,
        &next,
        &mut training,
        "strict-prepare-01",
    )
    .await?;
    Ok(Ready {
        f,
        prep_request,
        preparation,
        fresh,
        next,
        training,
        prepared,
    })
}
