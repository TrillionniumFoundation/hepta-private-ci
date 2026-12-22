use super::*;

use codex_hepta_codex_adapter::PromptRuntimePrepareRequest;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

#[path = "prompt_optimizer_product_fixture.rs"]
mod fixture;

use fixture::ByteTokenizer;
use fixture::build_fixture;

#[test]
fn named_agentd_product_executes_sealed_optimizer_chain_and_stages_attachment() {
    let fixture = build_fixture();
    let expected_factors = fixture.request.enumeration.required_factor_ids.clone();
    let prepared = run_canonical_prompt_product_v2(
        &fixture.pipeline,
        &fixture.verifier,
        fixture.request,
        &ByteTokenizer,
    )
    .expect("canonical product chain");
    prepared.validate().expect("prepared receipt");
    assert_eq!(prepared.staged, PromptRuntimeStageDisposition::Inserted);
    assert_eq!(
        prepared.portfolio().canonical().receipt.factor_ids,
        expected_factors,
    );
    assert!(!prepared.solver_audit_digest.is_zero());
    assert_eq!(
        prepared.exercise_decision().canonical().decision,
        PromptExerciseActionV1::Exercise,
    );
    let runtime = fixture.pipeline.runtime_owner();
    assert_eq!(runtime.staged_count().expect("staged count"), 1);
    let staged = runtime
        .prepare(PromptRuntimePrepareRequest {
            thread_id: "thread:product".to_owned(),
            turn_id: "turn:product".to_owned(),
            model_context_window: Some(4096),
        })
        .expect("prepare staged attachment")
        .expect("staged attachment");
    assert_eq!(staged.developer_fragments.len(), 1);
    assert_eq!(
        staged.developer_fragments[0].text.as_bytes(),
        fixture.payload,
    );
}

struct UnusedTokenizer;

impl ExactTokenizerV2 for UnusedTokenizer {
    fn tokenizer_digest(&self) -> Digest32 {
        panic!("Wait must return before compilation")
    }

    fn count_tokens(
        &self,
        _bytes: &[u8],
    ) -> Result<u64, codex_hepta_context_compiler::ContextCompilerV2Error> {
        panic!("Wait must return before compilation")
    }
}

#[test]
fn named_agentd_nonempty_policy_margin_wait_does_not_compile_or_stage() {
    let fixture = build_fixture();
    let mut request = fixture.request.clone();
    request.exercise_request.policy.minimum_exercise_margin_q32 =
        FixedQ32::from_raw(/*raw*/ 100);
    let result = run_canonical_prompt_product_v2(
        &fixture.pipeline,
        &fixture.verifier,
        request,
        &UnusedTokenizer,
    );
    let Err(AgentdCanonicalPromptProductError::ExerciseDeferred(decision)) = result else {
        panic!("positive nonempty portfolio at the policy margin must wait: {result:?}");
    };
    decision.validate_seal().expect("sealed Wait decision");
    assert_eq!(decision.canonical().decision, PromptExerciseActionV1::Wait);
    assert_eq!(
        decision.canonical().exercise_now_value_q32,
        FixedQ32::from_raw(/*raw*/ 100),
    );
    assert!(decision.canonical().exercise_now_value_q32 > decision.canonical().wait_value_q32);
    assert_eq!(
        fixture
            .pipeline
            .runtime_owner()
            .staged_count()
            .expect("staged count"),
        0,
    );

    // The same authenticated nonempty input exercises and stages when only the
    // minimum margin returns to zero, proving this was a policy-induced Wait.
    let prepared = run_canonical_prompt_product_v2(
        &fixture.pipeline,
        &fixture.verifier,
        fixture.request,
        &ByteTokenizer,
    )
    .expect("same nonempty source portfolio without the extra margin");
    assert_eq!(prepared.portfolio().canonical().selected.len(), 1);
    assert_eq!(
        prepared.exercise_decision().canonical().decision,
        PromptExerciseActionV1::Exercise,
    );
    assert_eq!(
        fixture
            .pipeline
            .runtime_owner()
            .staged_count()
            .expect("staged count"),
        1,
    );
}
