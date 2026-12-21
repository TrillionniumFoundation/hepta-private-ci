use super::*;
use crate::ContextCompilerRuntimeAttachmentV2;
use crate::PromptRuntimeHost;
use crate::install_prompt_runtime;
use codex_extension_api::ExtensionRegistry;
use codex_extension_api::MODEL_PROVIDER_EXACT_TOKENIZER_SCHEMA_VERSION;
use codex_extension_api::ModelProviderExactTokenizationReceipt;
use codex_extension_api::ModelProviderExactTokenizationState;
use codex_extension_api::ModelProviderExactTokenizer;
use codex_extension_api::ModelProviderExactTokenizerDescriptor;
use codex_extension_api::ModelProviderExactTokenizerHost;
use codex_extension_api::ModelProviderExactTokenizerRequest;
use codex_hepta_types::StableId;
use codex_protocol::ThreadId;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

type TestResult = Result<(), Box<dyn std::error::Error>>;
const CAPABILITY_ID: &str = "v2-exact-tokenizer-fixture";
const ATTEMPT_ID: &str = "v2-exact-attempt";
const PROVIDER_ID: &str = "fixture-provider";
const MODEL: &str = "fixture-model";
const PAYLOAD: &str = "approved developer policy";

fn fixture_digest(value: &[u8]) -> Result<ModelProviderSha256Digest, ModelProviderPolicyError> {
    ModelProviderSha256Digest::parse(Digest32::of_bytes(value).to_string())
}

fn policy_fixture_error(error: ModelProviderPolicyError) -> Box<dyn std::error::Error> {
    format!("{error:?}").into()
}

struct FixtureTokenizer {
    calls: Arc<AtomicUsize>,
}

impl ModelProviderExactTokenizer for FixtureTokenizer {
    fn tokenize(
        &self,
        request: ModelProviderExactTokenizerRequest<'_>,
    ) -> Result<ModelProviderExactTokenizationReceipt, ModelProviderPolicyError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        assert_eq!(
            request.canonical_final_request,
            br#"{"fixture":"canonical provider request"}"#
        );
        let tokenizer_version = "fixture-v1";
        let descriptor = ModelProviderExactTokenizerDescriptor::new(
            request.provider_id,
            request.model,
            fixture_digest(b"tokenizer implementation")?,
            tokenizer_version,
            fixture_digest(b"vocabulary")?,
            fixture_digest(b"normalization")?,
        )?;
        let final_request_bytes = request.canonical_final_request.len() as u64;
        let token_count = 8;
        ModelProviderExactTokenizationReceipt::new(
            request.attempt_id,
            CAPABILITY_ID,
            descriptor,
            request.wire_semantic_sha256.clone(),
            request.wire_semantic_sha256.clone(),
            final_request_bytes,
            token_count,
        )
    }
}

#[derive(Default)]
struct Calls {
    prepare: AtomicUsize,
    final_use: AtomicUsize,
    dispatch: AtomicUsize,
    terminal: AtomicUsize,
}

fn runtime_host(
    calls: Arc<Calls>,
) -> Result<ContextCompilerRuntimeHostV2, Box<dyn std::error::Error>> {
    let compilation_id = StableId::new("v2-tokenizer-compilation")?;
    let deadline_ms = current_unix_ms()? + 30_000;
    let prepare_calls = Arc::clone(&calls);
    let final_calls = Arc::clone(&calls);
    let dispatch_calls = Arc::clone(&calls);
    Ok(ContextCompilerRuntimeHostV2::new(
        "v2-tokenizer-runtime",
        move |request| {
            assert_eq!(request.attempt_id, ATTEMPT_ID);
            prepare_calls.prepare.fetch_add(1, Ordering::SeqCst);
            Box::pin(std::future::ready(
                ContextCompilerRuntimeAttachmentV2::new(
                    compilation_id.clone(),
                    Digest32::of_bytes(b"attachment"),
                    Digest32::of_bytes(b"preparation"),
                    Digest32::of_bytes(PAYLOAD.as_bytes()),
                    Digest32::of_bytes(PROVIDER_ID.as_bytes()),
                    Digest32::of_bytes(MODEL.as_bytes()),
                    PAYLOAD.len() as u64,
                    deadline_ms,
                    PAYLOAD.to_owned(),
                )
                .map(Some),
            ))
        },
        move |request| {
            final_calls.final_use.fetch_add(1, Ordering::SeqCst);
            Box::pin(std::future::ready(request.metadata.validate()))
        },
        move |record| {
            assert_eq!(record.intent().binding.provider_id, PROVIDER_ID);
            dispatch_calls.dispatch.fetch_add(1, Ordering::SeqCst);
            Box::pin(std::future::ready(Ok(())))
        },
        move |_record| {
            calls.terminal.fetch_add(1, Ordering::SeqCst);
            Box::pin(std::future::ready(Ok(())))
        },
    )?)
}

