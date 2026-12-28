//! Real in-process Memory/Replay/Generator/Ledger joins; the Encoder and
//! principals are fixtures. No external teacher or additional task examples.

use super::*;
use crate::ObjectiveDecisionStatisticsErrorV1;
use crate::ObjectiveDecisionStatisticsV1;
use std::assert_eq;

#[tokio::test]
async fn objective_decision_join_statistics_exact_q48_and_owner_canonical_roster() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let witness = source
        .replay
        .encode_semantic_body_for_cells(
            &source.store,
            source.request(),
            &profile,
            &mut fixture_encoder(&profile),
        )
        .await
        .unwrap();
    let mut learning = DecisionFixture::new(witness.objective_digest());
    let event = learning.append(witness.run_id().clone(), id("statistics-decision"));
    let projection = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    let signed = relation(&source, &learning, &projection, event, 0).await;
    let row = witness
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &projection,
            &profile,
            event,
            &signed,
        )
        .await
        .unwrap();
    // The signed request's original [read, abstain] is canonicalized by the
    // actual Ledger. The one-hot target must be column 1, not request slot 0.
    let roster = [id("abstain"), id("read")];
    let statistics = ObjectiveDecisionStatisticsV1::rebuild(
        &source.store,
        &learning.writer,
        &projection,
        profile.digest().unwrap(),
        &[0, 1],
        &roster,
        &[&row],
    )
    .await
    .unwrap();
    // Derive the independent expectation directly from the captured bytes.
    // This explicit fixture Encoder returns the first two byte/256 features.
    let body = &source.observed.record().objective_semantic_bytes;
    let a = i128::from(body[0]) << 16;
    let b = i128::from(body[1]) << 16;
    let q = 1_i128 << 24;
    assert_eq!(
        statistics.gram_q48(),
        &[
            vec![a * a, a * b, a * q],
            vec![a * b, b * b, b * q],
            vec![a * q, b * q, q * q],
        ]
    );
    assert_eq!(
        statistics.cross_q48(),
        &[vec![0, a * q], vec![0, b * q], vec![0, q * q],]
    );
    assert_eq!(statistics.n(), 1);
    assert_eq!(statistics.mask(), &[0, 1]);
    assert_eq!(statistics.roster(), &roster);
    assert_eq!(statistics.profile_digest(), profile.digest().unwrap());
    assert_eq!(statistics.projection_digest(), projection.binding_digest());
    assert_eq!(
        statistics.ledger_binding_digest(),
        projection.ledger_binding_digest()
    );
    assert_eq!(statistics.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(learning.writer.records().unwrap().len(), 1);
    source.finish().await;
}

#[tokio::test]
async fn objective_decision_join_statistics_rejects_same_member_under_a_second_request() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let mut encoder = fixture_encoder(&profile);
    let first = source
        .replay
        .encode_semantic_body_for_cells(&source.store, source.request(), &profile, &mut encoder)
        .await
        .unwrap();
    let mut request = source.request();
    request.request_id = id("statistics-second-request");
    let second = source
        .replay
        .encode_semantic_body_for_cells(&source.store, request, &profile, &mut encoder)
        .await
        .unwrap();
    let mut learning = DecisionFixture::new(first.objective_digest());
    let event = learning.append(first.run_id().clone(), id("statistics-decision"));
    let projection = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    let signed = relation(&source, &learning, &projection, event, 0).await;
    let a = first
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &projection,
            &profile,
            event,
            &signed,
        )
        .await
        .unwrap();
    let b = second
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &projection,
            &profile,
            event,
            &signed,
        )
        .await
        .unwrap();
    let roster = [id("abstain"), id("read")];
    let profile_digest = profile.digest().unwrap();
    assert!(matches!(
        ObjectiveDecisionStatisticsV1::rebuild(
            &source.store,
            &learning.writer,
            &projection,
            profile_digest,
            &[0],
            &roster,
            &[&a, &b],
        )
        .await,
        Err(ObjectiveDecisionStatisticsErrorV1::Binding(
            "duplicate source member"
        ))
    ));
    let first_view = ObjectiveDecisionStatisticsV1::rebuild(
        &source.store,
        &learning.writer,
        &projection,
        profile_digest,
        &[0],
        &roster,
        &[&a],
    )
    .await
    .unwrap();
    let second_view = ObjectiveDecisionStatisticsV1::rebuild(
        &source.store,
        &learning.writer,
        &projection,
        profile_digest,
        &[0],
        &roster,
        &[&b],
    )
    .await
    .unwrap();
    assert_eq!(
        first_view.member_set_digest(),
        second_view.member_set_digest()
    );
    assert_eq!(first_view.gram_q48(), second_view.gram_q48());
    assert_eq!(first_view.cross_q48(), second_view.cross_q48());
    assert_ne!(
        first_view.source_bindings_digest(),
        second_view.source_bindings_digest()
    );
    assert_ne!(first_view.digest(), second_view.digest());
    assert_eq!(learning.writer.records().unwrap().len(), 1);
    source.finish().await;
}

