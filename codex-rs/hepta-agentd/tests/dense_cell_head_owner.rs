//! Ordinary owner registration and cold read-only use, not training or adoption.

use codex_hepta_agentd as public_api;
use codex_hepta_agentd::DenseCellHeadLoadErrorV1 as E;
use codex_hepta_agentd::DenseCellHeadLoadSpecV1;
use codex_hepta_agentd::DenseCellHeadPredictionV1;
use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::DatasetWithdrawalNoticeV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_neuron::CellHeadArtifactError;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadError;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

#[path = "../src/dense_cell_head_test_support.rs"]
mod support;
use support::*;

struct Fixture {
    source: Source,
    storage: Owner,
    owner: LearningArtifactOwnerService,
    spec: DenseCellHeadLoadSpecV1,
    candidate: CellHeadArtifactV1,
}

impl Fixture {
    async fn new(candidate: CellHeadArtifactV1) -> TestResult<Self> {
        let source = Source::new().await?;
        let mut storage = Owner::new()?;
        let mut owner = storage.open()?;
        let spec = specification(&source, &candidate)?;
        for (manifest, payload) in [
            (spec.parent_manifest.clone(), spec.parent.to_bytes()?),
            (spec.manifest.clone(), candidate.to_bytes()?),
        ] {
            let receipt = storage.publish(&mut owner, manifest, payload)?;
            assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        }
        Ok(Self {
            source,
            storage,
            owner,
            spec,
            candidate,
        })
    }
}

#[tokio::test]
async fn signed_ordinary_parent_and_candidate_cold_load_exact_dense_numbers() -> TestResult<()> {
    let Fixture {
        source,
        storage,
        owner,
        spec,
        candidate,
    } = Fixture::new(candidate()?).await?;
    let expected_registry = owner.registry().snapshot();
    drop(owner);
    // Reopen the actual writer owner with an independently retained signed head.
    let owner = storage.open()?;
    assert_eq!(owner.registry().snapshot(), expected_registry);
    let host = source.host()?;
    let (snapshot, payload) = storage.files(&owner, &spec.manifest)?;
    let mut model = host
        .load_dense_cell_head(
            &owner,
            spec.clone(),
            source.current.policy_id(),
            snapshot,
            payload,
        )
        .await?;
    let input = batch(&candidate)?;
    let expected = DenseCellHeadPredictionV1 {
        artifact_id: spec.manifest.artifact_id.clone(),
        manifest_digest: codex_hepta_learning_artifacts::validate_artifact_manifest_v2(
            spec.manifest.clone(),
            now(),
        )?
        .manifest_digest,
        request_id: input.request_id().clone(),
        input_digest: input.input_digest(),
        feature_digest: input.feature_digest(),
        candidate_ids: spec.action.candidate_ids,
        output: candidate.head().evaluate(&input)?,
        authority: AuthorityPosture::DENY_ALL,
    };
    assert_eq!(
        host.predict_dense_cell_head(&mut model, &owner, &input)
            .await?,
        expected
    );
    assert_eq!(expected.output.action_logits_q24.as_ref(), &[Q, Q / 4]);
    assert_eq!(owner.registry().snapshot(), expected_registry);
    Ok(())
}

#[tokio::test]
async fn withdrawing_either_original_dataset_closes_the_loaded_consumer() -> TestResult<()> {
    for withdrawn in [
        digest("dense.parent.dataset"),
        digest("dense.update.dataset"),
    ] {
        let mut f = Fixture::new(candidate()?).await?;
        let host = f.source.host()?;
        let (snapshot, payload) = f.storage.files(&f.owner, &f.spec.manifest)?;
        let mut model = host
            .load_dense_cell_head(
                &f.owner,
                f.spec.clone(),
                f.source.current.policy_id(),
                snapshot,
                payload,
            )
            .await?;
        let mut next = f.owner.withdrawal_registry().clone();
        next.append(DatasetWithdrawalNoticeV1 {
            notice_id: id("dense.withdrawal"),
            dataset_digest: withdrawn,
            source_tombstone_digest: digest("dense.source.tombstone"),
            authority_id: id("dense.dataset.authority"),
            credential_chain_digest: digest("dense.fixture.credential"),
            signing_key_digest: digest("dense.fixture.withdrawal-key"),
            authority_epoch: 1,
            issued_at: now(),
        })?;
        // Trusted fixture distribution calls the real owner's monotonic install.
        f.owner.install_withdrawal_frontier(next)?;
        let input = batch(&f.candidate)?;
        assert!(matches!(
            host.predict_dense_cell_head(&mut model, &f.owner, &input)
                .await,
            Err(E::Manifest(ArtifactClosureError::WithdrawnDataset))
        ));
        assert!(matches!(
            host.predict_dense_cell_head(&mut model, &f.owner, &input)
                .await,
            Err(E::Pin(PinnedCandidateLoadError::Unavailable))
        ));
        let (snapshot, payload) = f.storage.files(&f.owner, &f.spec.manifest)?;
        assert!(matches!(
            host.load_dense_cell_head(
                &f.owner,
                f.spec,
                f.source.current.policy_id(),
                snapshot,
                payload
            )
            .await,
            Err(E::Manifest(ArtifactClosureError::WithdrawnDataset))
        ));
    }
    Ok(())
}

