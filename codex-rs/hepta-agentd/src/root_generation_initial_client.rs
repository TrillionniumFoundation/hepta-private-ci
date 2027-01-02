//! Private initial-only CURRENT proxy. Its original Root peer and five-lane
//! session are mandatory. It can express no update, forward recovery, arbitrary
//! CAS, alternate owner or retry after uncertain framing.

use crate::AgentdError;
use crate::authority_host_service::generation_initial::Command;
use crate::authority_host_service::generation_initial::InitialBootstrap;
use crate::authority_host_service::generation_initial::InitialProfile;
use crate::authority_host_service::generation_initial::PURPOSE;
use crate::authority_host_service::generation_initial::Request;
use crate::authority_host_service::generation_initial::Response;
use crate::authority_host_service::generation_initial::head_digest;
use crate::neuron_generation_current::types::CurrentHead;
use crate::root_generation_current_client::OriginalPublicationStream;
use std::sync::Mutex;
use std::sync::MutexGuard;
use std::sync::TryLockError;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

#[path = "root_generation_initial_peer_ready.rs"]
mod peer_ready;
#[path = "root_generation_initial_run_start.rs"]
mod run_start;
#[path = "root_generation_initial_source_capture.rs"]
mod source_capture;

#[path = "root_generation_initial_artifacts.rs"]
mod artifacts;
pub(crate) use artifacts::OriginalInitialArtifactReadbackV1;

struct Lane {
    stream: OriginalPublicationStream,
    sequence: u64,
}

pub(crate) struct RootGenerationInitialClient {
    profile: InitialProfile,
    mode: crate::RootGenerationInitialModeV1,
    connection: crate::RootGenerationPublicationConnectionV1,
    lane: Mutex<Option<Lane>>,
    lane_timeout: Duration,
    lane_end: Instant,
    fenced: AtomicBool,
    run_start_attempted: AtomicBool,
}

#[derive(Debug, thiserror::Error)]
#[error("original Root initial publication outcome is uncertain: {0}")]
pub(crate) struct RootGenerationInitialUncertain(String);

pub(crate) fn uncertain() -> AgentdError {
    AgentdError::Io(std::io::Error::other(RootGenerationInitialUncertain(
        "original session or acknowledgement unavailable".into(),
    )))
}

pub(crate) fn uncertain_after_prepare(error: AgentdError) -> AgentdError {
    AgentdError::Io(std::io::Error::other(RootGenerationInitialUncertain(
        format!("CURRENT preparation succeeded; retained recovery required: {error}"),
    )))
}

impl RootGenerationInitialClient {
    pub(crate) fn from_original_initial_stream(
        mut stream: OriginalPublicationStream,
        bootstrap: &InitialBootstrap,
        connection: crate::RootGenerationPublicationConnectionV1,
    ) -> Result<Self, AgentdError> {
        connection.require_original_publication_session()?;
        let request = Request {
            schema: 1,
            purpose: PURPOSE.into(),
            request_id: 1,
            profile: String::new(),
            command: Command::Observe,
        };
        let raw = stream
            .exchange(&serde_json::to_vec(&request)?)
            .map_err(AgentdError::Io)?;
        let response: Response = serde_json::from_slice(&raw)?;
        let profile = &response.profile;
        if response.schema != 1
            || response.purpose != PURPOSE
            || response.request_id != 1
            || profile.purpose != PURPOSE
            || profile.deployment != bootstrap.deployment
            || profile.writer != bootstrap.writer
            || profile.identity
                != crate::neuron_generation_process_identity_digest_v1(
                    &bootstrap.identity.identity()?,
                )?
                .to_string()
            || profile.digest()? != profile.binding
            || (response.mode == crate::RootGenerationInitialModeV1::Reserve
                && response.head.is_some())
            || (response.mode == crate::RootGenerationInitialModeV1::Recover
                && response.head.is_none())
        {
            return Err(uncertain());
        }
        validate_profile(profile)?;
        validate_head(profile, response.head.as_ref())?;
        connection.require_original_publication_session()?;
        let (lane_timeout, lane_end) = stream.original_frame_limits();
        Ok(Self {
            profile: response.profile,
            mode: response.mode,
            connection,
            lane: Mutex::new(Some(Lane {
                stream,
                sequence: 2,
            })),
            lane_timeout,
            lane_end,
            fenced: AtomicBool::new(false),
            run_start_attempted: AtomicBool::new(false),
        })
    }

