//! Exercise the real durable Agentd owner through its installed provider bridge.
use super::*;
use anyhow::Context;
use codex_extension_api::ExtensionData;
use codex_extension_api::ExtensionRegistry;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ModelProviderAttemptLease;
use codex_extension_api::ModelProviderInvocationInput;
use codex_extension_api::ModelProviderOutputBatch;
use codex_extension_api::ModelProviderOutputDecision;
use codex_extension_api::ModelProviderPolicyDecision;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ModelProviderTerminal;
use codex_extension_api::ModelProviderTransport;
use codex_extension_api::TurnContextContributionInput;
use codex_hepta_codex_adapter::install_prompt_runtime;
use codex_protocol::ThreadId;
use pretty_assertions::assert_eq;

struct BridgeFixture {
    owner: Arc<AgentdPromptRuntimeOwner>,
    registry: ExtensionRegistry<()>,
    session: ExtensionData,
    thread: ExtensionData,
    turn: ExtensionData,
    value: PromptRuntimeAttachmentV1,
    _temporary: tempfile::TempDir,
}

fn provider_digest(value: &str) -> ModelProviderSha256Digest {
    ModelProviderSha256Digest::parse(digest(value).to_string())
        .unwrap_or_else(|error| panic!("provider digest: {}", error.detail()))
}

fn output(sequence: u64) -> ModelProviderOutputBatch {
    ModelProviderOutputBatch {
        sequence,
        event_sha256: provider_digest("bridge-output"),
        encoded_bytes: 64,
    }
}

fn completed(end_turn: bool) -> ModelProviderTerminal {
    ModelProviderTerminal::Completed {
        response_id_sha256: provider_digest("bridge-response"),
        response_items_sha256: provider_digest("bridge-items"),
        token_usage_sha256: provider_digest("bridge-usage"),
        end_turn: Some(end_turn),
    }
}

impl BridgeFixture {
    fn new() -> anyhow::Result<Self> {
        let temporary = tempfile::tempdir()?;
        let owner = Arc::new(AgentdPromptRuntimeOwner::open_state_dir(
            &temporary.path().join("owner"),
        )?);
        let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
        let value = PromptRuntimeAttachmentV1::new(
            id("compilation:owner-bridge"),
            digest("owner-bridge-attachment"),
            digest("owner-bridge-payload"),
            "gpt-test",
            now.checked_add(/*rhs*/ 60_000)
                .context("fixture deadline")?,
            vec![PromptRuntimeDeveloperFragmentV1::new(
                "Verify before mutation.",
            )?],
        )?;
        let thread = ExtensionData::new("00000000-0000-4000-8000-000000000001");
        let turn = ExtensionData::new("turn:owner-bridge");
        stage_raw(&owner, thread.level_id(), turn.level_id(), value.clone());
        let mut builder = ExtensionRegistryBuilder::<()>::new();
        install_prompt_runtime(&mut builder, owner.host()?);
        Ok(Self {
            owner,
            registry: builder.build(),
            session: ExtensionData::new("session:owner-bridge"),
            thread,
            turn,
            value,
            _temporary: temporary,
        })
    }

    async fn assemble(&self) -> anyhow::Result<()> {
        let contributor = self
            .registry
            .context_contributors()
            .first()
            .context("prompt contributor")?;
        let fragments = contributor
            .contribute_turn_context(TurnContextContributionInput {
                thread_id: ThreadId::from_string(self.thread.level_id())?,
                turn_id: self.turn.level_id(),
                session_store: &self.session,
                thread_store: &self.thread,
                turn_store: &self.turn,
                model_context_window: Some(128_000),
            })
            .await;
        assert_eq!(fragments.len(), 1);
        assert_eq!(fragments[0].text(), "Verify before mutation.");
        Ok(())
    }

