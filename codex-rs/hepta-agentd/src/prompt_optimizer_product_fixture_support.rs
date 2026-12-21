use std::collections::BTreeSet;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_prompt_registry::DurablePromptRegistry;
use codex_hepta_prompt_registry::PromptFactor;
use codex_hepta_prompt_registry::PromptModelTupleV2;
use codex_hepta_prompt_registry::PromptRealizationBindingV2;
use codex_hepta_prompt_registry::final_use_admission_binding;
use codex_hepta_prompt_registry::final_use_realization_binding;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid id: {error}"))
}

pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) fn model_tuple() -> PromptModelTupleV2 {
    PromptModelTupleV2 {
        model_id: id("model:agentd-product"),
        model_version: "2026-09-26".to_owned(),
        model_digest: digest("model:agentd-product"),
        tokenizer_digest: digest("tokenizer:agentd-product"),
        template_digest: digest("template:agentd-product"),
        tool_schema_digest: digest("tool-schema:agentd-product"),
        context_profile_digest: digest("context-profile:agentd-product"),
        locale_id: id("locale:en-US"),
    }
}

pub(super) fn trusted_signer(
    principal_id: &str,
    controller_id: &str,
    seed: u8,
    role: LearningEvidenceRoleV1,
    scope_digest: Digest32,
) -> TrustedLearningSignerV1 {
    let key = SigningKey::from_bytes(&[seed; 32]);
    TrustedLearningSignerV1 {
        principal: AuthenticatedPrincipalV1 {
            principal_id: id(principal_id),
            credential_chain_digest: digest(&format!("credential:{principal_id}")),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            scope_digest,
            authority_epoch: 7,
            authenticated_at: 1,
            expires_at: 10_000,
        },
        controller_id: id(controller_id),
        verifying_key: key.verifying_key().to_bytes(),
        roles: vec![role],
        revoked_at: None,
    }
}

pub(super) fn sign_evidence(
    verifier: &LearningEvidenceVerifierV1,
    principal_id: &str,
    seed: u8,
    role: LearningEvidenceRoleV1,
    payload: &[u8],
) -> SignedLearningEvidenceV1 {
    let mut evidence = SignedLearningEvidenceV1 {
        evidence_id: id(&format!(
            "evidence:{principal_id}:{}",
            Digest32::of_bytes(payload)
        )),
        principal_id: id(principal_id),
        role,
        trust_digest: verifier.trust_digest(),
        scope_digest: verifier.scope_digest(),
        objective_digest: verifier.objective_digest(),
        authority_epoch: verifier.authority_epoch(),
        issued_at: 10,
        expires_at: 5_000,
        payload_digest: Digest32::of_bytes(payload),
        signature: [0; 64],
    };
    evidence.signature = SigningKey::from_bytes(&[seed; 32])
        .sign(&evidence.signing_bytes())
        .to_bytes();
    evidence
}

#[cfg(test)]
pub(super) fn install_prompt_registry(
    registry_root: &std::path::Path,
    authority_root: &std::path::Path,
    tuple: &PromptModelTupleV2,
    factor: &PromptFactor,
    realization: &PromptRealizationBindingV2,
    payload: &[u8],
) {
    let mut registry =
        DurablePromptRegistry::open_state_dir(registry_root, /*maximum_records*/ 64)
            .unwrap_or_else(|error| panic!("registry: {error}"));
    registry
        .register_factor(factor.clone())
        .unwrap_or_else(|error| panic!("register factor: {error}"));

    let signing_key = SigningKey::from_bytes(&[61; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        authority_root,
        "review-authority:agentd-prompt".to_owned(),
        signing_key.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .unwrap_or_else(|error| panic!("authority: {error}"));
    let wall_now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_else(|error| panic!("clock: {error}"))
        .as_millis() as u64;
    let reviewer = id("reviewer:agentd-prompt");
    let admission_scope = digest("scope:agentd-prompt-admission");
    let admission_evidence = digest("evidence:agentd-prompt");
    let admission_binding =
        final_use_admission_binding(factor, &reviewer, admission_scope, admission_evidence)
            .unwrap_or_else(|error| panic!("admission binding: {error}"));
    let admission_grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "review-authority:agentd-prompt".to_owned(),
        authority_epoch: 1,
        grant_id: "grant:agentd-prompt-admission".to_owned(),
        nonce: [62; 32],
        binding: admission_binding,
        not_before_unix_ms: wall_now.saturating_sub(/*rhs*/ 1_000),
        expires_at_unix_ms: wall_now + 30_000,
    };
    let signed_admission = SignedFinalUseGrant {
        signature: signing_key
            .sign(
                &admission_grant
                    .signing_bytes()
                    .unwrap_or_else(|error| panic!("admission signing bytes: {error}")),
            )
            .to_bytes()
            .to_vec(),
        grant: admission_grant,
    };
    registry
        .admit_factor_final_use(
            &authority,
            &signed_admission,
            &factor.factor_id,
            admission_scope,
            admission_evidence,
        )
        .unwrap_or_else(|error| panic!("admit factor: {error}"));
    let admitted = registry
        .registry()
        .unwrap_or_else(|error| panic!("registry read: {error}"))
        .factor(&factor.factor_id)
        .cloned()
        .unwrap_or_else(|| panic!("admitted factor missing"));
    let publisher = id("publisher:agentd-prompt");
    let realization_scope = digest("scope:agentd-prompt-realization");
    let realization_binding = final_use_realization_binding(
        &admitted,
        &publisher,
        realization_scope,
        realization,
        /*supersedes_realization_id*/ None,
    )
    .unwrap_or_else(|error| panic!("realization binding: {error}"));
    let realization_grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "review-authority:agentd-prompt".to_owned(),
        authority_epoch: 1,
        grant_id: "grant:agentd-prompt-realization".to_owned(),
        nonce: [63; 32],
        binding: realization_binding,
        not_before_unix_ms: wall_now.saturating_sub(/*rhs*/ 1_000),
        expires_at_unix_ms: wall_now + 30_000,
    };
    let signed_realization = SignedFinalUseGrant {
        signature: signing_key
            .sign(
                &realization_grant
                    .signing_bytes()
                    .unwrap_or_else(|error| panic!("realization signing bytes: {error}")),
            )
            .to_bytes()
            .to_vec(),
        grant: realization_grant,
    };
    registry
        .register_realization_payload_final_use_v2(
            &authority,
            &signed_realization,
            &publisher,
            realization_scope,
            realization.clone(),
            payload.to_vec(),
            /*supersedes_realization_id*/ None,
        )
        .unwrap_or_else(|error| panic!("register realization: {error}"));
    assert_eq!(tuple.model_id, realization.model_id);
    assert_eq!(tuple.model_version, realization.model_version);
    assert_eq!(tuple.model_digest, realization.model_digest);
    assert_eq!(tuple.tokenizer_digest, realization.tokenizer_digest);
    assert_eq!(tuple.template_digest, realization.template_digest);
    assert_eq!(tuple.tool_schema_digest, realization.tool_schema_digest);
    assert_eq!(
        tuple.context_profile_digest,
        realization.context_profile_digest
    );
    assert_eq!(tuple.locale_id, realization.locale_id);
}
