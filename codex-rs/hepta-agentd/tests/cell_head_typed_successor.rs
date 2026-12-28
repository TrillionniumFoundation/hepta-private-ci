//! Original owners -> exact program successor -> real publication -> cold use.
//! All fifteen finite-domain inputs were exposed. No future holdout or effect.
#![cfg(unix)]
use codex_hepta_agentd::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::fs::File;
use std::fs::OpenOptions;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;
#[path = "support/cell_head_typed_successor_context.rs"]
mod context;
#[path = "support/cell_head_typed_successor_owner.rs"]
mod native;
#[path = "support/cell_head_typed_successor_numeric.rs"]
mod numeric;
#[path = "support/cell_head_typed_successor_publisher.rs"]
mod publisher;
#[path = "support/cell_head_dual_native_witness.rs"]
mod witness;
use context::*;
use native::*;
use numeric::*;
use publisher::Publisher;
use witness::*;
#[path = "support/cell_head_typed_successor_fixture.rs"]
mod fixture;
use fixture::*;

fn winner(values: &[i64]) -> usize {
    values
        .iter()
        .enumerate()
        .fold(
            (0, i64::MIN),
            |best, (i, x)| if *x > best.1 { (i, *x) } else { best },
        )
        .0
}

async fn cold(mut prepared: Prepared) -> TestResult<(Programmed, PublishedCellHeadDualArtifactV1)> {
    let original = positive(prepared.run(AfterAck::Observe).await?)?;
    let original_receipt = original.receipt().clone();
    drop(original);
    let Prepared {
        programmed,
        operation,
        preview,
        lease,
    } = prepared;
    drop(preview);
    drop(lease);
    let Programmed {
        native,
        publisher,
        owner,
        mut journal,
        model,
        request,
        artifact,
        completed,
        journal_before,
        witness_before,
    } = programmed;
    drop(completed);
    drop(model);
    let state = journal.readback(&request)?;
    let CellHeadDualTrainingStatusV1::OutcomeRecorded { admission, outcome } = state else {
        return Err("original program outcome absent".into());
    };
    let attempt = outcome
        .attempt
        .as_ref()
        .ok_or("original program attempt absent")?;
    assert!(!attempt.fit_attempted);
    assert!(attempt.numerical.is_none());
    assert_eq!(
        attempt
            .program
            .as_ref()
            .ok_or("program observation absent")?
            .increments_q24,
        vec![16_963_562, 19_954_765]
    );
    let owners = CellHeadDualTrainingOwnerBindingV1 {
        budget: admission.inputs.owner_budget,
        training_owner_id: id("actual-native-dual-training-owner")?,
        attempt_id: request.proposal_id().clone(),
        sources: admission.inputs.source_grants,
        update_owner_id: id(ADMIN)?,
        update_authorization_id: id(MODEL_LEASE)?,
    };
    drop(journal);
    drop(owner);
    let Native {
        context,
        owner: memory,
        consumer,
        target,
        rows,
        expected,
        groups,
        probe,
        checks,
    } = native;
    probe.close().await;
    memory.close().await;
    let authority = Arc::new(RegistryMemoryAuthorityV1::from_registry(
        &context.layout,
        context.scope.clone(),
        context.admin.verifier(),
        context.clock.clone(),
        CURRENT_LEASE,
        1,
    )?);
    let memory =
        HostCurrentCutMemoryV1::open_current(&context.layout, authority, context.cut.clone())
            .await?;
    let probe = SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(context.root.as_path())?)
        .open_durable_evidence_pool(memory.database_path())
        .await?;
    let native = Native {
        context,
        owner: memory,
        consumer,
        target,
        rows,
        expected,
        groups,
        probe,
        checks,
    };
    let mut journal = native.journal(owners, Hook::ObserveOnly)?;
    let model =
        CellHeadDualModelUpdateLeaseV1::new(native.context.admin.verifier(), id(MODEL_LEASE)?, 1)?;
    let mut config = publisher.config.clone();
    config.required_current_head = Some(operation.signed_current_head.clone());
    config.now = native.context.clock.now_unix_ms()? / 1000;
    let owner = LearningArtifactOwnerService::open(config)?;
    let result = native
        .owner
        .with_dual_replay(native.replay_request(), |source| {
            journal.with_recorded_completion(
                &request,
                &mut source.authorization(&model),
                |completed| {
                    CompletedCellHeadDualPublicationV1::from_completed(&completed, publisher.pins())
                },
            )
        })
        .await?;
    result.memory_postcheck?;
    result.current_postcheck.ok_or("cold Current missing")??;
    let read = result.outcome?;
    read.qualification?;
    read.model_scope_exit?;
    let completed = read.consumer.ok_or("cold original completion absent")??;
    let preview = native
        .owner
        .preview_dual_publication(native.replay_request(), completed, &mut journal, &model)
        .await?;
    let published = PublishedCellHeadDualArtifactV1::recover_recorded(
        &preview,
        &owner,
        &operation,
        native.context.clock.as_ref(),
    )?;
    assert_eq!(published.receipt(), &original_receipt);
    assert_eq!(native.checks.load(Ordering::SeqCst), 2);
    let programmed = Programmed {
        native,
        publisher,
        owner,
        journal,
        model,
        request,
        artifact,
        completed: None,
        journal_before,
        witness_before,
    };
    programmed.unchanged_training()?;
    programmed.native.context.record("COLD_RECOVERY.json", &json!({
        "actual_ack":format!("{original_receipt:?}"),"closed_and_reopened":["Memory","Artifact","strict_journal","strict_witness"],
        "retained_original_control":["registry","Current_cut","clock"],"numeric_refits":0,
        "strict_witness_cas_total":programmed.native.checks.load(Ordering::SeqCst),"authority":"DENY_ALL"
    }))?;
    Ok((programmed, published))
}

