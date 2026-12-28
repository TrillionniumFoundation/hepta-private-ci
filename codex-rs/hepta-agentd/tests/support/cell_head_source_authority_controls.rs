//! Real two-source admission, reconstruction, anti-omission and independent veto.
use super::*;
use aggregate_fixture::Created;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveStoreError;

fn owners<'a>(
    c: &'a Created,
    a: &'a CellHeadSourceAuthorityLeaseV1,
    b: &'a CellHeadSourceAuthorityLeaseV1,
) -> [CellHeadSourceAuthorityOwnerV1<'a>; 2] {
    [
        CellHeadSourceAuthorityOwnerV1 {
            owner: &c.memory.memory,
            lease: a,
        },
        CellHeadSourceAuthorityOwnerV1 {
            owner: &c.fresh.memory,
            lease: b,
        },
    ]
}

async fn refused(
    c: &Created,
    origin: &CellHeadSourceAuthorityOriginV1,
    request: &CellHeadSourceAuthorityUseRequestV1,
    selected: [CellHeadSourceAuthorityOwnerV1<'_>; 2],
    label: &str,
) -> TestResult<HostCurrentCutMemoryErrorV1> {
    let result = with_current_cell_head_source_authority_v1(
        origin,
        request,
        selected,
        memory::replay_budget(),
        |_| panic!("refused aggregate entered"),
    )
    .await;
    let error = result
        .err()
        .ok_or("unapproved aggregate callback entered")?;
    save(
        &c.root,
        &format!("{label}-refusal.json"),
        &json!({"actual":format!("{error:?}"),"callback_entered":false}),
    )?;
    Ok(error)
}

async fn read(c: &mut Created, label: &str) -> TestResult {
    let selected = [
        CellHeadSourceAuthorityOwnerV1 {
            owner: &c.memory.memory,
            lease: &c.leases[0],
        },
        CellHeadSourceAuthorityOwnerV1 {
            owner: &c.fresh.memory,
            lease: &c.leases[1],
        },
    ];
    let value =
        with_current_cell_head_source_authority_v1(
            &c.origin,
            &c.request,
            selected,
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
                let now = c.memory.clock.now_unix_ms()? / 1000;
                let manifest = &c.publication.admission.validated_manifest.manifest;
                let snapshot = File::open(c.publisher.snapshot_path(&c.owner, now)?)?;
                let payload = File::open(c.publisher.root.join("payloads").join(format!(
                    "{}-{}.bin",
                    manifest.artifact_id, manifest.bytes_digest
                )))?;
                let mut shadow = published.load_shadow(
                    entry,
                    &c.owner,
                    snapshot,
                    payload,
                    c.memory.clock.as_ref(),
                )?;
                let request = CellHeadParentReadRequestV1 {
                    artifact_digest: shadow.binding().spec.artifact_digest,
                    binding_digest: shadow.binding().binding_digest,
                    successor_work_digest: c.request.successor_work_digest,
                };
                Ok(shadow.with_parent(entry, &c.owner, c.memory.clock.as_ref(), &request,
                |admission| {
                    save(&c.root, &format!("{label}-admission.json"),
                        &json!({"actual":format!("{admission:?}"),"fsync_before_callback":true}))?;
                    Ok(())
                }, |parent| parent.artifact().to_bytes())?)
            },
        )
        .await?;
    let attempt = aggregate_fixture::checked(&c.root, label, value)??;
    save(
        &c.root,
        &format!("{label}-artifact-boundary.json"),
        &json!({
            "source_postcheck":format!("{:?}",attempt.source_postcheck),
            "artifact_postcheck":format!("{:?}",attempt.artifact_postcheck),
            "authority":format!("{:?}",attempt.authority),"candidate_adopted":attempt.candidate_adopted,
        }),
    )?;
    attempt.source_postcheck?;
    attempt.artifact_postcheck?;
    assert_eq!(attempt.outcome?, c.candidate);
    assert_eq!(attempt.authority, AuthorityPosture::DENY_ALL);
    assert!(!attempt.candidate_adopted);
    Ok(())
}

