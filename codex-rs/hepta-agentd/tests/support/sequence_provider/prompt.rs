//! Fixture registration through the original durable Prompt owner before daemon startup.
//! Adapted from prompt_runtime_registry_tests.rs; no live second writer is opened.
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
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use codex_hepta_prompt_optimizer::canonical::PromptEnumerationRequestV1;
use codex_hepta_prompt_registry::DurablePromptRegistry;
use codex_hepta_types::Digest32;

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
    pub(crate) fn install(owner: &mut DurablePromptRegistry, authority_root: &Path) -> Self {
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
        let now = super::now_ms().unwrap();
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
            now_unix_ms: super::now_ms().unwrap(),
            required_factor_ids: vec![self.realization.factor_id.clone()],
            maximum_candidates: 1,
            selection_grammar_digest: digest("grammar"),
        }
    }
}
