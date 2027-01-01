use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_context_compiler::ContextCompilerV2Error;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use std::sync::Arc;

use super::AgentdPromptPipelineError;
use super::AgentdPromptPipelineOwner;
use super::ContextModelProfileV2;
use super::Digest32;
use super::ExactTokenizerV2;
use super::FixedQ32;
use super::PromptDecisionBoundaryV1;
use super::PromptExerciseRequestV1;
use super::advance_canonical_prompt_fixture;
use super::current_portfolio;
use super::digest;
use super::id;
use super::prepare_canonical_memory_prompt_fixture;

struct MeasuredTokenizer {
    identity: Digest32,
    calls: AtomicU64,
    extra: u64,
    fail_on: Option<u64>,
}

impl ExactTokenizerV2 for MeasuredTokenizer {
    fn tokenizer_digest(&self) -> Digest32 {
        self.identity
    }

    fn count_tokens(&self, payload: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        let call = self.calls.fetch_add(1, Ordering::Relaxed) + 1;
        if self.fail_on == Some(call) {
            return Err(ContextCompilerV2Error::Tokenizer(
                "current source changed".to_owned(),
            ));
        }
        Ok(payload.len() as u64 + self.extra)
    }
}

fn measured_tokenizer() -> MeasuredTokenizer {
    MeasuredTokenizer {
        identity: digest("fixed-prompt-unit-tokenizer"),
        calls: AtomicU64::new(0),
        extra: 0,
        fail_on: None,
    }
}

fn profile(tokenizer: &MeasuredTokenizer) -> ContextModelProfileV2 {
    ContextModelProfileV2 {
        model_digest: digest("fixed-prompt-unit-model"),
        provider_id_digest: digest("fixed-prompt-unit-provider"),
        provider_model_digest: digest("fixed-prompt-unit-provider-model"),
        tokenizer_digest: tokenizer.identity,
        serializer_digest:
            codex_hepta_context_compiler::canonical_context_text_serializer_digest_v3(),
        template_digest: codex_hepta_context_compiler::canonical_context_text_template_digest_v3(),
        tool_schema_digest: digest("fixed-prompt-unit-tools"),
        maximum_context_tokens: 65_536,
    }
}

fn owner(root: &std::path::Path) -> Arc<AgentdPromptPipelineOwner> {
    Arc::new(
        AgentdPromptPipelineOwner::open_state_dirs(
            &root.join("registry"),
            &root.join("runtime"),
            /*maximum_registry_records*/ 64,
        )
        .expect("actual independent fixture owners"),
    )
}

#[test]
fn fixed_prompt_preparation_rejects_owner_replacement_with_identical_registry() {
    let root = tempfile::tempdir().expect("private owners");
    let original = owner(root.path());
    let tokenizer = measured_tokenizer();
    let profile = profile(&tokenizer);
    let prepared = prepare_canonical_memory_prompt_fixture(&original, profile.clone(), &tokenizer)
        .expect("actual fixed registration");
    let before = original.current_registry().expect("current registry");
    drop(original);
    let reopened = owner(root.path());
    assert_eq!(
        reopened.current_registry().expect("same durable bytes"),
        before
    );
    assert!(
        prepared
            .require_current(
                &reopened,
                &profile,
                &tokenizer,
                prepared.prepared_at_unix_ms
            )
            .is_err()
    );
    assert_eq!(tokenizer.calls.load(Ordering::Relaxed), 2);
    assert_eq!(
        reopened.current_registry().expect("no repair write"),
        before
    );
}

#[test]
fn fixed_prompt_preparation_rejects_a_later_registry_mutation_without_refresh() {
    let root = tempfile::tempdir().expect("private owners");
    let owner = owner(root.path());
    let tokenizer = measured_tokenizer();
    let profile = profile(&tokenizer);
    let prepared = prepare_canonical_memory_prompt_fixture(&owner, profile.clone(), &tokenizer)
        .expect("actual fixed registration");
    let before = owner.current_registry().expect("initial registry");
    advance_canonical_prompt_fixture(&owner);
    let advanced = owner.current_registry().expect("actual mutation");
    assert_ne!(advanced, before);
    assert!(
        prepared
            .require_current(&owner, &profile, &tokenizer, prepared.prepared_at_unix_ms)
            .is_err()
    );
    assert_eq!(
        owner
            .current_registry()
            .expect("mutation remains authoritative"),
        advanced
    );
    assert_eq!(tokenizer.calls.load(Ordering::Relaxed), 2);
}

