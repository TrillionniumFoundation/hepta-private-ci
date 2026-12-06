//! One frozen synthetic fit, actual owners/publication and read-only shadow.
//! No provider is called. No selection, adoption, external effect or PoUW.
#![cfg(unix)]

use codex_hepta_agentd::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_learning_artifacts::*;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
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
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

#[path = "support/cell_head_artifact_memory.rs"]
mod memory;
#[path = "support/cell_head_artifact_numeric.rs"]
mod numeric;
#[path = "support/cell_head_artifact_owner.rs"]
mod publisher;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
fn id(s: &str) -> StableId {
    StableId::new(s).expect("bounded authored fixture ID")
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
    if let Some(path) = std::env::var_os("HEPTA_DENSE_PUBLICATION_TEST_ROOT") {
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
                CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())?;
            let published =
                candidate.publish(source, owner, request.clone(), memory.clock.as_ref())?;
            published.load_shadow(source, owner, snapshot, payload, memory.clock.as_ref())
        })
        .await
}

#[tokio::test]
async fn dense_cell_head_publication_one_fit_current_shadow_and_refusals() -> TestResult {
    let started = Instant::now();
    let root = root()?;
    write_new(&root.join("frozen-inputs.json"), numeric::FROZEN)?;
    write_new(&root.join("original-parent.json"), numeric::PARENT)?;
    let n = numeric::Numerical::new()?;
    let memory = memory::Memory::new(&root, &n).await?;
    let publisher = publisher::Publisher::new(&root, &n, memory.clock.now_unix_ms()? / 1000)?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    let parent_request = publisher.request(
        &owner,
        "publish-frozen-genesis",
        publisher.parent.manifest.clone(),
        numeric::PARENT.to_vec(),
        memory.clock.now_unix_ms()? / 1000,
    )?;
    let parent_ack = owner.publish(parent_request)?;
    save(
        &root,
        "parent-ack.json",
        &json!({"receipt":format!("{parent_ack:?}")}),
    )?;
    let mut training = memory.fit_once(&n).await?;
    let candidate = memory
        .replay(&mut training, "candidate-readback", |source| {
            CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())
        })
        .await?;
    let request =
        publisher.candidate_request(&owner, &candidate, memory.clock.now_unix_ms()? / 1000)?;

    memory
        .replay(&mut training, "wrong-pins", |source| {
            for case in ["parent", "profile", "order", "missing-ancestor", "cycle"] {
                let mut pins = publisher.pins();
                let parent = &mut pins.predecessor_closure[0];
                match case {
                    "parent" => parent.manifest.bytes_digest = d("different-parent-payload"),
                    "profile" => {
                        parent.manifest.normalization_digest = d("different-source-profile")
                    }
                    "order" => {
                        let mut spec = n.binding.spec.clone();
                        spec.candidate_ids.reverse();
                        parent.manifest.compatibility_digest =
                            FrozenCellActionHeadV1::from_activation_identity_bytes(
                                numeric::PARENT,
                                spec,
                            )?
                            .binding()
                            .binding_digest;
                    }
                    "missing-ancestor" => {
                        parent.manifest.predecessor_ids = vec![id("missing-ancestor")]
                    }
                    "cycle" => parent.manifest.predecessor_ids = vec![id("cycle-node")],
                    _ => unreachable!(),
                }
                *parent = validate_artifact_manifest_v2(
                    parent.manifest.clone(),
                    parent.manifest.created_at,
                )?;
                if case == "cycle" {
                    let mut other = parent.manifest.clone();
                    other.artifact_id = id("cycle-node");
                    other.predecessor_ids = vec![pins.predecessor_artifact_id.clone()];
                    pins.predecessor_closure.push(validate_artifact_manifest_v2(
                        other.clone(),
                        other.created_at,
                    )?);
                }
                let result = CompletedCellHeadPublicationV1::read_completed(source, pins);
                save(
                    &root,
                    &format!("rejected-{case}.json"),
                    &json!({
                        "error":result.as_ref().err().map(|e| format!("{e:?}")),
                        "new_fit_attempts":0,"numeric_attempts":0
                    }),
                )?;
                assert!(result.is_err());
            }
            Ok(())
        })
        .await?;

    let published = memory
        .replay(&mut training, "published", |source| {
            let published =
                candidate.publish(source, &mut owner, request.clone(), memory.clock.as_ref())?;
            save(
                &root,
                "candidate-ack.json",
                &json!({
                    "actual_receipt":format!("{:?}",published.receipt()),"adopted":false
                }),
            )?;
            Ok(published)
        })
        .await?;
    let first_ack = published.receipt().clone();
    let (snapshot, payload) = publisher.files(&owner, memory.clock.now_unix_ms()? / 1000)?;
    let mut positive = memory
        .replay(&mut training, "loaded-current", |source| {
            published.load_shadow(source, &owner, snapshot, payload, memory.clock.as_ref())
        })
        .await?;
    let expected: Value = serde_json::from_slice(numeric::PREDICTIONS)?;
    memory
        .replay(&mut training, "six-shadow", |source| {
            for i in 0..6 {
                let input = n.shadow_input(positive.binding(), i);
                let attempt =
                    positive.execute(source, &owner, memory.clock.as_ref(), &input, |a| {
                        admission(&root, &format!("admitted-positive-{i}.json"), a)
                    })?;
                save(
                    &root,
                    &format!("positive-{i}.json"),
                    &json!({
                        "actual_attempt":format!("{attempt:?}"),
                        "executions":positive.attempted_executions()
                    }),
                )?;
                assert!(attempt.source_postcheck.is_ok() && attempt.artifact_postcheck.is_ok());
                assert_eq!(attempt.authority, AuthorityPosture::DENY_ALL);
                assert_eq!(attempt.numerical.authority, AuthorityPosture::DENY_ALL);
                assert!(!attempt.candidate_adopted);
                assert_eq!(attempt.numerical.cost.encoder_owner_attempts, 1);
                assert_eq!(attempt.numerical.cost.head_attempts, 1);
                let output = attempt.numerical.outcome.map_err(|_| {
                    CellHeadPublicationErrorV1::Binding("fixed oracle readout failed")
                })?;
                assert_eq!(
                    json!(output.action_logits_q24.as_ref()),
                    expected[i]["logits_q24"]
                );
                assert_eq!(json!(output.value_q24), expected[i]["value_q24"]);
                assert_eq!(
                    json!(output.uncertainty_q24),
                    expected[i]["uncertainty_q24"]
                );
                assert_eq!(json!(output.abstain), expected[i]["abstain"]);
            }
            assert_eq!(positive.attempted_executions(), 6);
            Ok(())
        })
        .await?;

    // One original ACK is historical evidence even when a later postcheck fails.
    let failed_clock = ThirdReadUnavailable::new(memory.clock.clone());
    memory
        .replay(&mut training, "ack-postcheck-failure", |source| {
            let candidate =
                CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())?;
            let result = candidate.publish(source, &mut owner, request.clone(), &failed_clock);
            save(
                &root,
                "ack-postcheck-result.json",
                &json!({
                    "error":result.as_ref().err().map(|e| format!("{e:?}")),
                    "fault":"third Artifact clock read unavailable; no false time or grant"
                }),
            )?;
            match result {
                Err(CellHeadPublicationErrorV1::AcknowledgedUnavailable {
                    receipt,
                    source_postcheck,
                    artifact_postcheck,
                }) => {
                    assert_eq!(*receipt, first_ack);
                    assert!(source_postcheck.is_ok() && artifact_postcheck.is_err());
                }
                _ => {
                    return Err(CellHeadPublicationErrorV1::Binding(
                        "ACK evidence was not retained",
                    ));
                }
            }
            Ok(())
        })
        .await?;

    for case in ["query-profile", "query-order", "admission-io"] {
        let mut shadow = load_shadow(
            &memory,
            &mut training,
            &publisher,
            &mut owner,
            &request,
            case,
        )
        .await?;
        let valid = n.shadow_input(shadow.binding(), 0);
        let mut input = valid.clone();
        if case == "query-profile" {
            input.source_profile_digest = d("wrong-query-profile");
        }
        if case == "query-order" {
            let mut spec = shadow.binding().spec.clone();
            spec.candidate_ids.reverse();
            input.binding_digest =
                FrozenCellActionHeadV1::from_activation_identity_bytes(numeric::EXPECTED, spec)?
                    .binding()
                    .binding_digest;
        }
        if case == "admission-io" {
            write_new(&root.join("existing-original-admission"), b"original")?;
        }
        memory
            .replay(&mut training, &format!("{case}-use"), |source| {
                let attempted =
                    shadow.execute(source, &owner, memory.clock.as_ref(), &input, |a| {
                        if case == "admission-io" {
                            // Real create-new I/O failure, not a callback that claims fsync.
                            write_new(&root.join("existing-original-admission"), b"replacement")?;
                            Ok(())
                        } else {
                            admission(&root, &format!("unexpected-{case}"), a)
                        }
                    });
                save(
                    &root,
                    &format!("refusal-{case}.json"),
                    &json!({
                        "error":attempted.as_ref().err().map(|e| format!("{e:?}")),
                        "numeric_attempts":shadow.attempted_executions()
                    }),
                )?;
                assert!(attempted.is_err());
                assert_eq!(shadow.attempted_executions(), 0);
                assert!(
                    shadow
                        .execute(source, &owner, memory.clock.as_ref(), &valid, |_| Err(
                            CellHeadPublicationErrorV1::Binding("closed cache invoked admission")
                        ))
                        .is_err()
                );
                assert_eq!(shadow.attempted_executions(), 0);
                Ok(())
            })
            .await?;
    }

    let mut post = load_shadow(
        &memory,
        &mut training,
        &publisher,
        &mut owner,
        &request,
        "post-load",
    )
    .await?;
    let input = n.shadow_input(post.binding(), 0);
    let clock = ThirdReadUnavailable::new(memory.clock.clone());
    memory
        .replay(&mut training, "numeric-postcheck", |source| {
            let attempt = post.execute(source, &owner, &clock, &input, |a| {
                admission(&root, "admitted-postcheck.json", a)
            })?;
            save(
                &root,
                "numeric-postcheck-result.json",
                &json!({"actual_attempt":format!("{attempt:?}")}),
            )?;
            assert!(attempt.numerical.outcome.is_ok() && attempt.source_postcheck.is_ok());
            assert!(attempt.artifact_postcheck.is_err());
            assert_eq!(post.attempted_executions(), 1);
            assert!(
                post.execute(source, &owner, memory.clock.as_ref(), &input, |_| Err(
                    CellHeadPublicationErrorV1::Binding("closed postcheck cache admitted")
                ))
                .is_err()
            );
            assert_eq!(post.attempted_executions(), 1);
            Ok(())
        })
        .await?;

    let mut missing = load_shadow(
        &memory,
        &mut training,
        &publisher,
        &mut owner,
        &request,
        "missing-load",
    )
    .await?;
    let snapshot = publisher.snapshot_path(&owner, memory.clock.now_unix_ms()? / 1000)?;
    let held = root.join("fault-held-current-snapshot");
    std::fs::rename(&snapshot, &held)?;
    let unavailable = memory
        .replay(&mut training, "missing-current", |source| {
            let input = n.shadow_input(missing.binding(), 0);
            let result = missing.execute(source, &owner, memory.clock.as_ref(), &input, |_| {
                Err(CellHeadPublicationErrorV1::Binding(
                    "missing CURRENT admitted",
                ))
            });
            save(
                &root,
                "missing-current-result.json",
                &json!({
                    "error":result.as_ref().err().map(|e| format!("{e:?}")),
                    "numeric_attempts":missing.attempted_executions()
                }),
            )?;
            assert!(result.is_err());
            assert_eq!(missing.attempted_executions(), 0);
            Ok(())
        })
        .await;
    std::fs::rename(&held, &snapshot)?;
    unavailable?;
    memory
        .replay(&mut training, "restored-current-closed-cache", |source| {
            let input = n.shadow_input(missing.binding(), 0);
            assert!(
                missing
                    .execute(source, &owner, memory.clock.as_ref(), &input, |_| Err(
                        CellHeadPublicationErrorV1::Binding("restored closed cache admitted")
                    ))
                    .is_err()
            );
            assert_eq!(missing.attempted_executions(), 0);
            Ok(())
        })
        .await?;

    let mut withdrawn = load_shadow(
        &memory,
        &mut training,
        &publisher,
        &mut owner,
        &request,
        "withdraw-load",
    )
    .await?;
    let head_before = owner
        .current_registry_view(memory.clock.now_unix_ms()? / 1000)?
        .receipt()
        .head_digest;
    publisher.withdraw_parent(&mut owner, memory.clock.now_unix_ms()? / 1000)?;
    let head_after = owner
        .current_registry_view(memory.clock.now_unix_ms()? / 1000)?
        .receipt()
        .head_digest;
    assert_eq!(head_before, head_after);
    memory.replay(&mut training, "ancestor-withdrawal", |source| {
        let input = n.shadow_input(withdrawn.binding(), 0);
        let result = withdrawn.execute(source, &owner, memory.clock.as_ref(), &input,
            |_| Err(CellHeadPublicationErrorV1::Binding("withdrawn ancestor admitted")));
        save(&root, "withdrawn-ancestor-result.json", &json!({
            "error":result.as_ref().err().map(|e| format!("{e:?}")),
            "same_signed_current":head_after.to_string(),"numeric_attempts":withdrawn.attempted_executions()
        }))?;
        assert!(result.is_err()); assert_eq!(withdrawn.attempted_executions(), 0);
        let candidate = CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())?;
        let rejected = candidate.publish(source, &mut owner, request.clone(), memory.clock.as_ref());
        save(&root, "withdrawn-publication-readback.json", &json!({
            "error":rejected.as_ref().err().map(|e| format!("{e:?}"))
        }))?;
        assert!(matches!(rejected, Err(CellHeadPublicationErrorV1::PublicationRefused {
            historical_readback: Ok(Some(_)), ..
        })));
        Ok(())
    }).await?;

    let wait_started = Instant::now();
    while SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs() <= memory.expires_at as u64 {
        tokio::time::sleep(Duration::from_millis(250)).await;
    }
    let entered = AtomicUsize::new(0);
    let expired = memory
        .memory
        .with_replay(
            &memory.consumer,
            &memory.target,
            &memory.rows,
            &memory.uses,
            memory::replay_budget(),
            |_| {
                entered.fetch_add(1, Ordering::SeqCst);
                Ok(())
            },
        )
        .await;
    save(
        &root,
        "expired-source.json",
        &json!({
            "error":expired.as_ref().err().map(|e| format!("{e:?}")),
            "callback_entries":entered.load(Ordering::SeqCst),
            "original_expires_at":memory.expires_at,
            "actual_now":memory.clock.now_unix_ms()? / 1000,
            "expiry_wait_nanos":wait_started.elapsed().as_nanos().to_string()
        }),
    )?;
    assert!(matches!(
        expired,
        Err(HostCurrentCutMemoryErrorV1::Memory(
            CognitiveStoreError::AccessDenied(_)
        ))
    ));
    assert_eq!(entered.load(Ordering::SeqCst), 0);
    assert_eq!(
        owner.acknowledged_publication_receipt(&request)?,
        Some(first_ack)
    );
    save(
        &root,
        "summary.json",
        &json!({
            "new_synthetic_fits":1,"provider_calls":0,"numerical_shadow_callbacks":7,
            "candidate_sha256":numeric::CANDIDATE_SHA,"unique_candidate_publications":1,
            "actual_owner_status":format!("{:?}",owner.status(memory.clock.now_unix_ms()? / 1000)),
            "whole_test_elapsed_nanos":started.elapsed().as_nanos().to_string(),
            "selection":false,"candidate_adopted":false,"effects":0,"proof_of_useful_work":false,
            "generic_registry_revoke_issuance":"not implemented or claimed by this qualification"
        }),
    )?;
    memory.memory.close().await;
    Ok(())
}
