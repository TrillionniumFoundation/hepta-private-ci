//! Developer-payload runtime contract; this does not attest a full provider body.

#[path = "context_runtime_v2_extension.rs"]
mod extension;
pub(crate) use extension::install_context_compiler_runtime_v2;

use std::fmt;
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;

use codex_extension_api::ModelProviderExactTokenizerHost;
use codex_extension_api::ModelProviderSha256Digest;
use codex_hepta_contracts::ProviderInvocationIntent;
use codex_hepta_contracts::ProviderInvocationReceipt;
use codex_hepta_contracts::ProviderTerminal;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

const ATTACHMENT_DOMAIN: &[u8] = b"hepta.context-compiler.runtime-attachment.v2";
const DISPATCH_DOMAIN: &[u8] = b"hepta.context-compiler.runtime-dispatch.v2";
const MAX_PAYLOAD_BYTES: usize = 16 * 1024 * 1024;
const MAX_PAYLOAD_TOKENS: u64 = 1_000_000;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContextCompilerRuntimePrepareRequestV2 {
    pub attempt_id: String,
    pub base_logical_request_sha256: ModelProviderSha256Digest,
    pub thread_id: String,
    pub turn_id: String,
    pub provider_id: String,
    pub model: String,
    pub model_context_window: Option<i64>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContextCompilerRuntimeAttachmentMetadataV2 {
    compilation_id: StableId,
    context_attachment_digest: Digest32,
    preparation_digest: Digest32,
    payload_digest: Digest32,
    provider_id_digest: Digest32,
    provider_model_digest: Digest32,
    serialized_token_count: u64,
    deadline_ms: u64,
    source_binding_digest: Digest32,
}

impl ContextCompilerRuntimeAttachmentMetadataV2 {
    #[must_use]
    pub fn compilation_id(&self) -> &StableId {
        &self.compilation_id
    }

    #[must_use]
    pub const fn context_attachment_digest(&self) -> Digest32 {
        self.context_attachment_digest
    }

    #[must_use]
    pub const fn preparation_digest(&self) -> Digest32 {
        self.preparation_digest
    }

    #[must_use]
    pub const fn payload_digest(&self) -> Digest32 {
        self.payload_digest
    }

    #[must_use]
    pub const fn provider_id_digest(&self) -> Digest32 {
        self.provider_id_digest
    }

    #[must_use]
    pub const fn provider_model_digest(&self) -> Digest32 {
        self.provider_model_digest
    }

    #[must_use]
    pub const fn serialized_token_count(&self) -> u64 {
        self.serialized_token_count
    }

    #[must_use]
    pub const fn deadline_ms(&self) -> u64 {
        self.deadline_ms
    }

    #[must_use]
    pub const fn source_binding_digest(&self) -> Digest32 {
        self.source_binding_digest
    }

    pub fn validate(&self) -> Result<(), ContextCompilerRuntimeHostErrorV2> {
        if self.context_attachment_digest.is_zero()
            || self.preparation_digest.is_zero()
            || self.payload_digest.is_zero()
            || self.provider_id_digest.is_zero()
            || self.provider_model_digest.is_zero()
            || self.source_binding_digest.is_zero()
            || self.serialized_token_count == 0
            || self.serialized_token_count > MAX_PAYLOAD_TOKENS
            || self.deadline_ms == 0
            || self.source_binding_digest != self.compute_source_binding_digest()
        {
            return Err(ContextCompilerRuntimeHostErrorV2::new(
                "context_compiler_runtime_attachment_invalid",
                "context compiler runtime attachment metadata is invalid",
            ));
        }
        Ok(())
    }

    fn compute_source_binding_digest(&self) -> Digest32 {
        let mut bytes = ATTACHMENT_DOMAIN.to_vec();
        push_id(&mut bytes, &self.compilation_id);
        for digest in [
            self.context_attachment_digest,
            self.preparation_digest,
            self.payload_digest,
            self.provider_id_digest,
            self.provider_model_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.serialized_token_count.to_be_bytes());
        bytes.extend_from_slice(&self.deadline_ms.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }
}

/// One-shot exact provider-visible developer-policy payload.
///
/// Debug output is explicitly redacted; this type is not serializable and is
/// consumed when the extension creates the one physical-send proposal.
pub struct ContextCompilerRuntimeAttachmentV2 {
    metadata: ContextCompilerRuntimeAttachmentMetadataV2,
    serialized_payload: String,
}

impl fmt::Debug for ContextCompilerRuntimeAttachmentV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ContextCompilerRuntimeAttachmentV2")
            .field("metadata", &self.metadata)
            .field("payload_bytes", &self.serialized_payload.len())
            .finish()
    }
}

