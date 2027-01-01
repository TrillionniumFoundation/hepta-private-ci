//! Actual original NDU owner reads; policies/contributions are explicit test
//! inputs, not an activated production organ or a Memory-row value mapping.

use super::*;

use codex_hepta_ndu::EvaluationDisposition;
use pretty_assertions::assert_eq;

fn scalar_fixture(value: FixedQ32) -> Fixture {
    let (mut fixture, _) = signed::signed_fixture();
    // Equal original read/abstain utility leaves both on the Pareto frontier;
    // only then does the actual evaluator invoke its registered scalarizer.
    for contribution in &mut fixture.inputs.utility_contributions.contributions {
        contribution.utility[0].value = value;
    }
    fixture
}

fn current_value(
    value: &Fixture,
    owner: &NduAuthenticatedOwnerV1,
) -> (AgentdCurrentNduEvaluationV1, u64) {
    let expires = deadline(&value.request);
    let current = AgentdCurrentNduEvaluationV1::evaluate(
        owner,
        &value.request,
        value.inputs.utility_contributions.clone(),
        expires,
    )
    .expect("actual original policy evaluation");
    (current, expires)
}

#[test]
fn candidate_value_reads_original_scalar_and_exact_canonical_binding() {
    for raw in [0, FixedQ32::ONE.raw() / 2, FixedQ32::ONE.raw()] {
        let value = scalar_fixture(FixedQ32::from_raw(raw));
        let (owner, _store, _authority) = ndu_owner(&value);
        let (current, expires) = current_value(&value, &owner);
        let expected = owner
            .evaluate(value.inputs.utility_contributions.clone())
            .expect("unaltered original evaluation");
        assert_eq!(current.receipt().expect("live receipt"), &expected);
        assert_eq!(
            expected.base.disposition,
            EvaluationDisposition::ScalarizationTieRequiresSlowPath
        );
        let legal = codex_hepta_intelligence::build_legal_candidates(
            value.request.legal_candidates.clone(),
        )
        .expect("original complete read/abstain candidate set");
        let witness = current
            .candidate_value(&id("action.read"))
            .expect("actual scalar witness");
        let binding = AgentdNduCandidateValueBindingV1 {
            run_id: value.request.run_id.clone(),
            snapshot_digest: value.request.snapshot.digest(),
            candidate_set_digest: legal.candidate_set_digest,
            evaluation_digest: expected.evaluation_digest_v2,
            candidate_id: id("action.read"),
        };
        let actual_candidate = expected
            .base
            .pareto_frontier
            .iter()
            .find(|candidate| candidate.candidate_id == id("action.read"))
            .expect("actual scored frontier member");
        assert_eq!(
            witness.read(&binding).expect("exact live read"),
            AgentdNduCandidateValueObservationV1 {
                binding: binding.clone(),
                owner_context: owner.context().clone(),
                production_policy_digest: owner.production_policy_digest(),
                objective_digest: expected.base.objective_digest,
                candidate_support_digest: actual_candidate.support_digest,
                deadline_ms: expires,
                value: actual_candidate
                    .scalar_score
                    .expect("actual original scalar"),
            }
        );
        assert_eq!(actual_candidate.scalar_score, Some(FixedQ32::from_raw(raw)));
        for fault in ["run", "snapshot", "candidates", "evaluation", "candidate"] {
            let mut changed = binding.clone();
            match fault {
                "run" => changed.run_id = id("another.run"),
                "snapshot" => changed.snapshot_digest = digest("another.snapshot"),
                "candidates" => changed.candidate_set_digest = digest("another.candidate.set"),
                "evaluation" => changed.evaluation_digest = digest("another.evaluation"),
                "candidate" => changed.candidate_id = id("abstain"),
                _ => unreachable!(),
            }
            assert!(matches!(
                witness.read(&changed),
                Err(AgentdNduOwnerErrorV1::CandidateValueBinding)
            ));
        }
        assert_eq!(
            current.receipt().expect("no second evaluation or mutation"),
            &expected
        );
    }
}

