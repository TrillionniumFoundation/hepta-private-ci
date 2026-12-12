//! The source is a real signed fixture publication; the teacher and Encoder are
//! explicit fixtures. This qualifies joining semantics, not user-model utility.

use super::*;
use crate::ObjectiveEpisodeFeatureErrorV1;
use std::assert_eq;

#[path = "objective_input_episode_test_support.rs"]
mod support;
use support::EpisodeFixture;

#[tokio::test]
async fn objective_semantic_episode_join_preserves_unknown_labels_and_exact_teacher_propensity() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let mut encoder = fixture_encoder(&profile);
    let witness = source
        .replay
        .encode_semantic_body_for_cells(&source.store, source.request(), &profile, &mut encoder)
        .await
        .unwrap();
    let mut learning = EpisodeFixture::new(witness.objective_digest());
    let selected = learning.append(witness.run_id().clone(), id("joined-decision"));
    let projection = learning.project();
    let bindings = learning.relations(&source.source, &projection, 0);
    let joined = witness
        .join_learning_episode(
            &source.store,
            &learning.writer,
            &projection,
            &profile,
            selected,
            &bindings,
        )
        .await
        .unwrap();
    assert_eq!(joined.episode().decision_event_digest(), selected);
    assert_eq!(
        joined
            .episode()
            .teacher_decision()
            .selected_propensity
            .raw(),
        17
    );
    assert_eq!(joined.episode().current_outcome(), None);
    assert_eq!(joined.episode().terminal_value(), None);
    assert_eq!(joined.features().feature_digest(), witness.feature_digest());
    assert_eq!(joined.authority(), AuthorityPosture::DENY_ALL);
    assert!(!joined.binding_digest().is_zero());
    assert!(!joined.source_relation_digest().is_zero());
    let other_generator = learning.relations(&source.source, &projection, 3);
    assert!(matches!(
        witness
            .join_learning_episode(
                &source.store,
                &learning.writer,
                &projection,
                &profile,
                selected,
                &other_generator
            )
            .await,
        Err(ObjectiveEpisodeFeatureErrorV1::Relation(
            crate::DecisionReplayBindingErrorV1::Binding("original Generator identity")
        ))
    ));
    assert!(
        witness
            .join_learning_episode(
                &source.store,
                &learning.writer,
                &projection,
                &profile,
                selected,
                &[]
            )
            .await
            .is_err()
    );
    source.finish().await;
}

#[tokio::test]
async fn objective_semantic_episode_join_refuses_attested_wrong_run_or_objective() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let mut encoder = fixture_encoder(&profile);
    let witness = source
        .replay
        .encode_semantic_body_for_cells(&source.store, source.request(), &profile, &mut encoder)
        .await
        .unwrap();
    for (objective, run, expected) in [
        (
            witness.objective_digest(),
            id("different-run"),
            "captured run Episode",
        ),
        (
            digest("different-objective"),
            witness.run_id().clone(),
            "captured objective",
        ),
    ] {
        let mut learning = EpisodeFixture::new(objective);
        let selected = learning.append(run, id("joined-decision"));
        let projection = learning.project();
        let bindings = learning.relations(&source.source, &projection, 0);
        let result = witness
            .join_learning_episode(
                &source.store,
                &learning.writer,
                &projection,
                &profile,
                selected,
                &bindings,
            )
            .await;
        assert!(
            matches!(result, Err(ObjectiveEpisodeFeatureErrorV1::Binding(message)) if message == expected)
        );
    }
    source.finish().await;
}

#[tokio::test]
async fn objective_semantic_episode_join_revalidates_ledger_cut_and_current_replay() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let mut encoder = fixture_encoder(&profile);
    let witness = source
        .replay
        .encode_semantic_body_for_cells(&source.store, source.request(), &profile, &mut encoder)
        .await
        .unwrap();
    let mut learning = EpisodeFixture::new(witness.objective_digest());
    let selected = learning.append(witness.run_id().clone(), id("joined-decision"));
    let old = learning.project();
    let old_bindings = learning.relations(&source.source, &old, 0);
    learning.append(id("unrelated-run"), id("later-decision"));
    assert!(matches!(
        witness
            .join_learning_episode(
                &source.store,
                &learning.writer,
                &old,
                &profile,
                selected,
                &old_bindings
            )
            .await,
        Err(ObjectiveEpisodeFeatureErrorV1::Ledger(_))
    ));
    let current = learning.project();
    let bindings = learning.relations(&source.source, &current, 0);
    assert!(
        witness
            .join_learning_episode(
                &source.store,
                &learning.writer,
                &current,
                &profile,
                selected,
                &bindings
            )
            .await
            .is_ok()
    );
    source
        .store
        .revoke_shared_experience(&source.access, &source.source)
        .await
        .unwrap();
    assert!(matches!(
        witness
            .join_learning_episode(
                &source.store,
                &learning.writer,
                &current,
                &profile,
                selected,
                &bindings
            )
            .await,
        Err(ObjectiveEpisodeFeatureErrorV1::Feature(_))
    ));
    source.finish().await;
}

#[tokio::test]
async fn objective_semantic_episode_join_selects_exact_decision_in_dataset() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let mut encoder = fixture_encoder(&profile);
    let witness = source
        .replay
        .encode_semantic_body_for_cells(&source.store, source.request(), &profile, &mut encoder)
        .await
        .unwrap();
    let mut learning = EpisodeFixture::new(witness.objective_digest());
    let other = learning.append(id("different-run"), id("different-run-decision"));
    let selected = learning.append(witness.run_id().clone(), id("joined-decision"));
    let projection = learning.project();
    let bindings = learning.relations(&source.source, &projection, 0);
    assert_eq!(projection.episodes().len(), 3);
    let joined = witness
        .join_learning_episode(
            &source.store,
            &learning.writer,
            &projection,
            &profile,
            selected,
            &bindings,
        )
        .await
        .unwrap();
    assert_eq!(joined.episode().decision_event_digest(), selected);
    assert!(matches!(
        witness
            .join_learning_episode(
                &source.store,
                &learning.writer,
                &projection,
                &profile,
                other,
                &bindings
            )
            .await,
        Err(ObjectiveEpisodeFeatureErrorV1::Binding(
            "captured run Episode"
        ))
    ));
    assert!(matches!(
        witness
            .join_learning_episode(
                &source.store,
                &learning.writer,
                &projection,
                &profile,
                digest("absent-decision"),
                &bindings
            )
            .await,
        Err(ObjectiveEpisodeFeatureErrorV1::Binding(
            "exact Decision event"
        ))
    ));
    source.finish().await;
}
