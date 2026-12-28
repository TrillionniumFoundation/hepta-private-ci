//! Real Cell evaluation over the fixture's declared and released cohorts.

use codex_hepta_intelligence_eval::ProductEvaluationError;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use super::CellEvaluationErrorV1;
use super::support::Costs;
use super::support::Fixture;
use super::support::checked;
use super::support::id;

#[test]
fn declared_final_cohort_runs_both_existing_fixture_sizes() {
    for clusters in [128, 8192] {
        let mut fixture = Fixture::with_clusters(Costs::Complete, clusters);
        let plan = checked(fixture.freeze());
        let before = fixture.holdout_bytes();

        let receipt = checked(fixture.run(&plan));

        assert_eq!(receipt.plan(), &plan);
        assert_eq!((fixture.provider.calls, fixture.provider.releases), (1, 1));
        assert_ne!(fixture.holdout_bytes(), before);
    }
}

#[test]
fn changed_released_lineage_is_rejected_without_reusing_consumption() {
    #[derive(Clone, Copy, Debug)]
    enum Mutation {
        TrainingPrincipal,
        TrainingEpisode,
        TrainingWindow,
        HoldoutPrincipal,
        HoldoutEpisode,
        HoldoutWindow,
    }

    for mutation in [
        Mutation::TrainingPrincipal,
        Mutation::TrainingEpisode,
        Mutation::TrainingWindow,
        Mutation::HoldoutPrincipal,
        Mutation::HoldoutEpisode,
        Mutation::HoldoutWindow,
    ] {
        let mut fixture = Fixture::new(Costs::Complete);
        let plan = checked(fixture.freeze());
        let before = fixture.holdout_bytes();
        let original_inputs = fixture.provider.inputs.clone();
        let inputs = fixture.provider.inputs.as_mut().expect("fixture inputs");
        let changed = id("changed-cohort-member");
        match mutation {
            Mutation::TrainingPrincipal => inputs.training[0].principal_lineage = changed,
            Mutation::TrainingEpisode => inputs.training[0].episode_lineage = changed,
            Mutation::TrainingWindow => inputs.training[0].window_id = changed,
            Mutation::HoldoutPrincipal => inputs.targets[0].principal_lineage = changed,
            Mutation::HoldoutEpisode => inputs.targets[0].episode_lineage = changed,
            Mutation::HoldoutWindow => inputs.targets[0].window_id = changed,
        }
        let expected = match mutation {
            Mutation::HoldoutWindow => "released holdout cohort",
            Mutation::TrainingPrincipal
            | Mutation::TrainingEpisode
            | Mutation::TrainingWindow
            | Mutation::HoldoutPrincipal
            | Mutation::HoldoutEpisode => "frozen final holdout cohort",
        };

        assert!(
            matches!(
                fixture.run(&plan),
                Err(CellEvaluationErrorV1::Product(ProductEvaluationError::Binding(message)))
                    if message == expected
            ),
            "{mutation:?}"
        );
        assert_eq!((fixture.provider.calls, fixture.provider.releases), (1, 1));
        let consumed = fixture.holdout_bytes();
        assert_ne!(consumed, before);

        fixture.provider.inputs = original_inputs;
        assert!(matches!(
            fixture.run(&plan),
            Err(CellEvaluationErrorV1::Product(
                ProductEvaluationError::Binding("final holdout already consumed")
            ))
        ));
        assert_eq!((fixture.provider.calls, fixture.provider.releases), (2, 1));
        assert!(fixture.provider.inputs.is_some());
        assert_eq!(fixture.holdout_bytes(), consumed);
    }
}
