//! One explicitly configured capture owner. IPC peer identity is only the
//! transport gate; every admission/append still checks the original owners.

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_uds::UnixListener;
use codex_uds::UnixStream;
use tokio::sync::Semaphore;
use tokio::task::JoinSet;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

use crate::AgentdError;
use crate::AgentdState;
use crate::NativeCaptureProcessBootstrapV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1 as Recovery;
use crate::native_capture_process_io as frame;
use crate::native_capture_process_wire::*;
use crate::shared_terminal_clock::SharedTerminalClockV1;
use crate::shared_terminal_runtime::NativeCaptureAdmissionV1;
use crate::shared_terminal_runtime::NativeTerminalCaptureOwnerV1;

const CONNECTION_LIMIT: usize = 16;
const ADMISSION_LIMIT: usize = 64;
const CONNECTION_TIMEOUT: Duration = Duration::from_secs(30);

struct AdmissionSlot {
    receipt: NativeCapturePreflightReceiptV1,
    operation_id: StableId,
    prepared_once: Option<NativeCaptureAdmissionV1>,
}

pub(crate) struct NativeCaptureProcessServerV1 {
    socket_path: PathBuf,
    listener: UnixListener,
    owner: Arc<NativeCaptureProcessBootstrapV1>,
    admissions: Arc<Mutex<BTreeMap<Digest32, AdmissionSlot>>>,
    capture_lane: Arc<Semaphore>,
    state: Arc<AgentdState>,
    cancellation: CancellationToken,
}

impl NativeCaptureProcessServerV1 {
    #[cfg(unix)]
    pub(crate) async fn bind(
        owner: NativeCaptureProcessBootstrapV1,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
    ) -> Result<Self, AgentdError> {
        owner.require_identity(state.identity())?;
        let socket_path = crate::native_capture_socket_path_v1(&state.identity().control_socket);
        crate::control::prepare_socket(&socket_path).await?;
        let listener = UnixListener::bind(&socket_path).await?;
        crate::control::set_owner_only(&socket_path).await?;
        Ok(Self {
            socket_path,
            listener,
            owner: Arc::new(owner),
            admissions: Arc::new(Mutex::new(BTreeMap::new())),
            state,
            cancellation,
            capture_lane: Arc::new(Semaphore::new(1)),
        })
    }

    #[cfg(not(unix))]
    pub(crate) async fn bind(
        owner: NativeCaptureProcessBootstrapV1,
        state: Arc<AgentdState>,
        _cancellation: CancellationToken,
    ) -> Result<Self, AgentdError> {
        owner.require_identity(state.identity())?;
        Err(AgentdError::Invalid(
            "native capture process requires Unix".to_owned(),
        ))
    }

    pub(crate) async fn run(mut self) -> Result<(), AgentdError> {
        let permits = Arc::new(Semaphore::new(CONNECTION_LIMIT));
        // Dropping the set aborts outstanding connections before releasing the
        // owner. A disconnected producer cannot keep an unbounded task alive.
        let mut tasks = JoinSet::new();
        loop {
            let stream = tokio::select! {
                biased;
                _ = self.cancellation.cancelled() => return Ok(()),
                _ = tasks.join_next(), if !tasks.is_empty() => continue,
                accepted = self.listener.accept() => accepted?,
            };
            let current_user_peer = {
                #[cfg(unix)]
                {
                    stream.ensure_current_user_peer().is_ok()
                }
                #[cfg(not(unix))]
                {
                    false
                }
            };
            if !current_user_peer {
                continue;
            }
            let Ok(permit) = Arc::clone(&permits).try_acquire_owned() else {
                continue;
            };
            let owner = Arc::clone(&self.owner);
            let admissions = Arc::clone(&self.admissions);
            let capture_lane = Arc::clone(&self.capture_lane);
            let state = Arc::clone(&self.state);
            let cancellation = self.cancellation.clone();
            tasks.spawn(async move {
                let _permit = permit;
                let _ = timeout(
                    CONNECTION_TIMEOUT,
                    serve(stream, owner, admissions, capture_lane, state, cancellation),
                )
                .await;
            });
        }
    }
}

impl Drop for NativeCaptureProcessServerV1 {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.socket_path);
    }
}

