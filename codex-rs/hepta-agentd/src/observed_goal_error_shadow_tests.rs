//! Artificial vectors and outcomes exercise real source, Artifact, selector and
//! activation owners. These tests grant no model-quality or execution status.

use super::artifact_tests_support::Publisher;
use super::artifact_tests_support::files;
use super::test_realm::Realm;
use super::test_realm::TestResult;
use super::test_realm::digest;
use super::test_realm::id;
use super::*;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::sync::Arc;
use std::sync::Mutex;

fn declared_fixture() -> TestResult<(Vec<u8>, ObservedGoalErrorModelV1)> {
    let (bytes, original) = math_tests::original();
    let mut value: serde_json::Value = serde_json::from_slice(&bytes)?;
    value["source_plan_sha256"] =
        serde_json::json!(digest("artificial external source plan").to_string());
    value["heads"][0]["training_data_sha256"] =
        serde_json::json!(digest("artificial external training data").to_string());
    value["heads"][0]["adapter_sha256"] =
        serde_json::json!(digest("artificial external adapter").to_string());
    let bytes = serde_json::to_vec(&value)?;
    let parent = ObservedGoalErrorModelV1::from_frozen_readout(
        &bytes,
        Digest32::of_bytes(&bytes),
        original.original_readout()?,
    )?;
    Ok((bytes, parent))
}

#[tokio::test]
async fn original_owner_shadow_requires_exact_lineage_selector_activation_and_current_sources()
-> TestResult {
    original_owner_shadow_refusal("activation").await
}

#[tokio::test]
async fn original_owner_shadow_replay_withdrawal_preserves_history_and_closes_use() -> TestResult {
    original_owner_shadow_refusal("replay").await
}

#[tokio::test]
async fn original_owner_shadow_inherited_dataset_withdrawal_closes_use() -> TestResult {
    original_owner_shadow_refusal("inherited-dataset").await
}

