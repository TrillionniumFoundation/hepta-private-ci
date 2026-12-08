//! Exact fixed policy shared by the controller and its concrete Generator.
//! Building these bytes grants no permission; the original signer and ledger
//! independently authenticate them before any FinalUse effect.
use crate::{RegisteredVerificationPlanV1,SemanticPredictionResultV1 as Result};
use codex_hepta_learning_ledger::{AuthenticatedPrincipalV1,CandidateSetCompletenessReceiptV1,
    ProductionDecisionV2,candidate_ids_digest_v2,candidate_order_digest_v2};
use codex_hepta_types::{Digest32,ProbabilityQ32,StableId};

// The durable Ledger normalizes candidate IDs before hashing and appending.
// This checks that stored representation, not the Generator's input order.
// Matching this finite support alone supplies no authenticity or permission.
pub(crate) fn has_canonical_fixed_candidates(ids: &[StableId]) -> bool {
    ids.iter().map(StableId::as_str).eq(["abstain", "program.left", "program.right"])
}

pub(crate) fn original_fixed_decision(plan:&RegisteredVerificationPlanV1,source:Digest32,generator:&AuthenticatedPrincipalV1) -> Result<ProductionDecisionV2> {
    let ids=vec![StableId::new("program.left")?,StableId::new("program.right")?,StableId::new("abstain")?];
    let support=Digest32::of_parts(&[b"hepta.fixed-registered-verification-decision.v1",plan.digest.as_array(),source.as_array()]);
    Ok(ProductionDecisionV2 {
        record_id:StableId::new(format!("registered-verification:{support}"))?,
        episode_id:StableId::new(&plan.intent.run_id)?,run_snapshot_digest:plan.digest,objective_digest:plan.intent.objective,
        policy_digest:super::registered_verification_plan::controller_code_digest(),candidate_ids:ids.clone(),
        selected_candidate_id:ids[0].clone(),selected_propensity:ProbabilityQ32::ONE,
        completeness:CandidateSetCompletenessReceiptV1 {
            set_id:StableId::new(format!("registered-set:{support}"))?,state_digest:source,generator_id:generator.principal_id.clone(),
            generator_code_digest:super::registered_verification_plan::controller_code_digest(),
            grammar_digest:Digest32::of_bytes(b"registered program.left, program.right, abstain; complete finite support"),
            hard_filter_digest:plan.intent.workload,truncation_digest:Digest32::of_bytes(b"no candidate truncation"),
            candidates_digest:candidate_ids_digest_v2(&ids),candidate_count:3,omitted_count_bound:0,
            canonical_order_digest:candidate_order_digest_v2(&ids),complete_for_generator:true,
        },support_digest:support,
    })
}
