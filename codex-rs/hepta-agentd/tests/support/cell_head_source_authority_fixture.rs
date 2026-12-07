//! Complete original owner/journal creation; no synthetic aggregate capability.
use super::*;

pub struct Created {
    pub root: PathBuf,
    pub memory: memory::Memory,
    pub fresh: memory::Memory,
    pub publisher: publisher::Publisher,
    pub owner: LearningArtifactOwnerService,
    pub baseline: LearningArtifactPublishRequestV1,
    pub comparator_publication: LearningArtifactPublishRequestV1,
    pub comparator_pins: CellHeadPublicationPinsV1,
    pub publication: LearningArtifactPublishRequestV1,
    pub pins: CellHeadPublicationPinsV1,
    pub origin: CellHeadSourceAuthorityOriginV1,
    pub preview: CellHeadSourceAuthorityPreviewV1,
    pub request: CellHeadSourceAuthorityUseRequestV1,
    pub leases: [CellHeadSourceAuthorityLeaseV1; 2],
    pub bindings: [AuthorityLeaseBinding; 2],
    pub training: memory::Training,
    pub candidate: Vec<u8>,
    pub old_journal: Vec<u8>,
    pub old_witness: Vec<u8>,
}

pub fn reopen_training(
    root: &Path,
    scope: &str,
    objective: Digest32,
) -> TestResult<memory::Training> {
    let route = CellHeadSourceSetTrainingColdRouteV1::from_bytes(&std::fs::read(
        root.join("original-route.json"),
    )?)?;
    let open = |path: &Path| OpenOptions::new().read(true).write(true).open(path);
    let witness = FileAnchorWitnessStore::open(
        open(&root.join("independent-control-domain/fit.witness"))?,
        JournalScope {
            scope_digest: d(scope),
            objective_digest: objective,
        },
        Generation::new(1)?,
        2,
    )?;
    Ok(memory::Training {
        journal: CellHeadSourceSetTrainingJournalV1::open(
            open(&root.join("fit.journal"))?,
            witness,
            route.owners,
        )?,
        request: route.request,
    })
}

