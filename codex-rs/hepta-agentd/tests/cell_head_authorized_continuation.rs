//! Two authorized synthetic batches through original Memory, journals and Artifact CURRENT.
//! No provider, independent usefulness, adopted policy or reward authority is claimed.
#![cfg(unix)]

use codex_hepta_agentd::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;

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
        Err(error) => panic!("bounded authored fixture ID: {error:?}"),
    }
}
fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn private_dir(path: &Path) -> std::io::Result<()> {
    std::fs::create_dir_all(path)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))
}
fn new_file(path: &Path) -> std::io::Result<File> {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)
}
fn write_new(path: &Path, bytes: &[u8]) -> std::io::Result<()> {
    let mut file = new_file(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    File::open(
        path.parent()
            .ok_or_else(|| std::io::Error::other("missing parent"))?,
    )?
    .sync_all()
}
fn save(root: &Path, name: &str, value: &Value) -> std::io::Result<()> {
    let bytes = serde_json::to_vec(value).map_err(std::io::Error::other)?;
    write_new(&root.join(name), &bytes)
}
fn root() -> TestResult<PathBuf> {
    if let Some(path) = std::env::var_os("HEPTA_CELL_AUTHORIZED_CONTINUATION_TEST_ROOT") {
        let path = PathBuf::from(path);
        if !path.is_absolute() {
            return Err("qualification root must be absolute".into());
        }
        std::fs::DirBuilder::new().mode(0o700).create(&path)?;
        return Ok(path.canonicalize()?);
    }
    // Retain artifacts even on assertion failure; runner normally supplies root.
    let path = tempfile::tempdir()?.keep();
    private_dir(&path)?;
    Ok(path.canonicalize()?)
}
fn admission(
    root: &Path,
    name: &str,
    value: &CellHeadShadowAdmissionV1,
) -> Result<(), CellHeadPublicationErrorV1> {
    save(
        root,
        name,
        &json!({"actual_admission":format!("{value:?}"),
        "fsync_before_numeric":true,"authority":"DENY_ALL"}),
    )?;
    Ok(())
}
#[path = "support/cell_head_continuation_prepare.rs"]
mod prepare;
use std::cell::Cell;
use std::time::Instant;
const FRESH: &[u8] =
    include_bytes!("fixtures/dense_cell_head_publication/continuation-inputs.json");

fn selection(m: &memory::Memory) -> CellHeadCurrentReplayRequestV1<'_> {
    CellHeadCurrentReplayRequestV1 {
        owner: &m.memory,
        target: &m.target,
        rows: &m.rows,
        expected: &m.uses,
    }
}
fn require_pair<T>(value: CellHeadCurrentReplayPairOutcomeV1<T>) -> TestResult<T> {
    value.memory_postcheck?;
    for result in value
        .current_postchecks
        .ok_or("paired callback not entered")?
    {
        result?;
    }
    Ok(value.outcome?)
}
fn reopen_training(root: &Path, objective: Digest32) -> TestResult<memory::Training> {
    let route = CellHeadSourceSetTrainingColdRouteV1::from_bytes(&std::fs::read(
        root.join("original-route.json"),
    )?)?;
    let open = |path: &Path| OpenOptions::new().read(true).write(true).open(path);
    let witness = FileAnchorWitnessStore::open(
        open(&root.join("independent-control-domain/fit.witness"))?,
        JournalScope {
            scope_digest: d("fresh-generation-three-original-journal"),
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

#[tokio::test]
async fn fresh_model_update_from_current_gen2_publishes_gen3_and_reopens_original() -> TestResult {
    let root = root()?;
    assert_eq!(
        Digest32::of_bytes(FRESH).to_string(),
        "955dd4dbd1dabeda3b432ed3e9339f419f59f8983a290a9971e2793bfba6b452"
    );
    write_new(&root.join("frozen-fresh-inputs.json"), FRESH)?;
    let n = numeric::Numerical::new()?;
    let original = memory::Memory::new(&root, &n).await?;
    let publisher = publisher::Publisher::new(&root, &n, original.clock.now_unix_ms()? / 1000)?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    owner.publish(publisher.request(
        &owner,
        "publish-frozen-genesis",
        publisher.parent.manifest.clone(),
        numeric::PARENT.to_vec(),
        original.clock.now_unix_ms()? / 1000,
    )?)?;
    let mut training = original.fit_once(&n).await?;
    let candidate = original
        .replay(&mut training, "gen2-readback", |source| {
            CompletedCellHeadPublicationV1::read_completed(source, publisher.pins()?)
        })
        .await?;
    let gen2_binding = candidate.binding().clone();
    let gen2_request =
        publisher.candidate_request(&owner, &candidate, original.clock.now_unix_ms()? / 1000)?;
    let published = original
        .replay(&mut training, "gen2-publication", |source| {
            candidate.publish(
                source,
                &mut owner,
                gen2_request.clone(),
                original.clock.as_ref(),
            )
        })
        .await?;
    let (snapshot, payload) = publisher.files(&owner, original.clock.now_unix_ms()? / 1000)?;
    let mut parent = original
        .replay(&mut training, "gen2-load", |source| {
            published.load_shadow(source, &owner, snapshot, payload, original.clock.as_ref())
        })
        .await?;
    let mut pins = CellHeadParentReadRequestV1 {
        artifact_digest: gen2_binding.spec.artifact_digest,
        binding_digest: gen2_binding.binding_digest,
        successor_work_digest: Digest32::of_bytes(FRESH),
    };
    let descriptive = original
        .replay(&mut training, "prepare-new-dataset", |source| {
            parent.with_current_parent(
                source,
                &owner,
                original.clock.as_ref(),
                &pins,
                |value| admission(&root, "prepare-parent-admission.json", value),
                |current| current.artifact().to_bytes(),
            )
        })
        .await?;
    descriptive.source_postcheck?;
    descriptive.artifact_postcheck?;
    let parent_bytes = descriptive.outcome?;
    assert_eq!(parent_bytes, numeric::EXPECTED);
    let next = numeric::Numerical::from_authored(
        &parent_bytes,
        FRESH,
        "fresh-generation-three-work",
        "fresh-authored-row",
    )?;
    assert_eq!(next.binding, gen2_binding);
    let next_root = root.join("fresh-generation-three");
    private_dir(&next_root)?;
    let fresh_target =
        CellHeadMemoryReplayTargetV1::new(&next.parent, &next.binding, &next.data.scope)?;
    let fresh_rows = next.learner()?.source_rows_view(&next.binding)?;
    let fresh = memory::Memory::from_rows(&next_root, fresh_target, fresh_rows, FRESH).await?;
    assert_ne!(
        original.target.purpose(&original.consumer)?,
        fresh.target.purpose(&fresh.consumer)?
    );
    for requests in [
        [selection(&original), selection(&original)],
        [
            selection(&original),
            CellHeadCurrentReplayRequestV1 {
                owner: &fresh.memory,
                target: &original.target,
                rows: &fresh.rows,
                expected: &fresh.uses,
            },
        ],
    ] {
        assert!(
            with_current_cell_head_replay_pair_v1(
                &original.consumer,
                requests,
                memory::replay_budget(),
                |_, _| -> Result<(), CellHeadTrainingErrorV1> {
                    panic!("invalid Current pair entered")
                },
            )
            .await
            .is_err()
        );
    }
    // Opposite input order must serialize the same real mutexes and writers.
    let (forward, reverse) = tokio::join!(
        with_current_cell_head_replay_pair_v1(
            &original.consumer,
            [selection(&original), selection(&fresh)],
            memory::replay_budget(),
            |a, b| Ok((a.source_grants().len(), b.source_grants().len())),
        ),
        with_current_cell_head_replay_pair_v1(
            &original.consumer,
            [selection(&fresh), selection(&original)],
            memory::replay_budget(),
            |a, b| Ok((b.source_grants().len(), a.source_grants().len())),
        ),
    );
    assert_eq!(require_pair(forward?)?, require_pair(reverse?)?);
    let mut learner = next.learner()?;
    let prepare::Prepared {
        training: mut successor,
        model,
        work_digest,
    } = prepare::prepare(&fresh, &next, &learner).await?;
    pins.successor_work_digest = work_digest;
    let admission_ns = Cell::new(0_u128);
    let fsync_ns = Cell::new(0_u128);
    let strict_run_ns = Cell::new(0_u128);
    let began = Instant::now();
    let result = with_current_cell_head_replay_pair_v1(
        &original.consumer,
        [selection(&original), selection(&fresh)],
        memory::replay_budget(),
        |old, new| {
            admission_ns.set(began.elapsed().as_nanos());
            let mut source = CellHeadPublicationSourceV1 {
                journal: &mut training.journal,
                request: &training.request,
                replay: old,
            };
            Ok(parent.with_current_parent(
                &mut source,
                &owner,
                original.clock.as_ref(),
                &pins,
                |value| {
                    let began = Instant::now();
                    let result = admission(&root, "formal-gen3-parent-admission.json", value);
                    fsync_ns.set(began.elapsed().as_nanos());
                    result
                },
                |current| {
                    if current.artifact() != &next.parent || current.binding() != &next.binding {
                        return Err(CellHeadTrainingErrorV1::ContextMismatch);
                    }
                    let mut authorization = new.authorization(&model);
                    let began = Instant::now();
                    let result = successor
                        .journal
                        .admit(
                            &mut learner,
                            &successor.request,
                            &next.binding,
                            &mut authorization,
                        )
                        .and_then(codex_hepta_neuron::CellHeadSourceSetTrainingPermitV1::run);
                    strict_run_ns.set(began.elapsed().as_nanos());
                    result
                },
            ))
        },
    )
    .await?;
    let joined_ns = began.elapsed().as_nanos();
    save(
        &root,
        "formal-gen3-boundary.json",
        &json!({
            "actual_callback":format!("{:?}",result.outcome),
            "memory_postcheck":format!("{:?}",result.memory_postcheck),
            "current_postchecks":format!("{:?}",result.current_postchecks),
            "learner_attempt":format!("{:?}",learner.attempt_receipt()),
            "join_admission_ns":admission_ns.get(),"parent_admission_fsync_ns":fsync_ns.get(),
            "fresh_journal_admit_and_run_ns":strict_run_ns.get(),"join_total_ns":joined_ns,
            "nested_timings_not_additive":true
        }),
    )?;
    let attempt = require_pair(result)??;
    let parent_wrapper_ns = attempt.elapsed_nanos;
    attempt.source_postcheck?;
    attempt.artifact_postcheck?;
    let completion = attempt.outcome?;
    let gen3 = completion
        .artifact
        .ok_or("fresh authorized fit did not produce gen3")?;
    let gen3_bytes = gen3.to_bytes()?;
    assert_eq!(gen3.head().generation().get(), 3);
    write_new(&next_root.join("actual-candidate.json"), &gen3_bytes)?;
    assert_ne!(gen3_bytes, parent_bytes);
    let gen3_pins = CellHeadPublicationPinsV1 {
        artifact_id: id("authorized-generation-three-cell-head"),
        predecessor_artifact_id: gen2_request
            .admission
            .validated_manifest
            .manifest
            .artifact_id
            .clone(),
        predecessor_closure: vec![
            gen2_request.admission.validated_manifest.clone(),
            publisher.parent.clone(),
        ],
        ..publisher.pins()?
    };
    let candidate = fresh
        .replay(&mut successor, "gen3-completed-readback", |source| {
            CompletedCellHeadPublicationV1::read_completed(source, gen3_pins)
        })
        .await?;
    let gen3_binding = candidate.binding().clone();
    let now = fresh.clock.now_unix_ms()? / 1000;
    let gen3_request = publisher.request(
        &owner,
        "publish-authorized-generation-three",
        candidate.manifest(now, now + 180),
        candidate.payload().to_vec(),
        now,
    )?;
    let publication_ns = Cell::new(0_u128);
    let began = Instant::now();
    let publication = with_current_cell_head_replay_pair_v1(
        &original.consumer,
        [selection(&original), selection(&fresh)],
        memory::replay_budget(),
        |old, new| {
            // Validate the original published parent while both Memory writers
            // remain held. Publication then rechecks the full same ancestry.
            let mut old_source = CellHeadPublicationSourceV1 {
                journal: &mut training.journal,
                request: &training.request,
                replay: old,
            };
            let checked = parent
                .with_current_parent(
                    &mut old_source,
                    &owner,
                    original.clock.as_ref(),
                    &pins,
                    |value| admission(&root, "publication-parent-admission.json", value),
                    |_| (),
                )
                .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
            checked.source_postcheck?;
            checked
                .artifact_postcheck
                .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
            old.check_current()?;
            let mut new_source = CellHeadPublicationSourceV1 {
                journal: &mut successor.journal,
                request: &successor.request,
                replay: new,
            };
            let began = Instant::now();
            let result = candidate.publish(
                &mut new_source,
                &mut owner,
                gen3_request.clone(),
                fresh.clock.as_ref(),
            );
            publication_ns.set(began.elapsed().as_nanos());
            Ok(result)
        },
    )
    .await?;
    let publish_join_ns = began.elapsed().as_nanos();
    save(
        &root,
        "gen3-publication-boundary.json",
        &json!({
            "publication_error":publication.outcome.as_ref().ok().and_then(|r|r.as_ref().err()).map(|e|format!("{e:?}")),
            "memory_postcheck":format!("{:?}",publication.memory_postcheck),
            "current_postchecks":format!("{:?}",publication.current_postchecks),
            "publication_call_ns":publication_ns.get(),"publication_join_total_ns":publish_join_ns,
            "nested_timings_not_additive":true
        }),
    )?;
    let published = require_pair(publication)??;
    let receipt = format!("{:?}", published.receipt());
    drop(successor);
    drop(owner);
    let mut successor = reopen_training(&next_root, next.frozen.objective_class_digest.parse()?)?;
    let mut config = publisher.config.clone();
    config.now = fresh.clock.now_unix_ms()? / 1000;
    let mut owner = LearningArtifactOwnerService::open(config)?;
    let snapshot = File::open(publisher.snapshot_path(&owner, fresh.clock.now_unix_ms()? / 1000)?)?;
    let payload = File::open(publisher.root.join("payloads").join(format!(
        "{}-{}.bin", gen3_request.admission.validated_manifest.manifest.artifact_id,
        Digest32::of_bytes(&gen3_bytes),
    )))?;
    let mut gen3_shadow = fresh
        .replay(&mut successor, "gen3-cold-load", |source| {
            published.load_shadow(source, &owner, snapshot, payload, fresh.clock.as_ref())
        })
        .await?;
    let gen4_pins = CellHeadParentReadRequestV1 {
        artifact_digest: gen3_binding.spec.artifact_digest,
        binding_digest: gen3_binding.binding_digest,
        successor_work_digest: d("descriptive-gen4-read-only-no-model-update"),
    };
    let cold = fresh
        .replay(&mut successor, "gen3-cold-parent-read", |source| {
            gen3_shadow.with_current_parent(
                source,
                &owner,
                fresh.clock.as_ref(),
                &gen4_pins,
                |value| admission(&root, "cold-gen3-parent-admission.json", value),
                |current| current.artifact().to_bytes(),
            )
        })
        .await?;
    cold.source_postcheck?;
    cold.artifact_postcheck?;
    assert_eq!(cold.outcome?, gen3_bytes);
    publisher.withdraw_parent(&mut owner, fresh.clock.now_unix_ms()? / 1000)?;
    fresh
        .replay(&mut successor, "gen3-ancestor-withdrawal", |source| {
            let refused = gen3_shadow.with_current_parent(
                source,
                &owner,
                fresh.clock.as_ref(),
                &gen4_pins,
                |_| panic!("withdrawn ancestry admitted"),
                |_| panic!("withdrawn parent consumed"),
            );
            save(
                &root,
                "gen3-withdrawal-refusal.json",
                &json!({"actual_error":format!("{:?}",refused.err())}),
            )?;
            Ok(())
        })
        .await?;
    assert_eq!((), ());
    let retained = with_current_cell_head_replay_pair_v1(
        &original.consumer,
        [selection(&original), selection(&fresh)],
        memory::replay_budget(),
        |_, _| {
            fresh
                .admin
                .revoke(memory::MEMORY_LEASE, 1, [17; 32])
                .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
            Ok("entered before real fresh-owner revocation")
        },
    )
    .await?;
    save(
        &root,
        "paired-current-revocation.json",
        &json!({
            "outcome":format!("{:?}",retained.outcome),
            "memory_postcheck":format!("{:?}",retained.memory_postcheck),
            "current_postchecks":format!("{:?}",retained.current_postchecks)
        }),
    )?;
    assert_eq!(
        retained.outcome?,
        "entered before real fresh-owner revocation"
    );
    retained.memory_postcheck?;
    let [old_check, new_check] = retained
        .current_postchecks
        .ok_or("missing retained checks")?;
    old_check?;
    assert!(new_check.is_err());
    assert!(
        with_current_cell_head_replay_pair_v1(
            &original.consumer,
            [selection(&original), selection(&fresh)],
            memory::replay_budget(),
            |_, _| -> Result<(), CellHeadTrainingErrorV1> { panic!("revoked owner entered again") },
        )
        .await
        .is_err()
    );
    save(
        &root,
        "summary.json",
        &json!({
            "authorized_fits":2,"generations":[1,2,3],"fresh_model_update_issued":true,
            "gen3_published":true,"gen3_artifact_sha256":Digest32::of_bytes(&gen3_bytes).to_string(),
            "gen3_binding_digest":gen3_binding.binding_digest.to_string(),"gen3_receipt":receipt,
            "cold_original_journal_and_artifact_owner":true,"provider_calls":0,
            "candidate_adopted":false,"proof_of_useful_work":false,
            "original_retention_rows":1,"second_training_rows":2,
            "parent_wrapper_ns":parent_wrapper_ns,"fresh_journal_admit_and_run_ns":strict_run_ns.get(),
            "join_admission_ns":admission_ns.get(),"parent_admission_fsync_ns":fsync_ns.get(),
            "join_total_ns":joined_ns,"publication_call_ns":publication_ns.get(),
            "publication_join_total_ns":publish_join_ns,"nested_timings_not_additive":true
        }),
    )?;
    Ok(())
}