#[tokio::test]
async fn changed_and_revoked_replay_permissions_cannot_reuse_cached_numbers() -> TestResult<()> {
    enum Change {
        Revoked,
        Revised,
    }
    for change in [Change::Revoked, Change::Revised] {
        let f = Fixture::new(candidate()?).await?;
        let host = f.source.host()?;
        let (snapshot, payload) = f.storage.files(&f.owner, &f.spec.manifest)?;
        let mut model = host
            .load_dense_cell_head(
                &f.owner,
                f.spec.clone(),
                f.source.current.policy_id(),
                snapshot,
                payload,
            )
            .await?;
        match change {
            Change::Revoked => {
                f.source
                    .store
                    .revoke_shared_experience(&f.source.access, &f.source.current)
                    .await?
            }
            Change::Revised => {
                let mut grant = f.source.grant.clone();
                grant.expires_at_unix_seconds += 1;
                f.source
                    .store
                    .grant_shared_experience(
                        &f.source.access,
                        &grant,
                        f.source.current.policy_revision(),
                    )
                    .await?;
            }
        }
        let input = batch(&f.candidate)?;
        assert!(
            host.predict_dense_cell_head(&mut model, &f.owner, &input)
                .await
                .is_err()
        );
        assert!(matches!(
            host.predict_dense_cell_head(&mut model, &f.owner, &input)
                .await,
            Err(E::Pin(PinnedCandidateLoadError::Unavailable))
        ));
    }
    Ok(())
}

#[tokio::test]
async fn exact_parent_registered_manifest_and_source_interpretation_are_required() -> TestResult<()>
{
    #[derive(Debug)]
    enum Mismatch {
        Parent,
        Generation,
        Dataset,
        Actions,
        Source,
        History,
        RegisteredManifest,
    }
    let f = Fixture::new(candidate()?).await?;
    let host = f.source.host()?;
    let original = f.owner.registry().snapshot();
    for change in [
        Mismatch::Parent,
        Mismatch::Generation,
        Mismatch::Dataset,
        Mismatch::Actions,
        Mismatch::Source,
        Mismatch::History,
        Mismatch::RegisteredManifest,
    ] {
        let mut spec = f.spec.clone();
        match change {
            Mismatch::Parent => {
                spec.parent = head(/*generation*/ 1, vec![1; 20], vec![0, 0, Q / 7, Q / 2])?
            }
            Mismatch::Generation => {
                spec.manifest.generation = codex_hepta_types::Generation::new(3)?
            }
            Mismatch::Dataset => {
                spec.manifest.source_dataset_digests = vec![spec.update_dataset_digest]
            }
            Mismatch::Actions => spec.action.candidate_ids.reverse(),
            Mismatch::Source => {
                spec.action.source_profile_digest = digest("different-source-semantics")
            }
            Mismatch::History => {
                spec.training_use_digest = digest("different-original-training-inputs")
            }
            Mismatch::RegisteredManifest => {
                spec.manifest.training_code_digest = digest("different-unregistered-V2")
            }
        }
        let (snapshot, payload) = f.storage.files(&f.owner, &f.spec.manifest)?;
        assert!(
            host.load_dense_cell_head(
                &f.owner,
                spec,
                f.source.current.policy_id(),
                snapshot,
                payload
            )
            .await
            .is_err(),
            "{change:?}"
        );
        assert_eq!(f.owner.registry().snapshot(), original);
    }
    Ok(())
}