fn request(
    published: &PublishedCellHeadDualArtifactV1,
    case: &Case,
    name: &str,
) -> TestResult<CellHeadDualActionRequestV1> {
    Ok(CellHeadDualActionRequestV1 {
        request_id: id(name)?,
        binding_digest: published.binding().binding_digest,
        source_cell_id: id("next-use:finite-typed-contract")?,
        source_evidence_digest: digest(&case.id),
        source_profile_digest: published.binding().spec.source_profile_digest,
        input_digest: canonical_shared_encoder_input_digest_v1(&case.features_q24),
        input_q24: case.features_q24.clone(),
    })
}
fn issue(
    programmed: &Programmed,
    published: &PublishedCellHeadDualArtifactV1,
    request: &CellHeadDualActionRequestV1,
    name: &str,
) -> TestResult<(CellHeadDualNextUseLeaseV1, Digest32)> {
    let binding = cell_head_dual_next_use_binding_v1(published, request)?;
    let scope = Digest32::from_array(binding.scope_sha256);
    let now = programmed.native.context.clock.now_unix_ms()?;
    programmed.native.context.admin.put_lease(
        AuthorityLease {
            schema_version: 1,
            lease_id: name.into(),
            authority_epoch: 1,
            revision: 1,
            binding,
            issued_at_unix_ms: now,
            expires_at_unix_ms: now + 120_000,
        },
        0,
    )?;
    Ok((CellHeadDualNextUseLeaseV1::new(id(name)?, 1)?, scope))
}
fn next_journal(
    programmed: &Programmed,
    name: &str,
    scope: Digest32,
) -> TestResult<CellHeadDualNextUseJournalV1<FileAnchorWitnessStore>> {
    let root = &programmed.native.context.root;
    private_dir(&root.join("retained-control/next-use-witnesses"))?;
    let open = |path| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(path)
    };
    let witness = FileAnchorWitnessStore::open(
        open(root.join("retained-control/next-use-witnesses").join(name))?,
        JournalScope {
            scope_digest: scope,
            objective_digest: digest("strict-dual-next-use-actual-numeric-v1"),
        },
        Generation::new(1)?,
        2,
    )?;
    Ok(CellHeadDualNextUseJournalV1::open(
        open(root.join(format!("{name}.journal")))?,
        witness,
        scope,
    )?)
}
type Next = CellHeadDualCurrentReplayOutcomeV1<
    Result<CellHeadDualNextUseOutcomeV1<usize>, CellHeadDualPublicationErrorV1>,
