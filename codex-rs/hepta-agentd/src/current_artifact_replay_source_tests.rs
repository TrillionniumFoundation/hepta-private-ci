//! Real signed Artifact store plus protected-clock CurrentCut/SQLite fixtures.
//! Constant authored payload only; no historical worker or useful-model claim.
#[path = "population_capsule_source_tests.rs"]
mod population_capsule_tests;
use super::*;
use crate::current_artifact_replay_source::CurrentArtifactReplaySourceV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

mod test_realm {
    pub(super) type TestResult<T> = super::TestResult<T>;
    pub(super) fn id(value: &str) -> super::StableId {
        super::StableId::new(value).unwrap()
    }
    pub(super) fn digest(value: &str) -> super::Digest32 {
        super::Digest32::of_bytes(value.as_bytes())
    }
}
// Reuse the exact existing OS-keyed owner fixture; only its constant manifest
// projection is needed here, never the GoalError production policy or Dataset.
#[path = "observed_goal_error_artifact_tests_support.rs"]
mod publisher;
mod artifact_lineage {
    pub(super) fn projection(node: &super::ValidatedArtifactManifestV2) -> super::ArtifactManifest {
        let v = &node.manifest;
        super::ArtifactManifest {
            artifact_id: v.artifact_id.clone(),
            kind: v.kind,
            generation: v.generation,
            predecessor_id: v.predecessor_ids.first().cloned(),
            content_digest: v.bytes_digest,
            objective_digest: v.objective_class_digest,
            support_digest: node.manifest_digest,
            producer_id: v.producer_id.clone(),
            compatibility_digest: v.compatibility_digest,
            encoded_size_bytes: v.encoded_size_bytes,
        }
    }
}
use test_realm::digest;
use test_realm::id;

#[path = "policy_tool_state_dataset_owner_tests.rs"]
mod policy_tool_state_dataset_owner;
#[path="readout_source_final_time_tests.rs"]
mod readout_source_final_time_tests;

// This integration profile includes real owner fsync and signatures under
// concurrent package tests. It does not assert a five-second product SLA.
fn artifact_replay_budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_elapsed_micros: 15_000_000,
        ..budget()
    }
}

fn publication_request(
    publisher: &publisher::Publisher,
    owner: &LearningArtifactOwnerService,
    name: &str,
    now: u64,
) -> TestResult<LearningArtifactPublishRequestV1> {
    let payload = b"constant authored source; no fit".to_vec();
    let manifest = LearningArtifactManifestV2 {
        artifact_id: id(name),
        kind: ArtifactKind::Policy,
        generation: Generation::new(1)?,
        provenance_mode: ProvenanceModeV1::DatasetIndependent,
        source_dataset_digests: vec![],
        lineage_digests: vec![digest("constant authored constructor")],
        predecessor_ids: vec![],
        rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(&payload),
        encoded_size_bytes: payload.len() as u64,
        training_code_digest: digest("constant no-fit source"),
        runtime_tuple_digest: digest("native contract fixture"),
        device_profile_digest: digest("host"),
        objective_class_digest: digest("read-only source test"),
        compatibility_digest: digest("plain complete bytes"),
        schema_profile_digest: digest("constant fixture"),
        normalization_digest: digest("none"),
        producer_id: publisher.config.writer_lease.producer_id.clone(),
        created_at: now,
        expires_at: now + 60,
    };
    publisher.request(owner, &format!("publish-{name}"), manifest, payload, now)
}

fn publish(
    publisher: &publisher::Publisher,
    owner: &mut LearningArtifactOwnerService,
    name: &str,
    now: u64,
) -> TestResult<SignedCurrentArtifactHeadV1> {
    let request = publication_request(publisher, owner, name, now)?;
    let head = request.signed_current_head.clone();
    owner.publish(request)?;
    Ok(head)
}

fn setup(
    c: &Context,
) -> TestResult<(
    publisher::Publisher,
    LearningArtifactOwnerService,
    CurrentArtifactReplaySourceV1,
)> {
    let now = c.clock.now_unix_ms()? / 1000;
    let publisher = publisher::Publisher::new(&c.root.join("actual-artifact"), now)?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    let head = publish(&publisher, &mut owner, "constant", now)?;
    let view = owner.current_registry_view(now)?;
    let spec = PinnedCandidateSpec {
        registry_receipt: view.receipt(),
        manifest: view
            .registry()
            .manifest(&id("constant"))
            .ok_or("published candidate")?
            .clone(),
    };
    let root = &publisher.config.root;
    let snapshot = File::open(root.join("registries").join(format!(
        "{}-{}.snapshot",
        spec.registry_receipt.head_digest, spec.registry_receipt.file_digest
    )))?;
    let payload = File::open(root.join("payloads").join(format!(
        "{}-{}.bin",
        spec.manifest.artifact_id, spec.manifest.content_digest
    )))?;
    let loaded = load_pinned_candidate(snapshot, payload, spec)?;
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        root,
        publisher.config.trust.clone(),
        head,
        now,
    )?;
    Ok((
        publisher,
        owner,
        CurrentArtifactReplaySourceV1::new(reader, loaded),
    ))
}