#[tokio::test]
async fn real_registration_does_not_bypass_frozen_readouts_or_no_update() -> TestResult<()> {
    for candidate in [
        head(/*generation*/ 2, vec![0; 20], vec![0, 0, Q / 7, Q / 2])?,
        head(
            /*generation*/ 2,
            candidate()?.head().weights_q24().to_vec(),
            vec![0, 0, Q / 7 + 1, Q / 2],
        )?,
    ] {
        let f = Fixture::new(candidate).await?;
        let host = f.source.host()?;
        let (snapshot, payload) = f.storage.files(&f.owner, &f.spec.manifest)?;
        assert!(matches!(
            host.load_dense_cell_head(
                &f.owner,
                f.spec,
                f.source.current.policy_id(),
                snapshot,
                payload
            )
            .await,
            Err(E::Binding("action-only parameter change"))
        ));
    }
    Ok(())
}

#[tokio::test]
async fn ordinary_publication_cannot_turn_noncanonical_bytes_into_a_dense_head() -> TestResult<()> {
    let source = Source::new().await?;
    let mut storage = Owner::new()?;
    let mut owner = storage.open()?;
    let candidate = candidate()?;
    let mut spec = specification(&source, &candidate)?;
    storage.publish(
        &mut owner,
        spec.parent_manifest.clone(),
        spec.parent.to_bytes()?,
    )?;
    let mut padded = candidate.to_bytes()?;
    padded.push(b' ');
    spec.manifest.bytes_digest = Digest32::of_bytes(&padded);
    spec.manifest.encoded_size_bytes = padded.len() as u64;
    spec.action.artifact_digest = spec.manifest.bytes_digest;
    storage.publish(&mut owner, spec.manifest.clone(), padded)?;
    let host = source.host()?;
    let (snapshot, payload) = storage.files(&owner, &spec.manifest)?;
    assert!(matches!(
        host.load_dense_cell_head(&owner, spec, source.current.policy_id(), snapshot, payload)
            .await,
        Err(E::Codec(CellHeadArtifactError::NonCanonical))
    ));
    Ok(())
}

#[tokio::test]
async fn equal_source_content_under_another_replay_scope_is_not_the_published_use() -> TestResult<()>
{
    let f = Fixture::new(candidate()?).await?;
    let mut grant = f.source.grant.clone();
    grant.purpose = codex_hepta_memory::SharedExperiencePurposeV1::Replay {
        parameter_scope: "dense.other.action-head".into(),
        artifact_consumer: f.source.current.consumer().agent_id().clone(),
    };
    let other = f
        .source
        .store
        .grant_shared_experience(&f.source.access, &grant, /*expected_revision*/ 0)
        .await?;
    assert_eq!(
        other.source_support_digest(),
        f.source.current.source_support_digest()
    );
    assert_ne!(other.policy_id(), f.source.current.policy_id());
    let host = codex_hepta_agentd::AgentdSharedReplayHostV1::new(
        std::sync::Arc::clone(&f.source.store),
        other.consumer().clone(),
        "dense.other.action-head".into(),
        other.consumer().agent_id().clone(),
    )?;
    let (snapshot, payload) = f.storage.files(&f.owner, &f.spec.manifest)?;
    assert!(matches!(
        host.load_dense_cell_head(&f.owner, f.spec, other.policy_id(), snapshot, payload)
            .await,
        Err(E::Binding("parent Replay lineage"))
    ));
    Ok(())
}

