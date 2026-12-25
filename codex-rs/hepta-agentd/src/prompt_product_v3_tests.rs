use super::*;
use codex_hepta_contracts::PROVIDER_EVIDENCE_SCHEMA_VERSION;
use codex_hepta_contracts::ProviderRequestBinding;
use codex_hepta_contracts::ProviderRequestKind;
use codex_hepta_contracts::Sha256Digest;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn context() -> PromptRuntimeContextV3 {
    let payload = "historical source staging";
    PromptRuntimeContextV3::new(
        StableId::new("source-v3:compilation").expect("id"),
        digest("attachment"),
        Digest32::of_bytes(payload.as_bytes()),
        digest("source"),
        digest("profile"),
        digest("tokens"),
        payload.len() as u64,
        "fixture-model",
        10_000,
        payload,
    )
    .expect("metadata")
}

fn registry(temp: &tempfile::TempDir) -> Arc<Mutex<DurablePromptRegistry>> {
    Arc::new(Mutex::new(
        DurablePromptRegistry::open_state_dir(&temp.path().join("registry"), 16)
            .expect("real durable registry"),
    ))
}

fn request(context: &PromptRuntimeContextV3) -> PromptRuntimeFinalUseRequestV3 {
    PromptRuntimeFinalUseRequestV3 {
        compilation_id: context.compilation_id.clone(),
        context_binding_digest: context.binding_digest(),
        context_attachment_digest: context.context_attachment_digest,
        context_payload_digest: context.context_payload_digest,
        source_binding_digest: context.source_binding_digest,
        execution_profile_digest: context.execution_profile_digest,
        tokenization_proof_digest: context.tokenization_proof_digest,
        serialized_token_count: context.serialized_token_count,
        attempt_id: "source-v3-attempt".to_owned(),
        base_logical_request_sha256: codex_extension_api::ModelProviderSha256Digest::parse(
            digest("baseline").to_string(),
        )
        .expect("digest"),
        thread_id: "source-v3-thread".to_owned(),
        turn_id: "source-v3-turn".to_owned(),
        provider_id: "fixture-provider".to_owned(),
        model: "fixture-model".to_owned(),
        transport: codex_extension_api::ModelProviderTransport::Http,
    }
}

#[test]
fn original_schema_one_staging_metadata_reopens_without_send_evidence() {
    let temp = tempfile::tempdir().expect("temp");
    let registry = registry(&temp);
    let directory = temp.path().join("staging");
    let owner = AgentdPromptProductOwnerV3::open(registry.clone(), &directory).expect("owner");
    let context = context();
    let key = TurnKey {
        thread_id: "source-v3-thread".to_owned(),
        turn_id: "source-v3-turn".to_owned(),
    };
    let staged = stored_stage(&key, &context);
    owner
        .commit_durable(|state| {
            state.stages.insert(stage_id(&key), staged.clone());
            Ok(())
        })
        .expect("persist original bounded metadata");
    let before = std::fs::read(directory.join(STATE_FILE)).expect("state");
    let value: serde_json::Value = serde_json::from_slice(&before).expect("json");
    assert_eq!(value["schema"], 1);
    drop(owner);
    let reopened = AgentdPromptProductOwnerV3::open(registry, &directory).expect("reopen");
    assert!(matches!(
        reopened.prepare_context(PromptRuntimePrepareRequestV3 {
            thread_id: key.thread_id.clone(),
            turn_id: key.turn_id.clone(),
            model_context_window: Some(4096),
        }),
        Err(AgentdPromptProductErrorV3::RecompileRequired)
    ));
    let durable = reopened.durable.lock().expect("state");
    assert_eq!(durable.stages.get(&stage_id(&key)), Some(&staged));
    assert!(durable.dispatches.is_empty());
    assert!(durable.terminals.is_empty());
    drop(durable);
    drop(reopened);
    assert_eq!(
        std::fs::read(directory.join(STATE_FILE)).expect("state"),
        before
    );
}

