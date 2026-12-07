//! Actual ACK recovery after dropping the original Published handle.
//! Retained typed request is descriptive; the real owner authenticates every read.
#![cfg(unix)]

use codex_hepta_agentd::*;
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
    if let Some(path) = std::env::var_os("HEPTA_CELL_PUBLICATION_REOPEN_TEST_ROOT") {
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

fn reopen_training(root: &Path, objective: Digest32) -> TestResult<memory::Training> {
    let route = CellHeadSourceSetTrainingColdRouteV1::from_bytes(&std::fs::read(
        root.join("original-route.json"),
    )?)?;
    let open = |path: &Path| OpenOptions::new().read(true).write(true).open(path);
    let witness = FileAnchorWitnessStore::open(
        open(&root.join("independent-control-domain/fit.witness"))?,
        JournalScope {
            scope_digest: d("new-single-fit-original-journal"),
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
async fn original_ack_restores_without_published_handle_and_revalidates_current() -> TestResult {
    let root = root()?;
    let n = numeric::Numerical::new()?;
    let original = memory::Memory::new(&root, &n).await?;
    let publisher = publisher::Publisher::new(&root, &n, original.clock.now_unix_ms()? / 1000)?;
    let (request, ack, previous_head, selected_head) = {
        let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
        owner.publish(publisher.request(
            &owner,
            "reopen-genesis",
            publisher.parent.manifest.clone(),
            numeric::PARENT.to_vec(),
            original.clock.now_unix_ms()? / 1000,
        )?)?;
        let genesis_head = owner
            .current_registry_view(original.clock.now_unix_ms()? / 1000)?
            .receipt()
            .head_digest;
        let mut training = original.fit_once(&n).await?;
        let candidate = original
            .replay(&mut training, "initial-completion", |source| {
                CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())
            })
            .await?;
        let request = publisher.candidate_request(
            &owner,
            &candidate,
            original.clock.now_unix_ms()? / 1000,
        )?;
        original
            .replay(&mut training, "absent-ack", |source| {
                let pending =
                    CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())?;
                let result = pending.read_current_publication(
                    source,
                    &owner,
                    &request,
                    genesis_head,
                    original.clock.as_ref(),
                );
                assert!(matches!(
                    result,
                    Err(CellHeadPublicationErrorV1::Binding(
                        "original publication has no durable acknowledgement"
                    ))
                ));
                Ok(())
            })
            .await?;
        let published = original
            .replay(&mut training, "initial-publication", |source| {
                candidate.publish(source, &mut owner, request.clone(), original.clock.as_ref())
            })
            .await?;
        let ack = published.receipt().clone();
        let previous_head = ack.registry_head_digest;
        let mut independent_manifest = publisher.parent.manifest.clone();
        independent_manifest.artifact_id = id("separate-eligible-candidate");
        let selected_head = publisher.request(
            &owner,
            "independent-current-append",
            independent_manifest,
            numeric::PARENT.to_vec(),
            original.clock.now_unix_ms()? / 1000,
        )?;
        owner.publish(selected_head.clone())?;
        // No Published, loaded model, training journal or Artifact owner survives.
        drop(published);
        drop(training);
        drop(owner);
        (request, ack, previous_head, selected_head)
    };
    let mut config = publisher.config.clone();
    config.required_current_head = Some(selected_head.signed_current_head.clone());
    config.now = original.clock.now_unix_ms()? / 1000;
    let owner = LearningArtifactOwnerService::open(config.clone())?;
    let mut training = reopen_training(&root, n.frozen.objective_class_digest.parse()?)?;
    let current_head = owner
        .current_registry_view(original.clock.now_unix_ms()? / 1000)?
        .receipt()
        .head_digest;
    assert_ne!(current_head, previous_head);
    let publication_before = owner.status(original.clock.now_unix_ms()? / 1000);
    assert_eq!(publication_before.successful_requests, 0);
    assert_eq!(publication_before.terminal_replays, 0);
    original
        .replay(&mut training, "stale-current-pin", |source| {
            let candidate =
                CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())?;
            let value = candidate.read_current_publication(
                source,
                &owner,
                &request,
                previous_head,
                original.clock.as_ref(),
            );
            assert!(matches!(
                value,
                Err(CellHeadPublicationErrorV1::Binding(
                    "publication recovery CURRENT pin differs"
                ))
            ));
            Ok(())
        })
        .await?;
    for (label, mut changed) in [
        ("wrong-payload", request.clone()),
        ("wrong-manifest", request.clone()),
        ("wrong-signature", request.clone()),
        ("wrong-operation", request.clone()),
    ] {
        match label {
            "wrong-payload" => changed.payload[0] ^= 1,
            "wrong-manifest" => {
                changed
                    .admission
                    .validated_manifest
                    .manifest
                    .compatibility_digest = d("wrong-binding")
            }
            "wrong-signature" => changed.signed_current_head.signature[0] ^= 1,
            "wrong-operation" => changed.operation_id = id("unpublished-operation"),
            _ => unreachable!(),
        }
        original
            .replay(&mut training, label, |source| {
                let candidate =
                    CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())?;
                let value = candidate.read_current_publication(
                    source,
                    &owner,
                    &changed,
                    current_head,
                    original.clock.as_ref(),
                );
                match label {
                    "wrong-operation" => assert!(matches!(
                        value,
                        Err(CellHeadPublicationErrorV1::Binding(
                            "original publication has no durable acknowledgement"
                        ))
                    )),
                    "wrong-signature" => {
                        assert!(matches!(value, Err(CellHeadPublicationErrorV1::Owner(_))))
                    }
                    _ => assert!(matches!(
                        value,
                        Err(CellHeadPublicationErrorV1::Binding(_))
                            | Err(CellHeadPublicationErrorV1::Manifest(_))
                    )),
                }
                Ok(())
            })
            .await?;
    }
    let restored = original
        .replay(&mut training, "actual-ack-recovery", |source| {
            let candidate =
                CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())?;
            candidate.read_current_publication(
                source,
                &owner,
                &request,
                current_head,
                original.clock.as_ref(),
            )
        })
        .await?;
    assert_eq!(restored.receipt(), &ack);
    let (snapshot, payload) = publisher.files(&owner, original.clock.now_unix_ms()? / 1000)?;
    let mut loaded = original
        .replay(&mut training, "restored-load", |source| {
            restored.load_shadow(source, &owner, snapshot, payload, original.clock.as_ref())
        })
        .await?;
    let expected = CellHeadArtifactV1::from_bytes(numeric::EXPECTED)?;
    let mut spec = n.binding.spec.clone();
    spec.artifact_digest = Digest32::of_bytes(numeric::EXPECTED);
    let binding = FrozenCellActionHeadV1::from_activation_identity_bytes(numeric::EXPECTED, spec)?
        .binding()
        .clone();
    let pins = CellHeadParentReadRequestV1 {
        artifact_digest: binding.spec.artifact_digest,
        binding_digest: binding.binding_digest,
        successor_work_digest: d("read-only-original-parent-identity"),
    };
    let checked = original
        .replay(&mut training, "restored-parent", |source| {
            loaded.with_current_parent(
                source,
                &owner,
                original.clock.as_ref(),
                &pins,
                |value| admission(&root, "restored-parent-admission.json", value),
                |parent| parent.artifact().clone(),
            )
        })
        .await?;
    assert_eq!(checked.outcome, expected);
    checked.source_postcheck?;
    checked.artifact_postcheck?;
    assert_eq!(
        owner
            .status(original.clock.now_unix_ms()? / 1000)
            .successful_requests,
        0
    );
    assert_eq!(
        owner
            .status(original.clock.now_unix_ms()? / 1000)
            .terminal_replays,
        0
    );
    save(
        &root,
        "restored-parent-summary.json",
        &json!({
            "actual_ack_equal":true,"current_pin":current_head.to_string(),
            "old_ack_registry_head":previous_head.to_string(),
            "old_candidate_explicitly_selected_at_refreshed_CURRENT":true,
            "source_and_artifact_postchecks":"Ok","parent_sha256":numeric::CANDIDATE_SHA,
            "publication_requests_during_recovery":0,"terminal_publish_replays":0,
            "authorized_synthetic_fits":1,"subprocess_recovery":false,
            "old_published_value_survived":false,"candidate_adopted":false,"pouw":false
        }),
    )?;
    drop(loaded);
    drop(owner);

    // Removing the selected floor head cannot silently open an older owner.
    let head_path = publisher.root.join("heads").join(format!(
        "{}-{}.head",
        selected_head.signed_current_head.witness.generation.get(),
        Digest32::of_bytes(&selected_head.signed_current_head.signing_bytes()),
    ));
    let withheld = publisher.root.join("withheld-original-head");
    std::fs::rename(&head_path, &withheld)?;
    config.now = original.clock.now_unix_ms()? / 1000;
    let rollback = LearningArtifactOwnerService::open(config.clone());
    std::fs::rename(&withheld, &head_path)?;
    assert!(matches!(
        rollback,
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CurrentHeadRollback
        ))
    ));
    let mut owner = LearningArtifactOwnerService::open(config)?;
    publisher.withdraw_parent(&mut owner, original.clock.now_unix_ms()? / 1000)?;
    original
        .replay(&mut training, "ancestor-withdrawn", |source| {
            let candidate =
                CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())?;
            let refused = candidate.read_current_publication(
                source,
                &owner,
                &request,
                current_head,
                original.clock.as_ref(),
            );
            assert!(matches!(
                refused,
                Err(CellHeadPublicationErrorV1::Manifest(
                    ArtifactClosureError::WithdrawnDataset
                ))
            ));
            Ok(())
        })
        .await?;
    original
        .memory
        .revoke_shared_experience(
            &codex_hepta_memory::CognitiveAccess::agent_private(
                original.consumer.agent_id().clone(),
            ),
            &original.uses[0],
        )
        .await?;
    let denied = original
        .memory
        .with_replay(
            &original.consumer,
            &original.target,
            &original.rows,
            &original.uses,
            memory::replay_budget(),
            |_| -> Result<(), CellHeadTrainingErrorV1> {
                panic!("revoked source entered recovery");
            },
        )
        .await;
    assert!(matches!(
        denied,
        Err(HostCurrentCutMemoryErrorV1::Memory(
            codex_hepta_memory::CognitiveStoreError::AccessDenied(_)
        ))
    ));
    save(
        &root,
        "final-refusals.json",
        &json!({
            "missing_ack":true,"stale_CURRENT_pin":true,"manifest_payload_signature_operation_drift":true,
            "missing_original_head_floor":true,"ancestor_withdrawal":"Manifest(WithdrawnDataset)",
            "original_source_revocation":"Memory(AccessDenied)",
            "source_now_revoked":true,"publication_reissued":false
        }),
    )?;
    Ok(())
}