#[tokio::test]
async fn source_observes_real_head_advance_and_keeps_memory_withdrawal_boundary() -> TestResult {
    let c = Context::new()?;
    let memory = c.initialize().await?;
    let (request, usage) = granted(&c, &memory).await?;
    let (publisher, mut owner, mut source) = setup(&c)?;
    let result = memory
        .with_current_replay_sources_v1(
            &request.consumer,
            &request.purpose,
            std::slice::from_ref(&usage),
            artifact_replay_budget(),
            |live| -> TestResult<_> {
                Ok(source.with_current_source(live, |entry| -> TestResult<_> {
                    assert_eq!(entry.payload(), b"constant authored source; no fit");
                    let first = entry.current_observation_for_owner(&owner)?;
                    publish(
                        &publisher,
                        &mut owner,
                        "unrelated",
                        c.clock.now_unix_ms()? / 1000,
                    )?;
                    let next = entry.current_observation_for_owner(&owner)?;
                    let actual = owner.current_registry_view(next.observed_at().0 / 1000)?;
                    owner
                        .revalidate_current_registry_view(&actual, c.clock.now_unix_ms()? / 1000)?;
                    assert_ne!(first.receipt(), next.receipt());
                    assert_eq!(
                        (next.receipt(), next.trust_digest(), next.witness_digest()),
                        (
                            actual.receipt(),
                            actual.trust_digest(),
                            actual.witness_digest()
                        )
                    );
                    assert_eq!(
                        entry.spec().manifest,
                        *actual
                            .registry()
                            .manifest(&id("constant"))
                            .ok_or("original candidate")?
                    );
                    assert_eq!(entry.memory_sources()[0].usage(), &usage);
                    Ok(42)
                })?)
            },
        )
        .await?;
    result.source_postcheck?;
    let read = result.outcome?;
    read.source_postcheck?;
    assert_eq!(read.outcome?, 42);
    memory.revoke_shared_experience(&c.access(), &usage).await?;
    assert!(
        memory
            .with_current_replay_sources_v1(
                &request.consumer,
                &request.purpose,
                &[usage],
                artifact_replay_budget(),
                |_| panic!("withdrawn source entered")
            )
            .await
            .is_err()
    );
    memory.close().await;
    Ok(())
}

#[tokio::test]
async fn rollback_during_callback_retains_result_and_permanently_closes_cache() -> TestResult {
    let c = Context::new()?;
    let memory = c.initialize().await?;
    let (request, usage) = granted(&c, &memory).await?;
    let (publisher, mut owner, mut source) = setup(&c)?;
    let heads = publisher.config.root.join("heads");
    let first: std::collections::BTreeSet<_> = std::fs::read_dir(&heads)?
        .map(|e| e.map(|e| e.path()))
        .collect::<std::io::Result<_>>()?;
    publish(
        &publisher,
        &mut owner,
        "newer",
        c.clock.now_unix_ms()? / 1000,
    )?;
    let newer = std::fs::read_dir(&heads)?
        .map(|e| e.map(|e| e.path()))
        .collect::<std::io::Result<Vec<_>>>()?
        .into_iter()
        .find(|p| !first.contains(p))
        .ok_or("new signed head")?;
    let result = memory
        .with_current_replay_sources_v1(
            &request.consumer,
            &request.purpose,
            &[usage],
            artifact_replay_budget(),
            |live| -> TestResult<_> {
                let read = source.with_current_source(live, |entry| -> TestResult<_> {
                    let bytes = std::fs::read(&newer)?;
                    std::fs::remove_file(&newer)?;
                    assert!(entry.check_current().is_err());
                    std::fs::write(&newer, bytes)?;
                    assert!(entry.check_current().is_err());
                    Ok("original result retained")
                })?;
                assert!(
                    source
                        .with_current_source(live, |_| panic!("closed cache entered"))
                        .is_err()
                );
                Ok(read)
            },
        )
        .await?;
    result.source_postcheck?;
    let read = result.outcome?;
    assert!(read.source_postcheck.is_err());
    assert_eq!(read.outcome?, "original result retained");
    memory.close().await;
    Ok(())
}