#[test]
fn direct_physical_calls_refuse_without_registry_or_durable_mutation() {
    let temp = tempfile::tempdir().expect("temp");
    let registry = registry(&temp);
    let registry_before = registry
        .lock()
        .expect("registry")
        .registry()
        .expect("healthy registry")
        .snapshot_digest();
    let directory = temp.path().join("staging");
    let owner = AgentdPromptProductOwnerV3::open(registry.clone(), &directory).expect("owner");
    owner
        .store
        .persist(&DurableState::empty())
        .expect("empty state");
    let before = std::fs::read(directory.join(STATE_FILE)).expect("state");
    let context = context();
    let request = request(&context);
    assert!(matches!(
        owner.prepare_final_use(request.clone()),
        Err(AgentdPromptProductErrorV3::PhysicalSendUnavailable)
    ));
    // These are deliberately untrusted, well-shaped claims. They never enter
    // a prepared attempt or become an authority accepted by a physical send.
    let proof = PromptRuntimeFinalUseProofV3 {
        compilation_id: context.compilation_id.clone(),
        context_binding_digest: context.binding_digest(),
        context_payload_digest: context.context_payload_digest,
        source_binding_digest: context.source_binding_digest,
        execution_profile_digest: context.execution_profile_digest,
        tokenization_proof_digest: context.tokenization_proof_digest,
        preparation_digest: digest("untrusted-preparation"),
        authority_digest: digest("untrusted-authority"),
        serialized_token_count: context.serialized_token_count,
        attempt_id: request.attempt_id.clone(),
        thread_id: request.thread_id.clone(),
        turn_id: request.turn_id.clone(),
        provider_id: request.provider_id.clone(),
        model: request.model.clone(),
        prepared_unix_ms: 100,
    };
    proof
        .validate_for(&request)
        .expect("shape alone is not admission");
    let hash = Sha256Digest::for_bytes(b"negative input");
    let intent = ProviderInvocationIntent::for_host_attempt_id(
        &request.attempt_id,
        ProviderRequestBinding {
            schema_version: PROVIDER_EVIDENCE_SCHEMA_VERSION,
            thread_id: request.thread_id,
            turn_id: request.turn_id,
            host_request_binding_id_sha256: hash.clone(),
            request_kind: ProviderRequestKind::Turn,
            provider_id: request.provider_id,
            provider_config_sha256: hash.clone(),
            model: request.model,
            transport: ProviderTransport::Http,
            endpoint_sha256: hash.clone(),
            logical_request_sha256: hash.clone(),
            wire_semantic_sha256: hash.clone(),
            ephemeral_input_sha256: Some(Sha256Digest::for_bytes(
                context.developer_bundle().as_bytes(),
            )),
            ephemeral_input_witness_sha256: Some(hash),
            previous_response_id_sha256: None,
            generate: true,
        },
    );
    intent.validate().expect("well-shaped negative intent");
    assert!(matches!(
        owner.record_dispatch(PromptRuntimeDispatchRecordV3 {
            context,
            proof,
            intent: intent.clone(),
            dispatched_unix_ms: 100,
        }),
        Err(AgentdPromptProductErrorV3::PhysicalSendUnavailable)
    ));
    let receipt = ProviderInvocationReceipt::new(
        intent,
        ProviderTerminal::Rejected {
            reason_code: "unavailable_bridge".to_owned(),
        },
    );
    receipt.validate().expect("well-shaped negative receipt");
    assert!(matches!(
        owner.reconcile_provider_receipt(receipt, 100),
        Err(AgentdPromptProductErrorV3::PhysicalSendUnavailable)
    ));
    assert!(owner.live.lock().expect("live").prepared.is_empty());
    assert!(owner.durable.lock().expect("durable").dispatches.is_empty());
    assert!(owner.durable.lock().expect("durable").terminals.is_empty());
    assert_eq!(
        registry
            .lock()
            .expect("registry")
            .registry()
            .expect("healthy")
            .snapshot_digest(),
        registry_before
    );
    drop(owner);
    assert_eq!(
        std::fs::read(directory.join(STATE_FILE)).expect("state"),
        before
    );
}