async fn ordinary_b_only_cannot_reconstruct_tagged_ack(c: &mut Created) -> TestResult {
    let value = c
        .fresh
        .memory
        .with_replay(
            &c.fresh.consumer,
            &c.fresh.target,
            &c.fresh.rows,
            &c.fresh.uses,
            memory::replay_budget(),
            |entry| {
                let mut source = CellHeadPublicationSourceV1 {
                    journal: &mut c.training.journal,
                    request: &c.training.request,
                    replay: entry,
                };
                let candidate =
                    CompletedCellHeadPublicationV1::read_completed(&mut source, c.pins.clone());
                Ok(candidate.and_then(|candidate| {
                    candidate.read_current_publication(
                        &mut source,
                        &c.owner,
                        &c.publication,
                        c.request.required_current_head,
                        c.memory.clock.as_ref(),
                    )
                }))
            },
        )
        .await?;
    value.source_postcheck?;
    let result = value.outcome?;
    save(
        &c.root,
        "ordinary-b-only-tagged-ack-refusal.json",
        &json!({"actual":format!("{:?}",result.as_ref().err()),"published_recovered":false}),
    )?;
    assert!(matches!(
        result,
        Err(CellHeadPublicationErrorV1::Binding(_))
    ));
    Ok(())
}

pub async fn qualify(case: &str, revoked: RevokedDomain) -> TestResult {
    let mut c = aggregate_fixture::create(case).await?;
    ordinary_b_only_cannot_reconstruct_tagged_ack(&mut c).await?;
    let selected = [
        CellHeadSourceAuthorityOwnerV1 {
            owner: &c.memory.memory,
            lease: &c.leases[0],
        },
        CellHeadSourceAuthorityOwnerV1 {
            owner: &c.fresh.memory,
            lease: &c.leases[1],
        },
    ];
    let missing_ack = with_current_cell_head_source_authority_v1(
        &c.origin,
        &c.request,
        selected,
        memory::replay_budget(),
        |entry| {
            let completed = CompletedCellHeadSourceAuthorityV1::read_completed_for_current(
                &mut c.training.journal,
                &c.training.request,
                c.pins.clone(),
                entry,
                &c.owner,
                &c.baseline,
                c.memory.clock.as_ref(),
            )?;
            let mut missing = c.publication.clone();
            missing.operation_id = id("absent-actual-child-ack");
            completed.read_current_publication(entry, &c.owner, &missing, c.memory.clock.as_ref())
        },
    )
    .await?;
    let missing_ack = aggregate_fixture::checked(&c.root, "missing-actual-child-ack", missing_ack)?;
    save(
        &c.root,
        "missing-actual-child-ack-refusal.json",
        &json!({"actual":format!("{:?}",missing_ack.as_ref().err()),"publication_recovered":false}),
    )?;
    assert!(missing_ack.is_err());
    read(&mut c, "actual-original-owner-recovery").await?;
    let missing = CellHeadSourceAuthorityLeaseV1::new(id("absent-source-grant"), 1)?;
    for (label, a, b) in [
        ("only-a-current", &c.leases[0], &missing),
        ("only-b-current", &missing, &c.leases[1]),
    ] {
        assert!(matches!(
            refused(&c, &c.origin, &c.request, owners(&c, a, b), label).await?,
            HostCurrentCutMemoryErrorV1::Authority(_)
        ));
    }
    let mut wrong_work = c.request.clone();
    wrong_work.successor_work_digest = d("unapproved-aggregate-successor-work");
    let mut wrong_head = c.request.clone();
    wrong_head.required_current_head = d("unapproved-aggregate-current-head");
    for (label, request) in [("wrong-work", &wrong_work), ("wrong-current", &wrong_head)] {
        assert!(matches!(
            refused(
                &c,
                &c.origin,
                request,
                owners(&c, &c.leases[0], &c.leases[1]),
                label
            )
            .await?,
            HostCurrentCutMemoryErrorV1::Authority(_)
        ));
    }
    let mut wrong_consumer = c.request.clone();
    wrong_consumer.consumer_workspace = Sha256Digest::for_bytes(b"unapproved-aggregate-consumer");
    assert!(matches!(
        refused(
            &c,
            &c.origin,
            &wrong_consumer,
            owners(&c, &c.leases[0], &c.leases[1]),
            "wrong-consumer"
        )
        .await?,
        HostCurrentCutMemoryErrorV1::Invalid(_)
    ));
    let swapped = [
        CellHeadSourceAuthorityOwnerV1 {
            owner: &c.memory.memory,
            lease: &c.leases[0],
        },
        CellHeadSourceAuthorityOwnerV1 {
            owner: &c.memory.memory,
            lease: &c.leases[1],
        },
    ];
    assert!(matches!(
        refused(
            &c,
            &c.origin,
            &c.request,
            swapped,
            "substituted-actual-owner"
        )
        .await?,
        HostCurrentCutMemoryErrorV1::Invalid(_)
    ));
    let mut wrong_purpose = c.bindings[1].clone();
    wrong_purpose.operation_class =
        "cell.head.fit.budgeted-strict-source-set.action-only.v1".into();
    successor::issue(
        &c.fresh.admin,
        c.fresh.clock.as_ref(),
        "wrong-aggregate-purpose",
        wrong_purpose,
        60_000,
    )?;
    let wrong = CellHeadSourceAuthorityLeaseV1::new(id("wrong-aggregate-purpose"), 1)?;
    assert!(matches!(
        refused(
            &c,
            &c.origin,
            &c.request,
            owners(&c, &c.leases[0], &wrong),
            "modelupdate-not-aggregate-parentuse"
        )
        .await?,
        HostCurrentCutMemoryErrorV1::Authority(_)
    ));
    let encoded = serde_json::to_value(&c.origin)?;
    let mut omitted = encoded.clone();
    omitted["descriptor"]
        .as_object_mut()
        .ok_or("descriptor")?
        .remove("fresh");
    assert!(serde_json::from_value::<CellHeadSourceAuthorityOriginV1>(omitted).is_err());
    save(
        &c.root,
        "omitted-source-refusal.json",
        &json!({"decoded":false,"callback_entered":false}),
    )?;
    let mut reordered = encoded;
    let a = reordered["descriptor"]["inherited"]["sources"].clone();
    let b = reordered["descriptor"]["fresh"]["sources"].clone();
    reordered["descriptor"]["inherited"]["sources"] = b;
    reordered["descriptor"]["fresh"]["sources"] = a;
    let reordered: CellHeadSourceAuthorityOriginV1 = serde_json::from_value(reordered)?;
    assert_ne!(reordered.committed_root()?, c.origin.committed_root()?);
    assert!(matches!(
        refused(
            &c,
            &reordered,
            &c.request,
            owners(&c, &c.leases[0], &c.leases[1]),
            "reordered-source-domains"
        )
        .await?,
        HostCurrentCutMemoryErrorV1::Authority(_)
    ));
    successor::issue(
        &c.memory.admin,
        c.memory.clock.as_ref(),
        "aggregate-race-a",
        c.bindings[0].clone(),
        60_000,
    )?;
    let raced = CellHeadSourceAuthorityLeaseV1::new(id("aggregate-race-a"), 1)?;
    let entered = with_current_cell_head_source_authority_v1(
        &c.origin,
        &c.request,
        owners(&c, &raced, &c.leases[1]),
        memory::replay_budget(),
        |_| {
            let revoked = c.memory
                .admin
                .revoke("aggregate-race-a", 1, [8; 32]);
            assert!(revoked.is_ok(), "actual boundary revocation: {revoked:?}");
            23
        },
    )
    .await?;
    save(
        &c.root,
        "entered-result-retained.json",
        &json!({
            "callback_entered":entered.callback_entered,"outcome":format!("{:?}",entered.outcome),
            "authority_postchecks":format!("{:?}",entered.authority_postchecks),
            "current_postchecks":format!("{:?}",entered.current_postchecks),
            "metadata_postchecks":format!("{:?}",entered.metadata_postchecks),
            "release_postcheck":format!("{:?}",entered.release_postcheck),
        }),
    )?;
    assert!(entered.callback_entered);
    assert_eq!(entered.outcome?, 23);
    assert!(entered.authority_postchecks[0].is_err() && entered.authority_postchecks[1].is_ok());
    assert!(entered.current_postchecks.iter().all(Result::is_ok));
    assert!(entered.metadata_postchecks.iter().all(Result::is_ok));
    entered.release_postcheck?;
    read(&mut c, "clean-before-source-revocation").await?;
    let name = match revoked {
        RevokedDomain::Inherited | RevokedDomain::Fresh => {
            let (target, other, name) = match revoked {
                RevokedDomain::Inherited => (&c.memory, &c.fresh, "inherited-a"),
                RevokedDomain::Fresh => (&c.fresh, &c.memory, "fresh-b"),
                RevokedDomain::BaselineArtifact => unreachable!(),
            };
            let other_before = other.memory.current_anchor().await?;
            target
                .memory
                .revoke_shared_experience(
                    &CognitiveAccess::agent_private(target.memory.owner_agent_id().clone()),
                    &target.uses[0],
                )
                .await?;
            let error = refused(
                &c,
                &c.origin,
                &c.request,
                owners(&c, &c.leases[0], &c.leases[1]),
                "independent-original-policy-revocation",
            )
            .await?;
            assert!(matches!(
                error,
                HostCurrentCutMemoryErrorV1::Memory(CognitiveStoreError::AccessDenied(_))
            ));
            assert_eq!(other.memory.current_anchor().await?, other_before);
            name
        }
        RevokedDomain::BaselineArtifact => {
            let before = [
                c.memory.memory.current_anchor().await?,
                c.fresh.memory.current_anchor().await?,
            ];
            c.publisher
                .withdraw_parent(&mut c.owner, c.memory.clock.now_unix_ms()? / 1000)?;
            let selected = [
                CellHeadSourceAuthorityOwnerV1 {
                    owner: &c.memory.memory,
                    lease: &c.leases[0],
                },
                CellHeadSourceAuthorityOwnerV1 {
                    owner: &c.fresh.memory,
                    lease: &c.leases[1],
                },
            ];
            let denied = with_current_cell_head_source_authority_v1(
                &c.origin,
                &c.request,
                selected,
                memory::replay_budget(),
                |entry| {
                    CompletedCellHeadSourceAuthorityV1::read_completed_for_current(
                        &mut c.training.journal,
                        &c.training.request,
                        c.pins.clone(),
                        entry,
                        &c.owner,
                        &c.baseline,
                        c.memory.clock.as_ref(),
                    )
                },
            )
            .await?;
            let denied =
                aggregate_fixture::checked(&c.root, "independent-baseline-withdrawal", denied)?;
            save(
                &c.root,
                "independent-baseline-withdrawal-refusal.json",
                &json!({"actual":format!("{:?}",denied.as_ref().err()),"parent_callback_entered":false}),
            )?;
            assert!(matches!(
                denied,
                Err(CellHeadPublicationErrorV1::Manifest(
                    ArtifactClosureError::WithdrawnDataset
                ))
            ));
            assert_eq!(
                [
                    c.memory.memory.current_anchor().await?,
                    c.fresh.memory.current_anchor().await?
                ],
                before
            );
            "baseline-artifact"
        }
    };
    assert_eq!(std::fs::read(c.root.join("fit.journal"))?, c.old_journal);
    assert_eq!(
        std::fs::read(c.root.join("independent-control-domain/fit.witness"))?,
        c.old_witness
    );
    save(
        &c.root,
        "summary.json",
        &json!({
            "revoked_domain":name,"other_current_unchanged":true,"model_parent_callback_after_veto":false,
            "metadata_callback_after_veto":matches!(revoked,RevokedDomain::BaselineArtifact),
            "source_domains":2,"actual_fits":2,"actual_publication_requests":3,"provider_calls":0,
            "original_a_replay_expired":true,"tagged_ack_b_only_recovery_refused":true,
            "aggregate_values_dropped_before_recovery":true,"original_artifact_owner_reopened":true,
            "original_journal_reopened":true,"original_memory_owners_retained":true,"full_process_cold":false,
            "gen4_fresh_fit":false,"arbitrary_recursive_lineage":false,"independent_evaluation":false,
            "adoption":false,"pouw":false,"settlement":false
        }),
    )?;
    c.memory.memory.close().await;
    c.fresh.memory.close().await;
    Ok(())
}
