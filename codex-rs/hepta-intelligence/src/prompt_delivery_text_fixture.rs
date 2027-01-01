use std::cell::Cell;
use std::cell::RefCell;

use codex_hepta_context_compiler::ContextCompilerV2Error;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_context_compiler::canonical_context_text_serializer_digest_v3;
use codex_hepta_context_compiler::canonical_context_text_template_digest_v3;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_prompt_registry::DurablePromptRegistry;
use codex_hepta_prompt_registry::PromptModelTupleV2;
use codex_hepta_prompt_registry::PromptRealizationBindingV2;
use codex_hepta_prompt_registry::PromptRoleV2;
use codex_hepta_prompt_registry::final_use_realization_binding;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use crate::PromptRegistryCompilationRequestV2;
use crate::prompt_delivery::tests::CanonicalSelection;
use crate::prompt_delivery::tests::admitted_registry;
use crate::prompt_delivery::tests::canonical_selection;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid fixture identifier")
}

pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[derive(Default)]
pub(super) struct RecordingTokenizer {
    pub(super) calls: RefCell<Vec<Vec<u8>>>,
    pub(super) wrong_identity: bool,
    pub(super) drift_full_count: bool,
    full_counts: Cell<u64>,
}

impl ExactTokenizerV2 for RecordingTokenizer {
    fn tokenizer_digest(&self) -> Digest32 {
        digest(if self.wrong_identity {
            "wrong-tokenizer"
        } else {
            "tokenizer"
        })
    }

    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        // Test-only byte oracle: never a production generation tokenizer owner.
        self.calls.borrow_mut().push(bytes.to_vec());
        let count = u64::try_from(bytes.len()).expect("bounded fixture payload");
        if bytes.starts_with(b"hepta.context-canonical-text.v3\n") {
            let previous = self.full_counts.get();
            self.full_counts.set(previous + 1);
            if self.drift_full_count && previous > 0 {
                return Ok(count + 1);
            }
        }
        Ok(count)
    }
}

pub(super) struct TextFixture {
    pub(super) registry: DurablePromptRegistry,
    pub(super) tuple: PromptModelTupleV2,
    pub(super) profile: ContextModelProfileV2,
    pub(super) authority: FinalUseAuthority,
    pub(super) signing_key: SigningKey,
    pub(super) grant_now: u64,
}

impl TextFixture {
    pub(super) fn new(root: &std::path::Path, payload: &[u8], role: PromptRoleV2) -> Self {
        let (mut registry, mut tuple, authority, signing_key, grant_now) =
            admitted_registry(root, payload);
        tuple.template_digest = canonical_context_text_template_digest_v3();
        let profile = ContextModelProfileV2 {
            model_digest: tuple.model_digest,
            provider_id_digest: digest("provider"),
            provider_model_digest: tuple.model_digest,
            tokenizer_digest: tuple.tokenizer_digest,
            serializer_digest: canonical_context_text_serializer_digest_v3(),
            template_digest: tuple.template_digest,
            tool_schema_digest: tuple.tool_schema_digest,
            maximum_context_tokens: 4096,
        };
        tuple.context_profile_digest = profile.digest();
        let factor = registry
            .registry()
            .expect("current registry")
            .factor(&id("factor:verify"))
            .cloned()
            .expect("actual admitted factor");
        let realization = PromptRealizationBindingV2 {
            realization_id: id("realization:text:0"),
            factor_id: factor.factor_id.clone(),
            model_id: tuple.model_id.clone(),
            model_version: tuple.model_version.clone(),
            model_digest: tuple.model_digest,
            tokenizer_digest: tuple.tokenizer_digest,
            template_digest: tuple.template_digest,
            tool_schema_digest: tuple.tool_schema_digest,
            context_profile_digest: tuple.context_profile_digest,
            locale_id: tuple.locale_id.clone(),
            role,
            payload_digest: Digest32::of_bytes(payload),
            token_cost: u32::try_from(payload.len()).expect("bounded fixture payload"),
            expires_unix_ms: None,
        };
        let actor = id("publisher:text");
        let scope = digest("scope:text-realization");
        let binding = final_use_realization_binding(&factor, &actor, scope, &realization, None)
            .expect("actual realization authority binding");
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "review-authority:prompt".to_owned(),
            authority_epoch: 1,
            grant_id: "realization:text:0".to_owned(),
            nonce: [90; 32],
            binding,
            not_before_unix_ms: grant_now.saturating_sub(1_000),
            expires_at_unix_ms: grant_now + 30_000,
        };
        let signed = SignedFinalUseGrant {
            signature: signing_key
                .sign(&grant.signing_bytes().expect("realization signing bytes"))
                .to_bytes()
                .to_vec(),
            grant,
        };
        registry
            .register_realization_payload_final_use_v2(
                &authority,
                &signed,
                &actor,
                scope,
                realization,
                payload.to_vec(),
                None,
            )
            .expect("register exact text-profile bytes through the original final-use owner");
        Self {
            registry,
            tuple,
            profile,
            authority,
            signing_key,
            grant_now,
        }
    }

    pub(super) fn selection(&self) -> CanonicalSelection {
        canonical_selection(&self.registry, &self.tuple, 100)
    }

    pub(super) fn request(&self) -> PromptRegistryCompilationRequestV2 {
        PromptRegistryCompilationRequestV2 {
            compilation_id: id("compilation:text"),
            serialization_id: id("serialization:text"),
            attachment_id: id("attachment:text"),
            registry_model_tuple: self.tuple.clone(),
            context_model_profile: self.profile.clone(),
            now_unix_ms: 100,
            token_budget: 4096,
            truncation_policy_digest: digest("truncation"),
        }
    }
}
