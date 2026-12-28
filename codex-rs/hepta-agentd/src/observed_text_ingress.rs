//! Full observed HMI text enters the existing owner as provisional evidence.
//!
//! This bridge requires the caller's authenticated owner/HMI composition. It
//! neither authenticates that association nor grants Replay or learning use.
//! Only the existing sealed production capability performs semantic writes.

use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_codex_adapter::hmi::HmiBindingV1;
use codex_hepta_codex_adapter::hmi::HmiObservedTextTurnV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::KgFactSetDraft;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::ProductionCognitiveCommitAcknowledgementV1;
use codex_hepta_memory::ProductionCognitiveMutation;
use codex_hepta_memory::ProductionCognitiveMutationError;
use codex_hepta_memory::ProductionCognitiveMutationQueryV1;
use codex_hepta_memory::ProductionCognitiveMutationReceiptV1;
use codex_hepta_memory::ProductionCognitiveReadbackError;
use codex_hepta_memory::SourceDraft;
use serde::Serialize;

use crate::AgentdProductionWriterHost;

const MAX_OBSERVED_SOURCE_BYTES: usize = 64 * 1024;

#[derive(Debug, thiserror::Error)]
pub enum ObservedTextIngressErrorV1 {
    #[error("recovered production mutation capability is unavailable")]
    ProductionCapabilityUnavailable,
    #[error("observed text access owner differs from the production owner")]
    OwnerMismatch,
    #[error("observed text HMI binding differs from the expected composition")]
    HmiBindingMismatch,
    #[error("complete observed text payload is {actual} bytes; maximum is {maximum}")]
    PayloadTooLarge { actual: usize, maximum: usize },
    #[error("host ingress time is outside the supported Unix-second range")]
    ClockUnavailable,
    #[error(transparent)]
    Encoding(#[from] serde_json::Error),
    #[error(transparent)]
    Mutation(#[from] ProductionCognitiveMutationError),
    #[error(transparent)]
    Readback(#[from] ProductionCognitiveReadbackError),
}

/// One explicit owner/HMI association, backed by the owner's original capability.
///
/// Binding equality is a consistency check. The product caller must authenticate
/// the owner, endpoint and their association before constructing this bridge.
pub struct AgentdObservedTextIngressV1 {
    mutation: Arc<dyn ProductionCognitiveMutation>,
    access: CognitiveAccess,
    expected_hmi: HmiBindingV1,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct ObservedTextSourcePayloadV1<'a> {
    schema: &'static str,
    owner_agent_id: &'a AgentId,
    scope: &'a CognitiveScope,
    observation_state: &'static str,
    observed_at_unix_seconds: i64,
    observation: &'a HmiObservedTextTurnV1,
}

/// One immutable prepared operation; it cannot be cloned or restored from JSON.
///
/// Retain query() and source_content() before dispatch if cold readback is needed.
/// Dropping a commit future or losing its reply never authorizes another write.
#[must_use = "retain the original query and content before consuming the prepared commit"]
pub struct PreparedObservedTextIngressV1 {
    mutation: Arc<dyn ProductionCognitiveMutation>,
    access: CognitiveAccess,
    source: SourceDraft,
    draft: MemoryDraft,
    facts: KgFactSetDraft,
    query: ProductionCognitiveMutationQueryV1,
}

impl AgentdObservedTextIngressV1 {
    /// Reuse a recovered host's sealed capability without opening another store.
    ///
    /// expected_hmi and access must come from the authenticated product
    /// composition. Their public fields are not evidence of authentication.
    pub fn bind(
        host: &AgentdProductionWriterHost,
        access: CognitiveAccess,
        expected_hmi: HmiBindingV1,
    ) -> Result<Self, ObservedTextIngressErrorV1> {
        let mutation = host
            .production_mutation()
            .ok_or(ObservedTextIngressErrorV1::ProductionCapabilityUnavailable)?;
        if mutation.owner_agent_id() != access.agent_id() {
            return Err(ObservedTextIngressErrorV1::OwnerMismatch);
        }
        Ok(Self {
            mutation,
            access,
            expected_hmi,
        })
    }

    /// Freeze original bytes and host observation time before any semantic write.
    ///
    /// The input is minted by the actual HMI owner. This time is local ingress
    /// time, not the app-server completion time, and is never refreshed at commit.
    pub async fn prepare(
        &self,
        observation: &HmiObservedTextTurnV1,
    ) -> Result<PreparedObservedTextIngressV1, ObservedTextIngressErrorV1> {
        if observation.binding() != &self.expected_hmi {
            return Err(ObservedTextIngressErrorV1::HmiBindingMismatch);
        }
        let observed_at_unix_seconds = i64::try_from(
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map_err(|_| ObservedTextIngressErrorV1::ClockUnavailable)?
                .as_secs(),
        )
        .map_err(|_| ObservedTextIngressErrorV1::ClockUnavailable)?;
        let scope = match self.access.workspace_sha256() {
            Some(workspace_sha256) => CognitiveScope::WorkspacePrivate {
                workspace_sha256: workspace_sha256.clone(),
            },
            None => CognitiveScope::AgentPrivate,
        };
        let content = serde_json::to_string(&ObservedTextSourcePayloadV1 {
            schema: "hepta.agentd.observed-text-source.v1",
            owner_agent_id: self.mutation.owner_agent_id(),
            scope: &scope,
            observation_state: "unverified_observed_text",
            observed_at_unix_seconds,
            observation,
        })?;
        if content.len() > MAX_OBSERVED_SOURCE_BYTES {
            return Err(ObservedTextIngressErrorV1::PayloadTooLarge {
                actual: content.len(),
                maximum: MAX_OBSERVED_SOURCE_BYTES,
            });
        }
        let origin = observation.origin_id();
        let stable_key = format!("hmi:observed-text:v1:{origin}");
        let source = SourceDraft {
            scope: scope.clone(),
            // Existing turn-level bucket; content is the complete observation,
            // never a generated summary or a verified assistant conclusion.
            kind: LedgerSourceKind::TurnSummary,
            event_key: stable_key.clone(),
            content: content.as_bytes().to_vec(),
            observed_at_unix_seconds,
        };
        let draft = MemoryDraft {
            stable_key,
            revision: MemoryRevisionDraft {
                scope,
                content,
                verification: MemoryVerification::Provisional,
                lifecycle: MemoryLifecycleState::Active,
                valid_from_unix_seconds: observed_at_unix_seconds,
                valid_to_unix_seconds: None,
                citations: Vec::new(),
            },
        };
        let facts = KgFactSetDraft::default();
        let query = self
            .mutation
            .prepare_remember_query(&self.access, &source, &draft, &facts)
            .await?;
        Ok(PreparedObservedTextIngressV1 {
            mutation: Arc::clone(&self.mutation),
            access: self.access.clone(),
            source,
            draft,
            facts,
            query,
        })
    }

    /// Read only the original historical coordinates through the current owner.
    ///
    /// After restart, bind a host recovered from an independently retained exact
    /// cut, then pass the original query unchanged. None is this observation cut,
    /// not proof a prior write never began and never permission to resend it.
    /// Acknowledgement is neither current source eligibility nor a Replay grant.
    pub async fn read_commit(
        &self,
        original_query: &ProductionCognitiveMutationQueryV1,
    ) -> Result<Option<ProductionCognitiveCommitAcknowledgementV1>, ObservedTextIngressErrorV1>
    {
        Ok(self
            .mutation
            .read_remember_commit(&self.access, original_query)
            .await?)
    }
}

impl PreparedObservedTextIngressV1 {
    pub fn query(&self) -> &ProductionCognitiveMutationQueryV1 {
        &self.query
    }

    pub fn source_content(&self) -> &[u8] {
        &self.source.content
    }

    /// Consume this operation once. All original authority and input checks are
    /// performed by the sealed owner; no alternate write or retry is attempted.
    pub async fn commit(
        self,
    ) -> Result<ProductionCognitiveMutationReceiptV1, ObservedTextIngressErrorV1> {
        Ok(self
            .mutation
            .remember_prepared(
                &self.query,
                &self.access,
                &self.source,
                &self.draft,
                &self.facts,
            )
            .await?)
    }
}

#[cfg(test)]
#[cfg(unix)]
#[path = "observed_text_ingress_refusal_tests.rs"]
mod refusal_tests;
#[cfg(test)]
#[cfg(unix)]
#[path = "observed_text_ingress_socket_test_support.rs"]
mod socket_test_support;
#[cfg(test)]
#[cfg(unix)]
#[path = "observed_text_ingress_test_support.rs"]
mod test_support;
#[cfg(test)]
#[cfg(unix)]
#[path = "observed_text_ingress_tests.rs"]
mod tests;
