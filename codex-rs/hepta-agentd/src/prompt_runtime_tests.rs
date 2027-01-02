use super::*;
use codex_hepta_prompt_optimizer::canonical::*;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;

use std::collections::BTreeSet;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_contracts::FinalUseAuthority;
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
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::PromptDeliveryObservationV1;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid id: {error}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

struct ByteTokenizer;

impl codex_hepta_context_compiler::ExactTokenizerV2 for ByteTokenizer {
    fn tokenizer_digest(&self) -> Digest32 {
        digest("tokenizer:agentd-product")
    }
    fn count_tokens(
        &self,
        bytes: &[u8],
    ) -> Result<u64, codex_hepta_context_compiler::ContextCompilerV2Error> {
        Ok(bytes.len() as u64)
    }
}

fn attachment() -> PromptRuntimeAttachmentV1 {
    PromptRuntimeAttachmentV1::new(
        id("compilation:agentd-prompt"),
        digest("attachment"),
        digest("payload"),
        "gpt-test",
        /*deadline_ms*/ 10_000,
        vec![
            PromptRuntimeDeveloperFragmentV1::new("Verify before mutation.")
                .unwrap_or_else(|error| panic!("fragment: {error}")),
        ],
    )
    .unwrap_or_else(|error| panic!("attachment: {error}"))
}

fn stage_raw(
    owner: &AgentdPromptRuntimeOwner,
    thread_id: &str,
    turn_id: &str,
    value: PromptRuntimeAttachmentV1,
) {
    owner
        .commit_state(|state| {
            state.staged.insert(
                PromptRuntimeKey {
                    thread_id: thread_id.to_owned(),
                    turn_id: turn_id.to_owned(),
                },
                value,
            );
            Ok(())
        })
        .unwrap_or_else(|error| panic!("stage raw: {error}"));
}

fn dispatch(
    value: &PromptRuntimeAttachmentV1,
    thread_id: &str,
    turn_id: &str,
    attempt_id: &str,
    request_binding_id: &str,
    provider_request_digest: Digest32,
) -> PromptRuntimeDispatchRecordV1 {
    PromptRuntimeDispatchRecordV1 {
        compilation_id: value.compilation_id.clone(),
        context_attachment_digest: value.context_attachment_digest,
        context_payload_digest: value.context_payload_digest,
        source_binding_digest: value.source_binding_digest,
        thread_id: thread_id.to_owned(),
        turn_id: turn_id.to_owned(),
        attempt_id: attempt_id.to_owned(),
        request_binding_id: request_binding_id.to_owned(),
        provider_request_digest,
        dispatched_unix_ms: 5,
    }
}

fn delivered_terminal(
    value: &PromptRuntimeAttachmentV1,
    attempt_id: &str,
    request_binding_id: &str,
    provider_request_digest: Digest32,
    observed_unix_ms: u64,
) -> PromptRuntimeTerminalRecordV1 {
    let observation = PromptDeliveryObservationV1 {
        compilation_id: value.compilation_id.clone(),
        provider_request_digest,
        delivered: true,
        rejected_reason: None,
        observed_token_positions: None,
        truncation_observed: false,
    };
    observation
        .validate()
        .unwrap_or_else(|error| panic!("observation: {error}"));
    PromptRuntimeTerminalRecordV1 {
        compilation_id: value.compilation_id.clone(),
        context_attachment_digest: value.context_attachment_digest,
        context_payload_digest: value.context_payload_digest,
        source_binding_digest: value.source_binding_digest,
        thread_id: "thread:one".to_owned(),
        turn_id: "turn:one".to_owned(),
        attempt_id: attempt_id.to_owned(),
        request_binding_id: request_binding_id.to_owned(),
        provider_request_digest,
        outcome: PromptRuntimeTerminalOutcomeV1::Delivered,
        end_turn: Some(true),
        terminal_reason_code: None,
        delivery_observation: Some(observation),
        completed_output: None,
        observed_unix_ms,
    }
}