#[tokio::test]
async fn same_reader_view_refuses_a_different_actual_owner_and_fences_candidate() -> TestResult {
    let c = Context::new()?;
    let memory = c.initialize().await?;
    let (request, usage) = granted(&c, &memory).await?;
    let (_, owner, mut source) = setup(&c)?;
    let other = Context::new()?;
    let (_, other_owner, _) = setup(&other)?;
    let result = memory
        .with_current_replay_sources_v1(
            &request.consumer,
            &request.purpose,
            &[usage],
            artifact_replay_budget(),
            |live| -> TestResult<_> {
                let result = source.with_current_source(live, |entry| {
                    entry.current_observation_for_owner(&owner)?;
                    assert!(entry.current_observation_for_owner(&other_owner).is_err());
                    assert!(entry.check_current().is_err());
                    Ok::<_, crate::current_artifact_replay_source::CurrentArtifactReplayErrorV1>(
                        "original callback retained",
                    )
                })?;
                assert_eq!(result.outcome?, "original callback retained");
                assert!(result.source_postcheck.is_err());
                assert_eq!(result.cost.owner_checks, 2);
                Ok(())
            },
        )
        .await?;
    result.outcome?;
    result.source_postcheck?;
    memory.close().await;
    Ok(())
}

fn actual_artifact_head_expired(
    error: &crate::current_artifact_replay_source::CurrentArtifactReplayErrorV1,
) -> bool {
    use crate::current_artifact_replay_source::CurrentArtifactReplayErrorV1;
    match error {
        CurrentArtifactReplayErrorV1::Measured { source, .. } => {
            actual_artifact_head_expired(source)
        }
        CurrentArtifactReplayErrorV1::Artifact(ArtifactOwnerHostError::CurrentHeadExpired) => true,
        _ => false,
    }
}

#[tokio::test]
async fn real_head_expiry_during_current_read_refuses_reader_and_same_owner_modes() -> TestResult {
    use crate::current_artifact_replay_source::ArtifactReadDelayTargetV1;
    for target in [
        ArtifactReadDelayTargetV1::ReaderOnly,
        ArtifactReadDelayTargetV1::SameOwner,
    ] {
        let c = Context::new()?;
        let memory = c.initialize().await?;
        let (request, usage) = granted(&c, &memory).await?;
        let (publisher, mut owner, mut source) = setup(&c)?;
        let publish_short = |owner: &mut LearningArtifactOwnerService| -> TestResult {
            let now = c.clock.now_unix_ms()? / 1000;
            let publication = publisher.with_original_head_expiry(
                publication_request(&publisher, owner, "short-head", now)?,
                now + 3,
            )?;
            owner.publish(publication)?;
            Ok(())
        };
        if target == ArtifactReadDelayTargetV1::ReaderOnly {
            publish_short(&mut owner)?;
        }
        source.delay_current_read_for_test(target, std::time::Duration::from_secs(4));
        let result = memory
            .with_current_replay_sources_v1(
                &request.consumer,
                &request.purpose,
                &[usage],
                artifact_replay_budget(),
                |live| -> TestResult<_> {
                    let returned = source.with_current_source(live, |entry| -> TestResult<_> {
                        // The SameOwner case primes the general reader while its old
                        // original head is live, then actually publishes the short head.
                        if target == ArtifactReadDelayTargetV1::SameOwner {
                            publish_short(&mut owner)?;
                        }
                        Ok(entry.current_observation_for_owner(&owner))
                    });
                    match target {
                        ArtifactReadDelayTargetV1::ReaderOnly => {
                            let error = returned
                                .err()
                                .ok_or("ReaderOnly accepted an expired signed head")?;
                            assert!(
                                actual_artifact_head_expired(&error),
                                "wrong rejection: {error}"
                            );
                        }
                        ArtifactReadDelayTargetV1::SameOwner => {
                            let returned = returned?;
                            let error = returned
                                .outcome?
                                .err()
                                .ok_or("SameOwner accepted an expired signed head")?;
                            assert!(
                                actual_artifact_head_expired(&error),
                                "wrong rejection: {error}"
                            );
                            assert!(returned.source_postcheck.is_err());
                        }
                    }
                    assert_eq!(source.delayed_current_reads_for_test(), 1);
                    assert!(
                        source
                            .with_current_source(live, |_| panic!(
                                "expired candidate remained open"
                            ))
                            .is_err()
                    );
                    Ok(())
                },
            )
            .await?;
        result.outcome?;
        result.source_postcheck?;
        memory.close().await;
    }
    Ok(())
}
