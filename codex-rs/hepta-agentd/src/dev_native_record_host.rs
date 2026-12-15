//! Private opt-in owner path. The ordinary AppServer never receives this writer.
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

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
use crate::dev_native_record_diagnostics::DevNativeRecordStage;

// Includes the two string quotes. The fixed record payload has <=6,265 bytes
// of non-content metadata including the newline: 36-byte agent id, 64-hex
// digests, fixed source/memory ids, one citation, maximum u64/i64 widths and a
// <=128-byte lease escaped at most sixfold in four positions. Reserve 8,192;
// do not infer the encoded bound from the raw record's separate 64KiB limit.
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
        let pending: &Arc<DevMemoryOwnerTicketV1> = ticket
            .as_ref()
            .ok_or("dev operation has no active owner Pending")?;
        pending.verify(authority, agent)
    }
}

pub(crate) struct DevNativeRecordHostV1 {
    client: Arc<DevMemoryOwnerClientV1>,
    active: Arc<ActivePending>,
    writer: Arc<ProductionDurableWriter>,
    runtime: CognitiveRuntime,
    // Unknown after an attempt begins until its exact Ack is confirmed. Errors
    // never reset it, even if a response could already have been committed.
    unresolved: AtomicBool,
    // Queue whole attempts asynchronously without holding mutable state across I/O.
    write_slot: tokio::sync::Semaphore,
}

fn current_ready_running_generation(state: &AgentdState) -> Option<u64> {
    let expected = state.identity().spawn_generation.checked_add(/*rhs*/ 1)?;
    // This existing gate checks the complete core readiness tuple; it does
    // not require an Automation store. Both reads refresh the real registry.
    if !state.automation_admission_ready().ok()? {
        return None;
    }
    let current = state.current_generation().ok()?;
    (current == expected).then_some(current)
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
            unresolved: AtomicBool::new(/*v*/ false),
            write_slot: tokio::sync::Semaphore::new(/*permits*/ 1),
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
    ) -> Result<AgentdResponse, DevNativeRecordStage> {
        let encoded_record_bytes = serde_json::to_vec(&record_json)
            .map_err(|_| DevNativeRecordStage::BeforeBeginFrame)?
            .len();
        if encoded_record_bytes > MAX_DEV_NATIVE_RECORD_JSON_STRING_BYTES {
            return Err(DevNativeRecordStage::BeforeBeginFrame);
        }
        let saved_at = i64::try_from(
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map_err(|_| DevNativeRecordStage::BeforeBeginClock)?
                .as_secs(),
        )
        .map_err(|_| DevNativeRecordStage::BeforeBeginClock)?;
        let identity = state.identity();
        let prepared = PreparedDevNativeRecordV1::prepare(
            record_json,
            &identity.agent_id,
            identity.spawn_generation,
            saved_at,
        )
        .map_err(|_| DevNativeRecordStage::BeforeBeginPrepare)?;
        let operation = prepared.operation_digest().clone();
        let _write_slot = self
            .write_slot
            .acquire()
            .await
            .map_err(|_| DevNativeRecordStage::BeforeBeginHostState)?;
        if self.unresolved.load(Ordering::SeqCst) {
            return Err(DevNativeRecordStage::BeforeBeginHostState);
        }
        let control_generation = current_ready_running_generation(state)
            .ok_or(DevNativeRecordStage::BeforeBeginGeneration)?;
        self.unresolved.store(/*val*/ true, Ordering::SeqCst);
        let ticket = self
            .client
            .begin_record(operation.clone())
            .map_err(|_| DevNativeRecordStage::OwnerBegin)?;
        if ticket.authority() != *self.writer.authority() {
            return Err(DevNativeRecordStage::AfterBeginAuthority);
        }
        {
            let mut active = self
                .active
                .ticket
                .lock()
                .map_err(|_| DevNativeRecordStage::AfterBeginPendingAttach)?;
            if active.is_some() {
                return Err(DevNativeRecordStage::AfterBeginPendingAttach);
            }
            *active = Some(Arc::clone(&ticket));
        }
        let stored = prepared
            .persist(&self.writer, ticket.cut(), &operation)
            .await?;
        let cut = stored.cut.clone();
        let receipt = stored.mutation.receipt_sha256.clone();
        let current_generation = current_ready_running_generation(state)
            .ok_or(DevNativeRecordStage::AfterMemoryReturnGeneration)?;
        if current_generation != control_generation {
            return Err(DevNativeRecordStage::AfterMemoryReturnGeneration);
        }
        let response = AgentdResponse {
            schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
            request_id,
            agent_id: identity.agent_id.clone(),
            spawn_generation: identity.spawn_generation,
            current_generation,
            payload: AgentdPayload::DevNativeRecordStored {
                record: serde_json::to_value(stored)
                    .map_err(|_| DevNativeRecordStage::AfterMemoryReturnResponse)?,
            },
        };
        let complete_frame = serde_json::to_vec(&response)
            .map_err(|_| DevNativeRecordStage::AfterMemoryReturnFrame)?
            .len()
            .checked_add(1)
            .ok_or(DevNativeRecordStage::AfterMemoryReturnFrame)?;
        if u64::try_from(complete_frame)
            .map_err(|_| DevNativeRecordStage::AfterMemoryReturnFrame)?
            > crate::MAX_CONTROL_FRAME_BYTES
        {
            return Err(DevNativeRecordStage::AfterMemoryReturnFrame);
        }
        ticket
            .acknowledge(cut, Some(receipt))
            .map_err(|_| DevNativeRecordStage::AfterMemoryReturnOwnerAck)?;
        *self
            .active
            .ticket
            .lock()
            .map_err(|_| DevNativeRecordStage::AfterMemoryReturnPendingDetach)? = None;
        self.unresolved.store(/*val*/ false, Ordering::SeqCst);
        Ok(response)
    }
}

#[cfg(test)]
#[path = "dev_native_record_host_tests.rs"]
mod tests;