#[tokio::test]
async fn expired_original_source_cannot_enter_publication_recovery() -> TestResult {
    let base = if let Some(path) = std::env::var_os("HEPTA_CELL_PUBLICATION_REOPEN_TEST_ROOT") {
        PathBuf::from(path).with_extension("expiry")
    } else {
        tempfile::tempdir()?.keep()
    };
    private_dir(&base)?;
    let n = numeric::Numerical::new()?;
    let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
    let rows = n.learner()?.source_rows_view(&n.binding)?;
    let original =
        memory::Memory::from_rows_with_window(&base, target, rows, numeric::FROZEN, 10).await?;
    let publisher = publisher::Publisher::new(&base, &n, original.clock.now_unix_ms()? / 1000)?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    owner.publish(publisher.request(
        &owner,
        "expiry-genesis",
        publisher.parent.manifest.clone(),
        numeric::PARENT.to_vec(),
        original.clock.now_unix_ms()? / 1000,
    )?)?;
    let mut training = original.fit_once(&n).await?;
    let candidate = original
        .replay(&mut training, "expiry-completion", |source| {
            CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())
        })
        .await?;
    let request =
        publisher.candidate_request(&owner, &candidate, original.clock.now_unix_ms()? / 1000)?;
    let published = original
        .replay(&mut training, "expiry-publication", |source| {
            candidate.publish(source, &mut owner, request.clone(), original.clock.as_ref())
        })
        .await?;
    drop(published);
    let current = owner
        .current_registry_view(original.clock.now_unix_ms()? / 1000)?
        .receipt()
        .head_digest;
    original
        .replay(&mut training, "before-expiry", |source| {
            let candidate =
                CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())?;
            candidate
                .read_current_publication(
                    source,
                    &owner,
                    &request,
                    current,
                    original.clock.as_ref(),
                )
                .map(drop)
        })
        .await?;
    // Real original-source lifetime, not a patched owner clock or policy renewal.
    // This bounded wait exists solely to exercise the actual Memory time check.
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(12);
    while i64::try_from(original.clock.now_unix_ms()? / 1000)? < original.expires_at {
        if std::time::Instant::now() >= deadline {
            return Err("source expiry did not arrive".into());
        }
        tokio::time::sleep(std::time::Duration::from_millis(100)).await;
    }
    let refused = original
        .memory
        .with_replay(
            &original.consumer,
            &original.target,
            &original.rows,
            &original.uses,
            memory::replay_budget(),
            |_| -> Result<(), CellHeadTrainingErrorV1> {
                panic!("expired original source entered recovery");
            },
        )
        .await;
    assert!(matches!(
        refused,
        Err(HostCurrentCutMemoryErrorV1::Memory(
            codex_hepta_memory::CognitiveStoreError::AccessDenied(_)
        ))
    ));
    save(
        &base,
        "actual-source-expiry.json",
        &json!({
            "original_grant_expiry_unix_seconds":original.expires_at,
            "actual_observed_unix_seconds":original.clock.now_unix_ms()?/1000,
            "original_grant_window_seconds":10,"owner_and_model_lease_renewed":false,
            "callback_entered":false,"published_handle_reconstructed_from_json":false,
            "authorized_synthetic_fits":1,"pouw":false
        }),
    )?;
    Ok(())
}