#[test]
fn candidate_value_rejects_missing_rejected_and_unscalarized_candidates() {
    let (value, _) = signed::signed_fixture();
    let (owner, _store, _authority) = ndu_owner(&value);
    let (current, _expires) = current_value(&value, &owner);
    assert_eq!(
        current
            .receipt()
            .expect("actual unique receipt")
            .base
            .disposition,
        EvaluationDisposition::UniqueParetoRecommendation
    );
    for candidate in ["action.read", "abstain"] {
        assert!(matches!(
            current.candidate_value(&id(candidate)),
            Err(AgentdNduOwnerErrorV1::ScalarScoreMissing)
        ));
    }
    assert!(matches!(
        current.candidate_value(&id("memory.unrelated")),
        Err(AgentdNduOwnerErrorV1::CandidateMissing)
    ));

    let mut value = scalar_fixture(FixedQ32::ONE);
    value.inputs.utility_scalarization = None;
    let (owner, _store, _authority) = ndu_owner(&value);
    let (current, _expires) = current_value(&value, &owner);
    assert_eq!(
        current
            .receipt()
            .expect("actual unscalarized receipt")
            .base
            .disposition,
        EvaluationDisposition::ParetoSetRequiresSlowPath
    );
    assert!(matches!(
        current.candidate_value(&id("action.read")),
        Err(AgentdNduOwnerErrorV1::ScalarScoreMissing)
    ));

    let (mut value, _) = signed::signed_fixture();
    value
        .inputs
        .utility_contributions
        .contributions
        .iter_mut()
        .find(|candidate| candidate.candidate_id == id("action.read"))
        .expect("actual read contribution")
        .feasibility = FeasibilityPosture::HardConstraintViolation;
    let (owner, _store, _authority) = ndu_owner(&value);
    let (current, _expires) = current_value(&value, &owner);
    assert_eq!(
        current
            .receipt()
            .expect("actual rejected receipt")
            .base
            .rejected_candidates,
        vec![codex_hepta_ndu::RejectedCandidate {
            candidate_id: id("action.read"),
            reasons: vec![codex_hepta_ndu::CandidateRejectionReason::HardConstraintViolation],
        }]
    );
    assert!(matches!(
        current.candidate_value(&id("action.read")),
        Err(AgentdNduOwnerErrorV1::CandidateRejected)
    ));
}

#[test]
fn candidate_value_rejects_actual_out_of_range_scalars_without_clamping() {
    for raw in [-1, FixedQ32::ONE.raw() + 1] {
        let value = scalar_fixture(FixedQ32::from_raw(raw));
        let (owner, _store, _authority) = ndu_owner(&value);
        let (current, _expires) = current_value(&value, &owner);
        let receipt = current
            .receipt()
            .expect("actual owner admits signed utility");
        assert_eq!(
            receipt
                .base
                .pareto_frontier
                .iter()
                .find(|candidate| candidate.candidate_id == id("action.read"))
                .expect("actual scalarized frontier")
                .scalar_score,
            Some(FixedQ32::from_raw(raw))
        );
        assert!(matches!(
            current.candidate_value(&id("action.read")),
            Err(AgentdNduOwnerErrorV1::ScalarScoreOutOfRange)
        ));
    }
}

#[test]
fn candidate_value_does_not_keep_original_writer_alive() {
    let value = scalar_fixture(FixedQ32::ONE);
    let (owner, _store, _authority) = ndu_owner(&value);
    let (current, _expires) = current_value(&value, &owner);
    let witness = current
        .candidate_value(&id("action.read"))
        .expect("actual original owner");
    let binding = witness.binding();
    witness.read(&binding).expect("owner alive");
    drop(owner);
    assert!(matches!(
        witness.read(&binding),
        Err(AgentdNduOwnerErrorV1::Owner(NduOwnerError::InvalidContext(
            "evaluation owner retired"
        )))
    ));
}

#[tokio::test(flavor = "current_thread")]
async fn candidate_value_keeps_original_deadline_on_later_read() {
    let value = scalar_fixture(FixedQ32::ONE);
    let (owner, _store, _authority) = ndu_owner(&value);
    let expires = crate::intelligence_product::wall_clock_ms()
        .expect("real clock")
        .checked_add(/*original_window_ms*/ 2_000)
        .expect("bounded deadline");
    let current = AgentdCurrentNduEvaluationV1::evaluate(
        &owner,
        &value.request,
        value.inputs.utility_contributions.clone(),
        expires,
    )
    .expect("actual original evaluation before its deadline");
    let witness = current
        .candidate_value(&id("action.read"))
        .expect("original timely scalar");
    let binding = witness.binding();
    assert_eq!(
        witness.read(&binding).expect("original window").deadline_ms,
        expires
    );
    tokio::time::timeout(Duration::from_secs(3), async {
        while crate::intelligence_product::wall_clock_ms().expect("real clock") < expires {
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("bounded real deadline crossing");
    assert!(matches!(
        witness.read(&binding),
        Err(AgentdNduOwnerErrorV1::Deadline)
    ));
}