#[tokio::test]
async fn signed_parent_without_the_current_replay_use_is_not_inherited_as_permission()
-> TestResult<()> {
    let source = Source::new().await?;
    let mut storage = Owner::new()?;
    let mut owner = storage.open()?;
    let candidate = candidate()?;
    let mut spec = specification(&source, &candidate)?;
    let old_parent = codex_hepta_learning_artifacts::validate_artifact_manifest_v2(
        spec.parent_manifest.clone(),
        now(),
    )?
    .manifest_digest;
    let use_digest =
        codex_hepta_agentd::DenseCellHeadProfileV1::source_use_digest(&source.current)?;
    spec.parent_manifest
        .lineage_digests
        .retain(|digest| *digest != use_digest);
    let new_parent = codex_hepta_learning_artifacts::validate_artifact_manifest_v2(
        spec.parent_manifest.clone(),
        now(),
    )?
    .manifest_digest;
    spec.manifest
        .lineage_digests
        .retain(|digest| *digest != old_parent);
    spec.manifest.lineage_digests.push(new_parent);
    for (manifest, payload) in [
        (spec.parent_manifest.clone(), spec.parent.to_bytes()?),
        (spec.manifest.clone(), candidate.to_bytes()?),
    ] {
        storage.publish(&mut owner, manifest, payload)?;
    }
    let host = source.host()?;
    let (snapshot, payload) = storage.files(&owner, &spec.manifest)?;
    assert!(matches!(
        host.load_dense_cell_head(&owner, spec, source.current.policy_id(), snapshot, payload)
            .await,
        Err(E::Binding("parent Replay lineage"))
    ));
    Ok(())
}

#[tokio::test]
async fn substituted_payload_file_is_rejected_by_the_actual_registry_pin() -> TestResult<()> {
    use std::io::Write;
    let f = Fixture::new(candidate()?).await?;
    let host = f.source.host()?;
    let (snapshot, _original) = f.storage.files(&f.owner, &f.spec.manifest)?;
    let mut substituted = tempfile::tempfile()?;
    let mut bytes = f.candidate.to_bytes()?;
    bytes[0] ^= 1;
    substituted.write_all(&bytes)?;
    let result = host
        .load_dense_cell_head(
            &f.owner,
            f.spec,
            f.source.current.policy_id(),
            snapshot,
            substituted,
        )
        .await;
    assert!(matches!(
        result,
        Err(E::Pin(PinnedCandidateLoadError::Storage(_)))
    ));
    Ok(())
}

#[tokio::test]
async fn real_batch_generation_mismatch_closes_without_reconstructing_capabilities()
-> TestResult<()> {
    let f = Fixture::new(candidate()?).await?;
    let host = f.source.host()?;
    let (snapshot, payload) = f.storage.files(&f.owner, &f.spec.manifest)?;
    let mut model = host
        .load_dense_cell_head(
            &f.owner,
            f.spec.clone(),
            f.source.current.policy_id(),
            snapshot,
            payload,
        )
        .await?;
    let old_batch = batch(&f.spec.parent)?;
    assert!(matches!(
        host.predict_dense_cell_head(&mut model, &f.owner, &old_batch)
            .await,
        Err(E::Evaluation(CellHeadError::GenerationMismatch))
    ));
    let current_batch = batch(&f.candidate)?;
    assert!(matches!(
        host.predict_dense_cell_head(&mut model, &f.owner, &current_batch)
            .await,
        Err(E::Pin(PinnedCandidateLoadError::Unavailable))
    ));
    Ok(())
}

#[tokio::test]
async fn growing_real_signed_registry_prefix_keeps_exact_candidate_usable() -> TestResult<()> {
    let mut f = Fixture::new(candidate()?).await?;
    let host = f.source.host()?;
    let (snapshot, payload) = f.storage.files(&f.owner, &f.spec.manifest)?;
    let mut model = host
        .load_dense_cell_head(
            &f.owner,
            f.spec.clone(),
            f.source.current.policy_id(),
            snapshot,
            payload,
        )
        .await?;
    let input = batch(&f.candidate)?;
    let first = host
        .predict_dense_cell_head(&mut model, &f.owner, &input)
        .await?;
    let unrelated = manifest("unrelated.artifact", &f.spec.parent)?;
    f.storage
        .publish(&mut f.owner, unrelated, f.spec.parent.to_bytes()?)?;
    assert_eq!(
        host.predict_dense_cell_head(&mut model, &f.owner, &input)
            .await?,
        first
    );
    f.owner.begin_shutdown();
    assert!(matches!(
        host.predict_dense_cell_head(&mut model, &f.owner, &input)
            .await,
        Err(E::Binding("artifact owner unavailable"))
    ));
    assert!(matches!(
        host.predict_dense_cell_head(&mut model, &f.owner, &input)
            .await,
        Err(E::Pin(PinnedCandidateLoadError::Unavailable))
    ));
    Ok(())
}
