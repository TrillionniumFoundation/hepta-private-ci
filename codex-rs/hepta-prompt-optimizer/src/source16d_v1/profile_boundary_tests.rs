use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

#[test]
fn historical_compat_retains_original_digest_without_default_compat_domain()
-> Result<(), Box<dyn std::error::Error>> {
    let registry = Digest32::of_bytes(b"source-profile-registry");
    let request = crate::OptimizationRequest {
        decision_id: StableId::new("decision:profile-boundary")?,
        objective_digest: Digest32::of_bytes(b"source-profile-objective"),
        registry_snapshot_digest: registry,
        budget: 5,
        maximum_selected: 1,
        candidates: vec![crate::PromptCandidate {
            candidate_id: StableId::new("candidate:profile-boundary")?,
            factor_id: StableId::new("factor:profile-boundary")?,
            realization_id: StableId::new("realization:profile-boundary")?,
            admitted: true,
            legal: true,
            expected_gain: FixedQ32::from_raw(8_i64 << 32),
            cost: 3,
            registry_digest: registry,
            support_digest: Digest32::of_bytes(b"source-profile-support"),
        }],
    };
    let source_request = super::compat::OptimizationRequest {
        decision_id: request.decision_id.clone(),
        objective_digest: request.objective_digest,
        registry_snapshot_digest: request.registry_snapshot_digest,
        budget: request.budget,
        maximum_selected: request.maximum_selected,
        candidates: request
            .candidates
            .iter()
            .map(|candidate| super::compat::PromptCandidate {
                candidate_id: candidate.candidate_id.clone(),
                factor_id: candidate.factor_id.clone(),
                realization_id: candidate.realization_id.clone(),
                admitted: candidate.admitted,
                legal: candidate.legal,
                expected_gain: candidate.expected_gain,
                cost: candidate.cost,
                registry_digest: candidate.registry_digest,
                support_digest: candidate.support_digest,
            })
            .collect(),
    };
    let original_root = crate::optimize(request.clone())?;
    let current_compat = crate::compat::optimize(request)?;
    let historical = super::compat::optimize(source_request)?;
    assert_eq!(historical.receipt_digest, original_root.receipt_digest);
    assert_ne!(historical.receipt_digest, current_compat.receipt_digest);
    assert_eq!(historical.selected, original_root.selected);
    assert_eq!(historical.total_cost, original_root.total_cost);
    assert_eq!(historical.authority, AuthorityPosture::DENY_ALL);
    Ok(())
}