    async fn begin(
        &self,
        attempt: &str,
    ) -> Result<Box<dyn ModelProviderAttemptLease>, ModelProviderPolicyError> {
        let config = provider_digest("bridge-config");
        let endpoint = provider_digest("bridge-endpoint");
        let logical = provider_digest("bridge-logical");
        let wire = provider_digest("bridge-wire");
        let contributor = self
            .registry
            .model_provider_policy_contributors()
            .first()
            .unwrap_or_else(|| panic!("provider contributor"));
        let decision = contributor
            .begin(ModelProviderInvocationInput {
                schema_version: codex_extension_api::MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION,
                session_store: &self.session,
                thread_store: &self.thread,
                turn_store: &self.turn,
                attempt_id: attempt,
                request_binding_id: attempt,
                thread_id: self.thread.level_id(),
                turn_id: self.turn.level_id(),
                request_kind: ModelProviderRequestKind::Turn,
                provider_id: "test-provider",
                provider_config_sha256: &config,
                model: "gpt-test",
                transport: ModelProviderTransport::Http,
                endpoint_sha256: &endpoint,
                logical_request_sha256: &logical,
                wire_semantic_sha256: &wire,
                ephemeral_input_sha256: None,
                ephemeral_input_witness_sha256: None,
                previous_response_id_sha256: None,
                generate: true,
            })
            .await?;
        match decision {
            ModelProviderPolicyDecision::Allow { lease } => Ok(lease),
            ModelProviderPolicyDecision::Block {
                reason_code,
                message,
            } => Err(ModelProviderPolicyError::new(reason_code, message)),
        }
    }

    fn reconcile_delivered(&self, attempt: &str, end_turn: bool) -> anyhow::Result<()> {
        let dispatch = self
            .owner
            .dispatch_record(attempt)?
            .context("existing dispatch")?;
        let prior = self
            .owner
            .terminal_record(attempt)?
            .context("indeterminate terminal")?;
        let mut record = delivered_terminal(
            &self.value,
            attempt,
            &dispatch.request_binding_id,
            dispatch.provider_request_digest,
            prior
                .observed_unix_ms
                .checked_add(/*rhs*/ 1)
                .context("monotonic reconciliation")?,
        );
        record.thread_id = self.thread.level_id().to_owned();
        record.turn_id = self.turn.level_id().to_owned();
        record.end_turn = Some(end_turn);
        self.owner.record(record)?;
        Ok(())
    }

    fn record_indeterminate(&self, attempt: &str) -> anyhow::Result<()> {
        let dispatch = self
            .owner
            .dispatch_record(attempt)?
            .context("existing dispatch")?;
        self.owner.record(PromptRuntimeTerminalRecordV1 {
            compilation_id: dispatch.compilation_id,
            context_attachment_digest: dispatch.context_attachment_digest,
            context_payload_digest: dispatch.context_payload_digest,
            source_binding_digest: dispatch.source_binding_digest,
            thread_id: dispatch.thread_id,
            turn_id: dispatch.turn_id,
            attempt_id: dispatch.attempt_id,
            request_binding_id: dispatch.request_binding_id,
            provider_request_digest: dispatch.provider_request_digest,
            outcome: PromptRuntimeTerminalOutcomeV1::Indeterminate,
            end_turn: None,
            terminal_reason_code: Some("owner_reconciliation_pending".to_owned()),
            delivery_observation: None,
            observed_unix_ms: dispatch
                .dispatched_unix_ms
                .checked_add(/*rhs*/ 1)
                .context("monotonic unknown observation")?,
        })?;
        Ok(())
    }
}

#[tokio::test]
async fn live_owner_dispatch_allows_its_output_while_refusing_a_second_attempt()
-> anyhow::Result<()> {
    let fixture = BridgeFixture::new()?;
    fixture.assemble().await?;
    let mut lease = fixture
        .begin("attempt:live")
        .await
        .unwrap_or_else(|error| panic!("first begin: {}", error.detail()));
    assert!(fixture.owner.dispatch_record("attempt:live")?.is_some());
    assert_eq!(
        lease
            .authorize_output(output(/*sequence*/ 1))
            .await
            .unwrap_or_else(|error| panic!(
                "live output must retain its exact dispatch: {}",
                error.detail()
            )),
        ModelProviderOutputDecision::Allow
    );
    let error = match fixture.begin("attempt:blocked").await {
        Err(error) => error,
        Ok(_) => panic!("an unresolved dispatch must prevent another attempt"),
    };
    assert_eq!(
        error.reason_code(),
        "agentd_prompt_runtime_indeterminate_pending"
    );
    assert!(fixture.owner.dispatch_record("attempt:blocked")?.is_none());
    assert_eq!(
        lease
            .authorize_output(output(/*sequence*/ 2))
            .await
            .unwrap_or_else(|error| panic!("same live dispatch remains valid: {}", error.detail())),
        ModelProviderOutputDecision::Allow
    );
    lease
        .finish(completed(/*end_turn*/ false))
        .await
        .unwrap_or_else(|error| panic!("complete live dispatch: {}", error.detail()));
    assert_eq!(fixture.owner.staged_count()?, 1);
    let next = fixture
        .begin("attempt:continued")
        .await
        .unwrap_or_else(|error| panic!("completed continuation: {}", error.detail()));
    next.finish(completed(/*end_turn*/ true))
        .await
        .unwrap_or_else(|error| panic!("complete turn: {}", error.detail()));
    assert_eq!(fixture.owner.staged_count()?, 0);
    Ok(())
}

