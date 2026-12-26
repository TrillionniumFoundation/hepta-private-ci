//! Candidate membership is checked against the original compiled publication.

use super::*;
use crate::intelligence_product::checkpointed_preparation::CheckpointedObjectiveValidationV1;
use crate::objective_publication_validation::ObjectivePublicationValidationV1;
use pretty_assertions::assert_eq;

fn publication_input(value: &Fixture, record: &RunStartRecordV1) -> CanonicalPortInputV1 {
    CanonicalPortInputV1 {
        run_id: value.request.run_id.clone(),
        snapshot_digest: value.request.snapshot.digest(),
        objective_digest: record.snapshot.objective_digest,
        candidate_set_digest: digest("candidate-set"),
        predecessor_digest: digest("predecessor"),
        budget_micros: 10_000_000,
        stage: CanonicalStageV1::ObjectiveValidated,
    }
}

#[test]
fn checkpointed_objective_port_uses_published_action_ids_including_intrinsic_abstain() {
    let original = fixture();
    let record = published_fixture_record(
        &original,
        /*generation*/ 7,
        digest("published-candidate-fence"),
    );
    let input = publication_input(&original, &record);
    for (candidate, allowed) in [
        ("action.read", true),
        ("abstain", true),
        ("action.network", false),
        ("action.not-declared", false),
    ] {
        let mut value = fixture();
        value.inputs.intuition_request.candidates[0].candidate_id = id(candidate);
        let publication = ObjectivePublicationValidationV1::from_checkpointed_run_start(&record)
            .expect("same compiled publication");
        let mut ports = AgentdOwnerPortsV1::new(value.inputs, /*evaluation_session*/ None)
            .with_objective_publication(Some(CheckpointedObjectiveValidationV1::CurrentAdmission(
                publication,
            )));
        let actual = ports.validate_objective(&input);
        if allowed {
            let receipt = actual.expect("declared or compiler-intrinsic action");
            assert_eq!(receipt.output_digest, record.snapshot.objective_digest);
            assert!(!receipt.authority.grants_any());
        } else {
            let failure = actual.expect_err("candidate cannot extend the compiled action set");
            assert_eq!(failure.class, CanonicalPortFailureClassV1::Rejected);
            assert_eq!(
                failure.evidence_digest,
                AgentdOwnerPortsV1::reject(input.stage, "objective legal candidate binding")
                    .evidence_digest
            );
        }
    }
}

#[cfg(unix)]
#[test]
fn authenticated_replay_preserves_action_binding_without_source_readmission() {
    let original = fixture();
    let record = published_fixture_record(
        &original,
        /*generation*/ 7,
        digest("replayed-candidate-fence"),
    );
    let input = publication_input(&original, &record);
    for (candidate, allowed) in [
        ("action.read", true),
        ("abstain", true),
        ("action.network", false),
        ("action.not-declared", false),
    ] {
        let mut value = fixture();
        value.inputs.objective_context.now_unix_micros += 600_000_000;
        value.inputs.intuition_request.candidates[0].candidate_id = id(candidate);
        let publication = ObjectivePublicationValidationV1::from_checkpointed_run_start(&record)
            .expect("same retained compiled publication");
        let mut ports = AgentdOwnerPortsV1::new(value.inputs, /*evaluation_session*/ None)
            .with_objective_publication(Some(
                CheckpointedObjectiveValidationV1::AuthenticatedReplay {
                    run_id: record.snapshot.run_id.clone(),
                    objective_digest: record.snapshot.objective_digest,
                    publication,
                },
            ));
        let actual = ports.validate_objective(&input);
        if allowed {
            let receipt = actual.expect("retained publication does not re-admit stale source");
            assert_eq!(receipt.output_digest, record.snapshot.objective_digest);
            assert!(!receipt.authority.grants_any());
        } else {
            let failure = actual.expect_err("replay cannot extend the compiled action set");
            assert_eq!(failure.class, CanonicalPortFailureClassV1::Rejected);
            assert_eq!(
                failure.evidence_digest,
                AgentdOwnerPortsV1::reject(input.stage, "objective legal candidate binding")
                    .evidence_digest
            );
        }
    }
}