    pub(crate) fn profile(&self) -> &InitialProfile {
        &self.profile
    }
    pub(crate) fn mode(&self) -> crate::RootGenerationInitialModeV1 {
        self.mode
    }
    pub(crate) fn scope(&self) -> &codex_hepta_neuron::CellGenerationScopeV2 {
        self.profile.deployment.target.scope()
    }

    pub(crate) fn prepare_initial_current(&self) -> Result<(), AgentdError> {
        if self.mode != crate::RootGenerationInitialModeV1::Reserve {
            return Err(uncertain());
        }
        let command = Command::Prepare {
            expected: head_digest(&None)?,
            intent: self.profile.intent.clone(),
        };
        if self.exchange(command)?.as_ref() != Some(&self.profile.prepared) {
            self.fence();
            return Err(uncertain());
        }
        Ok(())
    }

    pub(crate) fn observe_initial_current(&self) -> Result<CurrentHead, AgentdError> {
        match self.exchange(Command::Observe)? {
            Some(head) => Ok(head),
            None => {
                self.fence();
                Err(uncertain())
            }
        }
    }

    pub(crate) fn publish_initial_current(
        &self,
        expected: &CurrentHead,
        next: &CurrentHead,
    ) -> Result<(), AgentdError> {
        if self.mode != crate::RootGenerationInitialModeV1::Reserve
            || expected != &self.profile.prepared
        {
            return Err(uncertain());
        }
        let (signed, witness) =
            crate::neuron_generation_current::initial_root::original_initial_record(
                &self.profile.prepared,
                next,
            )?
            .ok_or_else(uncertain)?;
        let command = Command::Publish {
            expected: head_digest(&Some(expected.clone()))?,
            intent: self.profile.intent.clone(),
            signed,
            witness,
        };
        if self.exchange(command)?.as_ref() != Some(next) {
            self.fence();
            return Err(uncertain());
        }
        Ok(())
    }

    #[track_caller]
    fn fence(&self) {
        eprintln!(
            "ORIGINAL_A_DIAGNOSTIC phase=initial.fence caller={}",
            std::panic::Location::caller()
        );
        self.fenced.store(true, Ordering::Release);
        if let Ok(mut held) = self.lane.try_lock() {
            held.take();
        }
    }

    fn acquire_lane(&self) -> Result<(MutexGuard<'_, Option<Lane>>, Instant), AgentdError> {
        // Contention before admission has sent no frame and allocated no
        // sequence. Wait only within this call's original frame budget.
        let end = Instant::now()
            .checked_add(self.lane_timeout)
            .ok_or_else(uncertain)?
            .min(self.lane_end);
        OriginalPublicationStream::with_blocking_io(|| {
            loop {
                if self.fenced.load(Ordering::Acquire) || Instant::now() >= end {
                    self.fence();
                    return Err(uncertain());
                }
                match self.lane.try_lock() {
                    Ok(mut held) => {
                        if self.fenced.load(Ordering::Acquire)
                            || Instant::now() >= end
                            || self
                                .connection
                                .require_original_publication_session()
                                .is_err()
                        {
                            self.fenced.store(true, Ordering::Release);
                            held.take();
                            return Err(uncertain());
                        }
                        return Ok((held, end));
                    }
                    Err(TryLockError::Poisoned(_)) => {
                        self.fence();
                        return Err(uncertain());
                    }
                    Err(TryLockError::WouldBlock) => {
                        let Some(remaining) = end.checked_duration_since(Instant::now()) else {
                            self.fence();
                            return Err(uncertain());
                        };
                        std::thread::sleep(remaining.min(Duration::from_millis(1)));
                    }
                }
            }
        })
    }

