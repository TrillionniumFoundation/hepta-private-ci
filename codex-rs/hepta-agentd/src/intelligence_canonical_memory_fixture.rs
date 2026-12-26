//! Qualification composition using the original MemoryCell owner and a real
//! original Prompt compilation. It creates no production model/profile owner.

use super::*;
use pretty_assertions::assert_eq;

pub(crate) fn current_memory_prompt_invocation_fixture(
    invocation: crate::AgentdIntelligenceInvocationV1,
    prompt: crate::AgentdCurrentPromptContextV1,
) -> (crate::AgentdIntelligenceInvocationV2, Box<dyn Send>) {
    let crate::AgentdIntelligenceInvocationV1 {
        request,
        inputs,
        intuition_product,
    } = invocation;
    let (mut memory, retained) =
        memory_owner::retain_memory_fixture_for_canonical_request(&request, inputs);
    let original = memory
        .signed_evaluation
        .as_ref()
        .expect("original independently signed fixture evaluation");
    // Keep the original fixture issuance window and trust, while the fixture
    // evaluator signs the actual newly compiled Context. Old signed evidence
    // is never relabeled as being about another owner's bytes.
    let issued_clock = original
        .bundle
        .generator
        .authenticated_at
        .checked_add(100)
        .expect("fixture issuance clock");
    let legal = codex_hepta_intelligence::build_legal_candidates(request.legal_candidates.clone())
        .expect("original complete legal candidate set");
    let binding = AgentdEvaluationBindingV1 {
        run_id: request.run_id.clone(),
        objective_digest: request.snapshot.objective_digest(),
        snapshot_digest: request.snapshot.digest(),
        context_receipt_digest: prompt.compilation().delivery_set_digest,
        candidate_set_digest: legal.candidate_set_digest,
        selected_candidate_id: memory.evaluation_request.candidate_id.clone(),
    };
    let (trust, signed) = super::super::evaluation_tests::evidence_fixture(&binding, issued_clock);
    assert_eq!(
        trust.verifier().trust_digest(),
        original.use_attestation.trust_digest
    );
    memory.signed_evaluation = Some(signed);
    let inputs = AgentdIntelligenceMemoryInputsV2 {
        objective_envelope: memory.objective_envelope,
        objective_profile: memory.objective_profile,
        objective_context: memory.objective_context,
        utility: memory.utility,
        neural_source: memory.neural_source,
        prompt_source: prompt,
        intuition_request: memory.intuition_request,
        evaluation_request: memory.evaluation_request,
        signed_evaluation: memory.signed_evaluation,
    };
    (
        crate::AgentdIntelligenceInvocationV2::CurrentMemoryContext(Box::new(
            crate::AgentdIntelligenceMemoryInvocationV2 {
                request,
                inputs,
                intuition_product,
            },
        )),
        retained,
    )
}
