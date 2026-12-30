use std::collections::BTreeSet;
use std::path::Path;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_prompt_registry::FactorSource;
use codex_hepta_prompt_registry::Lifecycle;
use codex_hepta_prompt_registry::PromptFactor;
use codex_hepta_prompt_registry::PromptModelTupleV2;
use codex_hepta_prompt_registry::PromptRealizationBindingV2;
use codex_hepta_prompt_registry::PromptRoleV2;
use codex_hepta_prompt_registry::final_use_admission_binding;
use codex_hepta_prompt_registry::final_use_realization_binding;
use codex_hepta_prompt_registry::final_use_revoke_binding;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

// Shared only by tests: registration, admission and revocation use the actual
// durable owner and signed final-use path. No production provider is installed.
pub(crate) struct RegisteredPromptFixture {
    pub(crate) tuple: PromptModelTupleV2,
    pub(crate) realization: PromptRealizationBindingV2,
    authority: FinalUseAuthority,
    key: SigningKey,
}

impl RegisteredPromptFixture {
    pub(crate) fn install(pipeline: &AgentdPromptPipelineOwner, authority_root: &Path) -> Self {
        let key = SigningKey::from_bytes(&[71; 32]);
        let authority = FinalUseAuthority::open_state_dir(
            authority_root,
            "prompt-reader-test".to_string(),
            key.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 1,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )
        .unwrap();
        let tuple = PromptModelTupleV2 {
            model_id: id("model:prompt-reader"),
            model_version: "test-v1".to_string(),
            model_digest: digest("model"),
            tokenizer_digest: digest("tokenizer"),
            template_digest: digest("template"),
            tool_schema_digest: digest("tools"),
            context_profile_digest: digest("context"),
            locale_id: id("locale:en"),
        };
        let payload = b"Inspect actual evidence.";
        let factor = PromptFactor {
            factor_id: id("factor:prompt-reader"),
            proposer_id: id("proposer:test"),
            semantic_version: id("v1"),
            semantic_purpose: "inspect evidence".to_string(),
            authority_class: "registered_prompt_factor".to_string(),
            eligible_objective_dimensions: vec![id("dimension:truth")],
            content_digest: digest("factor"),
            source: FactorSource::GovernedInternal,
            lifecycle: Lifecycle::Draft,
        };
        let realization = PromptRealizationBindingV2 {
            realization_id: id("realization:prompt-reader"),
            factor_id: factor.factor_id.clone(),
            model_id: tuple.model_id.clone(),
            model_version: tuple.model_version.clone(),
            model_digest: tuple.model_digest,
            tokenizer_digest: tuple.tokenizer_digest,
            template_digest: tuple.template_digest,
            tool_schema_digest: tuple.tool_schema_digest,
            context_profile_digest: tuple.context_profile_digest,
            locale_id: tuple.locale_id.clone(),
            role: PromptRoleV2::DeveloperInstruction,
            payload_digest: Digest32::of_bytes(payload),
            token_cost: payload.len().try_into().unwrap(),
            expires_unix_ms: None,
        };
        let fixture = Self {
            tuple,
            realization,
            authority,
            key,
        };
        let mut owner = pipeline.registry.lock().unwrap();
        owner.register_factor(factor.clone()).unwrap();
        let scope = digest("scope:admission");
        let evidence = digest("evidence:admission");
        let binding =
            final_use_admission_binding(&factor, &id("reviewer:test"), scope, evidence).unwrap();
        owner
            .admit_factor_final_use(
                &fixture.authority,
                &fixture.sign(binding, "admit", /*nonce*/ 72),
                &factor.factor_id,
                scope,
                evidence,
            )
            .unwrap();
        let admitted = owner.registry().unwrap().factor(&factor.factor_id).unwrap();
        let publisher = id("publisher:test");
        let scope = digest("scope:realization");
        let binding = final_use_realization_binding(
            admitted,
            &publisher,
            scope,
            &fixture.realization,
            /*supersedes_realization_id*/ None,
        )
        .unwrap();
        owner
            .register_realization_payload_final_use_v2(
                &fixture.authority,
                &fixture.sign(binding, "realize", /*nonce*/ 73),
                &publisher,
                scope,
                fixture.realization.clone(),
                payload.to_vec(),
                /*supersedes_realization_id*/ None,
            )
            .unwrap();
        fixture
    }