>;
async fn run_next<W: AnchorWitnessStore>(
    programmed: &Programmed,
    published: &PublishedCellHeadDualArtifactV1,
    request: &CellHeadDualActionRequestV1,
    lease: &CellHeadDualNextUseLeaseV1,
    journal: &mut CellHeadDualNextUseJournalV1<W>,
) -> TestResult<Next> {
    let now = programmed.native.context.clock.now_unix_ms()? / 1000;
    let (snapshot, payload) = programmed.publisher.files(
        &programmed.owner,
        published.binding().spec.artifact_digest,
        now,
    )?;
    Ok(programmed
        .native
        .owner
        .with_dual_next_use(
            programmed.native.replay_request(),
            lease,
            CellHeadDualNextUseMaterialV1 {
                published,
                artifact_owner: &programmed.owner,
                snapshot,
                payload,
                request,
                journal,
                clock: programmed.native.context.clock.as_ref(),
            },
            |actual| {
                let output = match &actual.outcome {
                    Ok(output) => output,
                    Err(error) => panic!("qualified actual head output: {error:?}"),
                };
                winner(&output.action_logits_q24)
            },
        )
        .await?)
}

#[path = "support/cell_head_typed_successor_denials.rs"]
mod denials;
#[path = "support/cell_head_typed_successor_recovery.rs"]
mod recovery;