impl ContextCompilerRuntimeAttachmentV2 {
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        compilation_id: StableId,
        context_attachment_digest: Digest32,
        preparation_digest: Digest32,
        payload_digest: Digest32,
        provider_id_digest: Digest32,
        provider_model_digest: Digest32,
        serialized_token_count: u64,
        deadline_ms: u64,
        serialized_payload: String,
    ) -> Result<Self, ContextCompilerRuntimeHostErrorV2> {
        if serialized_payload.is_empty()
            || serialized_payload.len() > MAX_PAYLOAD_BYTES
            || serialized_payload.as_bytes().contains(&0)
            || Digest32::of_bytes(serialized_payload.as_bytes()) != payload_digest
        {
            return Err(ContextCompilerRuntimeHostErrorV2::new(
                "context_compiler_runtime_payload_invalid",
                "context compiler runtime payload is empty, oversized or digest-mismatched",
            ));
        }
        let mut metadata = ContextCompilerRuntimeAttachmentMetadataV2 {
            compilation_id,
            context_attachment_digest,
            preparation_digest,
            payload_digest,
            provider_id_digest,
            provider_model_digest,
            serialized_token_count,
            deadline_ms,
            source_binding_digest: Digest32::ZERO,
        };
        metadata.source_binding_digest = metadata.compute_source_binding_digest();
        metadata.validate()?;
        Ok(Self {
            metadata,
            serialized_payload,
        })
    }

    pub fn into_parts(self) -> (ContextCompilerRuntimeAttachmentMetadataV2, String) {
        (self.metadata, self.serialized_payload)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContextCompilerRuntimeFinalUseV2 {
    pub metadata: ContextCompilerRuntimeAttachmentMetadataV2,
    pub attempt_id: String,
    pub thread_id: String,
    pub turn_id: String,
    pub provider_id: String,
    pub model: String,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContextCompilerRuntimeDispatchV2 {
    metadata: ContextCompilerRuntimeAttachmentMetadataV2,
    intent: ProviderInvocationIntent,
    dispatched_unix_ms: u64,
    dispatch_digest: Digest32,
}

impl ContextCompilerRuntimeDispatchV2 {
    pub fn new(
        metadata: ContextCompilerRuntimeAttachmentMetadataV2,
        intent: ProviderInvocationIntent,
        dispatched_unix_ms: u64,
    ) -> Result<Self, ContextCompilerRuntimeHostErrorV2> {
        metadata.validate()?;
        intent.validate().map_err(|detail| {
            ContextCompilerRuntimeHostErrorV2::new(
                "context_compiler_runtime_provider_intent_invalid",
                detail,
            )
        })?;
        let expected_input =
            Sha256Digest::parse(metadata.payload_digest.to_string()).map_err(|detail| {
                ContextCompilerRuntimeHostErrorV2::new(
                    "context_compiler_runtime_payload_digest_invalid",
                    detail,
                )
            })?;
        if dispatched_unix_ms == 0
            || dispatched_unix_ms >= metadata.deadline_ms
            || intent.binding.ephemeral_input_sha256.as_ref() != Some(&expected_input)
            || Digest32::of_bytes(intent.binding.provider_id.as_bytes())
                != metadata.provider_id_digest
            || Digest32::of_bytes(intent.binding.model.as_bytes()) != metadata.provider_model_digest
        {
            return Err(ContextCompilerRuntimeHostErrorV2::new(
                "context_compiler_runtime_dispatch_binding_mismatch",
                "provider intent does not bind the compiled context attachment",
            ));
        }
        let intent_bytes = intent.canonical_wire_bytes().map_err(|detail| {
            ContextCompilerRuntimeHostErrorV2::new(
                "context_compiler_runtime_provider_intent_invalid",
                detail,
            )
        })?;
        let mut bytes = DISPATCH_DOMAIN.to_vec();
        bytes.extend_from_slice(metadata.source_binding_digest.as_array());
        bytes.extend_from_slice(Digest32::of_bytes(&intent_bytes).as_array());
        bytes.extend_from_slice(&dispatched_unix_ms.to_be_bytes());
        let dispatch_digest = Digest32::of_bytes(&bytes);
        Ok(Self {
            metadata,
            intent,
            dispatched_unix_ms,
            dispatch_digest,
        })
    }

    #[must_use]
    pub const fn metadata(&self) -> &ContextCompilerRuntimeAttachmentMetadataV2 {
        &self.metadata
    }

    #[must_use]
    pub const fn intent(&self) -> &ProviderInvocationIntent {
        &self.intent
    }

    #[must_use]
    pub const fn dispatched_unix_ms(&self) -> u64 {
        self.dispatched_unix_ms
    }

    #[must_use]
    pub const fn dispatch_digest(&self) -> Digest32 {
        self.dispatch_digest
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContextCompilerRuntimeTerminalV2 {
    dispatch: ContextCompilerRuntimeDispatchV2,
    receipt: ProviderInvocationReceipt,
    observed_unix_ms: u64,
}

impl ContextCompilerRuntimeTerminalV2 {
    pub fn new(
        dispatch: ContextCompilerRuntimeDispatchV2,
        terminal: ProviderTerminal,
        observed_unix_ms: u64,
    ) -> Result<Self, ContextCompilerRuntimeHostErrorV2> {
        let receipt = ProviderInvocationReceipt::new(dispatch.intent.clone(), terminal);
        receipt.validate().map_err(|detail| {
            ContextCompilerRuntimeHostErrorV2::new(
                "context_compiler_runtime_provider_receipt_invalid",
                detail,
            )
        })?;
        if observed_unix_ms < dispatch.dispatched_unix_ms {
            return Err(ContextCompilerRuntimeHostErrorV2::new(
                "context_compiler_runtime_terminal_time_invalid",
                "provider terminal time precedes the durable dispatch claim",
            ));
        }
        Ok(Self {
            dispatch,
            receipt,
            observed_unix_ms,
        })
    }

    #[must_use]
    pub const fn dispatch(&self) -> &ContextCompilerRuntimeDispatchV2 {
        &self.dispatch
    }

    #[must_use]
    pub const fn receipt(&self) -> &ProviderInvocationReceipt {
        &self.receipt
    }

    #[must_use]
    pub const fn observed_unix_ms(&self) -> u64 {
        self.observed_unix_ms
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContextCompilerRuntimeHostErrorV2 {
    reason_code: String,
    detail: String,
}

impl ContextCompilerRuntimeHostErrorV2 {
    pub fn new(reason_code: impl Into<String>, detail: impl Into<String>) -> Self {
        Self {
            reason_code: reason_code.into(),
            detail: detail.into(),
        }
    }

    #[must_use]
    pub fn reason_code(&self) -> &str {
        &self.reason_code
    }

    #[must_use]
    pub fn detail(&self) -> &str {
        &self.detail
    }
}

impl fmt::Display for ContextCompilerRuntimeHostErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{}: {}", self.reason_code, self.detail)
    }
}

impl std::error::Error for ContextCompilerRuntimeHostErrorV2 {}

pub type ContextCompilerRuntimePrepareFutureV2 = Pin<
    Box<
        dyn Future<
                Output = Result<
                    Option<ContextCompilerRuntimeAttachmentV2>,
                    ContextCompilerRuntimeHostErrorV2,
                >,
            > + Send
            + 'static,
    >,
>;
pub type ContextCompilerRuntimeFinalUseFutureV2 =
    Pin<Box<dyn Future<Output = Result<(), ContextCompilerRuntimeHostErrorV2>> + Send + 'static>>;
pub type ContextCompilerRuntimeDispatchFutureV2 = ContextCompilerRuntimeFinalUseFutureV2;
pub type ContextCompilerRuntimeRecordFutureV2 = ContextCompilerRuntimeFinalUseFutureV2;

type PrepareFn = dyn Fn(ContextCompilerRuntimePrepareRequestV2) -> ContextCompilerRuntimePrepareFutureV2
    + Send
    + Sync
    + 'static;
type FinalUseFn = dyn Fn(ContextCompilerRuntimeFinalUseV2) -> ContextCompilerRuntimeFinalUseFutureV2
    + Send
    + Sync
    + 'static;
type DispatchFn = dyn Fn(ContextCompilerRuntimeDispatchV2) -> ContextCompilerRuntimeDispatchFutureV2
    + Send
    + Sync
    + 'static;
type RecordFn = dyn Fn(ContextCompilerRuntimeTerminalV2) -> ContextCompilerRuntimeRecordFutureV2
    + Send
    + Sync
    + 'static;

#[derive(Clone)]
pub struct ContextCompilerRuntimeHostV2 {
    capability_id: Arc<str>,
    prepare: Arc<PrepareFn>,
    final_use: Arc<FinalUseFn>,
    dispatch: Arc<DispatchFn>,
    record: Arc<RecordFn>,
    exact_tokenizer: Option<ModelProviderExactTokenizerHost>,
}

impl ContextCompilerRuntimeHostV2 {
    pub fn new<P, F, D, R>(
        capability_id: impl Into<String>,
        prepare: P,
        final_use: F,
        dispatch: D,
        record: R,
    ) -> Result<Self, ContextCompilerRuntimeHostErrorV2>
    where
        P: Fn(ContextCompilerRuntimePrepareRequestV2) -> ContextCompilerRuntimePrepareFutureV2
            + Send
            + Sync
            + 'static,
        F: Fn(ContextCompilerRuntimeFinalUseV2) -> ContextCompilerRuntimeFinalUseFutureV2
            + Send
            + Sync
            + 'static,
        D: Fn(ContextCompilerRuntimeDispatchV2) -> ContextCompilerRuntimeDispatchFutureV2
            + Send
            + Sync
            + 'static,
        R: Fn(ContextCompilerRuntimeTerminalV2) -> ContextCompilerRuntimeRecordFutureV2
            + Send
            + Sync
            + 'static,
    {
        let capability_id = capability_id.into();
        StableId::new(capability_id.clone()).map_err(|_| {
            ContextCompilerRuntimeHostErrorV2::new(
                "context_compiler_runtime_capability_invalid",
                "context compiler runtime capability identity is invalid",
            )
        })?;
        Ok(Self {
            capability_id: Arc::from(capability_id),
            prepare: Arc::new(prepare),
            final_use: Arc::new(final_use),
            dispatch: Arc::new(dispatch),
            record: Arc::new(record),
            exact_tokenizer: None,
        })
    }

    pub(crate) fn with_exact_tokenizer(
        mut self,
        exact_tokenizer: ModelProviderExactTokenizerHost,
    ) -> Self {
        self.exact_tokenizer = Some(exact_tokenizer);
        self
    }

    pub(crate) fn exact_tokenizer_capability_id(&self) -> Option<&str> {
        self.exact_tokenizer
            .as_ref()
            .map(ModelProviderExactTokenizerHost::capability_id)
    }

    async fn prepare(
        &self,
        request: ContextCompilerRuntimePrepareRequestV2,
    ) -> Result<Option<ContextCompilerRuntimeAttachmentV2>, ContextCompilerRuntimeHostErrorV2> {
        (self.prepare)(request).await
    }

    async fn final_use(
        &self,
        request: ContextCompilerRuntimeFinalUseV2,
    ) -> Result<(), ContextCompilerRuntimeHostErrorV2> {
        (self.final_use)(request).await
    }

    async fn dispatch(
        &self,
        record: ContextCompilerRuntimeDispatchV2,
    ) -> Result<(), ContextCompilerRuntimeHostErrorV2> {
        (self.dispatch)(record).await
    }

    async fn record(
        &self,
        record: ContextCompilerRuntimeTerminalV2,
    ) -> Result<(), ContextCompilerRuntimeHostErrorV2> {
        (self.record)(record).await
    }
}

impl fmt::Debug for ContextCompilerRuntimeHostV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ContextCompilerRuntimeHostV2")
            .field("capability_id", &self.capability_id)
            .finish_non_exhaustive()
    }
}

impl PartialEq for ContextCompilerRuntimeHostV2 {
    fn eq(&self, other: &Self) -> bool {
        self.capability_id == other.capability_id
            && Arc::ptr_eq(&self.prepare, &other.prepare)
            && Arc::ptr_eq(&self.final_use, &other.final_use)
            && Arc::ptr_eq(&self.dispatch, &other.dispatch)
            && Arc::ptr_eq(&self.record, &other.record)
            && self.exact_tokenizer == other.exact_tokenizer
    }
}

impl Eq for ContextCompilerRuntimeHostV2 {}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&u32::try_from(raw.len()).unwrap_or(u32::MAX).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
#[path = "context_runtime_v2_tests.rs"]
mod tests;
