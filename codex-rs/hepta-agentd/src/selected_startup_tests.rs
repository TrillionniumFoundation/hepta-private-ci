//! Component recovery uses the original real owners and signed fixture inputs.
//! It is not an OS restart or an observed user-task improvement measurement.
use super::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::path::Path;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
use crate as rank_product;
#[path = "../tests/support/native_same_domain_rank_loop_evaluation.rs"]
mod evaluation;
#[path = "../tests/support/native_capture_ranker_evaluation_owner.rs"]
mod evaluation_owners;
#[allow(dead_code)]
#[path = "../tests/support/native_same_domain_rank_loop_wire.rs"]
mod wire;
use wire::Wire;
#[path = "selected_startup_claims_test_support.rs"]
mod claims;
#[path = "selected_startup_model_test_support.rs"]
mod model;
#[path = "selected_startup_publication_test_support.rs"]
mod publication;
#[path = "selected_startup_test_support.rs"]
mod support;

fn id(value: &str) -> StableId {
    evaluation_owners::id(value)
}
fn digest(value: &str) -> Digest32 {
    evaluation_owners::digest(value)
}
fn rejected<T>(result: Result<T, AgentdError>) -> String {
    match result {
        Err(error) => error.to_string(),
        Ok(_) => panic!("invalid original startup accepted"),
    }
}

#[tokio::test]
async fn ordinary_selected_startup_ranks_then_cold_withdrawal_rejects_stale_and_latest_candidate()
-> TestResult {
    use codex_hepta_learning_artifacts::DatasetWithdrawalNoticeV1;
    let fixture = support::Fixture::new().await?;
    // Model generation and Fleet incarnation are separate original domains.
    assert_eq!(fixture.pin.generation.get(), 2);
    assert_eq!(fixture.identity.spawn_generation, 1);
    let (config, activation) = fixture.load(&fixture.selected, "first")??;
    let ranker = config
        .cognitive_ranker()
        .ok_or("actual configured ranker")?;
    let mut items = fixture.items.clone();
    ranker.rank(
        &fixture.identity.agent_id,
        fixture.identity.spawn_generation,
        "kumquat",
        &mut items,
    )?;
    assert_eq!(items[0], fixture.items[1]);
    fixture.assert_read_only_inputs()?;
    drop(config);
    drop(activation);
    assert!(
        ranker
            .rank(
                &fixture.identity.agent_id,
                fixture.identity.spawn_generation,
                "kumquat",
                &mut items
            )
            .is_err()
    );
    drop(ranker);

    let frontier_path = fixture
        .root
        .join("process-artifacts/writer/withdrawal-frontier-v1");
    let first_row = std::fs::read(frontier_path.join("00000000000000000001.frontier"))?;
    let (mut config, activation) = fixture.load(&fixture.selected, "exact-cold")??;
    let ranker = config.cognitive_ranker().ok_or("recovered ranker")?;
    let mut items = fixture.items.clone();
    ranker.rank(
        &fixture.identity.agent_id,
        fixture.identity.spawn_generation,
        "kumquat",
        &mut items,
    )?;
    assert_eq!(items[0], fixture.items[1]);
    assert_eq!(
        std::fs::read(frontier_path.join("00000000000000000001.frontier"))?,
        first_row
    );
    assert_eq!(std::fs::read_dir(&frontier_path)?.count(), 1);
    let mut bootstrap = config
        .take_shared_terminal_process_bootstrap()
        .ok_or("same original bootstrap")?;
    let registry_before = bootstrap.artifacts.registry().snapshot();
    let now = evaluation::clock()?.ledger_unix_millis();
    let mut latest = bootstrap.artifacts.withdrawal_registry().clone();
    latest.append(DatasetWithdrawalNoticeV1 {
        notice_id: id("startup.dataset-withdrawn"),
        dataset_digest: fixture.pin.dataset_digest,
        source_tombstone_digest: digest("startup.original-tombstone"),
        authority_id: id("process.authority"),
        credential_chain_digest: digest("startup.withdrawal-credential"),
        signing_key_digest: digest("startup.withdrawal-notice-key"),
        authority_epoch: 1,
        issued_at: now,
    })?;
    let statement = publication::sign_frontier(
        &latest,
        bootstrap.artifacts.signed_withdrawal_frontier_v1(),
        now,
    )?;
    bootstrap.artifacts.install_signed_withdrawal_frontier_v1(
        latest.clone(),
        statement.clone(),
        now,
    )?;
    assert_eq!(bootstrap.artifacts.registry().snapshot(), registry_before);
    assert!(
        ranker
            .rank(
                &fixture.identity.agent_id,
                fixture.identity.spawn_generation,
                "kumquat",
                &mut items
            )
            .is_err()
    );
    let second_row = std::fs::read(frontier_path.join("00000000000000000002.frontier"))?;
    drop(bootstrap);
    drop(config);
    drop(activation);
    drop(ranker);
    fixture.assert_read_only_inputs()?;

    let stale = rejected(fixture.load(&fixture.selected, "stale-cold")?);
    assert!(stale.contains("WithdrawalFrontierConflict"), "{stale}");
    let (latest_claim, artifact_claim) = fixture.latest_claims(&latest, &statement)?;
    let artifact_path = fixture.root.join("latest-artifact-direct.json");
    let artifact_pin = claims::save(&artifact_path, &artifact_claim)?;
    let restored = crate::load_shared_terminal_artifact_owner_v1(
        &artifact_path,
        artifact_pin,
        &fixture.identity,
    )?;
    assert_eq!(restored.signed_withdrawal_frontier_v1(), Some(&statement));
    assert_eq!(restored.registry().snapshot(), registry_before);
    assert!(
        restored
            .bind_live_dataset_v1(
                fixture.publication.rich.clone(),
                fixture.pin.dataset_digest,
                || Ok(now)
            )
            .is_err()
    );
    drop(restored);
    // Latest signed history restores the owner, not a revoked candidate.
    let _ = rejected(fixture.load(&latest_claim, "latest-cold-revoked")?);
    fixture.assert_read_only_inputs()?;
    assert_eq!(
        std::fs::read(frontier_path.join("00000000000000000001.frontier"))?,
        first_row
    );
    assert_eq!(
        std::fs::read(frontier_path.join("00000000000000000002.frontier"))?,
        second_row
    );
    assert_eq!(std::fs::read_dir(frontier_path)?.count(), 2);
    Ok(())
}