#[test]
fn owner_drop_releases_retained_descriptor_without_releasing_successor_lock() {
    let temporary = tempfile::tempdir().expect("private owner directory");
    let root = temporary
        .path()
        .canonicalize()
        .expect("canonical owner directory")
        .join("prompt-runtime-lock");
    let first = AgentdPromptRuntimeOwner::open_state_dir(&root).expect("first owner");
    stage_raw(&first, "thread:one", "turn:one", attachment());
    // A duplicate retains the same open file description as a forked child.
    let retained = first
        .store
        .as_ref()
        .expect("durable owner")
        ._lock
        .try_clone()
        .expect("retain inherited descriptor");
    assert!(matches!(
        AgentdPromptRuntimeOwner::open_state_dir(&root),
        Err(AgentdPromptRuntimeError::StateLocked)
    ));
    drop(first);
    let successor = AgentdPromptRuntimeOwner::open_state_dir(&root).expect("successor owner");
    assert_eq!(successor.staged_count().expect("retained prompt"), 1);
    drop(retained);
    assert!(matches!(
        AgentdPromptRuntimeOwner::open_state_dir(&root),
        Err(AgentdPromptRuntimeError::StateLocked)
    ));
    drop(successor);
    let reopened = AgentdPromptRuntimeOwner::open_state_dir(&root).expect("successor exit");
    assert_eq!(reopened.staged_count().expect("retained prompt"), 1);
}

#[test]
fn staged_attachment_is_bound_to_exact_thread_and_turn() {
    let owner = AgentdPromptRuntimeOwner::new();
    stage_raw(&owner, "thread:one", "turn:one", attachment());

    let exact = owner
        .prepare(PromptRuntimePrepareRequest {
            thread_id: "thread:one".to_owned(),
            turn_id: "turn:one".to_owned(),
            model_context_window: Some(4096),
        })
        .unwrap_or_else(|error| panic!("prepare: {error}"));
    assert!(exact.is_some());

    let wrong_thread = owner
        .prepare(PromptRuntimePrepareRequest {
            thread_id: "thread:two".to_owned(),
            turn_id: "turn:one".to_owned(),
            model_context_window: Some(4096),
        })
        .unwrap_or_else(|error| panic!("prepare: {error}"));
    assert!(wrong_thread.is_none());
}

#[test]
fn non_dispatch_terminal_is_idempotent_and_retains_stage_for_retry() {
    let owner = AgentdPromptRuntimeOwner::new();
    let value = attachment();
    stage_raw(&owner, "thread:one", "turn:one", value.clone());
    let provider_request_digest = digest("provider-request");
    owner
        .record_dispatch(dispatch(
            &value,
            "thread:one",
            "turn:one",
            "attempt:one",
            "request:one",
            provider_request_digest,
        ))
        .unwrap_or_else(|error| panic!("dispatch: {error}"));
    let record = PromptRuntimeTerminalRecordV1 {
        compilation_id: value.compilation_id.clone(),
        context_attachment_digest: value.context_attachment_digest,
        context_payload_digest: value.context_payload_digest,
        source_binding_digest: value.source_binding_digest,
        thread_id: "thread:one".to_owned(),
        turn_id: "turn:one".to_owned(),
        attempt_id: "attempt:one".to_owned(),
        request_binding_id: "request:one".to_owned(),
        provider_request_digest,
        outcome: PromptRuntimeTerminalOutcomeV1::NotDispatched,
        end_turn: None,
        terminal_reason_code: Some("cancelled_before_send".to_owned()),
        delivery_observation: None,
        completed_output: None,
        observed_unix_ms: 10,
    };
    owner
        .record(record.clone())
        .unwrap_or_else(|error| panic!("record: {error}"));
    owner
        .record(record.clone())
        .unwrap_or_else(|error| panic!("idempotent record: {error}"));
    assert_eq!(
        owner
            .terminal_record("attempt:one")
            .unwrap_or_else(|error| panic!("terminal lookup: {error}")),
        Some(record)
    );
    assert_eq!(
        owner
            .staged_count()
            .unwrap_or_else(|error| panic!("staged count: {error}")),
        1
    );
    assert!(
        owner
            .prepare(PromptRuntimePrepareRequest {
                thread_id: "thread:one".to_owned(),
                turn_id: "turn:one".to_owned(),
                model_context_window: Some(4096),
            })
            .unwrap_or_else(|error| panic!("retry prepare: {error}"))
            .is_some()
    );
}