async fn serve(
    mut stream: UnixStream,
    owner: Arc<NativeCaptureProcessBootstrapV1>,
    admissions: Arc<Mutex<BTreeMap<Digest32, AdmissionSlot>>>,
    capture_lane: Arc<Semaphore>,
    state: Arc<AgentdState>,
    cancellation: CancellationToken,
) -> Result<(), AgentdError> {
    let packet: Packet<Request> = frame::read(&mut stream).await?;
    if packet.schema != NATIVE_CAPTURE_PROCESS_SCHEMA_V1
        || packet.owner_binding != owner.owner_binding
        || packet.request_digest != request_digest(&packet.value)?
    {
        return Err(AgentdError::Protocol("capture request identity".into()));
    }
    let request_digest = packet.request_digest;
    let result: Result<Reply, Error> = async {
        NativeTerminalCaptureOwnerV1::require_admission(&state, &cancellation)?;
        match packet.value {
            Request::AdmitDecision { request } => {
                if request.ledger_binding != owner.ledger_binding
                    || request.policy_id != owner.policy_id.as_str()
                {
                    return Err(Error::Binding("capture Decision configured ledger/source"));
                }
                // Share the terminal lane: admitting a new Decision cannot
                // stale an Observer's already prepared predecessor while its
                // original signature is in flight. No predecessor is rebased.
                let _turn = capture_lane
                    .acquire_owned()
                    .await
                    .map_err(|_| Error::Closed)?;
                let receipt = owner
                    .capture
                    .admit_original_decision(
                        *request,
                        owner.trust_valid_until_ms,
                        &state,
                        &cancellation,
                    )
                    .await?;
                Ok(Reply::Appended { receipt })
            }
            Request::HistoricalDecision {
                ledger_binding,
                decision,
            } => {
                if ledger_binding != owner.ledger_binding {
                    return Err(Error::Binding("capture historical Decision ledger"));
                }
                let original = decision.original;
                let receipt = owner.learning.with_writer(|writer| -> Result<_, Error> {
                    NativeTerminalCaptureOwnerV1::require_admission(&state, &cancellation)?;
                    Ok(writer.historical_decision_receipt(
                        original.predecessor,
                        &original.decision,
                        &original.evidence,
                    )?)
                })??;
                Ok(match receipt {
                    Some(receipt) => Reply::Historical { receipt },
                    None => Reply::NoReceiptObserved,
                })
            }
            Request::Preflight { request } => {
                if request.policy_id != owner.policy_id.as_str() {
                    return Err(Error::Binding("capture configured source policy"));
                }
                if request.deadline_ms > owner.trust_valid_until_ms {
                    return Err(Error::Binding(
                        "capture preflight exceeds configured trust lifetime",
                    ));
                }
                let observer = owner
                    .observers
                    .get(&request.observer_principal)
                    .ok_or(Error::Binding("capture configured Observer"))?;
                let admitted = owner
                    .capture
                    .preflight(
                        *request,
                        owner.owner_binding,
                        observer,
                        &state,
                        &cancellation,
                    )
                    .await?;
                let mut map = admissions.lock().map_err(|_| Error::Closed)?;
                let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
                if admitted.receipt.deadline_ms <= now {
                    return Err(Error::Binding("capture preflight expired before retention"));
                }
                map.retain(|_, entry| entry.receipt.deadline_ms > now);
                if let Some(existing) = map.get(&request_digest) {
                    // Equal wire facts cannot renew an admission after the
                    // original run was released. Keep its original slot.
                    if existing.receipt != admitted.receipt
                        || existing
                            .prepared_once
                            .as_ref()
                            .is_none_or(|original| !original.run.same_instance(&admitted.run))
                    {
                        return Err(Error::Binding("capture original preflight changed"));
                    }
                    return Ok(Reply::Preflight {
                        receipt: existing.receipt.clone(),
                    });
                }
                if map.len() >= ADMISSION_LIMIT
                    || map
                        .values()
                        .any(|entry| entry.operation_id == admitted.request.operation_id)
                {
                    return Err(Error::Busy);
                }
                let receipt = admitted.receipt.clone();
                map.insert(
                    request_digest,
                    AdmissionSlot {
                        receipt: receipt.clone(),
                        operation_id: admitted.request.operation_id.clone(),
                        prepared_once: Some(admitted),
                    },
                );
                Ok(Reply::Preflight { receipt })
            }
            Request::Prepare {
                admission,
                observation,
            } => {
                // The Observer signs this exact head. Keep one preparation
                // through its original Commit so concurrent terminals cannot
                // manufacture mutually stale predecessors. Waiting is bounded
                // by the same connection cap and deadline; no ledger lock is
                // held across this await or across Observer I/O.
                let _turn = capture_lane
                    .acquire_owned()
                    .await
                    .map_err(|_| Error::Closed)?;
                let admitted = {
                    let mut map = admissions.lock().map_err(|_| Error::Closed)?;
                    let original = map
                        .get_mut(&admission.request_digest)
                        .ok_or(Error::Binding("capture preflight unavailable"))?;
                    if original.receipt != admission {
                        return Err(Error::Binding("capture preflight differs"));
                    }
                    // Keep the consumed operation as a bounded tombstone until
                    // its deadline. A dropped Commit reply never renews prepare.
                    original
                        .prepared_once
                        .take()
                        .ok_or(Error::Binding("capture preflight already consumed"))?
                };
                let observer = admitted.request.observer_principal.clone();
                let mut prepared = owner
                    .capture
                    .prepare_admitted(admitted, observation, &state, &cancellation)
                    .await?;
                prepared.limit_admission_deadline_ms(owner.trust_valid_until_ms);
                let reply = Reply::Prepared {
                    binding_bytes: crate::native_terminal_capture_payload_v1(prepared.binding())?,
                    ledger_binding: prepared.ledger_binding_digest(),
                    predecessor: prepared.expected_predecessor(),
                };
                send(&mut stream, &owner, request_digest, reply).await?;
                // Prepared never leaves this stack. A lost connection discards
                // it; only a recorded signed append intent can be read back.
                let commit: Packet<Commit> = frame::read(&mut stream).await?;
                if commit.schema != NATIVE_CAPTURE_PROCESS_SCHEMA_V1
                    || commit.owner_binding != owner.owner_binding
                    || commit.request_digest != request_digest
                    || commit.value.request_digest != request_digest
                {
                    return Err(Error::Binding("capture commit original connection"));
                }
                let signed = commit
                    .value
                    .signed
                    .into_signed()
                    .map_err(|_| Error::Binding("capture signed outcome shape"))?;
                if signed.outcome.observer.principal_id != observer {
                    return Err(Error::Binding("capture preflight Observer changed"));
                }
                let receipt = owner
                    .capture
                    .commit_native_terminal(prepared, signed, &state, &cancellation)
                    .await?;
                Ok(Reply::Appended { receipt })
            }
            Request::Historical {
                ledger_binding,
                predecessor,
                signed,
            } => {
                if ledger_binding != owner.ledger_binding {
                    return Err(Error::Binding("capture historical ledger"));
                }
                let signed = signed
                    .into_signed()
                    .map_err(|_| Error::Binding("capture historical signed shape"))?;
                let receipt = owner.learning.with_writer(|writer| -> Result<_, Error> {
                    NativeTerminalCaptureOwnerV1::require_admission(&state, &cancellation)?;
                    Ok(writer.historical_outcome_receipt(
                        predecessor,
                        &signed.outcome,
                        &signed.outcome_evidence,
                    )?)
                })??;
                Ok(match receipt {
                    Some(receipt) => Reply::Historical { receipt },
                    None => Reply::NoReceiptObserved,
                })
            }
        }
    }
    .await;
    let reply = result.unwrap_or_else(|error| match error.recovery() {
        Some(Recovery::LedgerAcknowledged(receipt)) => Reply::Appended { receipt },
        Some(Recovery::LedgerCommittedUnacknowledged(receipt)) => {
            Reply::CommittedUnacknowledged { receipt }
        }
        Some(Recovery::HistoricalAppend(receipt)) => Reply::Historical { receipt },
        _ => Reply::Refused {
            reason: error.to_string().chars().take(512).collect(),
        },
    });
    send(&mut stream, &owner, request_digest, reply).await
}

async fn send(
    stream: &mut UnixStream,
    owner: &NativeCaptureProcessBootstrapV1,
    request_digest: Digest32,
    value: Reply,
) -> Result<(), AgentdError> {
    frame::write(
        stream,
        &Packet {
            schema: NATIVE_CAPTURE_PROCESS_SCHEMA_V1,
            owner_binding: owner.owner_binding,
            request_digest,
            value,
        },
    )
    .await
}
