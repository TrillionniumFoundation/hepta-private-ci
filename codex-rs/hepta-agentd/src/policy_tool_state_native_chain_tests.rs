//! The actual frozen Tool fixture, separate from the old count profile. This
//! runs only when an explicit new persistent realm and complete pins are given.
use super::*;
use crate::learning_model_dispatch::LearningModelAttemptV1;
use crate::policy_tool_state_process::CapturedPolicyToolStateUpdateV1;
use crate::policy_tool_state_request::PolicyToolStateModeV1;
use crate::policy_tool_state_update::{PolicyToolStateSourcePlanV1, update_policy_tool_state_v1};
use codex_hepta_learning_artifacts::{ArtifactPublicationReceiptV1, ProvenanceModeV1};
use pretty_assertions::assert_eq;

fn receipt(value: &ArtifactPublicationReceiptV1) -> Value {
    json!({"operation_id":value.operation_id.as_str(),"admission_digest":value.admission_digest.to_string(),
        "registry_head_digest":value.registry_head_digest.to_string(),"witness_digest":value.witness_digest.to_string(),
        "state_digest":value.state_digest.to_string(),"acknowledged_at":value.acknowledged_at,"grants_any":value.authority.grants_any()})
}

#[tokio::test]
#[ignore = "actual Tool-only owners, two pinned Python children, complete publication/cold restore and real grant withdrawal"]
async fn actual_tool_state_updates_publishes_cold_restores_and_refuses_withdrawal() -> TestResult<()> {
    let began = std::time::Instant::now();
    let f = ToolFixture::create().await?;
    let c = &f.context;
    let publisher = native(publisher::CountPublisher::new_tool(&c.root.join("tool-artifact-owner"), c.clock.now_unix_ms()? / 1000))?;
    let owner = RefCell::new(LearningArtifactOwnerService::open(publisher.config.clone())?);
    let root_id = StableId::new("authored-conditional-tool-root")?;
    let now = c.clock.now_unix_ms()? / 1000;
    let manifest = native(f.authored.manifest(root_id.clone(), publisher.config.writer_lease.producer_id.clone(), now, now+180))?;
    let lineage = native(ToolArtifactLineageV1::from_manifests(&f.authored,vec![manifest.clone()]))?;
    let request = {
        let read = owner.try_borrow()?;
        native(publisher.request(&read, manifest.clone(), f.authored.payload().to_vec(), "publish-authored-tool-root", now))?
    };
    let head = request.signed_current_head.clone();
    let root_return = owner.try_borrow_mut()?.publish(request);
    save(&c.root, "ROOT-PUBLICATION-RETURN.json", &json!({"original_receipt":root_return.as_ref().ok().map(receipt),
        "original_error":root_return.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?;
    assert!(!root_return?.authority.grants_any());
    let mut prior = {
        let read = owner.try_borrow()?;
        native(publisher.cold_source(&read, &root_id, head, c.clock.now_unix_ms()? / 1000))?
    };
    let first_freeze = f.freeze(&mut prior, &lineage, &owner, "INITIAL").await?;
    let frozen = native(first_freeze.checked())?;
    let windows = f.windows.iter().collect::<Vec<_>>();
    let attempt = |name: &str| -> TestResult<_> { Ok(LearningModelAttemptV1 {
        transaction_id:StableId::new(format!("native_tool_{name}"))?, model_lease_id:format!("native-tool-{name}-model-update"),
        directory:c.root.join(name), lease_lifetime_ms:60_000, replay_budget:update_budget() }) };
    let first_return = update_policy_tool_state_v1(PolicyToolStateSourcePlanV1 { memory:&f.memory, consumer:&f.grant.consumer,
        purpose:&f.grant.purpose, uses:&f.uses, artifact:&mut prior, lineage:&lineage, artifact_owner:(&owner).into(), windows:&windows, frozen },
        &f.config, &f.identity, PolicyToolStateModeV1::Migrate, &c.admin, &c.clock, attempt("initial")?).await;
    save(&c.root, "INITIAL-RETURN.json", &json!({"original":first_return.as_ref().ok().map(|r|r.report()),
        "original_error":first_return.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?;
    let first = native(first_return)?;
    let completed = native(first.checked_completion(&f.config))?;
    let state: Value = serde_json::from_slice(completed.artifact())?;
    assert_eq!((state["checkpoint"]["sources"].as_array().unwrap().len(), state["checkpoint"]["stage_windows"].as_array().unwrap().len()), (14,2));
    assert_eq!(state["checkpoint"]["derived"]["functional_facts"], 6);
    let original_process = native(first.original_process())?;
    let p = original_process.original();
    assert!(!std::str::from_utf8(&p.request)?.contains("complete_artifact_lineage_utf8"));
    assert!(!std::str::from_utf8(&p.request)?.contains("source_dataset_digests"));
    let recovered = native(CapturedPolicyToolStateUpdateV1::recover(&f.config, &c.root.join("initial/worker"), &p.request))?;
    let q = recovered.original();
    assert_eq!((&q.request,&q.stdout,&q.stderr,&q.terminal,&q.preparation), (&p.request,&p.stdout,&p.stderr,&p.terminal,&p.preparation));

    let published = f.memory.with_current_replay_sources_v1(&f.grant.consumer,&f.grant.purpose,&f.uses,update_budget(),|live| {
        with_tool_state_source_v1(live,&mut prior,&lineage,(&owner).into(),f.identity.parameter_scope(),&windows,|entry| {
            frozen.with_current(entry,|dataset| -> TestResult<_> {
                let material = native(first.prepare_artifact(dataset,&f.config,&c.clock,StableId::new("conditional-tool-state-generation-2")?,
                    publisher.config.writer_lease.producer_id.clone()))?;
                assert_eq!(material.manifest().provenance_mode,ProvenanceModeV1::DatasetDerived);
                std::fs::DirBuilder::new().mode(0o700).create(material.publication_journal())?;
                crate::cell_semantic_process::write_new(&material.publication_journal().join("ORIGINAL-PROOF.json"),material.original_proof())?;
                File::open(material.publication_journal())?.sync_all()?; File::open(&c.root)?.sync_all()?;
                let mut request = {
                    let read = owner.try_borrow()?;
                    native(publisher.request(&read,material.manifest().clone(),material.payload().to_vec(),
                        "publish-conditional-tool-state-generation-2",c.clock.now_unix_ms()? / 1000))?
                };
                let head = request.signed_current_head.clone();
                native(material.check_current(dataset))?;
                request.now = c.clock.now_unix_ms()? / 1000;
                // No read borrow crosses this separately authorized effect.
                let returned = owner.try_borrow_mut()?.publish(request);
                let source_postcheck = material.check_current(dataset);
                let archive = save(&c.root,"TRAINED-PUBLICATION-RETURN.json",&json!({"original_receipt":returned.as_ref().ok().map(receipt),
                    "original_error":returned.as_ref().err().map(ToString::to_string),"source_postcheck_error":source_postcheck.as_ref().err().map(ToString::to_string),
                    "retry_authorized":false}));
                Ok((material,head,returned,source_postcheck,archive))
            })
        })
    }).await?;
    let source = native(published.outcome)?;
    let roles = native(source.outcome)?;
    let outer_archive = save(&c.root,"PUBLICATION-OUTER-CHECKS.json",&json!({"Memory":published.source_postcheck.as_ref().err().map(ToString::to_string),
        "Artifact":source.artifact_postcheck.as_ref().err().map(ToString::to_string),"Dataset":source.dataset_postcheck.as_ref().err().map(ToString::to_string),
        "roles":roles.source_and_role_postcheck.as_ref().err().map(ToString::to_string)}));
    let (material,head,returned,source_postcheck,archive) = roles.outcome?;
    // Preserve the owner's original ACK/error alongside all trailing failures.
    // None of the above post-effect paths replaces it with an early `?`.
    save(&c.root,"PUBLICATION-CAPTURE.json",&json!({"original_receipt":returned.as_ref().ok().map(receipt),
        "original_error":returned.as_ref().err().map(ToString::to_string),"archive_error":archive.as_ref().err().map(ToString::to_string),
        "outer_archive_error":outer_archive.as_ref().err().map(ToString::to_string),"source_postcheck_error":source_postcheck.as_ref().err().map(ToString::to_string),
        "retry_authorized":false}))?;
    archive?; outer_archive?;
    published.source_postcheck?; native(source.artifact_postcheck)?; native(source.dataset_postcheck)?;
    native(roles.source_and_role_postcheck)?; native(source_postcheck)?;
    assert!(!returned?.authority.grants_any());

    // The sole writer is really dropped/reopened, and a new reader loads the
    // full immutable payload under the retained original signed head.
    let mut cold_config = publisher.config.clone();
    cold_config.required_current_head = Some(head.clone()); cold_config.now = c.clock.now_unix_ms()? / 1000;
    drop(owner);
    let cold_owner = RefCell::new(LearningArtifactOwnerService::open(cold_config)?);
    let mut cold = {
        let read = cold_owner.try_borrow()?;
        native(publisher.cold_source(&read,&material.manifest().artifact_id,head,c.clock.now_unix_ms()? / 1000))?
    };
    let original=native(crate::policy_tool_state_history::OriginalToolStateTransitionV1::decode(material.original_proof(),
        Digest32::of_bytes(material.original_proof()),f.authored.payload(),material.payload(),&f.config,&f.identity))?;
    let grant_cut=native(original.into_original_grant_cut())?;
    let cold_lineage = native(native(ToolArtifactLineageV1::from_manifests(&f.authored,vec![manifest,material.manifest().clone()]))?
        .with_complete_original_grants(&[grant_cut]))?;
    let second_freeze = f.freeze(&mut cold,&cold_lineage,&cold_owner,"RESTORE").await?;
    let second_frozen = native(second_freeze.checked())?;
    let second_return = update_policy_tool_state_v1(PolicyToolStateSourcePlanV1 { memory:&f.memory,consumer:&f.grant.consumer,
        purpose:&f.grant.purpose,uses:&f.uses,artifact:&mut cold,lineage:&cold_lineage,artifact_owner:(&cold_owner).into(),windows:&windows,frozen:second_frozen },
        &f.config,&f.identity,PolicyToolStateModeV1::Restore,&c.admin,&c.clock,attempt("restored")?).await;
    save(&c.root,"RESTORE-RETURN.json",&json!({"original":second_return.as_ref().ok().map(|r|r.report()),
        "original_error":second_return.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?;
    let second = native(second_return)?;
    let restored = native(second.checked_completion(&f.config))?;
    assert_eq!(restored.artifact(),completed.artifact());
    let q = native(second.original_process())?.original();
    let previous: Value = serde_json::from_slice(&p.terminal)?;
    let current: Value = serde_json::from_slice(&q.terminal)?;
    assert_ne!(previous["child_pid"],current["child_pid"]);
    let request: Value = serde_json::from_slice(&q.request)?;
    assert_eq!(native(crate::policy_tool_state_codec::canonical_line(&request["prior_artifact"]))?,completed.artifact());

    f.memory.revoke_shared_experience(&c.access(),&f.uses[0]).await?;
    let denied = update_policy_tool_state_v1(PolicyToolStateSourcePlanV1 { memory:&f.memory,consumer:&f.grant.consumer,
        purpose:&f.grant.purpose,uses:&f.uses,artifact:&mut cold,lineage:&cold_lineage,artifact_owner:(&cold_owner).into(),windows:&windows,frozen:second_frozen },
        &f.config,&f.identity,PolicyToolStateModeV1::Restore,&c.admin,&c.clock,attempt("withdrawn")?).await;
    save(&c.root,"WITHDRAWAL-RETURN.json",&json!({"policy_id":f.uses[0].policy_id().as_str(),"original_error":denied.as_ref().err().map(ToString::to_string),
        "attempt_directory_created":c.root.join("withdrawn").exists(),"retry_authorized":false}))?;
    assert!(denied.is_err()); assert!(!c.root.join("withdrawn").exists());
    assert_eq!(std::fs::read(c.root.join("initial/worker/stdout.json"))?,p.stdout);
    assert_eq!(std::fs::read(c.root.join("restored/worker/stdout.json"))?,q.stdout);
    save(&c.root,"CHAIN.json",&json!({"schema":"hepta.actual-conditional-tool-state-native-mechanism.v1","initial_pid":previous["child_pid"],
        "restored_pid":current["child_pid"],"initial_dataset":frozen.digest().to_string(),"restore_dataset":second_frozen.digest().to_string(),
        "full_checkpoint_sha256":completed.artifact_digest().to_string(),"initial_runtime_epoch":f.identity.value(),
        "actual_elapsed_nanos":began.elapsed().as_nanos(),"actual_python_children":2,"state_changing_updates":1,"exact_restores":1,
        "historical_public_bodies":14,"bound_stage_windows":2,"new_tool_calls":0,"neural_forwards":0,"independent_science_n":0,
        "independent_goal_error_labels":0,"native_execution_custody_of_historical_tools":false,"adoption":"NO_ADOPTION",
        "boundary":"engineering fixture with independent real owners; no normal Tool CLI, new task, native DatasetV3 or performance advantage"}))?;
    File::open(&c.root)?.sync_all()?;
    f.memory.close().await;
    Ok(())
}