#[test]
fn final_delivered_terminal_releases_staged_turn() {
    let owner = AgentdPromptRuntimeOwner::new();
    let value = attachment();
    stage_raw(&owner, "thread:one", "turn:one", value.clone());
    let provider_request_digest = digest("provider-request-final");
    owner
        .record_dispatch(dispatch(
            &value,
            "thread:one",
            "turn:one",
            "attempt:final",
            "request:final",
            provider_request_digest,
        ))
        .unwrap_or_else(|error| panic!("dispatch: {error}"));
    owner
        .record(delivered_terminal(
            &value,
            "attempt:final",
            "request:final",
            provider_request_digest,
            /*observed_unix_ms*/ 11,
        ))
        .unwrap_or_else(|error| panic!("record: {error}"));
    assert_eq!(
        owner
            .staged_count()
            .unwrap_or_else(|error| panic!("staged count: {error}")),
        0
    );
}

#[test]
fn not_dispatched_retry_then_final_delivery_reopens_without_stale_stage_requirement() {
    let temporary = tempfile::tempdir().unwrap_or_else(|error| panic!("tempdir: {error}"));
    let root = temporary.path().join("prompt-runtime");
    let value = attachment();
    let first_digest = digest("provider-request-not-dispatched");
    let second_digest = digest("provider-request-retry-final");
    {
        let owner = AgentdPromptRuntimeOwner::open_state_dir(&root)
            .unwrap_or_else(|error| panic!("open owner: {error}"));
        stage_raw(&owner, "thread:one", "turn:one", value.clone());
        owner
            .record_dispatch(dispatch(
                &value,
                "thread:one",
                "turn:one",
                "attempt:first",
                "request:first",
                first_digest,
            ))
            .unwrap_or_else(|error| panic!("first dispatch: {error}"));
        owner
            .record(PromptRuntimeTerminalRecordV1 {
                compilation_id: value.compilation_id.clone(),
                context_attachment_digest: value.context_attachment_digest,
                context_payload_digest: value.context_payload_digest,
                source_binding_digest: value.source_binding_digest,
                thread_id: "thread:one".to_owned(),
                turn_id: "turn:one".to_owned(),
                attempt_id: "attempt:first".to_owned(),
                request_binding_id: "request:first".to_owned(),
                provider_request_digest: first_digest,
                outcome: PromptRuntimeTerminalOutcomeV1::NotDispatched,
                end_turn: None,
                terminal_reason_code: Some("pre_send_cancel".to_owned()),
                delivery_observation: None,
                completed_output: None,
                observed_unix_ms: 10,
            })
            .unwrap_or_else(|error| panic!("not-dispatched record: {error}"));
        owner
            .record_dispatch(dispatch(
                &value,
                "thread:one",
                "turn:one",
                "attempt:second",
                "request:second",
                second_digest,
            ))
            .unwrap_or_else(|error| panic!("second dispatch: {error}"));
        owner
            .record(delivered_terminal(
                &value,
                "attempt:second",
                "request:second",
                second_digest,
                /*observed_unix_ms*/ 11,
            ))
            .unwrap_or_else(|error| panic!("delivered record: {error}"));
        assert_eq!(
            owner
                .staged_count()
                .unwrap_or_else(|error| panic!("staged count: {error}")),
            0
        );
    }

    let reopened = AgentdPromptRuntimeOwner::open_state_dir(&root)
        .unwrap_or_else(|error| panic!("reopen owner: {error}"));
    assert_eq!(
        reopened
            .staged_count()
            .unwrap_or_else(|error| panic!("staged count: {error}")),
        0
    );
    assert_eq!(
        reopened
            .terminal_record("attempt:first")
            .unwrap_or_else(|error| panic!("first terminal: {error}"))
            .map(|record| record.outcome),
        Some(PromptRuntimeTerminalOutcomeV1::NotDispatched)
    );
    assert_eq!(
        reopened
            .terminal_record("attempt:second")
            .unwrap_or_else(|error| panic!("second terminal: {error}"))
            .map(|record| record.outcome),
        Some(PromptRuntimeTerminalOutcomeV1::Delivered)
    );
}