// Each refusal owns a fresh, complete independent realm. Give each existing
// case its own unchanged 60-second harness and diagnostic result instead of
// accumulating three disk-heavy lifecycles into one opaque timeout. All three
// fits/assertions and every original authority/source deadline remain intact.
async fn original_owner_shadow_refusal(refusal:&str) -> TestResult {
    let started=std::time::Instant::now();
    {
        let (checkpoint, parent) = declared_fixture()?;
        let realm = Realm::new(&parent).await?;
        let installed = test_sources::install(&realm, &parent).await?;
        let freeze = DatasetFreezePlanV2 {
            snapshot_id: id("shadow-protocol-snapshot"),
            objective_digest: digest("observed-test-objective"),
            inclusion_policy_digest: Digest32::of_bytes(model::RECIPE.as_bytes()),
        };
        let signed = realm.sign(
            LearningEvidenceRoleV1::Evaluator,
            &realm.source.freeze_signing_payload(&freeze).await?,
        )?;
        let data = Arc::new(
            realm
                .source
                .prepare(
                    &parent,
                    &checkpoint,
                    freeze,
                    &signed,
                    &[installed.reference],
                )
                .await?,
        );
        let directory = realm.root.join("fit");
        let execution = train_observed_program_goal_error_v1(
            &data,
            &parent,
            &math_tests::plan(),
            &realm.consumer,
            &realm.admin,
            ObservedGoalErrorTrainingAttemptV1 {
                attempt_id: "shadow-protocol-fit".into(),
                model_lease_id: "shadow-protocol-model".into(),
                directory: directory.clone(),
                lease_lifetime_ms: 30_000,
                replay_budget: shadow_live_setup::budget(),
            },
        )
        .await?;
        execution.result.source_postcheck?;
        let candidate = execution.result.outcome?;
        let reopened = Arc::new(
            realm
                .source
                .reopen_dataset(
                    &parent,
                    &checkpoint,
                    data.recovery_descriptor(),
                    data.digest(),
                )
                .await?,
        );
        let source = Arc::new(
            ObservedGoalErrorReplayV1::open_original(
                reopened,
                realm.consumer.clone(),
                &std::fs::read(directory.join("preview.json"))?,
                shadow_live_setup::budget(),
            )
            .await?,
        );
        let now = realm.clock.now_unix_ms()? / 1000;
        let publisher = Publisher::new(&realm.root.join("artifact-owner"), now)?;
        let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
        let mut pins = shadow_live_setup::pins(
            b"artificial protocol runtime",
            b"artificial device declaration",
        );
        let parent_manifest = observed_goal_error_imported_parent_manifest_v1(
            &parent,
            &checkpoint,
            &pins,
            now,
            now + 300,
        )?;
        let imported_dataset = parent_manifest.source_dataset_digests[0];
        let request = publisher.request(
            &owner,
            "protocol-parent-import",
            parent_manifest.clone(),
            observed_goal_error_artifact_bytes_v1(&parent)?,
            now,
        )?;
        owner.publish(request)?;
        pins.predecessor_closure = vec![validate_artifact_manifest_v2(parent_manifest, now)?];
        let mut omitted = pins.clone();
        omitted.predecessor_closure.clear();
        assert!(
            ObservedGoalErrorPublicationV1::read_completed(
                directory.clone(),
                candidate.completion_digest(),
                source.clone(),
                omitted
            )
            .await
            .is_err()
        );
        let publication = ObservedGoalErrorPublicationV1::read_completed(
            directory,
            candidate.completion_digest(),
            source.clone(),
            pins,
        )
        .await?;
        let manifest = publication.manifest(now, now + 300)?;
        assert!(manifest.source_dataset_digests.contains(&imported_dataset));
        assert!(manifest.source_dataset_digests.contains(&data.digest()));
        let request = publisher.request(
            &owner,
            "protocol-candidate",
            manifest.clone(),
            publication.payload().to_vec(),
            now,
        )?;
        publication.publish(&mut owner, request).await?;
        let now = realm.clock.now_unix_ms()? / 1000;
        let public =
            publisher.seal_selection(&owner, now, &realm.root.join("artifact-public.json"))?;
        let cfg = public.config(&realm.root.join("artifact-owner"), now)?;
        let selector = public.verifier(&cfg)?;
        let selection = public.selection(&cfg, &owner, now)?;
        let current = owner.current_registry_view(now)?;
        let verified = selector.verify(&selection, &current, now)?;
        let mut substituted = selection.clone();
        substituted.signature[0] ^= 1;
        assert!(selector.verify(&substituted, &current, now).is_err());
        let identity = daemon_tests::identity(&realm.root, realm.access.agent_id())?;
        let binding = observed_goal_error_shadow_binding_v1(
            &identity,
            &publication,
            verified.selection_digest(),
        )?;
        let issued = realm.clock.now_unix_ms()?;
        realm.admin.put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: "protocol-research-activation".into(),
                authority_epoch: 1,
                revision: 1,
                binding: binding.clone(),
                issued_at_unix_ms: issued,
                expires_at_unix_ms: issued + 60_000,
            },
            0,
        )?;
        let manifest = validate_artifact_manifest_v2(manifest, now)?;
        let (snapshot, payload) = files(&cfg.root, &owner, &manifest, now)?;
        let owner = Arc::new(Mutex::new(owner));
        let mut shadow = ObservedGoalErrorShadowV1::load(
            identity.clone(),
            publication,
            manifest,
            owner.clone(),
            snapshot,
            payload,
            selector,
            selection,
            ObservedGoalErrorShadowAuthorityV1 {
                verifier: realm.admin.verifier(),
                lease_id: "protocol-research-activation".into(),
                revision: 1,
            },
        )
        .await?;
        assert_eq!(
            (shadow.authority(), shadow.candidate_adopted()),
            (AuthorityPosture::DENY_ALL, false)
        );
        shadow
            .preflight(&identity, digest("registered-new-task"))
            .await?;
        // Completed fitting and research use have distinct original leases.
        // Revoking fit cannot renew it, nor does it forge an execution grant.
        realm.admin.revoke(
            "shadow-protocol-model",
            1,
            digest("fit finished and revoked").into_array(),
        )?;
        shadow
            .preflight(&identity, digest("registered-new-task"))
            .await?;
        match refusal {
            "activation" => {
                realm.admin.revoke(
                    "protocol-research-activation",
                    1,
                    digest("research use revoked").into_array(),
                )?;
            }
            "replay" => {
                realm
                    .memory
                    .revoke_shared_experience(&realm.access, &source.uses[0])
                    .await?;
            }
            "inherited-dataset" => {
                let mut original = owner.lock().map_err(|_| "owner poisoned")?;
                let mut withdrawal = original.withdrawal_registry().clone();
                // The lower owner API delegates notice authentication to its
                // host. This explicit fixture tests propagation, not enrollment.
                withdrawal.append(DatasetWithdrawalNoticeV1 {
                    notice_id: id("protocol-inherited-source-withdrawal"),
                    dataset_digest: imported_dataset,
                    source_tombstone_digest: digest("artificial authorized source tombstone"),
                    authority_id: id("protocol-withdrawal-owner"),
                    credential_chain_digest: digest("artificial withdrawal credential"),
                    signing_key_digest: digest("artificial withdrawal key"),
                    authority_epoch: 1,
                    issued_at: realm.clock.now_unix_ms()? / 1000,
                })?;
                original.install_withdrawal_frontier(withdrawal)?;
            }
            _ => unreachable!(),
        }
        // Activation revocation closes future numerical use, not historical
        // data. Current Memory or inherited dataset withdrawal still closes it.
        let historical = shadow
            .require_recorded_source_current(&identity, digest("registered-new-task"))
            .await;
        assert_eq!(historical.is_ok(), refusal == "activation");
        assert!(
            shadow
                .preflight(&identity, digest("registered-new-task"))
                .await
                .is_err(),
            "{refusal}"
        );
        assert!(
            shadow
                .preflight(&identity, digest("registered-new-task"))
                .await
                .unwrap_err()
                .to_string()
                .contains("closed")
        );
        // Historical exact bytes remain recoverable; current use is refused.
        assert_eq!(
            recover_observed_goal_error_candidate_v1(
                &realm.root.join("fit"),
                candidate.completion_digest()
            )?
            .model(),
            candidate.model()
        );
        drop(shadow);
        drop(owner);
        drop(source);
        drop(data);
        realm.close().await?;
        eprintln!("original shadow refusal {refusal} completed in {:?}",started.elapsed());
    }
    Ok(())
}
