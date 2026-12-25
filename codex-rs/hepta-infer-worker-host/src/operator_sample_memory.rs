//! Immediate reception of a still-private native sample by the real Memory owner.
//! Receipts are process-local, non-deserializable and bounded. They authorize no
//! Replay or ModelUpdate. A failed/cancelled write fences this ingress permanently.

use codex_hepta_agentd::HostCurrentCutMemoryV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveRecoveryAnchor;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryRevisionRecord;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use codex_hepta_memory::SourceRevisionId;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::json;

use super::NativeCalibratedActionSampleV1;
use super::NativeCalibratedDatasetV1;
use super::OperatorResult;

struct ReceivedSample {
    digest: Digest32,
    evidence_sha256: Sha256Digest,
    evidence_bytes: usize,
    source: SourceRevisionId,
    memory: MemoryRevisionRecord,
    observed_at: i64,
    acknowledged_cut: CognitiveRecoveryAnchor,
}

pub(crate) struct NativeActionMemoryIngressV1 {
    proposal_id: StableId,
    received: Vec<ReceivedSample>,
    fenced: bool,
}

impl NativeActionMemoryIngressV1 {
    pub(crate) fn new(proposal_id: StableId) -> Self {
        Self {
            proposal_id,
            received: Vec::new(),
            fenced: false,
        }
    }

    /// Reentry of this same live capability only verifies its actual receipt.
    /// No fresh timestamp, duplicate create, source grant or teacher call occurs.
    pub(crate) async fn receive(
        &mut self,
        sample: &NativeCalibratedActionSampleV1,
        memory: &HostCurrentCutMemoryV1,
        access: &CognitiveAccess,
        clock: &dyn AuthorityClock,
    ) -> OperatorResult<Vec<u8>> {
        if self.fenced
            || sample.choice.native_turn().owner().as_str() != memory.owner_agent_id().as_str()
            || access.agent_id() != memory.owner_agent_id()
        {
            return Err("native sample reception is fenced or has a different owner".into());
        }
        let evidence_sha256 = Sha256Digest::for_bytes(sample.evidence_bytes());
        if let Some(receipt) = self
            .received
            .iter()
            .find(|r| r.digest == sample.source_digest)
        {
            if receipt.evidence_sha256 != evidence_sha256
                || receipt.evidence_bytes != sample.evidence_bytes().len()
            {
                return Err("same native sample digest has conflicting evidence".into());
            }
            receipt.check(memory, access).await?;
            return receipt.describe();
        }
        if self.received.len() >= 16 {
            return Err("native sample reception capacity exceeded".into());
        }
        let now = i64::try_from(clock.now_unix_ms()? / 1000)?;
        let content = serde_json::to_string(&(
            "hepta.operator.native-sample-reference.v1",
            sample.source_digest.to_string(),
            &evidence_sha256,
            sample.evidence_bytes().len(),
            sample.usage.as_str(),
        ))?;
        // Cancellation after either write may be ambiguous. Never recover by
        // retrying create_memory: an existing stable key is a hard conflict.
        self.fenced = true;
        let source = memory
            .append_source(
                access,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::AssistantConclusion,
                    event_key: format!(
                        "native-action:{}:{}",
                        self.proposal_id, sample.source_digest
                    ),
                    content: sample.evidence_bytes().to_vec(),
                    observed_at_unix_seconds: now,
                },
            )
            .await?;
        let record = memory
            .create_memory(
                access,
                &MemoryDraft {
                    stable_key: format!(
                        "native-action-received:{}:{}",
                        self.proposal_id, sample.source_digest
                    ),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content,
                        // Verified association and bytes, not teacher correctness.
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: now,
                        valid_to_unix_seconds: None,
                        citations: vec![source.clone()],
                    },
                },
            )
            .await?;
        let receipt = ReceivedSample {
            digest: sample.source_digest,
            evidence_sha256,
            evidence_bytes: sample.evidence_bytes().len(),
            source,
            memory: record,
            observed_at: now,
            acknowledged_cut: memory.current_anchor().await?,
        };
        receipt.check(memory, access).await?;
        let bytes = receipt.describe()?;
        self.received.push(receipt);
        self.fenced = false;
        Ok(bytes)
    }

    /// Descriptive reads under the retained current-cut/registry authority.
    /// This cannot reconstruct native captures, training permits or this ingress.
    pub(crate) async fn readback(
        &self,
        memory: &HostCurrentCutMemoryV1,
        access: &CognitiveAccess,
    ) -> OperatorResult<serde_json::Value> {
        if self.fenced {
            return Err("native sample reception did not acknowledge all writes".into());
        }
        let mut receipts = Vec::with_capacity(self.received.len());
        for receipt in &self.received {
            receipt.check(memory, access).await?;
            receipts.push(serde_json::from_slice::<serde_json::Value>(
                &receipt.describe()?,
            )?);
        }
        Ok(
            json!({"schema":"hepta.operator.memory-reception-readback.v1",
            "samples":receipts, "source_grants_created":0, "model_update_issued":false,
            "native_capabilities_reconstructed":false}),
        )
    }

    pub(crate) async fn citations_for(
        &self,
        dataset: &NativeCalibratedDatasetV1,
        memory: &HostCurrentCutMemoryV1,
        access: &CognitiveAccess,
    ) -> OperatorResult<Vec<SourceRevisionId>> {
        if self.fenced || self.received.len() != dataset.evidence().len() {
            return Err("training requires every original acknowledged sample receipt".into());
        }
        let mut citations = Vec::with_capacity(self.received.len());
        for (digest, bytes) in dataset.evidence() {
            let receipt = self
                .received
                .iter()
                .find(|r| r.digest == *digest)
                .ok_or("dataset is not the actually received native sample set")?;
            if receipt.evidence_sha256 != Sha256Digest::for_bytes(bytes)
                || receipt.evidence_bytes != bytes.len()
            {
                return Err("received native source differs from training evidence".into());
            }
            receipt.check(memory, access).await?;
            citations.push(receipt.source.clone());
        }
        Ok(citations)
    }
}

impl ReceivedSample {
    async fn check(
        &self,
        memory: &HostCurrentCutMemoryV1,
        access: &CognitiveAccess,
    ) -> OperatorResult<()> {
        let head = memory
            .read_memory_head(access, &self.memory.id.memory_id)
            .await?;
        let citation = memory.read_citation(access, &self.source).await?;
        if head != self.memory
            || citation.id != self.source
            || citation.scope != CognitiveScope::AgentPrivate
            || citation.kind != LedgerSourceKind::AssistantConclusion
            || citation.content_sha256 != self.evidence_sha256
            || citation.content.len() != self.evidence_bytes
            || citation.observed_at_unix_seconds != self.observed_at
        {
            return Err("acknowledged native Memory source or citation changed".into());
        }
        Ok(())
    }

    fn describe(&self) -> OperatorResult<Vec<u8>> {
        Ok(serde_json::to_vec(&json!({
            "schema":"hepta.operator.native-sample-memory-receipt.v1",
            "source_digest":self.digest.to_string(), "source":self.source,
            "memory":self.memory.id, "evidence_sha256":self.evidence_sha256,
            "evidence_bytes":self.evidence_bytes, "observed_at_unix_seconds":self.observed_at,
            "acknowledged_cut":self.acknowledged_cut, "training_authority":false
        }))?)
    }
}