#[test]
fn dispatch_without_terminal_reopens_as_unknown_and_blocks_blind_retry() {
    let temporary = tempfile::tempdir().unwrap_or_else(|error| panic!("tempdir: {error}"));
    let root = temporary.path().join("prompt-runtime");
    let value = attachment();
    {
        let owner = AgentdPromptRuntimeOwner::open_state_dir(&root)
            .unwrap_or_else(|error| panic!("open owner: {error}"));
        stage_raw(&owner, "thread:one", "turn:one", value.clone());
        owner
            .record_dispatch(dispatch(
                &value,
                "thread:one",
                "turn:one",
                "attempt:unknown",
                "request:unknown",
                digest("provider-request-unknown"),
            ))
            .unwrap_or_else(|error| panic!("dispatch: {error}"));
    }

    let reopened = AgentdPromptRuntimeOwner::open_state_dir(&root)
        .unwrap_or_else(|error| panic!("reopen owner: {error}"));
    assert!(
        reopened
            .prepare(PromptRuntimePrepareRequest {
                thread_id: "thread:one".to_owned(),
                turn_id: "turn:one".to_owned(),
                model_context_window: Some(4096),
            })
            .is_err()
    );
    assert!(
        reopened
            .dispatch_record("attempt:unknown")
            .unwrap_or_else(|error| panic!("dispatch lookup: {error}"))
            .is_some()
    );
    assert!(
        reopened
            .terminal_record("attempt:unknown")
            .unwrap_or_else(|error| panic!("terminal lookup: {error}"))
            .is_none()
    );
}

#[test]
fn indeterminate_terminal_reopens_blocked_and_reconciles_monotonically() {
    let temporary = tempfile::tempdir().unwrap_or_else(|error| panic!("tempdir: {error}"));
    let root = temporary.path().join("prompt-runtime");
    let value = attachment();
    let provider_request_digest = digest("provider-request-indeterminate");
    {
        let owner = AgentdPromptRuntimeOwner::open_state_dir(&root)
            .unwrap_or_else(|error| panic!("open owner: {error}"));
        stage_raw(&owner, "thread:one", "turn:one", value.clone());
        owner
            .record_dispatch(dispatch(
                &value,
                "thread:one",
                "turn:one",
                "attempt:indeterminate",
                "request:indeterminate",
                provider_request_digest,
            ))
            .unwrap_or_else(|error| panic!("dispatch: {error}"));
        owner
            .record(PromptRuntimeTerminalRecordV1 {
                compilation_id: value.compilation_id.clone(),
                context_attachment_digest: value.context_attachment_digest,
                context_payload_digest: value.context_payload_digest,
                source_binding_digest: value.source_binding_digest,
                thread_id: "thread:one".to_owned(),
                turn_id: "turn:one".to_owned(),
                attempt_id: "attempt:indeterminate".to_owned(),
                request_binding_id: "request:indeterminate".to_owned(),
                provider_request_digest,
                outcome: PromptRuntimeTerminalOutcomeV1::Indeterminate,
                end_turn: None,
                terminal_reason_code: Some("ack_lost".to_owned()),
                delivery_observation: None,
                completed_output: None,
                observed_unix_ms: 10,
            })
            .unwrap_or_else(|error| panic!("indeterminate record: {error}"));
    }

    let reopened = AgentdPromptRuntimeOwner::open_state_dir(&root)
        .unwrap_or_else(|error| panic!("reopen owner: {error}"));
    assert!(
        reopened
            .prepare(PromptRuntimePrepareRequest {
                thread_id: "thread:one".to_owned(),
                turn_id: "turn:one".to_owned(),
                model_context_window: Some(4096),
            })
            .is_err()
    );
    reopened
        .record(delivered_terminal(
            &value,
            "attempt:indeterminate",
            "request:indeterminate",
            provider_request_digest,
            /*observed_unix_ms*/ 11,
        ))
        .unwrap_or_else(|error| panic!("reconcile delivered: {error}"));
    assert_eq!(
        reopened
            .staged_count()
            .unwrap_or_else(|error| panic!("staged count: {error}")),
        0
    );
    assert_eq!(
        reopened
            .terminal_record("attempt:indeterminate")
            .unwrap_or_else(|error| panic!("terminal: {error}"))
            .map(|record| record.outcome),
        Some(PromptRuntimeTerminalOutcomeV1::Delivered)
    );
}