#[derive(Clone, Copy, Eq, PartialEq)]
enum Scenario {
    Bound,
    MissingReceipt,
    OtherInstance,
}

struct Fixture {
    registry: ExtensionRegistry<()>,
    tokenizer: ModelProviderExactTokenizerHost,
    calls: Arc<Calls>,
    tokenizer_calls: Arc<AtomicUsize>,
    session: ExtensionData,
    thread: ExtensionData,
    turn: ExtensionData,
}

impl Fixture {
    fn new(scenario: Scenario) -> Result<Self, Box<dyn std::error::Error>> {
        let calls = Arc::new(Calls::default());
        let tokenizer_calls = Arc::new(AtomicUsize::new(0));
        let tokenizer = ModelProviderExactTokenizerHost::new(
            CAPABILITY_ID,
            FixtureTokenizer {
                calls: Arc::clone(&tokenizer_calls),
            },
        )
        .map_err(policy_fixture_error)?;
        let host = PromptRuntimeHost::new_context_compiler_v2(runtime_host(Arc::clone(&calls))?)
            .with_exact_tokenizer(tokenizer.clone());
        let mut builder = ExtensionRegistryBuilder::<()>::new();
        install_prompt_runtime(&mut builder, host);
        let turn = ExtensionData::new("v2-tokenizer-turn");
        if scenario == Scenario::OtherInstance {
            turn.insert(
                ModelProviderExactTokenizerHost::new(
                    CAPABILITY_ID,
                    FixtureTokenizer {
                        calls: Arc::clone(&tokenizer_calls),
                    },
                )
                .map_err(policy_fixture_error)?,
            );
        }
        Ok(Self {
            registry: builder.build(),
            tokenizer,
            calls,
            tokenizer_calls,
            session: ExtensionData::new("v2-tokenizer-session"),
            thread: ExtensionData::new("11111111-1111-4111-8111-111111111111"),
            turn,
        })
    }

    async fn contribute_before_attempt_capture(
        &self,
    ) -> Result<Arc<ModelProviderExactTokenizerHost>, Box<dyn std::error::Error>> {
        assert_eq!(self.registry.context_contributors().len(), 1);
        let fragments = self.registry.context_contributors()[0]
            .contribute_turn_context(TurnContextContributionInput {
                thread_id: ThreadId::from_string(self.thread.level_id())?,
                turn_id: self.turn.level_id(),
                session_store: &self.session,
                thread_store: &self.thread,
                turn_store: &self.turn,
                model_context_window: Some(4096),
            })
            .await;
        assert!(fragments.is_empty());
        // Core captures this capability before the ephemeral contributor runs.
        Ok(self
            .turn
            .get::<ModelProviderExactTokenizerHost>()
            .ok_or("the opt-in capability must already be available at attempt preparation")?)
    }

    async fn prepare_input(
        &self,
        base: &ModelProviderSha256Digest,
    ) -> Result<ModelProviderSha256Digest, Box<dyn std::error::Error>> {
        assert_eq!(self.registry.ephemeral_model_input_contributors().len(), 1);
        let cwd = if cfg!(windows) {
            r"C:\workspace"
        } else {
            "/workspace"
        };
        let proposal = self.registry.ephemeral_model_input_contributors()[0]
            .contribute(EphemeralModelInputContext {
                schema_version: codex_extension_api::EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION,
                session_store: &self.session,
                thread_store: &self.thread,
                turn_store: &self.turn,
                attempt_id: ATTEMPT_ID,
                base_logical_request_sha256: base,
                thread_id: self.thread.level_id(),
                turn_id: self.turn.level_id(),
                cwd: std::path::Path::new(cwd),
                request_kind: ModelProviderRequestKind::Turn,
                provider_id: PROVIDER_ID,
                model: MODEL,
                transport: ApiTransport::Http,
                generate: true,
                model_context_window: Some(4096),
                max_content_bytes: codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES,
                max_content_tokens: codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS,
            })
            .await
            .map_err(policy_fixture_error)?
            .ok_or("runtime attachment")?;
        let digest = proposal.content_sha256().clone();
        let (content, guard) = proposal.into_content_and_final_use_guard();
        assert_eq!(content, PAYLOAD);
        guard
            .ok_or("runtime final-use guard")?
            .revalidate()
            .await
            .map_err(policy_fixture_error)?;
        Ok(digest)
    }
}

