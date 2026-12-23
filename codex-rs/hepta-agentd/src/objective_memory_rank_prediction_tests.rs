//! Actual SQLite/source/model-owner regressions. Model targets and signed
//! registry trust remain explicitly named qualification fixtures.

use codex_hepta_bellman_operator::predict_tabular_operator;
use codex_hepta_contracts::AgentId;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

use crate::CognitiveContextItem;
use crate::ObjectiveMemoryCandidatesV1;
use crate::cognitive_action_id;
use crate::cognitive_sensor_id;

use super::*;

#[path = "objective_memory_rank_prediction_fixture.rs"]
mod fixture;
use fixture::RankFixture;

fn items(found: &ObjectiveMemoryCandidatesV1) -> Vec<CognitiveContextItem> {
    found
        .candidates
        .iter()
        .map(|item| CognitiveContextItem {
            memory_id: item.memory_id.clone(),
            revision: item.revision,
            content: item.content.clone(),
            content_sha256: item.content_sha256.clone(),
        })
        .collect()
}

async fn ranked_probe() -> (InputFixture, RankFixture, AgentdOwnedMemoryCandidatesV1) {
    let (test, source, _) = start_probe().await;
    seed_memory_value(&test, "second-ranked-lemon", "lemon second actual memory").await;
    let baseline = source
        .read_candidates("lemon", /*limit*/ 4)
        .await
        .expect("actual two-row read");
    assert_eq!(baseline.observation().candidates.len(), 2);
    let model = RankFixture::new(
        test._fixture.state.identity().agent_id.clone(),
        &items(baseline.observation()),
        &[-(2_i64 << 32), 3_i64 << 32],
    );
    assert!(
        test._fixture
            .state
            .cognitive_ranker
            .set(Arc::clone(&model.ranker))
            .is_ok()
    );
    let found = source
        .read_candidates("lemon", /*limit*/ 4)
        .await
        .expect("original ranked read");
    assert!(found.observation().selected_rank_policy_applied);
    (test, model, found)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn owned_memory_predictions_keep_full_values_model_pin_and_distinct_real_receipts() {
    let (test, model, found) = ranked_probe().await;
    let original = found.observation().clone();
    let before = cut_digest(&test).await;
    let rankings = model.ranker.metrics().rankings_applied;
    tokio::time::timeout(std::time::Duration::from_secs(3), async {
        while i64::try_from(now_ms().expect("actual clock") / 1_000).expect("seconds")
            <= original.observed_at_unix_seconds
        {
            tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("real clock advances within the unchanged signed deadline");
    let values = found
        .observe_rank_predictions()
        .await
        .expect("actual fresh predictions");
    assert_eq!(values.original_observation(), &original);
    assert_eq!(found.observation(), &original);
    assert_eq!(values.model_pin(), &model.pin);
    assert_eq!(values.authority(), AuthorityPosture::DENY_ALL);
    let current = values.current_observation();
    assert!(current.observed_at_unix_seconds > original.observed_at_unix_seconds);
    assert_eq!(current.candidates, original.candidates);
    assert_eq!(current.input, original.input);
    assert_eq!(current.memory_cut_digest, original.memory_cut_digest);
    assert_eq!(
        current.memory_snapshot_digest,
        original.memory_snapshot_digest
    );
    assert_eq!(
        current.memory_read_receipt_digest,
        original.memory_read_receipt_digest
    );
    assert_ne!(
        current.generator_observation_digest,
        original.generator_observation_digest
    );
    assert_ne!(
        current.candidate_receipt_digest,
        original.candidate_receipt_digest
    );
    assert_eq!(
        current.candidate_receipt_digest,
        current
            .recompute_candidate_receipt()
            .expect("actual receipt")
    );
    let sensor = cognitive_sensor_id("lemon").expect("query encoder");
    let expected: Vec<_> = items(&original)
        .iter()
        .map(|item| {
            predict_tabular_operator(
                &model.model,
                &sensor,
                &cognitive_action_id(item).expect("action encoder"),
            )
            .expect("original typed Bellman prediction")
        })
        .collect();
    assert_eq!(values.predictions(), expected.as_slice());
    assert_eq!(
        values
            .predictions()
            .iter()
            .map(|value| value.value)
            .collect::<Vec<_>>(),
        vec![
            FixedQ32::from_raw(3_i64 << 32),
            FixedQ32::from_raw(-(2_i64 << 32))
        ]
    );
    for prediction in values.predictions() {
        assert!(prediction.learned);
        assert!(prediction.synthetic);
        assert_eq!(prediction.authority, AuthorityPosture::DENY_ALL);
    }
    // Only the actual full reread increments the ranking count; observing
    // predictions does not pretend to perform another ranking or reorder rows.
    assert_eq!(model.ranker.metrics().rankings_applied, rankings + 1);
    assert_eq!(cut_digest(&test).await, before);
    assert!(
        test.client
            .run_status(test.request.body.run_id.clone())
            .await
            .expect("actual runtime")
            .is_none()
    );
    assert!(
        test._fixture
            .state
            .cognitive_retrieval_learning
            .get()
            .is_none()
    );
    test.stop().await;
    assert!(found.observe_rank_predictions().await.is_err());
    assert_eq!(values.original_observation(), &original);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn owned_memory_predictions_cannot_rescore_a_subset_of_an_abstained_group() {
    let (test, source, unranked) = start_probe().await;
    assert!(unranked.observe_rank_predictions().await.is_err());
    seed_memory_value(
        &test,
        "unsupported-ranked-lemon",
        "lemon unsupported actual memory",
    )
    .await;
    let baseline = source
        .read_candidates("lemon", /*limit*/ 1)
        .await
        .expect("one returned row from complete generator");
    assert_eq!(baseline.observation().candidates.len(), 1);
    assert!(baseline.observation().observed_candidates > 1);
    let model = RankFixture::new(
        test._fixture.state.identity().agent_id.clone(),
        &items(baseline.observation()),
        &[7],
    );
    assert!(
        test._fixture
            .state
            .cognitive_ranker
            .set(Arc::clone(&model.ranker))
            .is_ok()
    );
    let found = source
        .read_candidates("lemon", /*limit*/ 1)
        .await
        .expect("unchanged whole-group abstention");
    assert_eq!(
        found.observation().candidates,
        baseline.observation().candidates
    );
    assert!(!found.observation().selected_rank_policy_applied);
    assert!(
        model
            .ranker
            .observe_predictions(
                &test._fixture.state.identity().agent_id,
                /*body_generation*/ 1,
                "lemon",
                &items(found.observation()),
            )
            .expect("selected cell itself exists")
            .is_some()
    );
    assert!(found.observe_rank_predictions().await.is_err());
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn owned_memory_predictions_reject_actual_payload_and_publication_changes() {
    for fault in ["memory", "publication"] {
        let (test, _model, found) = ranked_probe().await;
        if fault == "memory" {
            seed_memory_value(&test, "third-ranked-lemon", "lemon new owner candidate").await;
        } else {
            let owner = Arc::clone(&test.owner);
            let run_id = id(&test.request.body.run_id);
            *test
                ._fixture
                .state
                .objective_candidates_after_observation
                .lock()
                .expect("actual read boundary") = Some(Box::new(move || {
                owner.take(&run_id).expect("withdraw original publication");
            }));
        }
        let before = cut_digest(&test).await;
        assert!(found.observe_rank_predictions().await.is_err(), "{fault}");
        assert_eq!(cut_digest(&test).await, before);
        assert!(
            test.client
                .run_status(test.request.body.run_id.clone())
                .await
                .expect("actual runtime")
                .is_none()
        );
        test.stop().await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn owned_memory_predictions_recheck_model_current_after_the_prediction_worker() {
    let (test, model, found) = ranked_probe().await;
    let current = Arc::clone(&model.current);
    let prior = current.0.lock().expect("current fixture").clone();
    *test
        ._fixture
        .state
        .objective_candidates_after_observation
        .lock()
        .expect("actual read boundary") = Some(Box::new(move || {
        *current
            .0
            .lock()
            .expect("withdraw CURRENT after model prediction") = None;
    }));
    assert!(found.observe_rank_predictions().await.is_err());
    *model.current.0.lock().expect("restore historical witness") = prior;
    assert!(found.observe_rank_predictions().await.is_err());
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn owned_memory_predictions_keep_original_identity_bounds_and_revocation_checks() {
    let (test, mut model, found) = ranked_probe().await;
    let owner = &test._fixture.state.identity().agent_id;
    let original = items(found.observation());
    let foreign = AgentId::parse("00000000-0000-4000-8000-000000000120").expect("foreign owner");
    assert_ne!(owner, &foreign);
    assert!(
        model
            .ranker
            .observe_predictions(&foreign, /*body_generation*/ 1, "lemon", &original)
            .is_err()
    );
    assert!(
        model
            .ranker
            .observe_predictions(owner, /*wrong_generation*/ 2, "lemon", &original)
            .is_err()
    );
    assert!(
        model
            .ranker
            .observe_predictions(owner, /*body_generation*/ 1, "", &original)
            .is_err()
    );
    assert!(
        model
            .ranker
            .observe_predictions(
                owner,
                /*body_generation*/ 1,
                &"q".repeat(2049),
                &original
            )
            .is_err()
    );
    assert!(
        model
            .ranker
            .observe_predictions(owner, /*body_generation*/ 1, "lemon", &[])
            .is_err()
    );
    assert!(
        model
            .ranker
            .observe_predictions(
                owner,
                /*body_generation*/ 1,
                "lemon",
                &vec![original[0].clone(); 1025]
            )
            .is_err()
    );
    let mut changed = original.clone();
    changed[1].revision += 1;
    assert!(
        model
            .ranker
            .observe_predictions(owner, /*body_generation*/ 1, "lemon", &changed)
            .expect("unsupported entire group")
            .is_none()
    );
    assert!(
        model
            .ranker
            .observe_predictions(owner, /*body_generation*/ 1, "unseen", &original)
            .expect("unsupported query")
            .is_none()
    );
    assert!(found.observe_rank_predictions().await.is_ok());
    let prior = model.current.0.lock().expect("current fixture").clone();
    model.revoke();
    assert!(found.observe_rank_predictions().await.is_err());
    *model
        .current
        .0
        .lock()
        .expect("restore revoked historical witness") = prior;
    assert!(found.observe_rank_predictions().await.is_err());
    test.stop().await;
}

#[path = "objective_memory_physical_tests.rs"]
mod physical_inputs;
