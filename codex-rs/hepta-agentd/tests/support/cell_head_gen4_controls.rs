//! Independent current-source denials; raw descriptions never restore authority.
use super::*;
use codex_hepta_contracts::Sha256Digest;
use gen4_reuse::Ready;

async fn refused(
    r: &Ready,
    origin: &CellHeadThreeSourceAuthorityOriginV1,
    request: &CellHeadSourceAuthorityUseRequestV1,
    leases: [&CellHeadThreeSourceAuthorityLeaseV1; 3],
    label: &str,
) -> TestResult<HostCurrentCutMemoryErrorV1> {
    let f = &r.f;
    let denied = with_current_cell_head_three_source_authority_v1(
        origin,
        request,
        gen4_reuse::owners(&f.c.memory, &f.c.fresh, &f.third, leases),
        memory::replay_budget(),
        |_| panic!("unauthorized three-source callback entered"),
    )
    .await;
    let error = denied.err().ok_or("expected pre-callback denial")?;
    save(
        &f.c.root,
        &format!("{label}-refusal.json"),
        &json!({"error":format!("{error:?}"),"callback_entered":false}),
    )?;
    Ok(error)
}
pub async fn shapes(r: &Ready) -> TestResult {
    let absent = CellHeadThreeSourceAuthorityLeaseV1::new(id("missing-current-three-source"), 1)?;
    for i in 0..3 {
        let mut leases = [&r.leases[0], &r.leases[1], &r.leases[2]];
        leases[i] = &absent;
        assert!(matches!(
            refused(
                r,
                &r.f.origin,
                &r.request,
                leases,
                &format!("gen4-missing-source-{i}")
            )
            .await?,
            HostCurrentCutMemoryErrorV1::Authority(_)
        ));
    }
    let mut work = r.request.clone();
    work.successor_work_digest = d("unapproved-gen4-child-work");
    let mut head = r.request.clone();
    head.required_current_head = d("unapproved-gen4-current");
    for (name, request) in [("work", &work), ("current", &head)] {
        assert!(matches!(
            refused(
                r,
                &r.f.origin,
                request,
                [&r.leases[0], &r.leases[1], &r.leases[2]],
                &format!("gen4-wrong-{name}")
            )
            .await?,
            HostCurrentCutMemoryErrorV1::Authority(_)
        ));
    }
    let mut consumer = r.request.clone();
    consumer.consumer_workspace = Sha256Digest::for_bytes(b"unapproved-gen4-consumer");
    assert!(matches!(
        refused(
            r,
            &r.f.origin,
            &consumer,
            [&r.leases[0], &r.leases[1], &r.leases[2]],
            "gen4-wrong-consumer"
        )
        .await?,
        HostCurrentCutMemoryErrorV1::Invalid(_)
    ));
    for (i, name) in [
        (0, "gen4-fit-parent-a"),
        (1, "gen4-fit-parent-b"),
        (2, memory::MODEL_LEASE),
    ] {
        let wrong = CellHeadThreeSourceAuthorityLeaseV1::new(id(name), 1)?;
        let mut leases = [&r.leases[0], &r.leases[1], &r.leases[2]];
        leases[i] = &wrong;
        assert!(matches!(
            refused(
                r,
                &r.f.origin,
                &r.request,
                leases,
                &format!("gen4-old-purpose-{i}")
            )
            .await?,
            HostCurrentCutMemoryErrorV1::Authority(_)
        ));
    }
    let f = &r.f;
    let denied = with_current_cell_head_three_source_authority_v1(
        &f.origin,
        &r.request,
        gen4_reuse::owners(
            &f.c.memory,
            &f.c.fresh,
            &f.c.fresh,
            [&r.leases[0], &r.leases[1], &r.leases[2]],
        ),
        memory::replay_budget(),
        |_| panic!("substituted C owner entered"),
    )
    .await;
    assert!(matches!(
        denied,
        Err(HostCurrentCutMemoryErrorV1::Invalid(_))
    ));
    save(
        &f.c.root,
        "gen4-substituted-C-owner.json",
        &json!({"error":format!("{:?}",denied.err()),"callback_entered":false}),
    )?;
    let encoded = serde_json::to_value(&f.origin)?;
    for (i, key) in ["inherited", "fresh"].into_iter().enumerate() {
        let mut omitted = encoded.clone();
        omitted["descriptor"]["parent"]
            .as_object_mut()
            .ok_or("parent descriptor")?
            .remove(key);
        assert!(serde_json::from_value::<CellHeadThreeSourceAuthorityOriginV1>(omitted).is_err());
        save(
            &f.c.root,
            &format!("gen4-omitted-parent-source-{i}.json"),
            &json!({"decoded":false,"callback_entered":false}),
        )?;
    }
    let mut omitted = encoded.clone();
    omitted["descriptor"]
        .as_object_mut()
        .ok_or("descriptor")?
        .remove("fresh");
    assert!(serde_json::from_value::<CellHeadThreeSourceAuthorityOriginV1>(omitted).is_err());
    save(
        &f.c.root,
        "gen4-omitted-C.json",
        &json!({"decoded":false,"callback_entered":false}),
    )?;
    let mut swapped = encoded;
    let a = swapped["descriptor"]["parent"]["inherited"]["sources"].clone();
    let b = swapped["descriptor"]["parent"]["fresh"]["sources"].clone();
    swapped["descriptor"]["parent"]["inherited"]["sources"] = b;
    swapped["descriptor"]["parent"]["fresh"]["sources"] = a;
    let swapped: CellHeadThreeSourceAuthorityOriginV1 = serde_json::from_value(swapped)?;
    assert_ne!(swapped.committed_root()?, f.origin.committed_root()?);
    assert!(matches!(
        refused(
            r,
            &swapped,
            &r.request,
            [&r.leases[0], &r.leases[1], &r.leases[2]],
            "gen4-reordered-inherited-sources"
        )
        .await?,
        HostCurrentCutMemoryErrorV1::Authority(_)
    ));
    Ok(())
}
pub async fn acknowledgements(r: &mut Ready) -> TestResult {
    let f = &mut r.f;
    let c_only = f
        .third
        .memory
        .with_replay(
            &f.third.consumer,
            &f.third.target,
            &f.third.rows,
            &f.third.uses,
            memory::replay_budget(),
            |entry| {
                let mut source = CellHeadPublicationSourceV1 {
                    journal: &mut f.training.journal,
                    request: &f.training.request,
                    replay: entry,
                };
                let completed =
                    CompletedCellHeadPublicationV1::read_completed(&mut source, f.pins.clone());
                Ok(completed.and_then(|completed| {
                    completed.read_current_publication(
                        &mut source,
                        &f.c.owner,
                        &f.publication,
                        f.head,
                        f.third.clock.as_ref(),
                    )
                }))
            },
        )
        .await?;
    c_only.source_postcheck?;
    let c_only = c_only.outcome?;
    save(
        &f.c.root,
        "gen4-C-only-tagged-ack-refusal.json",
        &json!({"error":format!("{:?}",c_only.as_ref().err()),"published_recovered":false}),
    )?;
    assert!(matches!(
        c_only,
        Err(CellHeadPublicationErrorV1::Binding(_))
    ));
    let missing = with_current_cell_head_three_source_authority_v1(
        &f.origin,
        &r.request,
        gen4_reuse::owners(
            &f.c.memory,
            &f.c.fresh,
            &f.third,
            [&r.leases[0], &r.leases[1], &r.leases[2]],
        ),
        memory::replay_budget(),
        |entry| {
            let completed = CompletedCellHeadThreeSourceAuthorityV1::read_completed_for_current(
                &mut f.training.journal,
                &f.training.request,
                f.pins.clone(),
                entry,
                &f.c.owner,
                &f.c.baseline,
                f.c.memory.clock.as_ref(),
            )?;
            let mut request = f.publication.clone();
            request.operation_id = id("absent-gen4-actual-child-ack");
            completed.read_current_publication(
                entry,
                &f.c.owner,
                &request,
                f.c.memory.clock.as_ref(),
            )
        },
    )
    .await?;
    let missing = boundary::triple(&f.c.root, "gen4-missing-actual-ack", missing)?;
    save(
        &f.c.root,
        "gen4-missing-actual-ack-refusal.json",
        &json!({"error":format!("{:?}",missing.as_ref().err()),"published_recovered":false}),
    )?;
    assert!(missing.is_err());
    let omitted = with_current_cell_head_three_source_authority_v1(
        &f.origin,
        &r.request,
        gen4_reuse::owners(
            &f.c.memory,
            &f.c.fresh,
            &f.third,
            [&r.leases[0], &r.leases[1], &r.leases[2]],
        ),
        memory::replay_budget(),
        |entry| {
            let mut pins = f.pins.clone();
            pins.predecessor_closure
                .retain(|m| m.manifest.generation.get() != 3);
            CompletedCellHeadThreeSourceAuthorityV1::read_completed_for_current(
                &mut f.training.journal,
                &f.training.request,
                pins,
                entry,
                &f.c.owner,
                &f.c.baseline,
                f.c.memory.clock.as_ref(),
            )
        },
    )
    .await?;
    let omitted = boundary::triple(&f.c.root, "gen4-omitted-gen3-manifest", omitted)?;
    save(
        &f.c.root,
        "gen4-omitted-gen3-manifest-refusal.json",
        &json!({"error":format!("{:?}",omitted.as_ref().err()),"completed_recovered":false}),
    )?;
    assert!(omitted.is_err());
    Ok(())
}
pub async fn independent_leases(r: &Ready) -> TestResult {
    let f = &r.f;
    for i in 0..3 {
        let memory = [&f.c.memory, &f.c.fresh, &f.third];
        let target = memory[i];
        let name = format!("gen4-midcallback-source-{i}");
        successor::issue(
            &target.admin,
            target.clock.as_ref(),
            &name,
            r.bindings[i].clone(),
            60_000,
        )?;
        let raced = CellHeadThreeSourceAuthorityLeaseV1::new(id(&name), 1)?;
        let mut leases = [&r.leases[0], &r.leases[1], &r.leases[2]];
        leases[i] = &raced;
        let v = with_current_cell_head_three_source_authority_v1(
            &f.origin,
            &r.request,
            gen4_reuse::owners(&f.c.memory, &f.c.fresh, &f.third, leases),
            memory::replay_budget(),
            |_| {
                let revoked = target
                    .admin
                    .revoke(&name, 1, [i as u8 + 1; 32]);
                assert!(revoked.is_ok(), "original registry revocation: {revoked:?}");
                71 + i
            },
        )
        .await?;
        save(
            &f.c.root,
            &format!("gen4-retained-result-source-{i}.json"),
            &json!({
                "callback_entered":v.callback_entered,"outcome":format!("{:?}",v.outcome),
                "authority":format!("{:?}",v.authority_postchecks),"current":format!("{:?}",v.current_postchecks),
                "metadata":format!("{:?}",v.metadata_postchecks),"release":format!("{:?}",v.release_postcheck)
            }),
        )?;
        assert!(v.callback_entered);
        assert_eq!(v.outcome?, 71 + i);
        for (j, p) in v.authority_postchecks.iter().enumerate() {
            assert_eq!(p.is_err(), j == i);
        }
        assert!(v.current_postchecks.iter().all(Result::is_ok));
        assert!(v.metadata_postchecks.iter().all(Result::is_ok));
        v.release_postcheck?;
    }
    Ok(())
}
pub async fn source_veto(case: &str, index: usize) -> TestResult {
    let mut r = gen4_reuse::create(case, false).await?;
    gen4_reuse::read(&mut r, "gen4-clean-before-policy-veto").await?;
    let f = &r.f;
    let memories = [&f.c.memory, &f.c.fresh, &f.third];
    let before = [
        memories[0].memory.current_anchor().await?,
        memories[1].memory.current_anchor().await?,
        memories[2].memory.current_anchor().await?,
    ];
    let target = memories[index];
    target
        .memory
        .revoke_shared_experience(
            &codex_hepta_memory::CognitiveAccess::agent_private(
                target.memory.owner_agent_id().clone(),
            ),
            &target.uses[0],
        )
        .await?;
    let e = refused(
        &r,
        &f.origin,
        &r.request,
        [&r.leases[0], &r.leases[1], &r.leases[2]],
        &format!("gen4-independent-original-policy-{index}"),
    )
    .await?;
    assert!(matches!(
        e,
        HostCurrentCutMemoryErrorV1::Memory(codex_hepta_memory::CognitiveStoreError::AccessDenied(
            _
        ))
    ));
    for i in 0..3 {
        if i != index {
            assert_eq!(memories[i].memory.current_anchor().await?, before[i]);
        }
    }
    save(
        &f.c.root,
        "gen4-policy-veto-summary.json",
        &json!({"source_index":index,"other_current_unchanged":true,"model_parent_callback_entered":false}),
    )?;
    gen4_reuse::finish(r, &format!("independent-policy-{index}")).await
}
