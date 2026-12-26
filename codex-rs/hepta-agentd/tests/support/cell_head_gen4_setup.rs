//! Gen3 actual ACK -> separately issued Prepare -> real fresh C strict preview.
use super::*;
pub struct Ready {
    pub c: aggregate_fixture::Created,
    pub third: memory::Memory,
    pub next: numeric::Numerical,
    pub training: memory::Training,
    pub shadow: CellHeadSourceAuthorityShadowV1,
    pub prepared: CellHeadSourceAuthorityPreparedSuccessorV1,
    pub duplicate: Option<CellHeadSourceAuthorityPreparedSuccessorV1>,
}
pub async fn prepare(case: &str, expire_b: bool) -> TestResult<Ready> {
    let mut c = aggregate_fixture::create_with_window(case, 20).await?;
    if expire_b {
        boundary::expire(&c.fresh, "old-b").await?;
    }
    let observed = with_current_cell_head_source_authority_v1(
        &c.origin,
        &c.request,
        boundary::ab(&c.memory, &c.fresh, &c.leases),
        memory::replay_budget(),
        |entry| -> TestResult<_> {
            let completed = CompletedCellHeadSourceAuthorityV1::read_completed_for_current(
                &mut c.training.journal,
                &c.training.request,
                c.pins.clone(),
                entry,
                &c.owner,
                &c.baseline,
                c.memory.clock.as_ref(),
            )?;
            let published = completed.read_current_publication(
                entry,
                &c.owner,
                &c.publication,
                c.memory.clock.as_ref(),
            )?;
            Ok(published.observe_current_origin(entry, &c.owner, c.memory.clock.as_ref())?)
        },
    )
    .await?;
    let observed = aggregate_fixture::checked(&c.root, "gen4-parent-observation", observed)??;
    let prep_request = CellHeadParentPreparationRequestV1 {
        consumer_agent: c.request.consumer_agent.clone(),
        consumer_workspace: c.request.consumer_workspace.clone(),
        preparation_digest: Digest32::of_parts(&[b"authored-gen4-prepare-C-v1", THIRD]),
        required_current_head: c.request.required_current_head,
        budget: memory::replay_budget(),
    };
    let bindings = cell_head_source_authority_preparation_bindings_v1(&observed, &prep_request)?;
    for (m, name, binding) in [
        (&c.memory, "gen4-prepare-a", &bindings[0]),
        (&c.fresh, "gen4-prepare-b", &bindings[1]),
    ] {
        successor::issue(&m.admin, m.clock.as_ref(), name, binding.clone(), 120_000)?;
    }
    let leases = [
        CellHeadSourceAuthorityPreparationLeaseV1::new(id("gen4-prepare-a"), 1)?,
        CellHeadSourceAuthorityPreparationLeaseV1::new(id("gen4-prepare-b"), 1)?,
    ];
    let old = [
        CellHeadSourceAuthorityPreparationLeaseV1::new(id("aggregate-parent-a"), 1)?,
        CellHeadSourceAuthorityPreparationLeaseV1::new(id("aggregate-parent-b"), 1)?,
    ];
    let denied = with_current_cell_head_source_authority_preparation_v1(
        &c.origin,
        &prep_request,
        boundary::prep(&c.memory, &c.fresh, &old),
        |_| panic!("old ParentUse entered Prepare"),
    )
    .await;
    assert!(matches!(
        denied,
        Err(HostCurrentCutMemoryErrorV1::Authority(_))
    ));
    save(
        &c.root,
        "gen4-parentuse-not-prepare.json",
        &json!({"error":format!("{:?}",denied.err()),"callback_entered":false}),
    )?;
    let fake = [
        CellHeadSourceAuthorityLeaseV1::new(id("gen4-prepare-a"), 1)?,
        CellHeadSourceAuthorityLeaseV1::new(id("gen4-prepare-b"), 1)?,
    ];
    let denied = with_current_cell_head_source_authority_v1(
        &c.origin,
        &c.request,
        boundary::ab(&c.memory, &c.fresh, &fake),
        memory::replay_budget(),
        |_| panic!("Prepare entered ParentUse"),
    )
    .await;
    assert!(matches!(
        denied,
        Err(HostCurrentCutMemoryErrorV1::Authority(_))
    ));
    save(
        &c.root,
        "gen4-prepare-not-parentuse.json",
        &json!({"error":format!("{:?}",denied.err()),"callback_entered":false}),
    )?;
    let mut changed = prep_request.clone();
    changed.budget.maximum_content_bytes += 1;
    let denied = with_current_cell_head_source_authority_preparation_v1(
        &c.origin,
        &changed,
        boundary::prep(&c.memory, &c.fresh, &leases),
        |_| panic!("changed bounds entered"),
    )
    .await;
    assert!(matches!(
        denied,
        Err(HostCurrentCutMemoryErrorV1::Authority(_))
    ));
    save(
        &c.root,
        "gen4-prepare-bounds.json",
        &json!({"error":format!("{:?}",denied.err()),"callback_entered":false}),
    )?;
    let value = with_current_cell_head_source_authority_preparation_v1(
        &c.origin,
        &prep_request,
        boundary::prep(&c.memory, &c.fresh, &leases),
        |entry| -> TestResult<_> {
            let candidate = CompletedCellHeadSourceAuthorityV1::read_completed_for_preparation(
                &mut c.training.journal,
                &c.training.request,
                c.pins.clone(),
                entry,
                &c.owner,
                &c.baseline,
                c.memory.clock.as_ref(),
            )?;
            let published = candidate.read_current_publication_for_preparation(
                entry,
                &c.owner,
                &c.publication,
                c.memory.clock.as_ref(),
            )?;
            let manifest = &c.publication.admission.validated_manifest.manifest;
            let now = c.memory.clock.now_unix_ms()? / 1000;
            let mut shadow = published.load_shadow_for_preparation(
                entry,
                &c.owner,
                File::open(c.publisher.snapshot_path(&c.owner, now)?)?,
                File::open(c.publisher.root.join("payloads").join(format!(
                    "{}-{}.bin",
                    manifest.artifact_id, manifest.bytes_digest
                )))?,
                c.memory.clock.as_ref(),
            )?;
            let read = CellHeadParentPreparationReadRequestV1 {
                artifact_digest: shadow.binding().spec.artifact_digest,
                binding_digest: shadow.binding().binding_digest,
                preparation_digest: prep_request.preparation_digest,
            };
            let attempt = shadow.with_parent_preparation(
                entry,
                &c.owner,
                c.memory.clock.as_ref(),
                &read,
                |v| boundary::persist(&c.root, "gen4-author-C", v),
                |parent| -> TestResult<_> {
                    let next = numeric::Numerical::from_authored(
                        &parent.artifact().to_bytes()?,
                        THIRD,
                        "derived-parent-generation-four",
                        "third-source-row",
                    )?;
                    let rows = next.learner()?.source_rows_view(&next.binding)?;
                    let target = CellHeadMemoryReplayTargetV1::new(
                        &next.parent,
                        &next.binding,
                        &next.data.scope,
                    )?;
                    Ok((next, rows, target))
                },
            )?;
            Ok((shadow, attempt))
        },
    )
    .await?;
    let (mut shadow, attempt) = aggregate_fixture::checked(&c.root, "gen4-prepare-parent", value)??;
    let (next, rows, target) = boundary::preparation(&c.root, "gen4-author-C", attempt)??;
    let third_root = c.root.join("third");
    private_dir(&third_root)?;
    let c_start = std::time::Instant::now();
    let c_at = c.memory.clock.now_unix_ms()?;
    let third = memory::Memory::from_rows_with_window(&third_root, target, rows, THIRD, 60).await?;
    boundary::phase(
        &c.root,
        "C-owner-and-original-Replay-create",
        c_start,
        c_at,
        third.clock.as_ref(),
    )?;
    let mut training = None;
    let read = CellHeadParentPreparationReadRequestV1 {
        artifact_digest: shadow.binding().spec.artifact_digest,
        binding_digest: shadow.binding().binding_digest,
        preparation_digest: prep_request.preparation_digest,
    };
    let prep_start = std::time::Instant::now();
    let prep_at = third.clock.now_unix_ms()?;
    let result = with_current_cell_head_source_authority_preparation_replay_v1(
        &c.origin,
        &prep_request,
        boundary::prep(&c.memory, &c.fresh, &leases),
        successor::selection(&third),
        |pair| {
            shadow.prepare_successor(
                pair,
                &c.owner,
                c.memory.clock.as_ref(),
                &read,
                |v| boundary::persist(&c.root, "gen4-strict-prepare", v),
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
                    work.proposal_id = id("separate-third-source-generation-four");
                    let witness = FileAnchorWitnessStore::open(
                        new_file(&third.root.join("independent-control-domain/fit.witness"))
                            .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?,
                        JournalScope {
                            scope_digest: d("gen4-third-original-journal"),
                            objective_digest: next
                                .frozen
                                .objective_class_digest
                                .parse()
                                .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?,
                        },
                        Generation::new(1).map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?,
                        2,
                    )
                    .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?;
                    let journal = CellHeadSourceSetTrainingJournalV1::open(
                        new_file(&third.root.join("fit.journal"))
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
                    training = Some(memory::Training {
                        journal,
                        request: work.clone(),
                    });
                    training
                        .as_mut()
                        .ok_or(CellHeadTrainingErrorV1::InvalidInput)?
                        .journal
                        .preview(&learner, &work, parent.binding())
                },
            )
        },
    )
    .await?;
    boundary::phase(
        &c.root,
        "strict-preview-three-owner-entry",
        prep_start,
        prep_at,
        third.clock.as_ref(),
    )?;
    let prepared = boundary::preparation(
        &c.root,
        "gen4-strict-prepare",
        boundary::pair(&c.root, "gen4-strict-prepare", result)??,
    )??;
    let route =
        CellHeadSourceSetTrainingColdRouteV1::from_preview(prepared.preview()).to_bytes()?;
    write_new(&third.root.join("original-route.json"), &route)?;
    save(
        &c.root,
        "gen4-private-prepared-work.json",
        &json!({
            "actual_work":prepared.preview().digest().to_string(),
            "preparation_intent":prepared.preparation_intent().to_string(),
            "actual_lease_digests":format!("{:?}",prepared.preparation_lease_digests()),
            "generation":prepared.preview().inputs().parent.head().generation().get(),
            "fresh_c_sources":prepared.preview().owners().sources.len(),
            "old_a_replay_expired":true,"old_b_replay_expired":expire_b,
            "fit_attempted":false,"same_authored_numeric_family":true
        }),
    )?;
    let mut training = training.ok_or("missing C journal")?;
    let duplicate = if case == "gen4-actual-positive" {
        let copy = with_current_cell_head_source_authority_preparation_replay_v1(
            &c.origin,
            &prep_request,
            boundary::prep(&c.memory, &c.fresh, &leases),
            successor::selection(&third),
            |pair| {
                shadow.prepare_successor(
                    pair,
                    &c.owner,
                    c.memory.clock.as_ref(),
                    &read,
                    |v| boundary::persist(&c.root, "gen4-prepare-duplicate-work", v),
                    |parent| {
                        let learner = next
                            .learner()
                            .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?;
                        training
                            .journal
                            .preview(&learner, &training.request, parent.binding())
                    },
                )
            },
        )
        .await?;
        let copy = boundary::preparation(
            &c.root,
            "gen4-prepare-duplicate-work",
            boundary::pair(&c.root, "gen4-prepare-duplicate-work", copy)??,
        )??;
        assert_eq!(copy.preview(), prepared.preview());
        Some(copy)
    } else {
        None
    };
    Ok(Ready {
        c,
        third,
        next,
        training,
        shadow,
        prepared,
        duplicate,
    })
}