async fn exercise_provider_bound_runtime(scenario: Scenario) -> TestResult {
    let fixture = Fixture::new(scenario)?;
    let captured = fixture.contribute_before_attempt_capture().await?;
    if scenario == Scenario::OtherInstance {
        assert_ne!(captured.as_ref(), &fixture.tokenizer);
    } else {
        assert_eq!(captured.as_ref(), &fixture.tokenizer);
    }
    let base = fixture_digest(b"base request").map_err(policy_fixture_error)?;
    let payload_digest = fixture.prepare_input(&base).await?;
    let canonical_request = br#"{"fixture":"canonical provider request"}"#;
    let wire = fixture_digest(canonical_request).map_err(policy_fixture_error)?;
    if scenario != Scenario::MissingReceipt {
        let receipt = captured
            .tokenize(ModelProviderExactTokenizerRequest {
                schema_version: MODEL_PROVIDER_EXACT_TOKENIZER_SCHEMA_VERSION,
                attempt_id: ATTEMPT_ID,
                provider_id: PROVIDER_ID,
                model: MODEL,
                wire_semantic_sha256: &wire,
                canonical_final_request: canonical_request,
            })
            .map_err(policy_fixture_error)?;
        fixture
            .turn
            .get_or_init(ModelProviderExactTokenizationState::default)
            .record(receipt)
            .map_err(policy_fixture_error)?;
    }
    let witness = fixture_digest(b"host witness").map_err(policy_fixture_error)?;
    assert_eq!(
        fixture.registry.model_provider_policy_contributors().len(),
        1
    );
    let decision = fixture.registry.model_provider_policy_contributors()[0]
        .begin(ModelProviderInvocationInput {
            schema_version: MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION,
            session_store: &fixture.session,
            thread_store: &fixture.thread,
            turn_store: &fixture.turn,
            attempt_id: ATTEMPT_ID,
            request_binding_id: "v2-tokenizer-request",
            thread_id: fixture.thread.level_id(),
            turn_id: fixture.turn.level_id(),
            request_kind: ModelProviderRequestKind::Turn,
            provider_id: PROVIDER_ID,
            provider_config_sha256: &base,
            model: MODEL,
            transport: ApiTransport::Http,
            endpoint_sha256: &base,
            logical_request_sha256: &base,
            wire_semantic_sha256: &wire,
            ephemeral_input_sha256: Some(&payload_digest),
            ephemeral_input_witness_sha256: Some(&witness),
            previous_response_id_sha256: None,
            generate: true,
        })
        .await
        .map_err(policy_fixture_error)?;
    if scenario == Scenario::Bound {
        let ModelProviderPolicyDecision::Allow { lease } = decision else {
            return Err("the captured matching tokenizer must permit normal dispatch".into());
        };
        assert_eq!(fixture.calls.dispatch.load(Ordering::SeqCst), 1);
        lease
            .finish(ApiTerminal::NotDispatched {
                reason_code: "fixture_completed_without_transport".to_owned(),
            })
            .await
            .map_err(policy_fixture_error)?;
        assert_eq!(fixture.calls.terminal.load(Ordering::SeqCst), 1);
    } else {
        let ModelProviderPolicyDecision::Block { reason_code, .. } = decision else {
            return Err("invalid tokenization must block before owner dispatch".into());
        };
        assert_eq!(
            reason_code,
            if scenario == Scenario::MissingReceipt {
                "prompt_runtime_exact_tokenization_missing"
            } else {
                "prompt_runtime_exact_tokenizer_conflict"
            }
        );
        assert_eq!(fixture.calls.dispatch.load(Ordering::SeqCst), 0);
        assert_eq!(fixture.calls.terminal.load(Ordering::SeqCst), 0);
    }
    assert_eq!(fixture.calls.prepare.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.calls.final_use.load(Ordering::SeqCst), 1);
    assert_eq!(
        fixture.tokenizer_calls.load(Ordering::SeqCst),
        usize::from(scenario != Scenario::MissingReceipt)
    );
    Ok(())
}

#[tokio::test]
async fn v2_tokenizer_is_captured_before_physical_input_and_reaches_dispatch() -> TestResult {
    exercise_provider_bound_runtime(Scenario::Bound).await
}

#[tokio::test]
async fn v2_missing_tokenization_receipt_blocks_before_dispatch() -> TestResult {
    exercise_provider_bound_runtime(Scenario::MissingReceipt).await
}

#[tokio::test]
async fn v2_same_label_different_tokenizer_instance_blocks_before_dispatch() -> TestResult {
    exercise_provider_bound_runtime(Scenario::OtherInstance).await
}

#[test]
fn v2_without_tokenizer_keeps_existing_registration_shape() -> TestResult {
    let calls = Arc::new(Calls::default());
    let host = PromptRuntimeHost::new_context_compiler_v2(runtime_host(calls)?);
    let mut builder = ExtensionRegistryBuilder::<()>::new();
    install_prompt_runtime(&mut builder, host);
    let registry = builder.build();
    assert!(registry.context_contributors().is_empty());
    assert_eq!(registry.ephemeral_model_input_contributors().len(), 1);
    assert_eq!(registry.model_provider_policy_contributors().len(), 1);
    Ok(())
}