    fn sign(&self, binding: FinalUseBinding, action: &str, nonce: u8) -> SignedFinalUseGrant {
        let now = crate::authbus_ingress::now_ms().unwrap();
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "prompt-reader-test".to_string(),
            authority_epoch: 1,
            grant_id: format!("grant:{action}"),
            nonce: [nonce; 32],
            binding,
            not_before_unix_ms: now.saturating_sub(1_000),
            expires_at_unix_ms: now + 60_000,
        };
        SignedFinalUseGrant {
            signature: self
                .key
                .sign(&grant.signing_bytes().unwrap())
                .to_bytes()
                .to_vec(),
            grant,
        }
    }

    pub(crate) fn request(&self, objective_digest: Digest32) -> PromptEnumerationRequestV1 {
        PromptEnumerationRequestV1 {
            set_id: id("set:prompt-reader"),
            objective_digest,
            state_digest: digest("state"),
            generation_vector_digest: digest("generation"),
            model_tuple: self.tuple.clone(),
            now_unix_ms: crate::authbus_ingress::now_ms().unwrap(),
            required_factor_ids: vec![self.realization.factor_id.clone()],
            maximum_candidates: 1,
            selection_grammar_digest: digest("grammar"),
        }
    }

    pub(crate) fn revoke(&self, pipeline: &AgentdPromptPipelineOwner) {
        let mut owner = pipeline.registry.lock().unwrap();
        let factor = owner
            .registry()
            .unwrap()
            .factor(&self.realization.factor_id)
            .unwrap();
        let actor = id("reviewer:revoke");
        let scope = digest("scope:revoke");
        let reason = digest("reason:revoke");
        let cutoff = crate::authbus_ingress::now_ms().unwrap();
        let binding = final_use_revoke_binding(factor, &actor, scope, reason, cutoff).unwrap();
        owner
            .revoke_factor_final_use(
                &self.authority,
                &self.sign(binding, "revoke", /*nonce*/ 74),
                &self.realization.factor_id,
                &actor,
                scope,
                reason,
                cutoff,
            )
            .unwrap();
    }
}

fn source_error(error: AgentdPromptPipelineError, expected: &str) {
    match error {
        AgentdPromptPipelineError::CandidateSource(message) => assert_eq!(message, expected),
        other => panic!("unexpected error: {other}"),
    }
}

