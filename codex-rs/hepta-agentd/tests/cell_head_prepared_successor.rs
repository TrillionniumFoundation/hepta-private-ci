//! Actual expired original Replay -> separate Prepare -> exact fresh work -> gen3.
//! Same-agent native synthetic owners; no Evaluation, adoption or settlement.
#![cfg(unix)]
use codex_hepta_agentd::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::authority_lease::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;

#[path = "support/cell_head_parent_use_fixture.rs"]
mod fixture;
#[path = "support/cell_head_artifact_memory.rs"]
mod memory;
#[path = "support/cell_head_artifact_numeric.rs"]
mod numeric;
#[path = "support/cell_head_artifact_owner.rs"]
mod publisher;
type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
fn id(s: &str) -> StableId {
    match StableId::new(s) {
        Ok(id) => id,
        Err(error) => panic!("bounded authored fixture identity: {error:?}"),
    }
}
fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn private_dir(p: &Path) -> std::io::Result<()> {
    std::fs::create_dir_all(p)?;
    std::fs::set_permissions(p, std::fs::Permissions::from_mode(0o700))
}
fn new_file(p: &Path) -> std::io::Result<File> {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(p)
}
fn write_new(p: &Path, bytes: &[u8]) -> std::io::Result<()> {
    let mut f = new_file(p)?;
    f.write_all(bytes)?;
    f.sync_all()?;
    File::open(p.parent().ok_or_else(|| std::io::Error::other("parent"))?)?.sync_all()
}
fn save(root: &Path, name: &str, value: &Value) -> std::io::Result<()> {
    write_new(
        &root.join(name),
        &serde_json::to_vec(value).map_err(std::io::Error::other)?,
    )
}
fn root(case: &str) -> TestResult<PathBuf> {
    let base = if let Some(p) = std::env::var_os("HEPTA_PARENT_USE_TEST_ROOT") {
        let p = PathBuf::from(p);
        assert!(p.is_absolute());
        private_dir(&p)?;
        p.canonicalize()?
    } else {
        let p = tempfile::tempdir()?.keep();
        private_dir(&p)?;
        p.canonicalize()?
    };
    let p = base.join(case);
    std::fs::create_dir(&p)?;
    std::fs::set_permissions(&p, std::fs::Permissions::from_mode(0o700))?;
    Ok(p)
}

#[path = "support/cell_head_prepared_successor_fixture.rs"]
mod successor;
const FRESH: &[u8] =
    include_bytes!("fixtures/dense_cell_head_publication/continuation-inputs.json");

#[path = "support/cell_head_successor_setup.rs"]
mod setup;

