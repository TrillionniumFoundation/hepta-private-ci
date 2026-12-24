//! Authored canonical numeric parents and small DTO controls are not production
//! grants. The current-Replay helper is called with a private observation from
//! the real Agentd/App Server transport fixture, whose provider is mocked.

use super::*;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::CellHeadRidgeError;
use codex_hepta_neuron::CellHeadRidgePlanV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::fit_cell_head_action_only_ridge;

const Q: i64 = 1 << 24;
const NUMERIC_BYTES: usize = (257 + 64 + 64) * 8;

fn parent(generation: u64, cell: &str, encoder: Digest32) -> Result<CellHeadArtifactV1> {
    let cell = StableId::new(cell)?;
    let generation = Generation::new(generation)?;
    let weights = vec![0; 4 * 64];
    // The parent prefers action 1; the actual teacher fixture chooses action 0.
    let biases = vec![0, Q, Q / 4, Q / 8];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, /*input_width*/ 64, /*action_width*/ 2, &weights,
        &biases, Q,
    );
    Ok(CellHeadArtifactV1::from_head(CellHeadV1::new(
        cell, generation, encoder, digest, /*input_width*/ 64, /*action_width*/ 2,
        weights, biases, Q,
    )?))
}

pub(super) fn profile() -> Result<NativeFiniteCellProfileV1> {
    NativeFiniteCellProfileV1::new(
        parent(
            /*generation*/ 7,
            "finite-byte64-head",
            native_byte_class64_feature_space_digest_v1(),
        )?,
        vec![StableId::new("read")?, StableId::new("abstain")?],
        FederationConsumerAccess::new(
            AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?,
            Sha256Digest::for_bytes(b"finite-byte64-consumer-workspace"),
        ),
    )
}

fn config() -> NativeWorkerConfig {
    NativeWorkerConfig {
        #[cfg(not(windows))]
        agentd_socket: PathBuf::from("/tmp/native-cell-input-test.sock"),
        #[cfg(windows)]
        agentd_socket: std::env::temp_dir().join("native-cell-input-test.sock"),
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap(),
        generation: 1,
        model: "provider-model".into(),
        timeout: Duration::from_secs(/*secs*/ 20),
    }
}

fn lexical_owner() -> Result<NativeTurnObservationOwnerV1> {
    let config = config();
    NativeTurnObservationOwnerV1::new(
        config.agent_id,
        config.generation,
        config.model,
        NativeTurnCaptureCapacityV1 {
            maximum_records: 4,
            maximum_payload_bytes: 1024 * 1024,
        },
    )?
    .with_teacher_profile(NativeTeacherProfileV1::new(
        profile()?.ordered_action_ids().to_vec(),
    )?)
    .with_lexical_input_capture(NativeLexicalCaptureCapacityV1 {
        maximum_records: 4,
        maximum_feature_bytes: 4 * (257 + 64) * 8,
    })
}

fn owner(records: usize, numeric_bytes: usize) -> Result<NativeTurnObservationOwnerV1> {
    lexical_owner()?.with_finite_cell_inputs(
        profile()?,
        NativeCellInputCapacityV1 {
            maximum_records: records,
            maximum_numeric_bytes: numeric_bytes,
        },
    )
}

fn input(text: &str, id: &str) -> (TurnStartParams, Vec<u8>, CodexOperationIntent) {
    let mut intent = binding().intent;
    let request = TurnStartParams {
        thread_id: intent.thread_id.to_string(),
        client_user_message_id: Some(id.to_string()),
        input: vec![UserInput::Text {
            text: text.into(),
            text_elements: Vec::new(),
        }],
        environments: Some(Vec::new()),
        output_schema: Some(
            NativeTeacherProfileV1::new(profile().unwrap().ordered_action_ids().to_vec())
                .unwrap()
                .output_schema()
                .clone(),
        ),
        ..Default::default()
    };
    let payload = serde_json::to_vec(&request).unwrap();
    intent.payload_digest = Digest32::of_bytes(&payload);
    intent.lease_payload_digest = intent.payload_digest;
    let binding = intent.app_server_binding.as_mut().unwrap();
    binding.client_user_message_id = StableId::new(id).unwrap();
    binding.user_input_digest = Digest32::of_bytes(&serde_json::to_vec(&request.input).unwrap());
    (request, payload, intent)
}