    fn exchange(&self, command: Command) -> Result<Option<CurrentHead>, AgentdError> {
        let original_a_started = std::time::Instant::now();
        crate::control::original_a_producer_phase_v20("initial.exchange_enter");
        if self.fenced.load(Ordering::Acquire) {
            return Err(uncertain());
        }
        crate::control::original_a_producer_phase_v20("initial.session_before");
        if self
            .connection
            .require_original_publication_session()
            .is_err()
        {
            self.fence();
            return Err(uncertain());
        }
        crate::control::original_a_producer_phase_v20("initial.session_return");
        crate::control::original_a_producer_phase_v20("initial.lane_wait_before");
        let (mut held, frame_end) = self.acquire_lane()?;
        crate::control::original_a_producer_phase_v20("initial.lane_wait_acquired");
        // The original frame deadline was fixed before entering this block.
        // Keep this synchronous exchange on the same thread while all nested
        // descriptor waits reuse one blocking region. No owner or reply check
        // is deferred, skipped or moved across the original response boundary.
        OriginalPublicationStream::with_blocking_io(|| {
            let mut lane = held.take().ok_or_else(uncertain)?;
            let request_id = lane.sequence;
            original_a_rpc_phase("request.begin", request_id, original_a_started);
            lane.sequence = request_id.checked_add(1).ok_or_else(uncertain)?;
            let request = Request {
                schema: 1,
                purpose: PURPOSE.into(),
                request_id,
                profile: self.profile.binding.clone(),
                command,
            };
            crate::control::original_a_producer_phase_v20("initial.frame_before");
            let raw = lane
                .stream
                .exchange_until(
                    &serde_json::to_vec(&request).map_err(|_| uncertain())?,
                    frame_end,
                )
                .map_err(|error| {
                    eprintln!("ORIGINAL_A_DIAGNOSTIC phase=initial.frame-exchange error={error}");
                    uncertain()
                })?;
            crate::control::original_a_producer_phase_v20("initial.frame_return");
            crate::control::original_a_producer_phase_v20("initial.validation_before");
            let response: Response = serde_json::from_slice(&raw).map_err(|_| uncertain())?;
            if response.schema != 1
                || response.purpose != PURPOSE
                || response.request_id != request_id
                || response.profile != self.profile
                || response.mode != self.mode
                || self.fenced.load(Ordering::Acquire)
            {
                return Err(uncertain());
            }
            validate_head(&self.profile, response.head.as_ref())?;
            crate::control::original_a_producer_phase_v20("initial.validation_return");
            crate::control::original_a_producer_phase_v20("initial.session_after_before");
            if self
                .connection
                .require_original_publication_session()
                .is_err()
            {
                self.fenced.store(true, Ordering::Release);
                return Err(uncertain());
            }
            crate::control::original_a_producer_phase_v20("initial.session_after_return");
            *held = Some(lane);
            original_a_rpc_phase("request.return", request_id, original_a_started);
            crate::control::original_a_producer_phase_v20("initial.exchange_return");
            Ok(response.head)
        })
    }
}

// HEPTA_A_INITIAL_RPC_OBSERVATION_BEGIN
fn original_a_rpc_phase(phase: &str, sequence: u64, started: std::time::Instant) {
    if sequence > 512 {
        return;
    }
    static START: std::sync::OnceLock<std::time::Instant> = std::sync::OnceLock::new();
    let elapsed_us = START
        .get_or_init(std::time::Instant::now)
        .elapsed()
        .as_micros();
    let request_us = started.elapsed().as_micros();
    eprintln!(
        "HEPTA_A_INITIAL_RPC phase={phase} sequence={sequence} elapsed_us={elapsed_us} request_us={request_us} pid={} thread={:?}",
        std::process::id(),
        std::thread::current().id()
    );
}
// HEPTA_A_INITIAL_RPC_OBSERVATION_END

fn validate_profile(profile: &InitialProfile) -> Result<(), AgentdError> {
    if let Some(pin) = &profile.learning_trust {
        pin.require_target(&profile.deployment.target)?;
    }
    crate::neuron_generation_current::initial_root::require_original_initial_contract(
        &profile.prepared,
        &profile.deployment.operation,
        &profile.deployment.target,
        profile.intent.parse().map_err(|_| uncertain())?,
        profile.selection.parse().map_err(|_| uncertain())?,
        &profile.final_use,
    )
}

fn validate_head(profile: &InitialProfile, head: Option<&CurrentHead>) -> Result<(), AgentdError> {
    if let Some(head) = head {
        crate::neuron_generation_current::initial_root::original_initial_record(
            &profile.prepared,
            head,
        )?;
    }
    Ok(())
}

#[path = "root_generation_initial_learning_trust.rs"]
mod learning_trust;
pub(crate) use learning_trust::OriginalRootInitialLearningTrustV1;