#[tokio::test]
async fn typed_program_original_owner_publish_cold_next_use_all_exposed_states() -> TestResult {
    let start = Instant::now();
    let n = Numerical::new()?;
    let prepared = Programmed::new("typed-positive", &n)
        .await?
        .prepare(Purpose::Publication)
        .await?;
    let (programmed, published) = cold(prepared).await?;
    let root = &programmed.native.context.root;
    std::fs::write(root.join("PARENT.json"), n.parent.to_bytes()?)?;
    std::fs::write(root.join("CANDIDATE.json"), programmed.artifact.to_bytes()?)?;
    assert_eq!(
        (
            n.parent.head().generation().get(),
            programmed.artifact.head().generation().get()
        ),
        (1, 2)
    );
    let changed: Vec<_> = n
        .parent
        .head()
        .weights_q24()
        .iter()
        .zip(programmed.artifact.head().weights_q24())
        .enumerate()
        .filter_map(|(i, (a, b))| (a != b).then_some((i, b - a)))
        .collect();
    assert_eq!(changed, vec![(30, 16_963_562), (52, 19_954_765)]);
    assert_eq!(
        n.parent.head().bias_q24(),
        programmed.artifact.head().bias_q24()
    );
    let mut outputs = Vec::new();
    let mut parent = FrozenCellHeadDualActionV1::from_signed_identity_bytes(
        &n.parent.to_bytes()?,
        n.binding.spec.clone(),
    )?;
    for (index, case) in n.cases.iter().enumerate() {
        let name = format!("typed-next:{index}");
        let request = request(&published, case, &name)?;
        let (lease, scope) = issue(&programmed, &published, &request, &name)?;
        let mut journal = next_journal(&programmed, &name, scope)?;
        let result = run_next(&programmed, &published, &request, &lease, &mut journal).await?;
        result.memory_postcheck?;
        result.current_postcheck.ok_or("next Current missing")??;
        let result = result.outcome??;
        result.storage?;
        result.source_postcheck?;
        result.artifact_postcheck?;
        result.purpose_postcheck?;
        result.after_consumer_source?;
        result.after_consumer_artifact?;
        result.after_consumer_purpose?;
        result.scope_exit?;
        let action = result.consumer.ok_or("actual next-use consumer absent")?;
        assert_eq!(action, expected(case));
        assert_eq!(journal.record_count(), 2);
        let mut before_request = request.clone();
        before_request.binding_digest = n.binding.binding_digest;
        let before = parent.execute(&before_request);
        let before_output = before
            .outcome
            .as_ref()
            .map_err(std::string::ToString::to_string)?;
        let after = result
            .attempt
            .outcome
            .as_ref()
            .map_err(std::string::ToString::to_string)?;
        let protected =
            n.data.retention.iter().any(|row| {
                row.parent_features.feature_vector_q24() == case.features_q24.as_slice()
            });
        if protected {
            assert_eq!(winner(&before_output.action_logits_q24), expected(case));
        }
        outputs.push(json!({"case":case.id,"request_id":name,"input_q24":request.input_q24,
            "input_digest":request.input_digest.to_string(),"expected_action_id":n.binding.spec.candidate_ids[expected(case)].as_str(),
            "parent_logits_q24":before_output.action_logits_q24,"candidate_logits_q24":after.action_logits_q24,
            "parent_action":winner(&before_output.action_logits_q24),"candidate_action":action,
            "parent_correct":winner(&before_output.action_logits_q24)==expected(case),"protected":protected,
            "parent_cost":format!("{:?}",before.cost),"candidate_cost":format!("{:?}",result.attempt.cost),
            "parent_encoder_attempts":before.cost.encoder_owner_attempts,"parent_head_attempts":before.cost.head_attempts,
            "candidate_encoder_attempts":result.attempt.cost.encoder_owner_attempts,"candidate_head_attempts":result.attempt.cost.head_attempts,
            "parent_numeric_nanos":before.cost.elapsed_nanos,"candidate_numeric_nanos":result.attempt.cost.elapsed_nanos,
            "load_elapsed_nanos":result.load_elapsed_nanos,"next_use_elapsed_nanos":result.total_elapsed_nanos,
            "scope":scope.to_string(),"journal_records":journal.record_count(),"exposed":true,"authority":"DENY_ALL"}));
        drop(journal);
        let mut recovered = next_journal(&programmed, &name, scope)?;
        assert_eq!(recovered.record_count(), 2);
        let duplicate = run_next(&programmed, &published, &request, &lease, &mut recovered).await?;
        duplicate.memory_postcheck?;
        duplicate
            .current_postcheck
            .ok_or("duplicate Current missing")??;
        assert!(matches!(
            duplicate.outcome?,
            Err(CellHeadDualPublicationErrorV1::Binding(
                "next-use original attempt already admitted"
            ))
        ));
        assert_eq!(recovered.record_count(), 2);
    }
    programmed.unchanged_training()?;
    assert_eq!(
        outputs
            .iter()
            .filter(|row| row["protected"] == true)
            .count(),
        7
    );
    assert_eq!(
        outputs
            .iter()
            .filter(|row| row["parent_correct"] == true)
            .count(),
        10
    );
    assert_eq!(
        outputs
            .iter()
            .filter(|row| row["parent_action"] != row["candidate_action"])
            .count(),
        5
    );
    programmed.native.context.record("ALL_EXPOSED_DOMAIN.json", &json!({
        "parent_generation":1,"candidate_generation":2,"changed_weight_indices":changed,
        "cell_id":n.parent.head().cell_id().as_str(),"input_width":10,"action_width":6,
        "source_profile_digest":n.binding.spec.source_profile_digest.to_string(),
        "encoder_digest":n.parent.head().encoder_digest().to_string(),
        "candidate_ids":n.binding.spec.candidate_ids.iter().map(codex_hepta_types::StableId::as_str).collect::<Vec<_>>(),
        "parent_artifact_sha256":Digest32::of_bytes(&n.parent.to_bytes()?).to_string(),
        "candidate_artifact_sha256":Digest32::of_bytes(&programmed.artifact.to_bytes()?).to_string(),
        "frozen_original_input_sha256":n.frozen_input_digest.to_string(),
        "actual_original_memory_policies":2,"actual_current_owners":1,"training_constraints":8,"protected_inputs":7,
        "total_wall_nanos":start.elapsed().as_nanos(),"rows":outputs,
        "independent_future_holdout":false,"external_effects":false,"authority":"DENY_ALL"
    }))?;
    programmed.native.close().await?;
    Ok(())
}