#[test]
fn post_rename_ack_loss_poison_reopens_to_dispatch_claim_not_absent() {
    let temporary = tempfile::tempdir().unwrap_or_else(|error| panic!("tempdir: {error}"));
    let root = temporary.path().join("prompt-runtime");
    let value = attachment();
    {
        let owner = AgentdPromptRuntimeOwner::open_state_dir(&root)
            .unwrap_or_else(|error| panic!("open owner: {error}"));
        stage_raw(&owner, "thread:one", "turn:one", value.clone());
        owner.fail_directory_sync_after_rename_once();
        assert!(
            owner
                .record_dispatch(dispatch(
                    &value,
                    "thread:one",
                    "turn:one",
                    "attempt:ack-loss",
                    "request:ack-loss",
                    digest("provider-request-ack-loss"),
                ))
                .is_err()
        );
        assert!(owner.requires_reopen());
    }

    let reopened = AgentdPromptRuntimeOwner::open_state_dir(&root)
        .unwrap_or_else(|error| panic!("reopen owner: {error}"));
    assert!(
        reopened
            .dispatch_record("attempt:ack-loss")
            .unwrap_or_else(|error| panic!("dispatch lookup: {error}"))
            .is_some()
    );
    assert!(
        reopened
            .prepare(PromptRuntimePrepareRequest {
                thread_id: "thread:one".to_owned(),
                turn_id: "turn:one".to_owned(),
                model_context_window: Some(4096),
            })
            .is_err()
    );
}

fn with_prompt_pipeline_fixture(
    case: impl FnOnce(
        &AgentdPromptPipelineOwner,
        &SelectedPromptPortfolioV1,
        &PromptExerciseRequestV1,
        codex_hepta_intelligence::PromptRegistryCompilationRequestV2,
        u64,
        &[u8],
        &Path,
    ),
) {
    let _ = with_retained_prompt_pipeline_fixture(case);
}

fn with_retained_prompt_pipeline_fixture<T>(
    case: impl FnOnce(
        &AgentdPromptPipelineOwner,
        &SelectedPromptPortfolioV1,
        &PromptExerciseRequestV1,
        codex_hepta_intelligence::PromptRegistryCompilationRequestV2,
        u64,
        &[u8],
        &Path,
    ) -> T,
) -> (T, tempfile::TempDir) {
    with_retained_prompt_pipeline_fixture_for_objective(
        digest("objective:agentd-product"),
        /*use_wall_clock*/ false,
        case,
    )
}

