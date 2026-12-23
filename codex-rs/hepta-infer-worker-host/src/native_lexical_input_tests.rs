//! Authored DTO controls exercise the private source boundary. The original
//! App Server integration test also calls the real pre-send path; these unit
//! fixtures alone are not observations of an external teacher.

use super::*;

const Q24: i64 = 1 << 24;
const FEATURE_BYTES: usize = (257 + 64) * 8;

fn config() -> NativeWorkerConfig {
    NativeWorkerConfig {
        agentd_socket: PathBuf::from("/tmp/native-lexical-test.sock"),
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap(),
        generation: 1,
        model: "provider-model".to_string(),
        timeout: Duration::from_secs(/*secs*/ 20),
    }
}

fn owner(records: usize) -> Result<NativeTurnObservationOwnerV1> {
    let config = config();
    NativeTurnObservationOwnerV1::new(
        config.agent_id,
        config.generation,
        config.model,
        NativeTurnCaptureCapacityV1 {
            maximum_records: 8,
            maximum_payload_bytes: 1024 * 1024,
        },
    )?
    .with_lexical_input_capture(NativeLexicalCaptureCapacityV1 {
        maximum_records: records,
        maximum_feature_bytes: records * FEATURE_BYTES,
    })
}

fn input(text: &str, id: &str) -> (TurnStartParams, Vec<u8>, CodexOperationIntent) {
    let mut intent = binding().intent;
    let request = TurnStartParams {
        thread_id: intent.thread_id.to_string(),
        client_user_message_id: Some(id.to_string()),
        input: vec![UserInput::Text {
            text: text.to_string(),
            text_elements: Vec::new(),
        }],
        environments: Some(Vec::new()),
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

#[test]
fn lexical_utf8_bytes_have_two_explicit_q24_recipes_and_no_target() -> Result<()> {
    let owner = owner(/*records*/ 2)?;
    let (request, payload, intent) = input("Aé", "utf8-input");
    owner.capture_lexical_input_before_send(
        &config(),
        &request,
        &payload,
        &intent,
        /*plain_without_cognitive_context*/ true,
    )?;
    let value = owner.lexical_input("utf8-input")?.unwrap();
    let exact = value.values_q24(NativeLexicalRecipeV1::ExactByte257);
    let classes = value.values_q24(NativeLexicalRecipeV1::ByteClass64);
    assert_eq!(exact.len(), 257);
    assert_eq!(classes.len(), 64);
    for (coordinate, actual) in exact[..256].iter().enumerate() {
        assert_eq!(
            *actual,
            if [0x41, 0xc3, 0xa9].contains(&coordinate) {
                Q24 / 3
            } else {
                0
            }
        );
    }
    for (coordinate, actual) in classes[..63].iter().enumerate() {
        assert_eq!(
            *actual,
            if [16, 48, 42].contains(&coordinate) {
                Q24 / 3
            } else {
                0
            }
        );
    }
    assert_eq!(exact[..256].iter().sum::<i64>(), Q24 - 1);
    assert_eq!(exact[256], 3 * 512);
    assert_eq!(classes[63], exact[256]);
    assert_eq!(value.text_digest(), Digest32::of_bytes("Aé".as_bytes()));
    assert_eq!(value.payload_digest(), Digest32::of_bytes(&payload));
    assert_eq!(value.request_digest(), codex_request_digest(&intent));
    assert_eq!(value.cost().input_bytes, 3);
    assert_eq!(value.cost().histogram_increments, 6);
    assert_eq!(value.cost().normalized_frequency_coordinates, 319);
    assert_eq!(value.cost().retained_feature_bytes, FEATURE_BYTES);
    assert_eq!(
        value.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_ne!(
        NativeLexicalRecipeV1::ExactByte257.feature_schema_digest(),
        NativeLexicalRecipeV1::ByteClass64.feature_schema_digest()
    );
    assert!(
        owner.get("utf8-input")?.is_none(),
        "input projection is not a completed output"
    );
    assert!(
        request.output_schema.is_none(),
        "projection does not install a teacher schema"
    );
    Ok(())
}

#[test]
fn lexical_order_loss_capacity_and_exact_retry_are_explicit() -> Result<()> {
    let owner = owner(/*records*/ 2)?;
    let (request, payload, intent) = input("AB", "first");
    owner.capture_lexical_input_before_send(
        &config(),
        &request,
        &payload,
        &intent,
        /*plain_without_cognitive_context*/ true,
    )?;
    let first = owner.lexical_input("first")?.unwrap();
    owner.capture_lexical_input_before_send(
        &config(),
        &request,
        &payload,
        &intent,
        /*plain_without_cognitive_context*/ true,
    )?;
    assert_eq!(
        owner.lexical_input("first")?.unwrap().digest(),
        first.digest()
    );
    let (second_request, second_payload, second_intent) = input("BA", "second");
    owner.capture_lexical_input_before_send(
        &config(),
        &second_request,
        &second_payload,
        &second_intent,
        /*plain_without_cognitive_context*/ true,
    )?;
    let second = owner.lexical_input("second")?.unwrap();
    for recipe in [
        NativeLexicalRecipeV1::ExactByte257,
        NativeLexicalRecipeV1::ByteClass64,
    ] {
        assert_eq!(first.values_q24(recipe), second.values_q24(recipe));
    }
    assert_ne!(first.text_digest(), second.text_digest());
    assert_ne!(first.request_digest(), second.request_digest());
    let (changed_request, changed_payload, changed_intent) = input("AC", "first");
    assert!(
        owner
            .capture_lexical_input_before_send(
                &config(),
                &changed_request,
                &changed_payload,
                &changed_intent,
                /*plain_without_cognitive_context*/ true
            )
            .is_err()
    );
    let (third_request, third_payload, third_intent) = input("unused", "full");
    owner.capture_lexical_input_before_send(
        &config(),
        &third_request,
        &third_payload,
        &third_intent,
        /*plain_without_cognitive_context*/ true,
    )?;
    assert!(owner.lexical_input("full")?.is_none());
    assert_eq!(owner.lexical_capacity_refusals()?, 1);
    assert_eq!(
        owner.lexical_input("first")?.unwrap().digest(),
        first.digest()
    );
    assert_eq!(
        owner.take_lexical_input("second")?.unwrap().digest(),
        second.digest()
    );
    owner.capture_lexical_input_before_send(
        &config(),
        &third_request,
        &third_payload,
        &third_intent,
        /*plain_without_cognitive_context*/ true,
    )?;
    assert!(owner.lexical_input("full")?.is_some());

    // Independent byte-budget control: a second record slot remains available.
    let byte_limited =
        self::owner(/*records*/ 2)?.with_lexical_input_capture(NativeLexicalCaptureCapacityV1 {
            maximum_records: 2,
            maximum_feature_bytes: FEATURE_BYTES,
        })?;
    byte_limited.capture_lexical_input_before_send(
        &config(),
        &request,
        &payload,
        &intent,
        /*plain_without_cognitive_context*/ true,
    )?;
    byte_limited.capture_lexical_input_before_send(
        &config(),
        &second_request,
        &second_payload,
        &second_intent,
        /*plain_without_cognitive_context*/ true,
    )?;
    assert!(byte_limited.lexical_input("first")?.is_some());
    assert!(byte_limited.lexical_input("second")?.is_none());
    assert_eq!(byte_limited.lexical_capacity_refusals()?, 1);
    byte_limited.take_lexical_input("first")?;
    byte_limited.capture_lexical_input_before_send(
        &config(),
        &second_request,
        &second_payload,
        &second_intent,
        /*plain_without_cognitive_context*/ true,
    )?;
    assert!(byte_limited.lexical_input("second")?.is_some());
    Ok(())
}

#[test]
fn lexical_default_off_source_binding_and_byte_limits_fail_closed() -> Result<()> {
    let config = config();
    let off = NativeTurnObservationOwnerV1::new(
        config.agent_id.clone(),
        /*generation*/ 1,
        config.model.clone(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 4,
            maximum_payload_bytes: 1024 * 1024,
        },
    )?;
    let (request, payload, intent) = input("ABC", "disabled");
    off.capture_lexical_input_before_send(
        &config, &request, &payload, &intent, /*plain_without_cognitive_context*/ true,
    )?;
    assert!(off.lexical_input("disabled")?.is_none());
    let owner = owner(/*records*/ 4)?;
    owner.capture_lexical_input_before_send(
        &config, &request, &payload, &intent, /*plain_without_cognitive_context*/ false,
    )?;
    assert!(owner.lexical_input("disabled")?.is_none());
    let mut wrong = intent.clone();
    wrong.payload_digest = Digest32::of_bytes(b"different payload");
    assert!(
        owner
            .capture_lexical_input_before_send(
                &config, &request, &payload, &wrong, /*plain_without_cognitive_context*/ true
            )
            .is_err()
    );
    let mut wrong_request = request.clone();
    wrong_request.output_schema = Some(serde_json::json!({"type":"object"}));
    assert!(
        owner
            .capture_lexical_input_before_send(
                &config,
                &wrong_request,
                &payload,
                &intent,
                /*plain_without_cognitive_context*/ true
            )
            .is_err()
    );
    wrong_request = request.clone();
    wrong_request.additional_context = Some(Default::default());
    assert!(
        owner
            .capture_lexical_input_before_send(
                &config,
                &wrong_request,
                &payload,
                &intent,
                /*plain_without_cognitive_context*/ true
            )
            .is_err()
    );
    let mut wrong_config = self::config();
    wrong_config.generation += 1;
    assert!(
        owner
            .capture_lexical_input_before_send(
                &wrong_config,
                &request,
                &payload,
                &intent,
                /*plain_without_cognitive_context*/ true
            )
            .is_err()
    );
    for text in [String::new(), "a".repeat(MAX_PROMPT_BYTES + 1)] {
        let (request, payload, intent) = input(&text, "bad-size");
        assert!(
            owner
                .capture_lexical_input_before_send(
                    &config, &request, &payload, &intent,
                    /*plain_without_cognitive_context*/ true
                )
                .is_err()
        );
    }
    assert!(owner.lexical_input("disabled")?.is_none());
    let (request, payload, intent) = input(&"a".repeat(MAX_PROMPT_BYTES), "maximum");
    owner.capture_lexical_input_before_send(
        &config, &request, &payload, &intent, /*plain_without_cognitive_context*/ true,
    )?;
    let maximum = owner.lexical_input("maximum")?.unwrap();
    assert_eq!(
        maximum.values_q24(NativeLexicalRecipeV1::ExactByte257)[97],
        Q24
    );
    assert_eq!(
        maximum.values_q24(NativeLexicalRecipeV1::ExactByte257)[256],
        Q24
    );
    assert_eq!(
        maximum.values_q24(NativeLexicalRecipeV1::ByteClass64)[24],
        Q24
    );
    assert_eq!(maximum.cost().input_bytes, MAX_PROMPT_BYTES);
    Ok(())
}