fn capture(owner: &NativeTurnObservationOwnerV1, text: &str, id: &str) -> Result<()> {
    let (request, payload, intent) = input(text, id);
    owner.capture_lexical_input_before_send(
        &config(),
        &request,
        &payload,
        &intent,
        /*plain_without_cognitive_context*/ true,
    )?;
    owner.capture_cell_input_before_send(&intent, /*plain_without_cognitive_context*/ true);
    Ok(())
}

#[test]
fn finite_cell_batch_uses_actual_parent_generation_and_preserves_lexical_collisions() -> Result<()>
{
    let owner = owner(/*records*/ 2, 2 * NUMERIC_BYTES)?;
    capture(&owner, "AB", "first")?;
    capture(&owner, "BA", "second")?;
    let first = owner.pre_target_cell_input("first")?.unwrap();
    let second = owner.pre_target_cell_input("second")?.unwrap();
    assert_eq!(first.lexical_input().generation(), 1);
    assert_eq!(first.batch().generation().get(), 7);
    assert_eq!(
        first.batch().generation(),
        first.profile().parent().head().generation()
    );
    assert_eq!(first.batch().request_id().as_str(), "first");
    assert_eq!(
        first.batch().cell_ids(),
        &[StableId::new("finite-byte64-head")?]
    );
    assert_eq!(first.batch().feature_vector_q24().len(), 64);
    assert_eq!(
        first.batch().feature_vector_q24(),
        first
            .lexical_input()
            .values_q24(NativeLexicalRecipeV1::ByteClass64)
    );
    assert_eq!(
        first.batch().feature_vector_q24(),
        second.batch().feature_vector_q24()
    );
    assert_eq!(first.batch().input_digest(), second.batch().input_digest());
    assert_ne!(
        first.lexical_input().request_digest(),
        second.lexical_input().request_digest()
    );
    assert_ne!(first.digest(), second.digest());
    assert_eq!(
        first.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let actual_readout = first.profile().parent().head().evaluate(first.batch())?;
    assert_eq!(actual_readout.action_logits_q24.as_ref(), &[0, Q]);
    assert!(
        owner.get("first")?.is_none(),
        "input alone is no teacher observation"
    );
    let next = parent(
        /*generation*/ 8,
        "finite-byte64-head",
        native_byte_class64_feature_space_digest_v1(),
    )?;
    assert_eq!(
        next.head().evaluate(first.batch()),
        Err(CellHeadError::GenerationMismatch)
    );
    let foreign = parent(
        /*generation*/ 7,
        "another-head",
        native_byte_class64_feature_space_digest_v1(),
    )?;
    assert_eq!(
        foreign.head().evaluate(first.batch()),
        Err(CellHeadError::CellNotInBatch)
    );
    Ok(())
}

#[test]
fn finite_cell_budget_retry_and_context_configuration_fail_closed_without_a_target() -> Result<()> {
    // A real second slot is available; the independent numeric byte cap refuses it.
    let owner = owner(/*records*/ 2, NUMERIC_BYTES)?;
    capture(&owner, "AB", "first")?;
    let first = owner.pre_target_cell_input("first")?.unwrap();
    capture(&owner, "AB", "first")?;
    assert_eq!(
        owner.pre_target_cell_input("first")?.unwrap().digest(),
        first.digest()
    );
    let (_, _, changed) = input("AC", "first");
    owner.capture_cell_input_before_send(&changed, /*plain_without_cognitive_context*/ true);
    assert_eq!(owner.cell_input_capture_refusals()?, 1);
    assert_eq!(
        owner.pre_target_cell_input("first")?.unwrap().digest(),
        first.digest()
    );
    capture(&owner, "BA", "second")?;
    assert!(owner.lexical_input("second")?.is_some());
    assert!(owner.pre_target_cell_input("second")?.is_none());
    assert_eq!(owner.cell_input_capture_refusals()?, 2);
    owner.take_pre_target_cell_input("first")?;
    capture(&owner, "BA", "second")?;
    assert!(owner.pre_target_cell_input("second")?.is_some());

    let default_off = lexical_owner()?;
    capture(&default_off, "AB", "default-off")?;
    assert!(default_off.pre_target_cell_input("default-off")?.is_none());
    let declared = profile()?;
    let reversed = NativeFiniteCellProfileV1::new(
        declared.parent().clone(),
        declared
            .ordered_action_ids()
            .iter()
            .rev()
            .cloned()
            .collect(),
        declared.consumer().clone(),
    )?;
    assert!(
        lexical_owner()?
            .with_finite_cell_inputs(
                reversed,
                NativeCellInputCapacityV1 {
                    maximum_records: 1,
                    maximum_numeric_bytes: NUMERIC_BYTES,
                }
            )
            .is_err()
    );
    assert!(
        NativeFiniteCellProfileV1::new(
            parent(
                /*generation*/ 7,
                "finite-byte64-head",
                Digest32::of_bytes(b"different encoder recipe")
            )?,
            declared.ordered_action_ids().to_vec(),
            declared.consumer().clone(),
        )
        .is_err()
    );
    // Builder order cannot silently change the context frozen by Cell capture.
    let _attached = AppServerModelDriver::new(config())?
        .with_observation_owner(Arc::new(self::owner(/*records*/ 1, NUMERIC_BYTES)?))?;
    let reconfigured = self::owner(/*records*/ 1, NUMERIC_BYTES)?.with_teacher_profile(
        NativeTeacherProfileV1::new(
            declared
                .ordered_action_ids()
                .iter()
                .rev()
                .cloned()
                .collect(),
        )?,
    );
    assert!(
        AppServerModelDriver::new(config())?
            .with_observation_owner(Arc::new(reconfigured))
            .is_err()
    );
    let passive = self::owner(/*records*/ 1, NUMERIC_BYTES)?.with_passive_visible_capture();
    assert!(
        AppServerModelDriver::new(config())?
            .with_observation_owner(Arc::new(passive))
            .is_err()
    );
    Ok(())
}

pub(super) async fn exercise_current_cell_sample(
    observed: &NativeObservedTurnV1,
    input: &NativePreTargetCellInputV1,
    expected: &NativeFiniteCellProfileV1,
) -> Result<()> {
    let temporary = tempfile::tempdir()?;
    let layout = codex_hepta_paths::HeptaFleetRoot::parse(temporary.path().join("fleet"))?
        .layout()
        .agent(observed.owner());
    let store = CognitiveStore::open(&layout).await?;
    let access = CognitiveAccess::agent_private(observed.owner().clone());
    let now = i64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs())?;
    let saved = observed.save_plain_for_replay(&store, &access, now).await?;
    let purpose = expected.replay_purpose();
    let mut request = SharedExperienceGrantV1 {
        memory_id: saved.memory().id.memory_id.clone(),
        memory_revision: saved.memory().id.revision,
        consumer: expected.consumer().clone(),
        purpose: purpose.clone(),
        expires_at_unix_seconds: now + 3600,
    };
    assert!(
        saved
            .admit_replay(
                &store,
                expected.consumer(),
                &Sha256Digest::for_bytes(b"absent finite-cell policy"),
                &purpose
            )
            .await
            .is_err()
    );
    let allowed = store
        .grant_shared_experience(&access, &request, /*expected_revision*/ 0)
        .await?;
    let replay = saved
        .admit_replay(&store, expected.consumer(), allowed.policy_id(), &purpose)
        .await?;
    let first = input.read_action_sample(&store, &replay, expected).await?;
    assert_eq!(first.numerical().targets_q24, vec![Q, 0]);
    assert_eq!(
        first.numerical().features.generation(),
        expected.parent().head().generation()
    );
    assert_eq!(first.pre_target_digest(), input.digest());
    assert_eq!(first.observation_digest(), observed.digest());
    assert_eq!(
        first.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(
        expected
            .parent()
            .head()
            .evaluate(input.batch())?
            .action_logits_q24
            .as_ref(),
        &[0, Q]
    );

    // Each alternate profile is internally canonical, not a corrupted digest.
    let reversed = NativeFiniteCellProfileV1::new(
        expected.parent().clone(),
        expected
            .ordered_action_ids()
            .iter()
            .rev()
            .cloned()
            .collect(),
        expected.consumer().clone(),
    )?;
    let next = NativeFiniteCellProfileV1::new(
        parent(
            /*generation*/ 8,
            "finite-byte64-head",
            native_byte_class64_feature_space_digest_v1(),
        )?,
        expected.ordered_action_ids().to_vec(),
        expected.consumer().clone(),
    )?;
    let foreign = NativeFiniteCellProfileV1::new(
        expected.parent().clone(),
        expected.ordered_action_ids().to_vec(),
        FederationConsumerAccess::new(
            expected.consumer().agent_id().clone(),
            Sha256Digest::for_bytes(b"foreign workspace"),
        ),
    )?;
    for changed in [reversed, next, foreign] {
        assert!(
            input
                .read_action_sample(&store, &replay, &changed)
                .await
                .is_err()
        );
    }
    let other_input_owner = owner(/*records*/ 1, NUMERIC_BYTES)?;
    capture(
        &other_input_owner,
        "different actual request",
        "other-request",
    )?;
    let other = other_input_owner
        .pre_target_cell_input("other-request")?
        .unwrap();
    assert!(
        other
            .read_action_sample(&store, &replay, expected)
            .await
            .is_err()
    );

    let wrong_purpose = SharedExperiencePurposeV1::Replay {
        parameter_scope: "finite-cell-wrong-parameter-scope".into(),
        artifact_consumer: expected.consumer().agent_id().clone(),
    };
    let mut wrong_request = request.clone();
    wrong_request.purpose = wrong_purpose.clone();
    let wrong_grant = store
        .grant_shared_experience(&access, &wrong_request, /*expected_revision*/ 0)
        .await?;
    let wrong_replay = saved
        .admit_replay(
            &store,
            expected.consumer(),
            wrong_grant.policy_id(),
            &wrong_purpose,
        )
        .await?;
    assert!(
        input
            .read_action_sample(&store, &wrong_replay, expected)
            .await
            .is_err()
    );

    request.expires_at_unix_seconds = now + 7200;
    let renewed = store
        .grant_shared_experience(&access, &request, allowed.policy_revision())
        .await?;
    assert_eq!(renewed.policy_id(), allowed.policy_id());
    assert!(
        input
            .read_action_sample(&store, &replay, expected)
            .await
            .is_err()
    );
    let refreshed = saved
        .admit_replay(&store, expected.consumer(), renewed.policy_id(), &purpose)
        .await?;
    let second = input
        .read_action_sample(&store, &refreshed, expected)
        .await?;
    assert_eq!(first.numerical().row_id, second.numerical().row_id);
    assert_eq!(
        first.numerical().source_digest,
        second.numerical().source_digest
    );
    assert_eq!(
        first.numerical().targets_q24,
        second.numerical().targets_q24
    );
    assert_ne!(
        first.replay_binding_digest(),
        second.replay_binding_digest()
    );

    // One small original numerical call verifies the emitted action-only sample
    // contract. It grants no production fit, publication, credit or efficacy.
    let plan = CellHeadRidgePlanV1 {
        ridge: 1.0,
        maximum_parameter_delta_q24: 2 * Q,
        maximum_solver_payload_bytes: 128 * 1024,
        maximum_solver_multiply_adds: 1_000_000,
    };
    let fit = fit_cell_head_action_only_ridge(
        expected.parent().head(),
        &plan,
        std::slice::from_ref(first.numerical()),
    )?;
    assert_eq!(
        fit.artifact().head().weights_q24()[2 * 64..],
        expected.parent().head().weights_q24()[2 * 64..]
    );
    assert_eq!(
        fit.artifact().head().bias_q24()[2..],
        expected.parent().head().bias_q24()[2..]
    );
    assert!(matches!(
        fit_cell_head_action_only_ridge(
            expected.parent().head(),
            &plan,
            &[first.numerical().clone(), second.numerical().clone()]
        ),
        Err(CellHeadRidgeError::Samples)
    ));

    store.close().await;
    let store = CognitiveStore::open(&layout).await?;
    // Only the durable Memory owner is reopened. Both private live capabilities
    // remain in this process; no cold JSON is promoted into pre-target evidence.
    let cold_read = input
        .read_action_sample(&store, &refreshed, expected)
        .await?;
    assert_eq!(cold_read.numerical().row_id, first.numerical().row_id);
    store.revoke_shared_experience(&access, &renewed).await?;
    assert!(
        input
            .read_action_sample(&store, &refreshed, expected)
            .await
            .is_err()
    );
    assert_eq!(
        first.numerical().targets_q24,
        vec![Q, 0],
        "exported bytes cannot be erased"
    );
    store.close().await;
    Ok(())
}
