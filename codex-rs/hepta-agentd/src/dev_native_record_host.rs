//! Private opt-in owner path. The ordinary AppServer never receives this writer.
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use anyhow::Context;
use codex_hepta_agent_protocol::MAX_DEV_NATIVE_RECORD_JSON_STRING_BYTES;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveRecoveryRequirement;
use codex_hepta_memory::CognitiveRuntime;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityVerifier;
use codex_hepta_memory::ProductionDurableWriter;

use crate::AgentdPayload;
use crate::AgentdResponse;
use crate::AgentdState;
use crate::dev_memory_owner::DevMemoryOwnerClientV1;
use crate::dev_memory_owner::DevMemoryOwnerTicketV1;
use crate::dev_native_record::PreparedDevNativeRecordV1;

// Includes the two string quotes. The fixed record payload has <=6,265 bytes
// of non-content metadata including the newline: 36-byte agent id, 64-hex
// digests, fixed source/memory ids, one citation, maximum u64/i64 widths and a
// <=128-byte lease escaped at most sixfold in four positions. Reserve 8,192;
// do not infer the encoded bound from the raw record's separate 64KiB limit.
enum WriteState {
    Ready,
    Unknown,
}

#[derive(Default)]
struct ActivePending {
    ticket: Mutex<Option<Arc<DevMemoryOwnerTicketV1>>>,
}

impl ProductionAuthorityVerifier for ActivePending {
    fn verify(&self, authority: &ProductionAuthorityLease, agent: &AgentId) -> Result<(), String> {
        let ticket = self
            .ticket
            .lock()
            .map_err(|_| "dev active owner lock poisoned")?;
        ticket
            .as_ref()
            .ok_or("dev operation has no active owner Pending")?
            .verify(authority, agent)
    }
}

pub(crate) struct DevNativeRecordHostV1 {
    client: Arc<DevMemoryOwnerClientV1>,
    active: Arc<ActivePending>,
    writer: Arc<ProductionDurableWriter>,
    runtime: CognitiveRuntime,
    // Unknown after an attempt begins until its exact Ack is confirmed. Errors
    // never reset it, even if a response could already have been committed.
    unresolved: tokio::sync::Mutex<WriteState>,
}

impl DevNativeRecordHostV1 {
    pub(crate) async fn open(state: &AgentdState, descriptor: &Path) -> anyhow::Result<Self> {
        let identity = state.identity();
        let client = DevMemoryOwnerClientV1::load(descriptor, identity)?;
        state.refresh_generation()?;
        let operation = Sha256Digest::for_bytes(&serde_json::to_vec(&(
            "hepta.dev.native-record-memory-bootstrap.v1",
            &identity.agent_id,
            identity.spawn_generation,
        ))?);
        let ticket = client.begin_bootstrap(operation)?;
        let active = Arc::new(ActivePending::default());
        *active
            .ticket
            .lock()
            .map_err(|_| anyhow::anyhow!("dev active owner lock poisoned"))? =
            Some(Arc::clone(&ticket));
        let authority = ticket.authority();
        let store = CognitiveStore::open_with_recovery(
            &identity.layout,
            CognitiveRecoveryRequirement::ExactCurrentCut(ticket.cut()),
            &authority,
            active.as_ref(),
        )
        .await?;
        let runtime = CognitiveRuntime::Available(Arc::new(store.clone()));
        let verifier: Arc<dyn ProductionAuthorityVerifier> = active.clone();
        let writer = Arc::new(
            ProductionDurableWriter::open_with_live_verifier(
                store,
                authority,
                verifier,
                client.lease_id(),
                identity.spawn_generation,
            )
            .await?,
        );
        let cut = writer.recovery_anchor().await?;
        state.refresh_generation()?;
        ticket.acknowledge(cut, /*receipt*/ None)?;
        *active
            .ticket
            .lock()
            .map_err(|_| anyhow::anyhow!("dev active owner lock poisoned"))? = None;
        Ok(Self {
            client,
            active,
            writer,
            runtime,
            unresolved: tokio::sync::Mutex::new(WriteState::Ready),
        })
    }

    // This is a private same-generation read-side clone, not a type-level
    // read-only Store. Startup rejects other configured mutation owners, and
    // the control route separately disables federation mutations in this mode.
    pub(crate) fn cognitive_runtime(&self) -> CognitiveRuntime {
        self.runtime.clone()
    }

    pub(crate) async fn remember(
        &self,
        state: &AgentdState,
        request_id: u64,
        record_json: String,
    ) -> anyhow::Result<AgentdResponse> {
        anyhow::ensure!(
            serde_json::to_vec(&record_json)?.len() <= MAX_DEV_NATIVE_RECORD_JSON_STRING_BYTES,
            "native record cannot fit the complete control response"
        );
        let saved_at = i64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs())?;
        let identity = state.identity();
        let prepared = PreparedDevNativeRecordV1::prepare(
            record_json,
            &identity.agent_id,
            identity.spawn_generation,
            saved_at,
        )?;
        let operation = prepared.operation_digest().clone();
        let mut unresolved = self.unresolved.lock().await;
        anyhow::ensure!(
            matches!(*unresolved, WriteState::Ready),
            "dev Memory host has an unresolved operation"
        );
        state.refresh_generation()?;
        *unresolved = WriteState::Unknown;
        let ticket = self.client.begin_record(operation.clone())?;
        anyhow::ensure!(
            ticket.authority() == *self.writer.authority(),
            "dev owner authority changed after bootstrap"
        );
        {
            let mut active = self
                .active
                .ticket
                .lock()
                .map_err(|_| anyhow::anyhow!("dev active owner lock poisoned"))?;
            anyhow::ensure!(active.is_none(), "dev owner Pending already attached");
            *active = Some(Arc::clone(&ticket));
        }
        let stored = prepared
            .persist(&self.writer, ticket.cut(), &operation)
            .await?;
        let cut = stored.cut.clone();
        let receipt = stored.mutation.receipt_sha256.clone();
        state.refresh_generation()?;
        let response = AgentdResponse {
            schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
            request_id,
            agent_id: identity.agent_id.clone(),
            spawn_generation: identity.spawn_generation,
            current_generation: state.current_generation()?,
            payload: AgentdPayload::DevNativeRecordStored {
                record: serde_json::to_value(stored)?,
            },
        };
        anyhow::ensure!(
            response.current_generation == identity.spawn_generation,
            "committed dev record generation changed; keep Pending"
        );
        let complete_frame = serde_json::to_vec(&response)?
            .len()
            .checked_add(1)
            .context("dev response length overflow")?;
        anyhow::ensure!(
            u64::try_from(complete_frame)? <= crate::MAX_CONTROL_FRAME_BYTES,
            "committed dev record exceeds complete response frame; keep Pending"
        );
        ticket.acknowledge(cut, Some(receipt))?;
        *self
            .active
            .ticket
            .lock()
            .map_err(|_| anyhow::anyhow!("dev active owner lock poisoned"))? = None;
        *unresolved = WriteState::Ready;
        Ok(response)
    }
}
