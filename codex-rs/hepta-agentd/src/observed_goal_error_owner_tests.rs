//! Original CurrentCut + signed Observer + durable ledger + new model lease.
//! Protocol fixtures test ownership; they do not establish real-model quality.

use super::test_realm::Realm;
use super::test_realm::TestResult;
use super::test_realm::digest;
use super::test_realm::id;
use super::*;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;

fn freeze_plan() -> DatasetFreezePlanV2 {
    DatasetFreezePlanV2 {
        snapshot_id: id("observed-risk-training-snapshot"),
        objective_digest: digest("observed-test-objective"),
        inclusion_policy_digest: codex_hepta_types::Digest32::of_bytes(model::RECIPE.as_bytes()),
    }
}

fn attempt(realm: &Realm, name: &str) -> ObservedGoalErrorTrainingAttemptV1 {
    ObservedGoalErrorTrainingAttemptV1 {
        attempt_id: name.into(),
        model_lease_id: format!("{name}-model"),
        directory: realm.root.join(name),
        lease_lifetime_ms: 30_000,
        replay_budget: SharedReplayConsumerBudgetV1 {
            maximum_content_bytes: 4 * 1024 * 1024,
            maximum_elapsed_micros: 10_000_000,
        },
    }
}

async fn dataset(
    realm: &Realm,
    parent: &ObservedGoalErrorModelV1,
    checkpoint: &[u8],
    source: &test_sources::Source,
) -> TestResult<ObservedGoalErrorDatasetV1> {
    let plan = freeze_plan();
    let payload = realm.source.freeze_signing_payload(&plan).await?;
    let signed = realm.sign(LearningEvidenceRoleV1::Evaluator, &payload)?;
    realm
        .source
        .prepare(
            parent,
            checkpoint,
            plan,
            &signed,
            std::slice::from_ref(&source.reference),
        )
        .await
}

#[tokio::test]
async fn observed_goal_source_owned_fit_cold_restores_and_never_refits_an_existing_attempt()
-> TestResult {
    let (checkpoint, parent) = math_tests::original();
    let realm = Realm::new(&parent).await?;
    let source = test_sources::install(&realm, &parent).await?;
    let data = dataset(&realm, &parent, &checkpoint, &source).await?;
    assert_eq!(
        (data.observed_program_count(), data.target_recipe()),
        (1, model::RECIPE)
    );
    let plan = math_tests::plan();
    let output = realm.root.join("original-fit");
    let execution = train_observed_program_goal_error_v1(
        &data,
        &parent,
        &plan,
        &realm.consumer,
        &realm.admin,
        attempt(&realm, "original-fit"),
    )
    .await?;
    execution.result.source_postcheck?;
    let complete = execution.result.outcome?;
    let cold = recover_observed_goal_error_candidate_v1(&output, complete.completion_digest())?;
    assert_eq!(
        (
            cold.model(),
            cold.measurements(),
            cold.parent_digest(),
            cold.dataset_digest()
        ),
        (
            complete.model(),
            complete.measurements(),
            parent.digest()?,
            data.digest()
        )
    );
    assert_eq!(cold.model().generation(), parent.generation() + 1);
    assert_ne!(cold.model().numerical_digest(), parent.numerical_digest());
    let actual_row = math_tests::row(true);
    assert!(
        cold.model().estimate_goal_error(&actual_row.features)?
            > parent.estimate_goal_error(&actual_row.features)?
    );
    let before = realm.admin.frontier()?;
    assert!(
        train_observed_program_goal_error_v1(
            &data,
            &parent,
            &plan,
            &realm.consumer,
            &realm.admin,
            attempt(&realm, "original-fit")
        )
        .await
        .is_err()
    );
    assert_eq!(realm.admin.frontier()?, before);
    // Cold loading this research result cannot renew its actual original lease.
    let binding = realm
        .admin
        .read_lease("original-fit-model")?
        .ok_or("retained model lease absent")?
        .lease
        .binding;
    realm.admin.revoke(
        "original-fit-model",
        /*expected_revision*/ 1,
        digest("post-fit-test-revocation").into_array(),
    )?;
    assert_eq!(
        recover_observed_goal_error_candidate_v1(&output, complete.completion_digest())?.model(),
        cold.model()
    );
    assert!(
        realm
            .admin
            .verifier()
            .verify_use("original-fit-model", /*expected_revision*/ 1, &binding)
            .is_err()
    );
    drop(data);
    realm.close().await?;
    Ok(())
}

#[tokio::test]
async fn observed_goal_actual_ledger_correction_and_memory_revocation_prevent_fit_admission()
-> TestResult {
    for changed in ["correction", "memory-revocation"] {
        let (checkpoint, parent) = math_tests::original();
        let realm = Realm::new(&parent).await?;
        let source = test_sources::install(&realm, &parent).await?;
        let data = dataset(&realm, &parent, &checkpoint, &source).await?;
        if changed == "correction" {
            let mut corrected = source.outcome.clone();
            corrected.record_id = id("observed-test-corrected-outcome");
            corrected.outcome_id = id("observed-test-corrected-result");
            corrected.watermark.correction_predecessor = Some(source.outcome.outcome_id.clone());
            corrected.value = Some(codex_hepta_types::FixedQ32::ONE);
            let signed = realm.sign(
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&corrected),
            )?;
            let now = realm.clock.now_unix_ms()?;
            realm.learning.with_writer(|writer| {
                writer.append_outcome(writer.snapshot()?.head_digest, corrected, &signed, now)
            })??;
        } else {
            realm.admin.revoke(
                "observed-test-memory",
                /*expected_revision*/ 1,
                digest("source-owner-revocation").into_array(),
            )?;
        }
        let output = realm.root.join(changed);
        let result = train_observed_program_goal_error_v1(
            &data,
            &parent,
            &math_tests::plan(),
            &realm.consumer,
            &realm.admin,
            attempt(&realm, changed),
        )
        .await;
        assert!(result.is_err());
        assert!(!output.join("admitted.json").exists());
        assert!(!output.join("candidate.json").exists());
        assert!(
            realm
                .admin
                .read_lease(&format!("{changed}-model"))?
                .is_none()
        );
        drop(data);
        realm.close().await?;
    }
    Ok(())
}

#[tokio::test]
async fn observed_goal_factory_rejects_substituted_parent_and_source_before_a_new_recipe_fit()
-> TestResult {
    let (checkpoint, parent) = math_tests::original();
    let realm = Realm::new(&parent).await?;
    let mut source = test_sources::install(&realm, &parent).await?;
    source.reference.content_digest = digest("substituted-source-index");
    assert!(
        dataset(&realm, &parent, &checkpoint, &source)
            .await
            .is_err()
    );
    let mut changed = checkpoint;
    changed.push(b' ');
    assert!(dataset(&realm, &parent, &changed, &source).await.is_err());
    assert!(realm.admin.read_lease("unissued-model")?.is_none());
    realm.close().await?;
    Ok(())
}
