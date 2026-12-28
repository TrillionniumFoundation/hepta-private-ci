//! Current published parent continuity across two synthetic numerical batches.
//! Only the first fit has ModelUpdate authority; the second is a read-only
//! numerical probe. This does not claim online CLI adoption or useful work.
#![cfg(unix)]

use codex_hepta_agentd::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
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
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

#[path = "support/cell_head_artifact_memory.rs"]
mod memory;
#[path = "support/cell_head_artifact_numeric.rs"]
mod numeric;
#[path = "support/cell_head_artifact_owner.rs"]
mod publisher;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
fn id(s: &str) -> StableId {
    match StableId::new(s) {
        Ok(value) => value,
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
    if let Some(path) = std::env::var_os("HEPTA_CELL_PARENT_TEST_ROOT") {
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
struct ThirdReadUnavailable {
    actual: Arc<dyn AuthorityClock>,
    reads: AtomicUsize,
}
impl ThirdReadUnavailable {
    fn new(actual: Arc<dyn AuthorityClock>) -> Self {
        Self {
            actual,
            reads: AtomicUsize::new(0),
        }
    }
}
impl AuthorityClock for ThirdReadUnavailable {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        if self.reads.fetch_add(1, Ordering::SeqCst) >= 2 {
            return Err(AuthorityTrustError::Unavailable);
        }
        self.actual.now_unix_ms()
    }
}
async fn load_shadow(
    memory: &memory::Memory,
    training: &mut memory::Training,
    publisher: &publisher::Publisher,
    owner: &mut LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
    name: &str,
) -> TestResult<CellHeadPublishedShadowV1> {
    let (snapshot, payload) = publisher.files(owner, memory.clock.now_unix_ms()? / 1000)?;
    memory
        .replay(training, name, |source| {
            let candidate =
                CompletedCellHeadPublicationV1::read_completed(source, publisher.pins()?)?;
            let published =
                candidate.publish(source, owner, request.clone(), memory.clock.as_ref())?;
            published.load_shadow(source, owner, snapshot, payload, memory.clock.as_ref())
        })
        .await
}

#[tokio::test]
async fn current_parent_two_batch_cold_recovery_and_refusals() -> TestResult {
    let root = root()?;
    let n = numeric::Numerical::new()?;
    let memory = memory::Memory::new(&root, &n).await?;
    let publisher = publisher::Publisher::new(&root, &n, memory.clock.now_unix_ms()? / 1000)?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    owner.publish(publisher.request(
        &owner,
        "publish-frozen-genesis",
        publisher.parent.manifest.clone(),
        numeric::PARENT.to_vec(),
        memory.clock.now_unix_ms()? / 1000,
    )?)?;
    let mut training = memory.fit_once(&n).await?;
    let candidate = memory
        .replay(&mut training, "first-readback", |source| {
            CompletedCellHeadPublicationV1::read_completed(source, publisher.pins()?)
        })
        .await?;
    let publication =
        publisher.candidate_request(&owner, &candidate, memory.clock.now_unix_ms()? / 1000)?;
    let published = memory
        .replay(&mut training, "first-publication", |source| {
            candidate.publish(
                source,
                &mut owner,
                publication.clone(),
                memory.clock.as_ref(),
            )
        })
        .await?;
    let (snapshot, payload) = publisher.files(&owner, memory.clock.now_unix_ms()? / 1000)?;
    let mut warm = memory
        .replay(&mut training, "warm-load", |source| {
            published.load_shadow(source, &owner, snapshot, payload, memory.clock.as_ref())
        })
        .await?;
    let second_batch: Vec<_> = (0..2)
        .map(|index| {
            let mut input = vec![0; warm.binding().spec.source_input_width];
            input[index] = numeric::Q;
            input[2] = numeric::Q / 2;
            let mut targets = vec![0, 0];
            targets[index] = numeric::Q;
            (input, targets)
        })
        .collect();
    let second_frozen = serde_json::to_vec(&second_batch)?;
    write_new(&root.join("second-frozen-inputs.json"), &second_frozen)?;
    let read = CellHeadParentReadRequestV1 {
        artifact_digest: warm.binding().spec.artifact_digest,
        binding_digest: warm.binding().binding_digest,
        successor_work_digest: Digest32::of_parts(&[
            b"authored-positive-activation-second-batch-v2-no-model-update",
            &second_frozen,
            &n.plan.ridge.ridge.to_bits().to_be_bytes(),
        ]),
    };
    let warm_bytes = memory
        .replay(&mut training, "warm-parent", |source| {
            let attempt = warm.with_current_parent(
                source,
                &owner,
                memory.clock.as_ref(),
                &read,
                |a| admission(&root, "warm-parent-admission.json", a),
                |parent| parent.artifact().to_bytes(),
            )?;
            assert_eq!(
                (attempt.authority, attempt.candidate_adopted),
                (AuthorityPosture::DENY_ALL, false)
            );
            attempt.source_postcheck?;
            attempt.artifact_postcheck?;
            Ok(attempt.outcome)
        })
        .await??;
    assert_eq!(warm_bytes, numeric::EXPECTED);
    assert_eq!(
        (warm.attempted_parent_reads(), warm.attempted_executions()),
        (1, 0)
    );
    drop(warm);
    drop(training);
    drop(owner);

    // Reopen the actual original journal plus its independently retained witness.
    // Decoded routing data alone cannot create a completed training capability.
    let route = CellHeadSourceSetTrainingColdRouteV1::from_bytes(&std::fs::read(
        root.join("original-route.json"),
    )?)?;
    let witness = FileAnchorWitnessStore::open(
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(root.join("independent-control-domain/fit.witness"))?,
        JournalScope {
            scope_digest: d("new-single-fit-original-journal"),
            objective_digest: n.frozen.objective_class_digest.parse()?,
        },
        Generation::new(1)?,
        2,
    )?;
    let mut training = memory::Training {
        journal: CellHeadSourceSetTrainingJournalV1::open(
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(root.join("fit.journal"))?,
            witness,
            route.owners,
        )?,
        request: route.request,
    };
    let mut cold_config = publisher.config.clone();
    cold_config.now = memory.clock.now_unix_ms()? / 1000;
    let mut owner = LearningArtifactOwnerService::open(cold_config)?;
    let mut cold = load_shadow(
        &memory,
        &mut training,
        &publisher,
        &mut owner,
        &publication,
        "cold-load",
    )
    .await?;
    let attempt = memory
        .replay(&mut training, "second-numerical-batch", |source| {
            cold.with_current_parent(
                source,
                &owner,
                memory.clock.as_ref(),
                &read,
                |a| admission(&root, "second-batch-admission.json", a),
                |parent| -> TestResult<CellHeadActionOnlyFitV1> {
                    assert_eq!(parent.artifact().to_bytes()?, warm_bytes);
                    assert_eq!(
                        (
                            parent.binding().spec.artifact_digest,
                            parent.binding().binding_digest
                        ),
                        (read.artifact_digest, read.binding_digest)
                    );
                    let head = parent.artifact().head();
                    assert_eq!(head.generation(), Generation::new(2)?);
                    let mut encoder = CellActivationIdentityEncoderV1::new(
                        parent.binding().spec.source_profile_digest,
                        head.generation(),
                        head.input_width(),
                    )?
                    .into_owner()?;
                    let mut samples = Vec::new();
                    for (index, (input, targets_q24)) in second_batch.iter().enumerate() {
                        let features = encoder.encode_for_cells(
                            &SharedEncoderRequestV1 {
                                request_id: id(&format!("new-authored-second-batch-{index}")),
                                generation: head.generation(),
                                encoder_digest: encoder.encoder_digest(),
                                input_digest: canonical_shared_encoder_input_digest_v1(input),
                                input_features_q24: input.clone(),
                            },
                            std::slice::from_ref(head.cell_id()),
                        )?;
                        samples.push(CellHeadFitSampleV1 {
                            row_id: d(&format!("new-authored-second-row-{index}")),
                            source_digest: read.successor_work_digest,
                            features,
                            targets_q24: targets_q24.clone(),
                        });
                    }
                    let fit = fit_cell_head_action_only_ridge(head, &n.plan.ridge, &samples)?;
                    let next = fit.artifact().head();
                    assert_eq!(fit.receipt().fit.parent_head_digest, head.head_digest());
                    assert_eq!(next.generation(), head.generation().next()?);
                    assert_eq!(next.cell_id(), head.cell_id());
                    let frozen_start = head.action_width() * head.input_width();
                    assert_eq!(
                        &next.weights_q24()[frozen_start..],
                        &head.weights_q24()[frozen_start..]
                    );
                    assert_eq!(
                        &next.bias_q24()[head.action_width()..],
                        &head.bias_q24()[head.action_width()..]
                    );
                    assert_ne!(next.head_digest(), head.head_digest());
                    Ok(fit)
                },
            )
        })
        .await?;
    save(
        &root,
        "second-batch-result.json",
        &json!({
            "actual_attempt":format!("{attempt:?}"), "successor_model_update_issued":false,
        }),
    )?;
    attempt.source_postcheck?;
    attempt.artifact_postcheck?;
    assert_eq!(
        (attempt.authority, attempt.candidate_adopted),
        (AuthorityPosture::DENY_ALL, false)
    );
    let second = attempt.outcome?;
    let bytes = second.artifact().to_bytes()?;
    write_new(&root.join("second-numerical-candidate.json"), &bytes)?;
    let reloaded = CellHeadArtifactV1::from_bytes(&std::fs::read(
        root.join("second-numerical-candidate.json"),
    )?)?;
    assert_eq!(reloaded.to_bytes()?, bytes);
    assert_eq!(reloaded.head().generation(), Generation::new(3)?);
    assert_eq!(
        (cold.attempted_parent_reads(), cold.attempted_executions()),
        (1, 0)
    );

    for case in ["different-parent", "different-binding", "unbound-work"] {
        let mut rejected = load_shadow(
            &memory,
            &mut training,
            &publisher,
            &mut owner,
            &publication,
            &format!("load-{case}"),
        )
        .await?;
        let mut wrong = read.clone();
        match case {
            "different-parent" => wrong.artifact_digest = Digest32::of_bytes(numeric::PARENT),
            "different-binding" => wrong.binding_digest = n.binding.binding_digest,
            "unbound-work" => wrong.successor_work_digest = Digest32::ZERO,
            _ => unreachable!(),
        }
        memory
            .replay(&mut training, case, |source| {
                let result = rejected.with_current_parent(
                    source,
                    &owner,
                    memory.clock.as_ref(),
                    &wrong,
                    |_| panic!("mismatched parent admitted"),
                    |_| panic!("mismatched parent consumed"),
                );
                assert!(matches!(
                    result,
                    Err(CellHeadPublicationErrorV1::Binding(_))
                ));
                assert_eq!(rejected.attempted_parent_reads(), 0);
                assert!(
                    rejected
                        .with_current_parent(
                            source,
                            &owner,
                            memory.clock.as_ref(),
                            &read,
                            |_| panic!("closed cache admitted"),
                            |_| panic!("closed cache consumed"),
                        )
                        .is_err()
                );
                Ok(())
            })
            .await?;
    }
    let mut post = load_shadow(
        &memory,
        &mut training,
        &publisher,
        &mut owner,
        &publication,
        "post-load",
    )
    .await?;
    let unavailable = ThirdReadUnavailable::new(memory.clock.clone());
    memory
        .replay(&mut training, "retained-postcheck", |source| {
            let attempt = post.with_current_parent(
                source,
                &owner,
                &unavailable,
                &read,
                |a| admission(&root, "post-admission.json", a),
                |parent| parent.binding().binding_digest,
            )?;
            assert_eq!(attempt.outcome, read.binding_digest);
            assert!(attempt.source_postcheck.is_ok() && attempt.artifact_postcheck.is_err());
            assert_eq!(post.attempted_parent_reads(), 1);
            assert!(
                post.with_current_parent(
                    source,
                    &owner,
                    memory.clock.as_ref(),
                    &read,
                    |_| panic!("failed postcheck admitted reuse"),
                    |_| (),
                )
                .is_err()
            );
            save(
                &root,
                "retained-postcheck.json",
                &json!({"actual_attempt":format!("{attempt:?}")}),
            )?;
            Ok(())
        })
        .await?;
    let mut withdrawn = load_shadow(
        &memory,
        &mut training,
        &publisher,
        &mut owner,
        &publication,
        "withdraw-load",
    )
    .await?;
    publisher.withdraw_parent(&mut owner, memory.clock.now_unix_ms()? / 1000)?;
    memory
        .replay(&mut training, "ancestor-withdrawal", |source| {
            let result = withdrawn.with_current_parent(
                source,
                &owner,
                memory.clock.as_ref(),
                &read,
                |_| panic!("withdrawn ancestor admitted"),
                |_| panic!("withdrawn ancestor consumed"),
            );
            assert!(result.is_err());
            assert_eq!(withdrawn.attempted_parent_reads(), 0);
            save(
                &root,
                "withdrawn-parent.json",
                &json!({"actual_error":format!("{:?}",result.err())}),
            )?;
            Ok(())
        })
        .await?;
    save(
        &root,
        "summary.json",
        &json!({
            "authorized_synthetic_fits":1, "successor_numerical_probes":1,
            "parent_sha256":read.artifact_digest.to_string(),
            "second_candidate_sha256":Digest32::of_bytes(&bytes).to_string(),
            "generations":[1,2,3], "cold_original_journal_and_artifact_owner":true,
            "provider_calls":0, "candidate_adopted":false, "proof_of_useful_work":false,
        }),
    )?;
    memory.memory.close().await;
    Ok(())
}