#[test]
fn fixed_prompt_preparation_rejects_profile_tokenizer_and_clock_substitution() {
    let root = tempfile::tempdir().expect("private owners");
    let owner = owner(root.path());
    let tokenizer = measured_tokenizer();
    let profile = profile(&tokenizer);
    let prepared = prepare_canonical_memory_prompt_fixture(&owner, profile.clone(), &tokenizer)
        .expect("actual fixed registration");
    let before = owner.current_registry().expect("initial registry");
    let mut changed = profile.clone();
    changed.maximum_context_tokens -= 1;
    assert!(
        prepared
            .require_current(&owner, &changed, &tokenizer, prepared.prepared_at_unix_ms)
            .is_err()
    );
    let mut different = measured_tokenizer();
    different.identity = digest("another-tokenizer-owner");
    assert!(
        prepared
            .require_current(&owner, &profile, &different, prepared.prepared_at_unix_ms)
            .is_err()
    );
    assert!(
        prepared
            .require_current(&owner, &profile, &tokenizer, prepared.valid_until_unix_ms)
            .is_err()
    );
    assert!(
        prepared
            .require_current(
                &owner,
                &profile,
                &tokenizer,
                prepared.prepared_at_unix_ms - 1
            )
            .is_err()
    );
    assert_eq!(
        owner.current_registry().expect("no renewal or replacement"),
        before
    );
    assert_eq!(
        (
            tokenizer.calls.load(Ordering::Relaxed),
            different.calls.load(Ordering::Relaxed)
        ),
        (2, 0)
    );
}

#[test]
fn fixed_costs_do_not_replace_current_item_or_second_serialization_measurements() {
    let root = tempfile::tempdir().expect("private owners");
    let owner = owner(root.path());
    let original = measured_tokenizer();
    let profile = profile(&original);
    let prepared = prepare_canonical_memory_prompt_fixture(&owner, profile.clone(), &original)
        .expect("actual fixed registration");
    let before = owner.current_registry().expect("initial registry");
    for (extra, fail_on, expected_calls) in [(1, None, 1), (0, Some(4), 4)] {
        let changed = MeasuredTokenizer {
            identity: original.identity,
            calls: AtomicU64::new(0),
            extra,
            fail_on,
        };
        let now = prepared.prepared_at_unix_ms;
        prepared
            .require_current(&owner, &profile, &changed, now)
            .expect("same declared identity");
        let portfolio = current_portfolio(&prepared, &owner, digest("current-unit-objective"), now);
        let exercise = PromptExerciseRequestV1 {
            decision_boundary: PromptDecisionBoundaryV1::BeforeModelOrToolDispatch,
            current_state_digest: portfolio.state_digest,
            generation_vector_digest: portfolio.generation_vector_digest,
            model_tuple: portfolio.model_tuple.clone(),
            now_unix_ms: now,
            wait_value_q32: FixedQ32::ZERO,
            policy_digest: digest("exercise-policy"),
        };
        let request = codex_hepta_intelligence::PromptRegistryCompilationRequestV2 {
            compilation_id: id("current-unit-compilation"),
            serialization_id: id("current-unit-serialization"),
            attachment_id: id("current-unit-attachment"),
            registry_model_tuple: portfolio.model_tuple.clone(),
            context_model_profile: profile.clone(),
            now_unix_ms: now,
            token_budget: 65_536,
            truncation_policy_digest: digest("qualification.no-truncation"),
        };
        assert!(matches!(
            owner.compile_current_text_context(&portfolio, &exercise, request, &changed),
            Err(AgentdPromptPipelineError::Compilation(_))
        ));
        assert_eq!(changed.calls.load(Ordering::Relaxed), expected_calls);
        assert_eq!(
            owner
                .current_registry()
                .expect("no cached success or registry rewrite"),
            before
        );
    }
    assert_eq!(original.calls.load(Ordering::Relaxed), 2);
}
