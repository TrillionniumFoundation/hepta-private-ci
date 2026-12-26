//! One fresh C fit and one real gen4 publication through original owners.
use super::*;
pub struct Created {
    pub c: aggregate_fixture::Created,
    pub third: memory::Memory,
    pub training: memory::Training,
    pub pins: CellHeadPublicationPinsV1,
    pub publication: LearningArtifactPublishRequestV1,
    pub origin: CellHeadThreeSourceAuthorityOriginV1,
    pub preview: Option<CellHeadThreeSourceAuthorityPreviewV1>,
    pub candidate: Vec<u8>,
    pub head: Digest32,
    pub expired_b: bool,
}
pub async fn create(case: &str, expire_b: bool) -> TestResult<Created> {
    create_inner(case, expire_b, false)
        .await?
        .ok_or_else(|| "unexpected gap-control outcome".into())
}
pub async fn gap_veto(case: &str) -> TestResult {
    assert!(create_inner(case, false, true).await?.is_none());
    Ok(())
}
async fn create_inner(case: &str, expire_b: bool, gap_revoke: bool) -> TestResult<Option<Created>> {
    let gen4_setup::Ready {
        mut c,
        third,
        next,
        mut training,
        mut shadow,
        prepared,
        duplicate,
    } = gen4_setup::prepare(case, expire_b).await?;
    let request = prepared.parent_use_request().clone();
    let bindings = prepared.parent_use_bindings()?;
    for (m, name, binding) in [
        (&c.memory, "gen4-fit-parent-a", &bindings[0]),
        (&c.fresh, "gen4-fit-parent-b", &bindings[1]),
    ] {
        successor::issue(&m.admin, m.clock.as_ref(), name, binding.clone(), 120_000)?;
    }
    let issue_start = std::time::Instant::now();
    let issue_at = third.clock.now_unix_ms()?;
    successor::issue(
        &third.admin,
        third.clock.as_ref(),
        memory::MODEL_LEASE,
        cell_head_source_set_model_update_binding_v1(prepared.preview())?,
        30_000,
    )?;
    boundary::phase(
        &c.root,
        "C-ModelUpdate-issue",
        issue_start,
        issue_at,
        third.clock.as_ref(),
    )?;
    let model = CellHeadSourceSetModelUpdateLeaseV1::new(
        third.admin.verifier(),
        id(memory::MODEL_LEASE),
        1,
    )?;
    let leases = [
        CellHeadSourceAuthorityLeaseV1::new(id("gen4-fit-parent-a"), 1)?,
        CellHeadSourceAuthorityLeaseV1::new(id("gen4-fit-parent-b"), 1)?,
    ];
    let denied = with_current_cell_head_source_authority_parent_replay_v1(
        &c.origin,
        &request,
        boundary::ab(&c.memory, &c.fresh, &c.leases),
        successor::selection(&third),
        memory::replay_budget(),
        |_| panic!("old work grant authorized actual gen4 preview"),
    )
    .await;
    assert!(matches!(
        denied,
        Err(HostCurrentCutMemoryErrorV1::Authority(_))
    ));
    save(
        &c.root,
        "gen4-old-parent-work-refused.json",
        &json!({"error":format!("{:?}",denied.err()),"fit_entered":false}),
    )?;
    let mut wrong = request.clone();
    wrong.successor_work_digest = d("not-the-private-gen4-preview");
    let denied = with_current_cell_head_source_authority_parent_replay_v1(
        &c.origin,
        &wrong,
        boundary::ab(&c.memory, &c.fresh, &leases),
        successor::selection(&third),
        memory::replay_budget(),
        |_| panic!("changed work entered"),
    )
    .await;
    assert!(matches!(
        denied,
        Err(HostCurrentCutMemoryErrorV1::Authority(_))
    ));
    save(
        &c.root,
        "gen4-changed-work-refused.json",
        &json!({"error":format!("{:?}",denied.err()),"fit_entered":false}),
    )?;
    save(
        &c.root,
        "gen4-fit-intent.json",
        &json!({"new_gen4_fit_attempts":1,"automatic_retry":false,"provider_calls":0}),
    )?;
    let fit_start = std::time::Instant::now();
    let fit_at = third.clock.now_unix_ms()?;
    let fit=with_current_cell_head_source_authority_parent_replay_v1(
        &c.origin,&request,boundary::ab(&c.memory,&c.fresh,&leases),successor::selection(&third),memory::replay_budget(),
        |pair| -> TestResult<_> {
            let mut learner=next.learner()?;
            let attempt=shadow.run_prepared_successor(prepared,pair,&c.owner,c.memory.clock.as_ref(),
                &mut training.journal,&mut learner,&model,|v|boundary::persist(&c.root,"gen4-fit",v));
            save(&c.root,"gen4-actual-fit-receipt.json",&json!({
                "actual":format!("{:?}",learner.attempt_receipt()),"fit_entered":learner.attempt_receipt().is_some(),
                "outer_error":format!("{:?}",attempt.as_ref().err())
            }))?;
            assert!(learner.attempt_receipt().is_some());
            Ok(attempt?)
        },
    ).await?;
    boundary::phase(
        &c.root,
        "fit-owner-entry-through-postchecks",
        fit_start,
        fit_at,
        third.clock.as_ref(),
    )?;
    let (completion, seed) = boundary::parent(
        &c.root,
        "gen4-fit",
        boundary::pair(&c.root, "gen4-fit", fit)??,
    )??;
    if let Some(duplicate) = duplicate {
        let before_journal = std::fs::read(third.root.join("fit.journal"))?;
        let before_witness =
            std::fs::read(third.root.join("independent-control-domain/fit.witness"))?;
        let duplicate_value=with_current_cell_head_source_authority_parent_replay_v1(
            &c.origin,&request,boundary::ab(&c.memory,&c.fresh,&leases),successor::selection(&third),memory::replay_budget(),
            |pair| -> TestResult<_> {
                let mut learner=next.learner()?;
                let value=shadow.run_prepared_successor(duplicate,pair,&c.owner,c.memory.clock.as_ref(),
                    &mut training.journal,&mut learner,&model,|v|boundary::persist(&c.root,"gen4-duplicate-work",v))?;
                save(&c.root,"gen4-duplicate-attempt-receipt.json",&json!({
                    "actual":format!("{:?}",learner.attempt_receipt()),"fit_entered":learner.attempt_receipt().is_some(),
                    "error":format!("{:?}",value.outcome.as_ref().err())
                }))?;
                assert!(learner.attempt_receipt().is_none());
                Ok(value)
            }).await?;
        let denied = boundary::parent(
            &c.root,
            "gen4-duplicate-work",
            boundary::pair(&c.root, "gen4-duplicate-work", duplicate_value)??,
        )?;
        assert!(matches!(
            denied,
            Err(CellHeadTrainingErrorV1::AttemptAlreadyAdmitted)
        ));
        assert_eq!(
            std::fs::read(third.root.join("fit.journal"))?,
            before_journal
        );
        assert_eq!(
            std::fs::read(third.root.join("independent-control-domain/fit.witness"))?,
            before_witness
        );
        save(
            &c.root,
            "gen4-original-journal-no-cold-refit.json",
            &json!({
                "separately_prepared_same_work_refused":true,"actual_fit_receipt_absent":true,
                "journal_and_independent_witness_unchanged":true
            }),
        )?;
    }
    let artifact = completion
        .artifact
        .ok_or("gen4 fit produced no candidate")?;
    assert_eq!(artifact.head().generation().get(), 4);
    let candidate_bytes = artifact.to_bytes()?;
    write_new(&third.root.join("actual-candidate.json"), &candidate_bytes)?;
    let mut closure = c.pins.predecessor_closure.clone();
    closure.push(c.publication.admission.validated_manifest.clone());
    let pins = CellHeadPublicationPinsV1 {
        artifact_id: id("actual-three-source-gen4"),
        predecessor_artifact_id: c
            .publication
            .admission
            .validated_manifest
            .manifest
            .artifact_id
            .clone(),
        predecessor_closure: closure,
        ..c.publisher.pins()?
    };
    let completed_start = std::time::Instant::now();
    let completed_at = third.clock.now_unix_ms()?;
    let completed = with_current_cell_head_source_authority_parent_replay_v1(
        &c.origin,
        &request,
        boundary::ab(&c.memory, &c.fresh, &leases),
        successor::selection(&third),
        memory::replay_budget(),
        |pair| {
            CompletedCellHeadThreeSourceAuthorityV1::read_completed(
                seed,
                pair,
                &mut training.journal,
                &training.request,
                pins.clone(),
            )
        },
    )
    .await?;
    boundary::phase(
        &c.root,
        "completed-journal-readback",
        completed_start,
        completed_at,
        third.clock.as_ref(),
    )?;
    let completed = boundary::pair(&c.root, "gen4-completed", completed)??;
    assert_eq!(completed.payload(), candidate_bytes);
    let now = c.memory.clock.now_unix_ms()? / 1000;
    let sign_start = std::time::Instant::now();
    let sign_at = third.clock.now_unix_ms()?;
    let publication = c.publisher.request(
        &c.owner,
        "publish-actual-three-source-gen4",
        completed.manifest(now, now + 180),
        completed.payload().to_vec(),
        now,
    )?;
    boundary::phase(
        &c.root,
        "signed-publication-proposal",
        sign_start,
        sign_at,
        third.clock.as_ref(),
    )?;
    assert_eq!(
        publication
            .admission
            .validated_manifest
            .manifest
            .schema_profile_digest,
        Digest32::of_bytes(b"hepta.cell-head.source-authority-three-domain.v1")
    );
    save(
        &c.root,
        "gen4-signed-publication-request.json",
        &json!({
            "actual":format!("{publication:?}"),
            "manifest_digest":publication.admission.validated_manifest.manifest_digest.to_string(),
            "payload_sha256":Digest32::of_bytes(&publication.payload).to_string(),
            "signed_current_bytes":publication.signed_current_head.signing_bytes(),
            "signed_current_signature":publication.signed_current_head.signature.to_vec()
        }),
    )?;
    let outer_start = std::time::Instant::now();
    let outer_at = third.clock.now_unix_ms()?;
    let value=with_current_cell_head_source_authority_parent_replay_v1(
        &c.origin,&request,boundary::ab(&c.memory,&c.fresh,&leases),successor::selection(&third),memory::replay_budget(),
        |pair| -> TestResult<_> {
            let publish_start=std::time::Instant::now();let publish_at=third.clock.now_unix_ms()?;
            let published=completed.publish(pair,&mut training.journal,&training.request,&mut c.owner,
                publication.clone(),c.memory.clock.as_ref())?;
            boundary::phase(&c.root,"publication-call",publish_start,publish_at,third.clock.as_ref())?;
            save(&c.root,"gen4-published-actual-ack.json",&json!({
                "receipt":format!("{:?}",published.receipt()),"observed_at_unix_ms":third.clock.now_unix_ms()?,
                "origin_observation_not_yet_entered":true,"ack_is_new_use_authority":false
            }))?;
            Ok(published)
        },
    ).await?;
    boundary::phase(
        &c.root,
        "publication-entry-through-postchecks",
        outer_start,
        outer_at,
        third.clock.as_ref(),
    )?;
    let published = boundary::pair(&c.root, "gen4-publish", value)??;
    let head = published.receipt().registry_head_digest;
    // Release the first complete guard. ACK is historical, so re-enter A/B/C
    // through their actual original Current/registry/SQLite owners before observation.
    if gap_revoke {
        let others = [
            c.fresh.memory.current_anchor().await?,
            third.memory.current_anchor().await?,
        ];
        c.memory
            .memory
            .revoke_shared_experience(
                &codex_hepta_memory::CognitiveAccess::agent_private(
                    c.memory.memory.owner_agent_id().clone(),
                ),
                &c.memory.uses[0],
            )
            .await?;
        assert_eq!(
            [
                c.fresh.memory.current_anchor().await?,
                third.memory.current_anchor().await?
            ],
            others
        );
        save(
            &c.root,
            "gen4-between-phases-source-revocation.json",
            &json!({
                "source":"inherited A","durable_ACK_already_observed":true,
                "other_current_unchanged":true,"new_use_grants_issued":false
            }),
        )?;
    }
    let observe_start = std::time::Instant::now();
    let observe_at = third.clock.now_unix_ms()?;
    let mut observation_entered = false;
    let observation = with_current_cell_head_source_authority_parent_replay_v1(
        &c.origin,
        &request,
        boundary::ab(&c.memory, &c.fresh, &leases),
        successor::selection(&third),
        memory::replay_budget(),
        |pair| -> TestResult<_> {
            observation_entered = true;
            let nested_start = std::time::Instant::now();
            let nested_at = third.clock.now_unix_ms()?;
            let preview =
                published.observe_origin(pair, &c.owner, c.memory.clock.as_ref(), head)?;
            boundary::phase(
                &c.root,
                "ack-origin-observation",
                nested_start,
                nested_at,
                third.clock.as_ref(),
            )?;
            save(
                &c.root,
                "gen4-actual-ack.json",
                &json!({
                    "receipt":format!("{:?}",published.receipt()),"current_head":head.to_string(),
                    "root":preview.origin().committed_root()?.to_string(),
                    "independent_full_three_owner_reentry":true,"ack_is_new_use_authority":false
                }),
            )?;
            drop(published);
            Ok(preview)
        },
    )
    .await;
    boundary::phase(
        &c.root,
        "observation-entry-through-postchecks",
        observe_start,
        observe_at,
        third.clock.as_ref(),
    )?;
    if gap_revoke {
        assert!(!observation_entered);
        let error = observation
            .err()
            .ok_or("revoked source entered second phase")?;
        assert!(matches!(
            error,
            HostCurrentCutMemoryErrorV1::Memory(
                codex_hepta_memory::CognitiveStoreError::AccessDenied(_)
            )
        ));
        let c_only = third
            .memory
            .with_replay(
                &third.consumer,
                &third.target,
                &third.rows,
                &third.uses,
                memory::replay_budget(),
                |entry| {
                    let mut source = CellHeadPublicationSourceV1 {
                        journal: &mut training.journal,
                        request: &training.request,
                        replay: entry,
                    };
                    let plain =
                        CompletedCellHeadPublicationV1::read_completed(&mut source, pins.clone());
                    Ok(plain.and_then(|plain| {
                        plain.read_current_publication(
                            &mut source,
                            &c.owner,
                            &publication,
                            head,
                            third.clock.as_ref(),
                        )
                    }))
                },
            )
            .await?;
        c_only.source_postcheck?;
        let c_only = c_only.outcome?;
        assert!(matches!(
            c_only,
            Err(CellHeadPublicationErrorV1::Binding(_))
        ));
        assert!(!c.root.join("gen4-origin-description.json").exists());
        save(
            &c.root,
            "gen4-gap-veto-summary.json",
            &json!({
                "source_error":format!("{error:?}"),"observation_callback_entered":observation_entered,
                "C_only_error":format!("{:?}",c_only.as_ref().err()),"tagged_ack_C_only_recovered":false,
                "durable_ACK_already_observed":true,"ack_is_new_use_authority":false,
                "actual_fits":3,"actual_publication_requests":4,"new_gen4_use_authority":false,
                "provider_calls":0,"independent_evaluation":false,"pouw":false,"settlement":false
            }),
        )?;
        c.memory.memory.close().await;
        c.fresh.memory.close().await;
        third.memory.close().await;
        return Ok(None);
    }
    let preview = boundary::pair(&c.root, "gen4-observe", observation?)??;
    let encoded = serde_json::to_vec(preview.origin())?;
    write_new(&c.root.join("gen4-origin-description.json"), &encoded)?;
    let origin: CellHeadThreeSourceAuthorityOriginV1 = serde_json::from_slice(&encoded)?;
    assert_eq!(&origin, preview.origin());
    drop(shadow);
    drop(training);
    let mut config = c.publisher.config.clone();
    config.now = c.memory.clock.now_unix_ms()? / 1000;
    config.required_current_head = Some(publication.signed_current_head.clone());
    // Original Artifact owner is dropped before opening its exact durable files.
    drop(c.owner);
    c.owner = LearningArtifactOwnerService::open(config)?;
    let training = aggregate_fixture::reopen_training(
        &third.root,
        "gen4-third-original-journal",
        c.publisher.parent.manifest.objective_class_digest,
    )?;
    save(
        &c.root,
        "gen4-actual-recovery-boundary.json",
        &json!({
            "published_and_shadow_dropped":true,"original_artifact_owner_reopened":true,
            "original_c_journal_reopened":true,"original_memory_owners_retained":true,
            "full_process_cold":false,"refit":false,"republish":false
        }),
    )?;
    Ok(Some(Created {
        c,
        third,
        training,
        pins,
        publication,
        origin,
        preview: Some(preview),
        candidate: candidate_bytes,
        head,
        expired_b: expire_b,
    }))
}