fn with_retained_prompt_pipeline_fixture_for_objective<T>(
    objective_digest: Digest32,
    use_wall_clock: bool,
    case: impl FnOnce(
        &AgentdPromptPipelineOwner,
        &SelectedPromptPortfolioV1,
        &PromptExerciseRequestV1,
        codex_hepta_intelligence::PromptRegistryCompilationRequestV2,
        u64,
        &[u8],
        &Path,
    ) -> T,
) -> (T, tempfile::TempDir) {
    let temporary = tempfile::tempdir().unwrap_or_else(|error| panic!("tempdir: {error}"));
    let registry_root = temporary.path().join("prompt-registry");
    let runtime_root = temporary.path().join("prompt-runtime");
    let authority_root = temporary.path().join("prompt-authority");
    let pipeline = AgentdPromptPipelineOwner::open_state_dirs(
        &registry_root,
        &runtime_root,
        /*maximum_registry_records*/ 64,
    )
    .unwrap_or_else(|error| panic!("pipeline owner: {error}"));
    let payload = b"Inspect evidence before mutation.";
    let factor = PromptFactor {
        factor_id: id("factor:agentd-product"),
        proposer_id: id("proposer:agentd-product"),
        semantic_version: id("v1"),
        semantic_purpose: "inspect evidence before mutation".to_owned(),
        authority_class: "registered_prompt_factor".to_owned(),
        eligible_objective_dimensions: vec![id("dimension:truth")],
        content_digest: digest("factor:agentd-product"),
        source: FactorSource::GovernedInternal,
        lifecycle: Lifecycle::Draft,
    };
    let signing_key = SigningKey::from_bytes(&[61; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        &authority_root,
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
        final_use_admission_binding(&factor, &reviewer, admission_scope, admission_evidence)
            .unwrap_or_else(|error| panic!("admission binding: {error}"));
    let admission_grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "review-authority:agentd-prompt".to_owned(),
        authority_epoch: 1,
        grant_id: "grant:agentd-prompt-admission".to_owned(),
        nonce: [62; 32],
        binding: admission_binding,
        not_before_unix_ms: wall_now.saturating_sub(1_000),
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

    let tuple = PromptModelTupleV2 {
        model_id: id("model:agentd-product"),
        model_version: "2026-09-20".to_owned(),
        model_digest: digest("model:agentd-product"),
        tokenizer_digest: digest("tokenizer:agentd-product"),
        template_digest: digest("template:agentd-product"),
        tool_schema_digest: digest("tool-schema:agentd-product"),
        context_profile_digest: digest("context-profile:agentd-product"),
        locale_id: id("locale:en-US"),
    };
    let realization = PromptRealizationBindingV2 {
        realization_id: id("realization:agentd-product"),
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
        token_cost: u32::try_from(payload.len()).expect("bounded test payload"),
        expires_unix_ms: None,
    };
    let publisher = id("publisher:agentd-prompt");
    let realization_scope = digest("scope:agentd-prompt-realization");

    {
        let mut registry = pipeline
            .registry
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        registry
            .register_factor(factor.clone())
            .unwrap_or_else(|error| panic!("register factor: {error}"));
        registry
            .admit_factor_final_use(
                &authority,
                &signed_admission,
                &factor.factor_id,
                admission_scope,
                admission_evidence,
            )
            .unwrap_or_else(|error| panic!("admit factor: {error}"));
        let admitted_factor = registry
            .registry()
            .unwrap_or_else(|error| panic!("registry read: {error}"))
            .factor(&factor.factor_id)
            .cloned()
            .unwrap_or_else(|| panic!("admitted factor missing"));
        let realization_binding = final_use_realization_binding(
            &admitted_factor,
            &publisher,
            realization_scope,
            &realization,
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
            not_before_unix_ms: wall_now.saturating_sub(1_000),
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
    }

    // The canonical runner revalidates against SystemTime. Its fixture must
    // enumerate, expire, exercise, and compile on that same clock.
    let logical_now = if use_wall_clock { wall_now } else { 100 };
    let candidates = pipeline
        .enumerate_candidates(PromptEnumerationRequestV1 {
            set_id: id("enumeration:agentd-product"),
            objective_digest,
            state_digest: digest("state:agentd-product"),
            generation_vector_digest: digest("generation:agentd-product"),
            model_tuple: tuple.clone(),
            now_unix_ms: logical_now,
            required_factor_ids: vec![factor.factor_id.clone()],
            maximum_candidates: 8,
            selection_grammar_digest: digest("grammar:agentd-product"),
        })
        .unwrap_or_else(|error| panic!("enumerate: {error}"));
    assert_eq!(candidates.candidates[0].realization, realization);
    let portfolio = SelectedPromptPortfolioV1 {
        receipt: PromptPortfolioReceiptV1 {
            portfolio_id: id("portfolio:agentd-product"),
            candidate_set_digest: candidates.receipt.receipt_digest,
            factor_ids: vec![factor.factor_id],
            interaction_digest: digest("interaction"),
            expected_utility_q32: FixedQ32::ONE,
            total_token_upper_bound: realization.token_cost,
            valid_until_unix_ms: logical_now + 10_000,
            receipt_digest: digest("portfolio-receipt"),
            authority: AuthorityPosture::DENY_ALL,
        },
        selected: candidates.candidates,
        objective_digest,
        state_digest: digest("state:agentd-product"),
        model_tuple: tuple.clone(),
        model_tuple_digest: tuple.digest(),
        generation_vector_digest: digest("generation:agentd-product"),
        pricing_set_digest: digest("pricing-set"),
        graph_generation_digest: digest("graph-generation"),
        selection_method: PromptSelectionMethodV1::GreedyPrerequisiteBundleV1,
        optimality: PromptOptimalityDisclosureV1::HeuristicNoCertificate,
    };
    let exercise_request = PromptExerciseRequestV1 {
        decision_boundary: PromptDecisionBoundaryV1::BeforeModelOrToolDispatch,
        current_state_digest: portfolio.state_digest,
        generation_vector_digest: portfolio.generation_vector_digest,
        model_tuple: tuple.clone(),
        now_unix_ms: logical_now,
        wait_value_q32: FixedQ32::ZERO,
        policy_digest: digest("exercise-policy"),
    };

    let compilation_request = codex_hepta_intelligence::PromptRegistryCompilationRequestV2 {
        compilation_id: id("compilation:agentd-product"),
        serialization_id: id("serialization:agentd-product"),
        attachment_id: id("attachment:agentd-product"),
        registry_model_tuple: tuple.clone(),
        context_model_profile: ContextModelProfileV2 {
            model_digest: tuple.model_digest,
            provider_id_digest: digest("provider:agentd-product"),
            provider_model_digest: digest("gpt-test"),
            tokenizer_digest: tuple.tokenizer_digest,
            serializer_digest: digest("serializer:agentd-product"),
            template_digest: tuple.template_digest,
            tool_schema_digest: tuple.tool_schema_digest,
            maximum_context_tokens: 4096,
        },
        now_unix_ms: logical_now,
        token_budget: 4096,
        truncation_policy_digest: digest("truncation:agentd-product"),
    };
    let result = case(
        &pipeline,
        &portfolio,
        &exercise_request,
        compilation_request,
        wall_now,
        payload,
        &runtime_root,
    );
    drop(pipeline);
    (result, temporary)
}

#[test]
fn named_agentd_pipeline_stages_exact_registry_bytes_for_app_server_host() {
    with_prompt_pipeline_fixture(
        |pipeline, portfolio, exercise_request, compilation_request, wall_now, payload, _| {
            let disposition = pipeline
                .compile_and_stage(
                    "thread:product",
                    "turn:product",
                    "gpt-test",
                    wall_now + 60_000,
                    portfolio,
                    exercise_request,
                    compilation_request,
                    &ByteTokenizer,
                )
                .unwrap_or_else(|error| panic!("compile and stage: {error}"));
            assert_eq!(disposition, PromptRuntimeStageDisposition::Inserted);

            let runtime = pipeline.runtime_owner();
            let staged = runtime
                .prepare(PromptRuntimePrepareRequest {
                    thread_id: "thread:product".to_owned(),
                    turn_id: "turn:product".to_owned(),
                    model_context_window: Some(128),
                })
                .unwrap_or_else(|error| panic!("prepare staged product prompt: {error}"))
                .unwrap_or_else(|| panic!("staged attachment missing"));
            assert_eq!(staged.developer_fragments.len(), 1);
            assert_eq!(staged.developer_fragments[0].text.as_bytes(), payload);
        },
    );
}

#[cfg(windows)]
#[test]
fn windows_prompt_runtime_private_owner_reopens_without_reset_or_acl_waiver() {
    let temp = tempfile::tempdir().unwrap_or_else(|error| panic!("fixture: {error}"));
    let root = temp.path().join("prompt-runtime-owner");
    let (mut store, initial) =
        PromptRuntimeStore::open(&root).unwrap_or_else(|error| panic!("secure open: {error}"));
    assert_eq!(initial, PromptRuntimeState::default());
    store
        .persist(&initial)
        .unwrap_or_else(|error| panic!("private durable persist: {error}"));
    drop(store);
    let (reopened, state) =
        PromptRuntimeStore::open(&root).unwrap_or_else(|error| panic!("secure reopen: {error}"));
    assert_eq!(state, PromptRuntimeState::default());
    drop(reopened);

    // An on-disk hardlink must not let a second name mutate the same state
    // inode. The owner refuses it, even if the owner SID matches.
    std::fs::hard_link(root.join(STATE_FILE), root.join("linked-state"))
        .unwrap_or_else(|error| panic!("hardlink fixture: {error}"));
    assert!(matches!(
        PromptRuntimeStore::open(&root),
        Err(AgentdPromptRuntimeError::Unavailable)
    ));
}

#[cfg(windows)]
#[test]
fn windows_prompt_runtime_existing_insecure_directory_is_never_repaired() {
    let temp = tempfile::tempdir().unwrap_or_else(|error| panic!("fixture: {error}"));
    let root = temp.path().join("inherited-prompt-runtime");
    std::fs::create_dir(&root).unwrap_or_else(|error| panic!("directory: {error}"));
    // A normal inherited ACL may be private or public depending on runner
    // identity. Never silently reset the ACL: compare the handle owner's
    // fail-closed verdict to the canonical audited NTFS verifier.
    let direct = codex_utils_path::open_private_state_directory(&root);
    let opened = PromptRuntimeStore::open(&root);
    assert_eq!(opened.is_ok(), direct.is_ok());
}

#[test]
fn owner_remains_send_sync_with_fault_injection() {
    fn assert_send_sync<T: Send + Sync>() {}
    assert_send_sync::<super::AgentdPromptRuntimeOwner>();
}

#[path = "prompt_runtime_model_tests.rs"]
mod model_binding;

#[path = "prompt_runtime_compilation_tests.rs"]
mod current_compilation;

/// Qualification data only: original durable registry, optimizer and compiler.
pub(crate) fn canonical_prompt_fixture(
    objective_digest: Digest32,
) -> (
    Arc<AgentdPromptPipelineOwner>,
    AgentdCurrentPromptCompilationV1,
    tempfile::TempDir,
) {
    let ((portfolio, exercise, request), directory) =
        with_retained_prompt_pipeline_fixture_for_objective(
            objective_digest,
            /*use_wall_clock*/ true,
            |_, portfolio, exercise, request, _, _, _| {
                (portfolio.clone(), exercise.clone(), request)
            },
        );
    let owner = Arc::new(
        AgentdPromptPipelineOwner::open_state_dirs(
            &directory.path().join("prompt-registry"),
            &directory.path().join("prompt-runtime"),
            /*maximum_registry_records*/ 64,
        )
        .expect("reopened original fixture owner"),
    );
    let compilation = owner
        .compile_current_context(&portfolio, &exercise, request, &ByteTokenizer)
        .expect("real current Context V2 compilation");
    (owner, compilation, directory)
}

#[path = "prompt_runtime_completed_output_tests.rs"]
mod completed_output;