#[tokio::test]
async fn expired_replay_new_prepare_actual_work_and_dual_source_gen3() -> TestResult {
    let setup::Ready {
        mut f,
        prep_request,
        preparation,
        fresh,
        mut next,
        mut training,
        prepared,
    } = setup::new().await?;
    assert_ne!(prepared.preview().digest(), prep_request.preparation_digest);
    let actual_request = prepared.parent_use_request().clone();
    let actual_work = prepared.preview().digest();
    let route =
        CellHeadSourceSetTrainingColdRouteV1::from_preview(prepared.preview()).to_bytes()?;
    write_new(&fresh.root.join("original-route.json"), &route)?;
    successor::issue(
        &f.memory.admin,
        f.memory.clock.as_ref(),
        "actual-fresh-work-parent",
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
    let parent_lease = CellHeadParentUseLeaseV1::new(id("actual-fresh-work-parent"), 1)?;
    let model = CellHeadSourceSetModelUpdateLeaseV1::new(
        fresh.admin.verifier(),
        id(memory::MODEL_LEASE),
        1,
    )?;
    let mut wrong_work = actual_request.clone();
    wrong_work.successor_work_digest = prep_request.preparation_digest;
    let refused = with_current_cell_head_parent_replay_v1(
        &f.memory.memory,
        &f.origin,
        &wrong_work,
        &parent_lease,
        successor::selection(&fresh),
        memory::replay_budget(),
        |_| panic!("intent cannot be actual work"),
    )
    .await;
    assert!(matches!(
        refused,
        Err(HostCurrentCutMemoryErrorV1::Authority(_))
    ));
    save(
        &f.root,
        "intent-is-not-work.json",
        &json!({"error":format!("{:?}",refused.err())}),
    )?;

    // The prepared object is consumed even on this refusal. The actual journal
    // stays Empty, so a fresh current preparation is required before retry.
    let original_ridge = next.plan.ridge.ridge;
    next.plan.ridge.ridge = original_ridge * 2.0;
    let t = training.as_mut().ok_or("missing actual new journal")?;
    let mismatch = with_current_cell_head_parent_replay_v1(
        &f.memory.memory,
        &f.origin,
        &actual_request,
        &parent_lease,
        successor::selection(&fresh),
        memory::replay_budget(),
        |pair| {
            let mut learner = next.learner()?;
            let attempt = f.shadow.run_prepared_successor(
                prepared,
                pair,
                &f.owner,
                f.memory.clock.as_ref(),
                &mut t.journal,
                &mut learner,
                &model,
                |v| successor::parent_admission(&f.root, "different-learner", v),
            )?;
            assert!(learner.attempt_receipt().is_none());
            Ok::<_, Box<dyn std::error::Error>>(attempt)
        },
    )
    .await?;
    let mismatch = successor::parent(
        &f.root,
        "different-learner",
        successor::pair(&f.root, "different-learner", mismatch)??,
    )?;
    save(
        &f.root,
        "different-learner-refusal.json",
        &json!({"actual":format!("{mismatch:?}"),"fit_entered":false,
        "journal":format!("{:?}",t.journal.readback(&t.request)?)}),
    )?;
    assert!(matches!(
        mismatch,
        Err(CellHeadTrainingErrorV1::Learner(
            CellExecutionError::InvalidInput
        ))
    ));
    assert!(matches!(
        t.journal.readback(&t.request)?,
        CellHeadSourceSetTrainingStatusV1::Empty
    ));
    next.plan.ridge.ridge = original_ridge;
    let prepared = successor::prepare_actual(
        &mut f,
        &prep_request,
        &preparation,
        &fresh,
        &next,
        &mut training,
        "strict-prepare-02",
    )
    .await?;
    assert_eq!(prepared.preview().digest(), actual_work);
    let t = training.as_mut().ok_or("missing actual new journal")?;
    let began = std::time::Instant::now();
    let trained=with_current_cell_head_parent_replay_v1(&f.memory.memory,&f.origin,&actual_request,&parent_lease,
        successor::selection(&fresh),memory::replay_budget(),|pair| {
            let mut learner=next.learner()?;
            let attempt=f.shadow.run_prepared_successor(prepared,pair,&f.owner,f.memory.clock.as_ref(),
                &mut t.journal,&mut learner,&model,|v|successor::parent_admission(&f.root,"actual-fit",v))?;
            save(&f.root,"actual-learner-receipt.json",&json!({"actual":format!("{:?}",learner.attempt_receipt()),
                "proposal_elapsed_nanos_including_fit_and_retention":learner.attempt_receipt().map(|r|r.elapsed_nanos)}))?;
            Ok::<_,Box<dyn std::error::Error>>(attempt)
        }).await?;
    save(
        &f.root,
        "actual-fit-wall.json",
        &json!({"pair_total_nanos":began.elapsed().as_nanos().to_string(),"nested_not_additive":true}),
    )?;
    let completion = successor::parent(
        &f.root,
        "actual-fit",
        successor::pair(&f.root, "actual-fit", trained)??,
    )??;
    let artifact = completion.artifact.ok_or("actual fit has no candidate")?;
    assert_eq!(artifact.head().generation().get(), 3);
    let gen3 = artifact.to_bytes()?;
    write_new(&fresh.root.join("actual-candidate.json"), &gen3)?;
    let t = training.as_mut().ok_or("missing completed new journal")?;
    let repeated = with_current_cell_head_parent_replay_v1(
        &f.memory.memory,
        &f.origin,
        &actual_request,
        &parent_lease,
        successor::selection(&fresh),
        memory::replay_budget(),
        |pair| -> TestResult<_> {
            let mut learner = next.learner()?;
            let mut auth = pair.fresh().authorization(&model);
            let refused = t
                .journal
                .admit(&mut learner, &t.request, &next.binding, &mut auth)
                .err()
                .ok_or("completed journal unexpectedly admitted again")?;
            assert!(learner.attempt_receipt().is_none());
            Ok(refused)
        },
    )
    .await?;
    assert_eq!(
        successor::pair(&f.root, "duplicate-completion", repeated)??,
        CellHeadTrainingErrorV1::AttemptAlreadyAdmitted
    );

    let pins = CellHeadPublicationPinsV1 {
        artifact_id: id("separate-derived-parent-gen3"),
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
        ..f.publisher.pins()?
    };
    let publication = with_current_cell_head_parent_replay_v1(
        &f.memory.memory,
        &f.origin,
        &actual_request,
        &parent_lease,
        successor::selection(&fresh),
        memory::replay_budget(),
        |pair| -> TestResult<_> {
            let before = f.shadow.with_derived_parent(
                pair.parent(),
                &f.owner,
                f.memory.clock.as_ref(),
                &CellHeadParentReadRequestV1 {
                    artifact_digest: next.binding.spec.artifact_digest,
                    binding_digest: next.binding.binding_digest,
                    successor_work_digest: actual_work,
                },
                |v| successor::parent_admission(&f.root, "before-publication", v),
                |_| (),
            )?;
            successor::parent(&f.root, "before-publication", before)?;
            pair.check_current()?;
            let mut source = CellHeadPublicationSourceV1 {
                journal: &mut t.journal,
                request: &t.request,
                replay: pair.fresh(),
            };
            let candidate = CompletedCellHeadPublicationV1::read_completed(&mut source, pins)?;
            assert_eq!(candidate.payload(), gen3);
            let now = f.memory.clock.now_unix_ms()? / 1000;
            let request = f.publisher.request(
                &f.owner,
                "publish-separate-derived-parent-gen3",
                candidate.manifest(now, now + 180),
                candidate.payload().to_vec(),
                now,
            )?;
            let published =
                candidate.publish(&mut source, &mut f.owner, request, f.memory.clock.as_ref())?;
            pair.check_current()?;
            Ok(format!("{:?}", published.receipt()))
        },
    )
    .await?;
    let acknowledgement = successor::pair(&f.root, "actual-publication", publication)??;
    f.unchanged_training()?;
    save(
        &f.root,
        "summary.json",
        &json!({
            "status":"actual_expired_replay_prepare_exact_work_fresh_model_update_gen3",
            "original_replay_expired":true,"new_prepare_issued_after_original_expiry":true,
            "actual_work":actual_work.to_string(),"preparation_intent":prep_request.preparation_digest.to_string(),
            "route_digest":Digest32::of_bytes(&route).to_string(),"candidate_sha256":Digest32::of_bytes(&gen3).to_string(),
            "publication_acknowledgement":acknowledgement,
            "synthetic_native_fits":2,"original_fit":1,"fresh_fit":1,"publication_requests":3,
            "source_old_journal_changed":false,"mismatched_learner_fit_entered":false,"duplicate_fit_entered":false,
            "prepared_values_consumed":2,"actual_strict_previews":2,
            "same_agent_distinct_databases":true,"retained_published":true,"stage8_full_process_cold":false,
            "aggregate_derived_origin_implemented":false,"provider_calls":0,
            "candidate_adopted":false,"independent_usefulness":false,"evaluation":false,"pouw":false,"settlement":false
        }),
    )?;
    Ok(())
}