pub fn checked<T>(
    root: &Path,
    name: &str,
    value: CellHeadSourceAuthorityOutcomeV1<T>,
) -> TestResult<T> {
    save(
        root,
        &format!("{name}-all-source-boundary.json"),
        &json!({
            "callback_entered":value.callback_entered,
            "outcome_error":value.outcome.as_ref().err().map(ToString::to_string),
            "authority_postchecks":format!("{:?}",value.authority_postchecks),
            "current_postchecks":format!("{:?}",value.current_postchecks),
            "metadata_postchecks":format!("{:?}",value.metadata_postchecks),
            "release_postcheck":format!("{:?}",value.release_postcheck),
        }),
    )?;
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

pub async fn create(case: &str) -> TestResult<Created> {
    let setup::Ready {
        mut f,
        fresh,
        next,
        mut training,
        prepared,
        ..
    } = setup::new_case(case).await?;
    let actual_request = prepared.parent_use_request().clone();
    let actual_work = prepared.preview().digest();
    let route =
        CellHeadSourceSetTrainingColdRouteV1::from_preview(prepared.preview()).to_bytes()?;
    write_new(&fresh.root.join("original-route.json"), &route)?;
    successor::issue(
        &f.memory.admin,
        f.memory.clock.as_ref(),
        "aggregate-create-parent",
        prepared.parent_use_binding()?,
        120_000,
    )?;
    successor::issue(
        &fresh.admin,
        fresh.clock.as_ref(),
        memory::MODEL_LEASE,
        cell_head_source_set_model_update_binding_v1(prepared.preview())?,
        30_000,
    )?;
    let parent_lease = CellHeadParentUseLeaseV1::new(id("aggregate-create-parent"), 1)?;
    let model = CellHeadSourceSetModelUpdateLeaseV1::new(
        fresh.admin.verifier(),
        id(memory::MODEL_LEASE),
        1,
    )?;
    let objective = f.publisher.parent.manifest.objective_class_digest;
    let mut original = reopen_training(&f.root, "new-single-fit-original-journal", objective)?;
    let read = CellHeadParentReadRequestV1 {
        artifact_digest: f.shadow.binding().spec.artifact_digest,
        binding_digest: f.shadow.binding().binding_digest,
        successor_work_digest: actual_work,
    };
    let seed = f.memory.memory.with_parent_use(
        &f.origin, &actual_request, &parent_lease, memory::replay_budget(), |entry| -> TestResult<_> {
            for (label, wrong) in {
                let mut bytes = f.baseline_publication.clone();
                bytes.payload[0] ^= 1;
                let mut acknowledgement = f.baseline_publication.clone();
                acknowledgement.operation_id = id("absent-original-baseline-ack");
                [("altered-baseline", bytes), ("missing-baseline-ack", acknowledgement)]
            } {
                let attempt = f.shadow.observe_single_source_seed(
                    entry, &mut original.journal, &original.request, &wrong, &f.owner,
                    f.memory.clock.as_ref(), &read,
                    |v| successor::parent_admission(&f.root, label, v),
                )?;
                let refused = successor::parent(&f.root, label, attempt)?;
                save(&f.root, &format!("{label}-seed-refusal.json"),
                    &json!({"actual_error":format!("{:?}",refused.as_ref().err()),"seed_created":false}))?;
                assert!(refused.is_err());
            }
            let mut unrelated = original.request.clone();
            unrelated.proposal_id = id("unrelated-first-strict-completion");
            let wrong_first = f.shadow.observe_single_source_seed(
                entry, &mut original.journal, &unrelated, &f.baseline_publication,
                &f.owner, f.memory.clock.as_ref(), &read,
                |v| successor::parent_admission(&f.root, "wrong-first-completion", v),
            )?;
            let refused = successor::parent(&f.root, "wrong-first-completion", wrong_first)?;
            save(&f.root, "wrong-first-completion-refusal.json",
                &json!({"actual":format!("{:?}",refused.as_ref().err()),"seed_created":false}))?;
            assert!(refused.is_err());
            let attempt = f.shadow.observe_single_source_seed(
                entry, &mut original.journal, &original.request, &f.baseline_publication,
                &f.owner, f.memory.clock.as_ref(), &read,
                |v| successor::parent_admission(&f.root, "actual-seed", v),
            )?;
            Ok(successor::parent(&f.root, "actual-seed", attempt)??)
        },
    ).await?;
    save(
        &f.root,
        "actual-seed-current-boundary.json",
        &json!({
            "authority":format!("{:?}",seed.authority_postcheck),
            "current":format!("{:?}",seed.current_postcheck),
            "metadata":format!("{:?}",seed.metadata_postcheck),
        }),
    )?;
    seed.authority_postcheck?;
    seed.current_postcheck?;
    seed.metadata_postcheck?;
    let seed = seed.outcome?;
    drop(original);
    f.unchanged_training()?;
    let mut t = training.take().ok_or("missing fresh actual journal")?;
    save(
        &f.root,
        "fresh-fit-intent.json",
        &json!({"actual_work":actual_work.to_string(),
        "new_fit_attempts":1,"automatic_retry":false,"provider_calls":0}),
    )?;
    let trained = with_current_cell_head_parent_replay_v1(
        &f.memory.memory,
        &f.origin,
        &actual_request,
        &parent_lease,
        successor::selection(&fresh),
        memory::replay_budget(),
        |pair| -> TestResult<_> {
            let mut learner = next.learner()?;
            let attempt = f.shadow.run_prepared_successor(
                prepared,
                pair,
                &f.owner,
                f.memory.clock.as_ref(),
                &mut t.journal,
                &mut learner,
                &model,
                |v| successor::parent_admission(&f.root, "aggregate-fresh-fit", v),
            )?;
            save(
                &f.root,
                "fresh-fit-receipt.json",
                &json!({
                    "actual":format!("{:?}",learner.attempt_receipt()),
                    "fit_entered":learner.attempt_receipt().is_some(),
                }),
            )?;
            assert!(learner.attempt_receipt().is_some());
            Ok(attempt)
        },
    )
    .await?;
    let completion = successor::parent(
        &f.root,
        "aggregate-fresh-fit",
        successor::pair(&f.root, "aggregate-fresh-fit", trained)??,
    )??;
    let candidate_bytes = completion.artifact.ok_or("fresh fit absent")?.to_bytes()?;
    write_new(&fresh.root.join("actual-candidate.json"), &candidate_bytes)?;
    let pins = CellHeadPublicationPinsV1 {
        artifact_id: id("actual-two-source-gen3"),
        predecessor_artifact_id: f
            .publication
            .admission
            .validated_manifest
            .manifest
            .artifact_id
            .clone(),
        predecessor_closure: vec![
            f.publication.admission.validated_manifest.clone(),
            f.publisher.parent.clone(),
        ],
        ..f.publisher.pins()
    };
    let candidate = with_current_cell_head_parent_replay_v1(
        &f.memory.memory,
        &f.origin,
        &actual_request,
        &parent_lease,
        successor::selection(&fresh),
        memory::replay_budget(),
        |pair| {
            CompletedCellHeadSourceAuthorityV1::read_completed(
                seed,
                pair,
                &mut t.journal,
                &t.request,
                pins.clone(),
            )
        },
    )
    .await?;
    let candidate = successor::pair(&f.root, "aggregate-completed", candidate)??;
    assert_eq!(candidate.payload(), candidate_bytes);
    let now = f.memory.clock.now_unix_ms()? / 1000;
    // The actual original Artifact signer runs outside all bounded source borrows.
    let publication = f.publisher.request(
        &f.owner,
        "publish-actual-two-source-gen3",
        candidate.manifest(now, now + 180),
        candidate.payload().to_vec(),
        now,
    )?;
    save(
        &f.root,
        "aggregate-signed-publication-request.json",
        &json!({
            "actual":format!("{publication:?}"),
            "manifest_digest":publication.admission.validated_manifest.manifest_digest.to_string(),
            "payload_sha256":Digest32::of_bytes(&publication.payload).to_string(),
            "signed_current_bytes":publication.signed_current_head.signing_bytes(),
            "signed_current_signature":publication.signed_current_head.signature.to_vec(),
        }),
    )?;
    let published = with_current_cell_head_parent_replay_v1(
        &f.memory.memory, &f.origin, &actual_request, &parent_lease,
        successor::selection(&fresh), memory::replay_budget(), |pair| -> TestResult<_> {
            let published = candidate.publish(pair, &mut t.journal, &t.request,
                &mut f.owner, publication.clone(), f.memory.clock.as_ref())?;
            let head = f.owner.current_registry_view(f.memory.clock.now_unix_ms()? / 1000)?.receipt().head_digest;
            let preview = published.observe_origin(pair, &f.owner, f.memory.clock.as_ref(), head)?;
            save(&f.root, "aggregate-actual-ack.json", &json!({
                "receipt":format!("{:?}",published.receipt()),
                "current_head":head.to_string(),"root":preview.origin().committed_root()?.to_string(),
            }))?;
            // No aggregate Published or Shadow handle survives this callback.
            drop(published);
            Ok((preview, head))
        },
    ).await?;
    let (preview, head) = successor::pair(&f.root, "aggregate-publish", published)??;
    let encoded = serde_json::to_vec(preview.origin())?;
    write_new(&f.root.join("aggregate-origin-description.json"), &encoded)?;
    let origin: CellHeadSourceAuthorityOriginV1 = serde_json::from_slice(&encoded)?;
    assert_eq!(&origin, preview.origin());
    let request = CellHeadSourceAuthorityUseRequestV1 {
        consumer_agent: f.memory.consumer.agent_id().clone(),
        consumer_workspace: f.memory.consumer.workspace_sha256().clone(),
        successor_work_digest: d("aggregate-gen3-parent-observation-no-new-fit"),
        required_current_head: head,
    };
    let bindings = cell_head_source_authority_use_bindings_v1(&preview, &request)?;
    successor::issue(
        &f.memory.admin,
        f.memory.clock.as_ref(),
        "aggregate-parent-a",
        bindings[0].clone(),
        120_000,
    )?;
    successor::issue(
        &fresh.admin,
        fresh.clock.as_ref(),
        "aggregate-parent-b",
        bindings[1].clone(),
        120_000,
    )?;
    let leases = [
        CellHeadSourceAuthorityLeaseV1::new(id("aggregate-parent-a"), 1)?,
        CellHeadSourceAuthorityLeaseV1::new(id("aggregate-parent-b"), 1)?,
    ];
    drop(t);
    f.unchanged_training()?;
    let comparator_pins = f.publisher.pins();
    let fixture::Fixture {
        root,
        memory,
        publisher,
        owner,
        shadow,
        baseline_publication: baseline,
        publication: comparator_publication,
        journal_before: old_journal,
        witness_before: old_witness,
        ..
    } = f;
    drop(shadow);
    drop(owner);
    let mut config = publisher.config.clone();
    config.now = memory.clock.now_unix_ms()? / 1000;
    config.required_current_head = Some(publication.signed_current_head.clone());
    let owner = LearningArtifactOwnerService::open(config)?;
    let training = reopen_training(
        &fresh.root,
        "prepared-successor-original-journal",
        objective,
    )?;
    save(
        &root,
        "actual-recovery-boundary.json",
        &json!({
            "aggregate_values_dropped":true,"original_artifact_owner_reopened":true,
            "original_fresh_journal_reopened":true,"original_memory_owners_retained":true,
            "full_process_cold":false,"refit":false,"republish":false,
        }),
    )?;
    Ok(Created {
        root,
        memory,
        fresh,
        publisher,
        owner,
        baseline,
        comparator_publication,
        comparator_pins,
        publication,
        pins,
        origin,
        preview,
        request,
        leases,
        bindings,
        training,
        candidate: candidate_bytes,
        old_journal,
        old_witness,
    })
}