#[tokio::test]
async fn selected_startup_rejects_wrong_pin_unknown_field_and_oversized_claims_before_owners()
-> TestResult {
    let fixture = support::Fixture::new().await?;
    let (path, _) = fixture.descriptor(&fixture.selected, "wrong-pin")?;
    let _ = rejected(load_selected_shared_terminal_process_v2(
        &path,
        digest("wrong-bytes"),
        fixture.config()?,
    ));
    let mut extra = fixture.selected.clone();
    extra["unregistered_owner"] = json!(true);
    let _ = rejected(fixture.load(&extra, "unknown-field")?);
    let oversized = vec![b' '; json::MAX_DESCRIPTOR + 1];
    let oversized_path = fixture.root.join("oversized.json");
    std::fs::write(&oversized_path, &oversized)?;
    let _ = rejected(load_selected_shared_terminal_process_v2(
        &oversized_path,
        Digest32::of_bytes(&oversized),
        fixture.config()?,
    ));
    assert!(
        !fixture
            .root
            .join("process-artifacts/writer/withdrawal-frontier-v1")
            .exists()
    );
    fixture.assert_read_only_inputs()?;
    Ok(())
}

#[tokio::test]
async fn selected_startup_requires_original_holdout_signature_dataset_and_current_fleet()
-> TestResult {
    use codex_hepta_fleet::AgentLifecycle;
    let fixture = support::Fixture::new().await?;
    for (index, pointer) in [
        "/evaluation/selector/signature/0",
        "/withdrawal_frontier/signature/0",
    ]
    .into_iter()
    .enumerate()
    {
        let mut bad = fixture.selected.clone();
        let byte = bad.pointer_mut(pointer).ok_or("original signature byte")?;
        *byte = json!(byte.as_u64().ok_or("signature integer")? ^ 1);
        let _ = rejected(fixture.load(&bad, &format!("bad-signature-{index}"))?);
    }
    let mut missing_holdout = fixture.selected.clone();
    missing_holdout["holdout"]["confirmed_sequence"] = json!(0);
    let _ = rejected(fixture.load(&missing_holdout, "unconfirmed-holdout")?);
    let mut mismatched = fixture.selected.clone();
    mismatched["evaluation"]["dataset"]["snapshot"]["dataset_digest"] =
        json!(digest("another-dataset").to_string());
    let _ = rejected(fixture.load(&mismatched, "mismatched-native-dataset")?);
    let mut wrong_units = fixture.selected.clone();
    // This is the original signed native millisecond field, not a replacement
    // microsecond time supplied to the verifier. Its mutation must invalidate it.
    let native_time = wrong_units
        .pointer_mut("/evaluation/dataset/producer/authenticated_at")
        .ok_or("original native timestamp")?;
    *native_time = json!(
        native_time
            .as_u64()
            .ok_or("native integer")?
            .checked_mul(1_000)
            .ok_or("native overflow")?
    );
    let _ = rejected(fixture.load(&wrong_units, "wrong-signed-time-unit")?);
    fixture.assert_read_only_inputs()?;
    assert!(
        !fixture
            .root
            .join("process-artifacts/writer/withdrawal-frontier-v1")
            .exists()
    );
    let config = fixture.config()?;
    fixture.registry.compare_and_transition(
        &fixture.identity.agent_id,
        fixture.identity.spawn_generation,
        AgentLifecycle::Running,
    )?;
    let (path, pin) = fixture.descriptor(&fixture.selected, "late-fleet-change")?;
    let _ = rejected(load_selected_shared_terminal_process_v2(&path, pin, config));
    fixture.assert_read_only_inputs()?;
    Ok(())
}