#[tokio::test]
async fn reconciled_indeterminate_owner_allows_a_new_attempt_in_the_same_assembled_turn()
-> anyhow::Result<()> {
    let fixture = BridgeFixture::new()?;
    fixture.assemble().await?;
    let lease = fixture
        .begin("attempt:unknown")
        .await
        .unwrap_or_else(|error| panic!("begin: {}", error.detail()));
    lease
        .finish(ModelProviderTerminal::Indeterminate {
            reason_code: "ack_lost".to_owned(),
            partial_response_sha256: None,
        })
        .await
        .unwrap_or_else(|error| panic!("record unknown: {}", error.detail()));
    let error = match fixture.begin("attempt:before-reconcile").await {
        Err(error) => error,
        Ok(_) => panic!("unknown dispatch cannot be retried before reconciliation"),
    };
    assert_eq!(
        error.reason_code(),
        "agentd_prompt_runtime_indeterminate_pending"
    );
    assert!(
        fixture
            .owner
            .dispatch_record("attempt:before-reconcile")?
            .is_none()
    );
    fixture.reconcile_delivered("attempt:unknown", /*end_turn*/ false)?;
    assert_eq!(fixture.owner.staged_count()?, 1);
    assert_eq!(
        fixture
            .owner
            .terminal_record("attempt:unknown")?
            .context("reconciled terminal")?
            .outcome,
        PromptRuntimeTerminalOutcomeV1::Delivered
    );
    let mut next = fixture
        .begin("attempt:after-reconcile")
        .await
        .unwrap_or_else(|error| panic!("reconciled owner must be rechecked: {}", error.detail()));
    assert_eq!(
        next.authorize_output(output(/*sequence*/ 1))
            .await
            .unwrap_or_else(|error| panic!("new exact dispatch output: {}", error.detail())),
        ModelProviderOutputDecision::Allow
    );
    next.finish(completed(/*end_turn*/ true))
        .await
        .unwrap_or_else(|error| panic!("complete: {}", error.detail()));
    assert_eq!(fixture.owner.staged_count()?, 0);
    Ok(())
}

#[tokio::test]
async fn output_refusal_closes_the_old_lease_after_owner_reconciliation() -> anyhow::Result<()> {
    let fixture = BridgeFixture::new()?;
    fixture.assemble().await?;
    let mut old = fixture
        .begin("attempt:old-output")
        .await
        .unwrap_or_else(|error| panic!("begin: {}", error.detail()));
    fixture.record_indeterminate("attempt:old-output")?;
    let first = old
        .authorize_output(output(/*sequence*/ 1))
        .await
        .err()
        .unwrap_or_else(|| panic!("an owner terminal must refuse further output"));
    assert_eq!(first.reason_code(), "agentd_prompt_runtime_output_terminal");
    fixture.reconcile_delivered("attempt:old-output", /*end_turn*/ false)?;
    let repeated = old
        .authorize_output(output(/*sequence*/ 2))
        .await
        .err()
        .unwrap_or_else(|| panic!("reconciliation cannot reopen a refused output lease"));
    assert_eq!(repeated.reason_code(), first.reason_code());
    drop(old);
    let mut next = fixture
        .begin("attempt:new-output")
        .await
        .unwrap_or_else(|error| panic!("new owner-checked attempt: {}", error.detail()));
    assert_eq!(
        next.authorize_output(output(/*sequence*/ 1))
            .await
            .unwrap_or_else(|error| panic!("new exact dispatch: {}", error.detail())),
        ModelProviderOutputDecision::Allow
    );
    next.finish(completed(/*end_turn*/ true))
        .await
        .unwrap_or_else(|error| panic!("complete: {}", error.detail()));
    assert_eq!(fixture.owner.staged_count()?, 0);
    Ok(())
}