#[test]
fn registry_read_and_bounded_enumeration_use_actual_admission_and_reject_revocation() {
    let temp = tempfile::tempdir().unwrap();
    let pipeline = AgentdPromptPipelineOwner::open_state_dirs(
        &temp.path().join("registry"),
        &temp.path().join("runtime"),
        /*maximum_registry_records*/ 64,
    )
    .unwrap();
    let before = pipeline.current_registry().unwrap();
    let fixture = RegisteredPromptFixture::install(&pipeline, &temp.path().join("authority"));
    let current = pipeline.current_registry().unwrap();
    assert_ne!(before, current);
    let objective = digest("objective");
    let request = fixture.request(objective);
    let expected = pipeline.enumerate_candidates(request.clone()).unwrap();
    let actual = pipeline
        .enumerate_current_candidates(objective, &current, request.clone())
        .unwrap();
    assert_eq!(actual, expected);
    assert_eq!(actual.candidates[0].realization, fixture.realization);
    assert_eq!(actual.receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(pipeline.current_registry().unwrap(), current);
    source_error(
        pipeline
            .enumerate_current_candidates(objective, &before, request.clone())
            .unwrap_err(),
        "prompt registry changed since the expected observation",
    );
    source_error(
        pipeline
            .enumerate_current_candidates(digest("wrong-objective"), &current, request.clone())
            .unwrap_err(),
        "prompt enumeration objective differs from the admitted objective",
    );
    for maximum_candidates in [0, 129] {
        let mut invalid = request.clone();
        invalid.maximum_candidates = maximum_candidates;
        source_error(
            pipeline
                .enumerate_current_candidates(objective, &current, invalid)
                .unwrap_err(),
            "CandidateLimit",
        );
    }
    let mut invalid = request.clone();
    invalid.required_factor_ids = vec![fixture.realization.factor_id.clone(); 129];
    source_error(
        pipeline
            .enumerate_current_candidates(objective, &current, invalid)
            .unwrap_err(),
        "CandidateLimit",
    );
    let mut invalid = request.clone();
    invalid.now_unix_ms = 0;
    source_error(
        pipeline
            .enumerate_current_candidates(objective, &current, invalid)
            .unwrap_err(),
        "InvalidTime",
    );
    fixture.revoke(&pipeline);
    let revoked = pipeline.current_registry().unwrap();
    assert!(revoked.revocation_frontier > current.revocation_frontier);
    source_error(
        pipeline
            .enumerate_current_candidates(objective, &current, request.clone())
            .unwrap_err(),
        "prompt registry changed since the expected observation",
    );
    source_error(
        pipeline
            .enumerate_current_candidates(objective, &revoked, request)
            .unwrap_err(),
        "Registry(\"RequiredFactorUnavailable\")",
    );
    assert_eq!(pipeline.runtime_owner().staged_count().unwrap(), 0);
}

#[test]
fn registry_read_refuses_empty_busy_and_poisoned_original_owner() {
    let temp = tempfile::tempdir().unwrap();
    let populated = AgentdPromptPipelineOwner::open_state_dirs(
        &temp.path().join("populated"),
        &temp.path().join("populated-runtime"),
        /*maximum_registry_records*/ 64,
    )
    .unwrap();
    let fixture = RegisteredPromptFixture::install(&populated, &temp.path().join("authority"));
    let pipeline = AgentdPromptPipelineOwner::open_state_dirs(
        &temp.path().join("empty"),
        &temp.path().join("empty-runtime"),
        /*maximum_registry_records*/ 64,
    )
    .unwrap();
    let current = pipeline.current_registry().unwrap();
    let objective = digest("objective");
    let mut request = fixture.request(objective);
    request.required_factor_ids.clear();
    source_error(
        pipeline
            .enumerate_current_candidates(objective, &current, request.clone())
            .unwrap_err(),
        "prompt registry has no compatible candidates",
    );
    {
        let _guard = pipeline.registry.lock().unwrap();
        source_error(
            pipeline.current_registry().unwrap_err(),
            "prompt registry owner is busy",
        );
        source_error(
            pipeline
                .enumerate_current_candidates(objective, &current, request.clone())
                .unwrap_err(),
            "prompt registry owner is busy",
        );
    }
    assert!(
        std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            let _guard = pipeline.registry.lock().unwrap();
            panic!("poison this fixture owner");
        }))
        .is_err()
    );
    assert!(matches!(
        pipeline.current_registry(),
        Err(AgentdPromptPipelineError::StatePoisoned)
    ));
    assert!(matches!(
        pipeline.enumerate_current_candidates(objective, &current, request),
        Err(AgentdPromptPipelineError::StatePoisoned)
    ));
}

#[test]
fn current_enumeration_cannot_backdate_an_expired_registered_realization() {
    let temp = tempfile::tempdir().unwrap();
    let pipeline = AgentdPromptPipelineOwner::open_state_dirs(
        &temp.path().join("registry"),
        &temp.path().join("runtime"),
        /*maximum_registry_records*/ 64,
    )
    .unwrap();
    let fixture = RegisteredPromptFixture::install(&pipeline, &temp.path().join("authority"));
    {
        let mut owner = pipeline.registry.lock().unwrap();
        let factor = owner
            .registry()
            .unwrap()
            .factor(&fixture.realization.factor_id)
            .unwrap();
        let mut expired = fixture.realization.clone();
        expired.realization_id = id("realization:expired");
        expired.expires_unix_ms = Some(2);
        let actor = id("publisher:test");
        let scope = digest("scope:expired");
        let binding = final_use_realization_binding(
            factor,
            &actor,
            scope,
            &expired,
            Some(&fixture.realization.realization_id),
        )
        .unwrap();
        owner
            .register_realization_payload_final_use_v2(
                &fixture.authority,
                &fixture.sign(binding, "expired", /*nonce*/ 75),
                &actor,
                scope,
                expired,
                b"Inspect actual evidence.".to_vec(),
                Some(fixture.realization.realization_id.clone()),
            )
            .unwrap();
    }
    let current = pipeline.current_registry().unwrap();
    let objective = digest("objective");
    let mut historical = fixture.request(objective);
    historical.now_unix_ms = 1;
    assert_eq!(
        pipeline
            .enumerate_candidates(historical.clone())
            .unwrap()
            .candidates
            .len(),
        1
    );
    source_error(
        pipeline
            .enumerate_current_candidates(objective, &current, historical)
            .unwrap_err(),
        "Registry(\"RequiredFactorUnavailable\")",
    );
}
