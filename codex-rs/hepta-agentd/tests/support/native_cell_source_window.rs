//! Controlled real-clock expiration after real Cell owner snapshot work.
//! Every owner method delegates to the actual CellPartitionOwner; only the
//! second snapshot is delayed to expose the original synchronous waiting gap.
use std::sync::atomic::{AtomicUsize, Ordering};
use codex_hepta_agentd::CellHeadObservationHostErrorV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, StableId};

use crate::TestResult;
use crate::artifact_support::{NativeCellArtifacts, seconds};
use crate::checks::{self, EncoderLog, RecordingByteMean};
use crate::state_support::NativeCellState;

pub async fn expiry_after_snapshot(
    saved: &NativeStoredTurnV1,
    store: &CognitiveStore,
    consumer: &FederationConsumerAccess,
    control: &DurableInferenceControl,
    artifacts: &mut NativeCellArtifacts,
    state: &mut NativeCellState,
) -> TestResult<()> {
    let scope = "native-cell.after-snapshot.fixture";
    let expiry = seconds()? + 2;
    let (replay, _) = checks::grant(saved, store, consumer, scope, expiry).await?;
    let mut config = state.config(consumer);
    config.replay_parameter_scope = scope.into();
    let mut host = artifacts.host(config)?;
    let contract = host.current_contract()?;
    let log = EncoderLog::default();
    let mut encoder = SharedEncoderOwnerV1::new(contract.encoder_digest, contract.generation,
        RecordingByteMean { log: log.clone(), reject: false })?;
    let observed = replay.observe_cell_head(store, control, &checks::profile(consumer, scope)?,
        &mut encoder, NativeCellObservationTargetV1 { contract: &contract, cell_id: &state.scope.cell_id }).await?;
    let mut request = state.request(observed.trajectories().digest(), observed.source_bytes())?;
    request.proposal_id = crate::cell_support::id("fixture:source-window-proposal");
    request.source_frontier = state.owner.snapshot(&state.scope)?.source_frontier;
    let waiting = SnapshotWait {
        inner: &mut state.owner, expires: expiry, snapshots: AtomicUsize::new(0),
    };
    let result = observed.propose(store, &mut host, &state.definition, &waiting, &request).await;
    let error = match result {
        Err(error) => error,
        Ok(_) => return Err("expired Replay reached the ridge solver after owner wait".into()),
    };
    assert!(matches!(&error, NativeCellObservationErrorV1::AfterEncoder { source, .. }
        if matches!(source.as_ref(), NativeCellObservationErrorV1::Proposal(
            CellHeadObservationHostErrorV1::AfterUpdate { cost: None, source }
        ) if matches!(source.as_ref(), CellHeadObservationHostErrorV1::Source(CognitiveStoreError::AccessDenied(_))))));
    std::assert_eq!(waiting.snapshots.load(Ordering::SeqCst), 2);
    std::assert_eq!(log.calls.load(Ordering::SeqCst), 1);
    std::assert_eq!(error.encoder_attempt().ok_or("missing real Encoder cost")?.owner_calls, 1);
    assert!(error.update_cost().is_none()); // Original solver port was not called.
    Ok(())
}

struct SnapshotWait<'a> {
    inner: &'a mut CellPartitionOwnerV1,
    expires: i64,
    snapshots: AtomicUsize,
}

impl CellStateOwnerV1 for SnapshotWait<'_> {
    fn require_writable(&self, scope: &CellScopeV1) -> Result<(), CellExecutionError> {
        self.inner.require_writable(scope)
    }
    fn admit_inference(&mut self, admission: CellInferenceAdmissionV1) -> Result<(), CellExecutionError> {
        self.inner.admit_inference(admission)
    }
    fn pending_inference(&self, scope: &CellScopeV1) -> Result<Option<CellInferenceAdmissionV1>, CellExecutionError> {
        self.inner.pending_inference(scope)
    }
    fn record_host_queue_age(&mut self, scope: &CellScopeV1, operation_id: &StableId,
        request_digest: Digest32, host_queue_age_micros: u64) -> Result<(), CellExecutionError>
    {
        self.inner.record_host_queue_age(scope, operation_id, request_digest, host_queue_age_micros)
    }
    fn lookup(&self, scope: &CellScopeV1, operation_id: &StableId, semantic_request_digest: Digest32)
        -> Result<Option<CellDecisionReceiptV1>, CellExecutionError>
    {
        self.inner.lookup(scope, operation_id, semantic_request_digest)
    }
    fn snapshot(&self, scope: &CellScopeV1) -> Result<CellOwnerSnapshotV1, CellExecutionError> {
        if self.snapshots.fetch_add(1, Ordering::SeqCst) == 1 {
            let began = std::time::Instant::now();
            while seconds().map_err(|_| CellExecutionError::OwnerUnavailable)? < self.expires {
                if began.elapsed() > std::time::Duration::from_secs(3) {
                    return Err(CellExecutionError::OwnerUnavailable);
                }
                std::thread::sleep(std::time::Duration::from_millis(5));
            }
        }
        self.inner.snapshot(scope)
    }
    fn commit(&mut self, proposal: CellStateProposalV1, now_micros: u64)
        -> Result<CellDecisionReceiptV1, CellExecutionError>
    {
        self.inner.commit(proposal, now_micros)
    }
    fn reconcile(&self, scope: &CellScopeV1, operation_id: &StableId, operation_digest: Digest32)
        -> Result<Option<CellDecisionReceiptV1>, CellExecutionError>
    {
        self.inner.reconcile(scope, operation_id, operation_digest)
    }
}