#[tokio::test]
async fn objective_decision_join_statistics_refuses_profile_roster_mask_and_partial_cut() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let witness = source
        .replay
        .encode_semantic_body_for_cells(
            &source.store,
            source.request(),
            &profile,
            &mut fixture_encoder(&profile),
        )
        .await
        .unwrap();
    let mut learning = DecisionFixture::new(witness.objective_digest());
    let event = learning.append(witness.run_id().clone(), id("statistics-decision"));
    let projection = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    let signed = relation(&source, &learning, &projection, event, 0).await;
    let row = witness
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &projection,
            &profile,
            event,
            &signed,
        )
        .await
        .unwrap();
    let roster = [id("abstain"), id("read")];
    let profile_digest = profile.digest().unwrap();
    assert!(matches!(
        ObjectiveDecisionStatisticsV1::rebuild(
            &source.store,
            &learning.writer,
            &projection,
            digest("wrong-profile"),
            &[0],
            &roster,
            &[&row],
        )
        .await,
        Err(ObjectiveDecisionStatisticsErrorV1::Binding(
            "feature profile"
        ))
    ));
    assert!(matches!(
        ObjectiveDecisionStatisticsV1::rebuild(
            &source.store,
            &learning.writer,
            &projection,
            profile_digest,
            &[0],
            &[id("read"), id("abstain")],
            &[&row],
        )
        .await,
        Err(ObjectiveDecisionStatisticsErrorV1::Binding("action roster"))
    ));
    for mask in [vec![1, 0], vec![0, 0], (0..32).collect()] {
        assert!(matches!(
            ObjectiveDecisionStatisticsV1::rebuild(
                &source.store,
                &learning.writer,
                &projection,
                profile_digest,
                &mask,
                &roster,
                &[&row],
            )
            .await,
            Err(ObjectiveDecisionStatisticsErrorV1::Binding(
                "ascending unique feature mask"
            ))
        ));
    }
    assert!(matches!(
        ObjectiveDecisionStatisticsV1::rebuild(
            &source.store,
            &learning.writer,
            &projection,
            profile_digest,
            &[2],
            &roster,
            &[&row],
        )
        .await,
        Err(ObjectiveDecisionStatisticsErrorV1::Binding(
            "feature coordinate"
        ))
    ));
    learning.append(id("other-run"), id("other-statistics-decision"));
    let current = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    let current_signed = relation(&source, &learning, &current, event, 0).await;
    let current_row = witness
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &current,
            &profile,
            event,
            &current_signed,
        )
        .await
        .unwrap();
    assert!(matches!(
        ObjectiveDecisionStatisticsV1::rebuild(
            &source.store,
            &learning.writer,
            &current,
            profile_digest,
            &[0],
            &roster,
            &[&current_row],
        )
        .await,
        Err(ObjectiveDecisionStatisticsErrorV1::Binding(
            "complete Decision coverage"
        ))
    ));
    source.finish().await;
}

#[tokio::test]
async fn objective_decision_join_statistics_rechecks_current_replay_and_witnessed_cut() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let witness = source
        .replay
        .encode_semantic_body_for_cells(
            &source.store,
            source.request(),
            &profile,
            &mut fixture_encoder(&profile),
        )
        .await
        .unwrap();
    let mut learning = DecisionFixture::new(witness.objective_digest());
    let event = learning.append(witness.run_id().clone(), id("statistics-decision"));
    let projection = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    let signed = relation(&source, &learning, &projection, event, 0).await;
    let row = witness
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &projection,
            &profile,
            event,
            &signed,
        )
        .await
        .unwrap();
    let roster = [id("abstain"), id("read")];
    let profile_digest = profile.digest().unwrap();
    source
        .store
        .revoke_shared_experience(&source.access, &source.source)
        .await
        .unwrap();
    assert!(matches!(
        ObjectiveDecisionStatisticsV1::rebuild(
            &source.store,
            &learning.writer,
            &projection,
            profile_digest,
            &[0],
            &roster,
            &[&row],
        )
        .await,
        Err(ObjectiveDecisionStatisticsErrorV1::Source(_))
    ));
    learning.append(id("other-run"), id("other-statistics-decision"));
    assert!(matches!(
        ObjectiveDecisionStatisticsV1::rebuild(
            &source.store,
            &learning.writer,
            &projection,
            profile_digest,
            &[0],
            &roster,
            &[&row],
        )
        .await,
        Err(ObjectiveDecisionStatisticsErrorV1::Ledger(_))
    ));
    source.finish().await;
}
