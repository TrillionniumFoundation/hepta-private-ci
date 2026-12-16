//! The request digest is a commitment, not an admission or authority proof.

use super::*;
use crate::intelligence_ingress::canonical_intelligence_request_digest_v1;

#[test]
fn request_commitment_is_permutation_stable_and_binds_all_budgets() {
    let mut request = fixture().request;
    request.legal_candidates.candidates.push(LegalActionCandidateV1 {
        candidate_id: id("action.inspect"),
        support_digest: digest("inspect support"),
    });
    let original = canonical_intelligence_request_digest_v1(&request)
        .expect("valid request commitment");
    let mut reordered = request.clone();
    reordered.legal_candidates.candidates.reverse();
    std::assert_ne!(
        request.legal_candidates.candidates,
        reordered.legal_candidates.candidates
    );
    std::assert_eq!(
        canonical_intelligence_request_digest_v1(&reordered)
            .expect("reordered request commitment"),
        original
    );
    for field in 0..8 {
        let mut changed = request.clone();
        let value = match field {
            0 => &mut changed.budget.total_micros,
            1 => &mut changed.budget.objective_micros,
            2 => &mut changed.budget.utility_micros,
            3 => &mut changed.budget.neural_micros,
            4 => &mut changed.budget.prompt_micros,
            5 => &mut changed.budget.intuition_micros,
            6 => &mut changed.budget.context_micros,
            7 => &mut changed.budget.evaluation_micros,
            _ => unreachable!("bounded field inventory"),
        };
        *value = value.checked_add(1).expect("fixture budget has room");
        std::assert_ne!(
            canonical_intelligence_request_digest_v1(&changed)
                .expect("changed budget commitment"),
            original,
            "budget field {field} must be bound"
        );
    }
}

#[test]
fn request_commitment_binds_run_snapshot_and_legal_set_identity() {
    let fixture = fixture();
    let request = fixture.request;
    let original = canonical_intelligence_request_digest_v1(&request)
        .expect("valid request commitment");
    for field in 0..8 {
        let mut changed = request.clone();
        match field {
            0 => changed.run_id = id("other.run"),
            1 => {
                changed.snapshot = CanonicalIntelligenceSnapshotV1::admit(
                    CanonicalSnapshotRequestV1 {
                        objective_digest: request.snapshot.objective_digest(),
                        authority_epoch: request.snapshot.authority_epoch(),
                        body_generation: request.snapshot.body_generation(),
                        configuration_digest: digest("other configuration"),
                        revocation_frontier_digest: request
                            .snapshot
                            .revocation_frontier_digest(),
                        owner_bindings: fixture.owners.clone(),
                    },
                )
                .expect("other valid snapshot");
            }
            2 => changed.legal_candidates.candidate_set_id = id("other.set"),
            3 => changed.legal_candidates.state_digest = digest("other state"),
            4 => changed.legal_candidates.grammar_digest = digest("other grammar"),
            5 => changed.legal_candidates.support_floor_ppm += 1,
            6 => changed.legal_candidates.candidates[0].candidate_id = id("other.action"),
            7 => {
                changed.legal_candidates.candidates[0].support_digest =
                    digest("other support");
            }
            _ => unreachable!("bounded field inventory"),
        }
        std::assert_ne!(
            canonical_intelligence_request_digest_v1(&changed)
                .expect("changed identity commitment"),
            original,
            "identity field {field} must be bound"
        );
    }
}

#[test]
fn request_commitment_rejects_invalid_legal_candidates() {
    let request = fixture().request;
    for field in 0..4 {
        let mut changed = request.clone();
        match field {
            0 => changed.legal_candidates.generator_id = id("foreign.generator"),
            1 => changed.legal_candidates.candidates.clear(),
            2 => {
                let duplicate = changed.legal_candidates.candidates[0].clone();
                changed.legal_candidates.candidates.push(duplicate);
            }
            3 => changed.legal_candidates.candidates[0].support_digest = Digest32::ZERO,
            _ => unreachable!("bounded invalid-case inventory"),
        }
        assert!(canonical_intelligence_request_digest_v1(&changed).is_err());
    }
}
