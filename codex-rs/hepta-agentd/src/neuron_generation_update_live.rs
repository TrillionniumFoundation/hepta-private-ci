//! Live existing-authority checks for an installed generation owner.
//!
//! This module carries no issuer key and cannot issue a token. It retains the
//! original Artifact writer or the actual Root Initial client's concrete read
//! view, and the original consumed FinalUse authority. The protected Control
//! current remains independent. A supplied clock alone is no attestation claim.

use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_neuron::CellGenerationCurrentV1;
use codex_hepta_neuron::CellGenerationErrorV2;
use codex_hepta_neuron::CellGenerationOpenModeV1;
use codex_hepta_neuron::CellGenerationOwnerBindingV1;

use crate::AgentdError;
use crate::neuron_generation_current::NeuronGenerationCurrentOwnerV1;
use crate::neuron_generation_current::PublishedNeuronGenerationInitialV1;
use crate::neuron_generation_current::PublishedNeuronGenerationUpdateV1;
use crate::neuron_generation_update_selection::AgentdSelectedGenerationV1;

#[path = "neuron_generation_artifact_readback.rs"]
pub(crate) mod artifacts;
use artifacts::GenerationArtifactOwnerV1;

/// Existing concrete owners. The public constructor retains the original
/// writer; only the actual Root Initial client can create its read-only branch.
/// There is no default, permissive callback or serialization path.
#[derive(Clone)]
pub struct AgentdGenerationUpdateAuthoritiesV1 {
    pub(crate) artifacts: GenerationArtifactOwnerV1,
    pub(crate) final_use: Arc<FinalUseAuthority>,
    pub(crate) clock: Arc<dyn AuthorityClock>,
}

impl AgentdGenerationUpdateAuthoritiesV1 {
    pub fn new(
        artifacts: Arc<Mutex<LearningArtifactOwnerService>>,
        final_use: Arc<FinalUseAuthority>,
        clock: Arc<dyn AuthorityClock>,
    ) -> Result<Self, AgentdError> {
        clock.now_unix_ms().map_err(invalid)?;
        // Reject compatibility authorities with no independent rollback owner.
        // This is read-only and never claims a grant or repairs a frontier.
        final_use.current_external_frontier().map_err(invalid)?;
        Ok(Self {
            artifacts: GenerationArtifactOwnerV1::Writer(artifacts),
            final_use,
            clock,
        })
    }

    pub(crate) fn now(&self) -> Result<u64, AgentdError> {
        self.clock.now_unix_ms().map_err(invalid)
    }
}

enum RetainedPublication {
    Update(PublishedNeuronGenerationUpdateV1),
    Initial(PublishedNeuronGenerationInitialV1),
}

impl RetainedPublication {
    fn target(&self) -> &CellGenerationOwnerBindingV1 {
        match self {
            Self::Update(record) => record.target(),
            Self::Initial(record) => record.target(),
        }
    }

    fn signed_grant(&self) -> &SignedFinalUseGrant {
        match self {
            Self::Update(record) => record.signed_grant(),
            Self::Initial(record) => record.signed_grant(),
        }
    }

    fn witness(&self) -> &VerifiedUseTokenWitnessV1 {
        match self {
            Self::Update(record) => record.witness(),
            Self::Initial(record) => record.witness(),
        }
    }
}

pub(crate) struct LiveGenerationCurrent {
    current: Arc<NeuronGenerationCurrentOwnerV1>,
    authorities: AgentdGenerationUpdateAuthoritiesV1,
    selected: Mutex<AgentdSelectedGenerationV1>,
    publication: RetainedPublication,
    expected: FinalUseBinding,
}

impl LiveGenerationCurrent {
    pub(crate) fn with_retained_use_signature_scope<T>(&self, read: impl FnOnce() -> T) -> T {
        codex_hepta_learning_artifacts::with_artifact_signature_verification_scope(|| {
            self.authorities
                .final_use
                .with_retained_use_signature_scope(read)
        })
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn original_historical_successor_current(
        &self,
        original_a: &crate::root_historical_task_read_client::OriginalHistoricalTaskReadReceiptV1,
    ) -> Result<Arc<NeuronGenerationCurrentOwnerV1>, AgentdError> {
        if !matches!(&self.publication, RetainedPublication::Update(_)) {
            return Err(invalid("original published successor required"));
        }
        self.check_current(self.publication.target())
            .map_err(invalid)?;
        NeuronGenerationCurrentOwnerV1::require_original_root_historical_receipt(
            &self.current,
            original_a,
        )?;
        self.check_current(self.publication.target())
            .map_err(invalid)?;
        Ok(Arc::clone(&self.current))
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn original_initial_source_current(
        &self,
        session: &crate::AgentdRootAuthoritySession,
        identity: &crate::AgentdIdentity,
    ) -> Result<Arc<NeuronGenerationCurrentOwnerV1>, AgentdError> {
        if !matches!(&self.publication, RetainedPublication::Initial(_)) {
            return Err(invalid(
                "source capture requires original Initial publication",
            ));
        }
        self.check_current(self.publication.target())
            .map_err(invalid)?;
        self.current
            .require_original_initial_source_session(session, identity)?;
        self.check_current(self.publication.target())
            .map_err(invalid)?;
        Ok(Arc::clone(&self.current))
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn read_initial_learning_trust(
        &self,
        session: &crate::AgentdRootAuthoritySession,
        identity: &crate::AgentdIdentity,
    ) -> Result<crate::OriginalRootInitialLearningTrustV1, AgentdError> {
        if !matches!(&self.publication, RetainedPublication::Initial(_)) {
            return Err(invalid("original Initial learning trust required"));
        }
        self.check_current(self.publication.target())
            .map_err(invalid)?;
        let trust = self
            .current
            .read_root_initial_learning_trust(session, identity)?;
        self.check_current(self.publication.target())
            .map_err(invalid)?;
        Ok(trust)
    }

    pub(crate) fn new(
        current: Arc<NeuronGenerationCurrentOwnerV1>,
        authorities: AgentdGenerationUpdateAuthoritiesV1,
        selected: AgentdSelectedGenerationV1,
        publication: PublishedNeuronGenerationUpdateV1,
        expected: FinalUseBinding,
    ) -> Result<Arc<Self>, AgentdError> {
        authorities.artifacts.writer()?;
        Self::from_publication(
            current,
            authorities,
            selected,
            RetainedPublication::Update(publication),
            expected,
        )
    }

    pub(crate) fn new_initial(
        current: Arc<NeuronGenerationCurrentOwnerV1>,
        authorities: AgentdGenerationUpdateAuthoritiesV1,
        selected: AgentdSelectedGenerationV1,
        publication: PublishedNeuronGenerationInitialV1,
        expected: FinalUseBinding,
    ) -> Result<Arc<Self>, AgentdError> {
        Self::from_publication(
            current,
            authorities,
            selected,
            RetainedPublication::Initial(publication),
            expected,
        )
    }

    fn from_publication(
        current: Arc<NeuronGenerationCurrentOwnerV1>,
        authorities: AgentdGenerationUpdateAuthoritiesV1,
        selected: AgentdSelectedGenerationV1,
        publication: RetainedPublication,
        expected: FinalUseBinding,
    ) -> Result<Arc<Self>, AgentdError> {
        if publication.signed_grant().grant.binding != expected {
            return Err(invalid(
                "published grant differs from the original operation",
            ));
        }
        let guard = Arc::new(Self {
            current,
            authorities,
            selected: Mutex::new(selected),
            publication,
            expected,
        });
        guard
            .check_current(guard.publication.target())
            .map_err(invalid)?;
        Ok(guard)
    }

    fn check_live(&self) -> Result<(), CellGenerationErrorV2> {
        // Lock order is artifact owner -> selected payload -> FinalUse owner.
        // The update coordinator temporarily rebinds its terminal old journal
        // to the concrete Control floor before it holds this artifact lock.
        original_a_lookup_phase("live.artifact_lock.before");
        let artifacts = self
            .authorities
            .artifacts
            .lock_initial()
            .inspect_err(|error| original_a_progress_error("live.artifact_lock", error))
            .map_err(|_| CellGenerationErrorV2::Unavailable)?;
        original_a_lookup_phase("live.artifact_lock.return");
        original_a_lookup_phase("live.selection_lock.before");
        let mut selected = self
            .selected
            .lock()
            .inspect_err(|error| original_a_progress_error("live.selection_lock", error))
            .map_err(|_| CellGenerationErrorV2::Unavailable)?;
        original_a_lookup_phase("live.selection_lock.return");
        original_a_lookup_phase("live.artifact_revalidation.before");
        artifacts
            .readback()
            .revalidate_owner(
                &self.current,
                &mut selected,
                self.authorities
                    .clock
                    .now_unix_ms()
                    .inspect_err(|error| original_a_progress_error("live.clock", error))
                    .map_err(|_| CellGenerationErrorV2::Unavailable)?,
            )
            .inspect_err(|error| original_a_progress_error("live.artifact_revalidation", error))
            .map_err(|_| CellGenerationErrorV2::Unavailable)?;
        original_a_lookup_phase("live.artifact_revalidation.return");
        original_a_lookup_phase("live.retained_use.before");
        self.authorities
            .final_use
            .verify_retained_use(
                self.publication.signed_grant(),
                &self.expected,
                self.publication.witness(),
            )
            .inspect_err(|error| original_a_progress_error("live.retained_use", error))
            .map_err(|_| CellGenerationErrorV2::Unavailable)?;
        original_a_lookup_phase("live.retained_use.return");
        Ok(())
    }
}

impl CellGenerationCurrentV1 for LiveGenerationCurrent {
    fn check_open(
        &self,
        binding: &CellGenerationOwnerBindingV1,
    ) -> Result<CellGenerationOpenModeV1, CellGenerationErrorV2> {
        self.check_current(binding)?;
        Ok(CellGenerationOpenModeV1::Active)
    }

    fn check_current(
        &self,
        binding: &CellGenerationOwnerBindingV1,
    ) -> Result<(), CellGenerationErrorV2> {
        if binding != self.publication.target() {
            return Err(CellGenerationErrorV2::InvalidBinding);
        }
        original_a_lookup_phase("live.control_first.before");
        self.current
            .check_current(binding)
            .inspect_err(|error| original_a_progress_error("live.control_first", error))?;
        original_a_lookup_phase("live.control_first.return");
        original_a_lookup_phase("live.authorities.before");
        self.check_live()?;
        original_a_lookup_phase("live.authorities.return");
        // CURRENT/authority I/O cannot make an earlier Control sample fresh.
        original_a_lookup_phase("live.control_final.before");
        let original_a_result = self
            .current
            .check_current(binding)
            .inspect_err(|error| original_a_progress_error("live.control_final", error));
        original_a_lookup_phase("live.control_final.return");
        original_a_result
    }
}

// HEPTA_A_LOOKUP_OBSERVATION_BEGIN
thread_local! {
    static ORIGINAL_A_LOOKUP_OBSERVATION: std::cell::RefCell<Option<(std::time::Instant, u32)>> = const { std::cell::RefCell::new(None) };
}

pub(crate) struct OriginalALookupObservation(Option<(std::time::Instant, u32)>);

impl OriginalALookupObservation {
    pub(crate) fn begin() -> Self {
        let previous = ORIGINAL_A_LOOKUP_OBSERVATION
            .with(|state| state.replace(Some((std::time::Instant::now(), 0))));
        original_a_lookup_phase("lookup.begin");
        Self(previous)
    }
}

impl Drop for OriginalALookupObservation {
    fn drop(&mut self) {
        original_a_lookup_phase("lookup.exit");
        let previous = self.0.take();
        let _ = ORIGINAL_A_LOOKUP_OBSERVATION.try_with(|state| state.replace(previous));
    }
}

pub(crate) fn original_a_lookup_phase(phase: &str) {
    crate::control::original_a_producer_lookup_phase_v20(phase);
    static TOTAL: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    let entry = ORIGINAL_A_LOOKUP_OBSERVATION
        .try_with(|state| {
            let Ok(mut state) = state.try_borrow_mut() else {
                return None;
            };
            let Some((started, count)) = state.as_mut() else {
                return None;
            };
            if *count >= 128 {
                return None;
            }
            let event = *count;
            *count += 1;
            Some((started.elapsed().as_micros(), event))
        })
        .ok()
        .flatten();
    if let Some((elapsed_us, event)) = entry {
        let total = TOTAL.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        if total < 512 {
            eprintln!(
                "HEPTA_A_LOOKUP_CURRENT phase={phase} elapsed_us={elapsed_us} event={event} total={total} pid={} thread={:?}",
                std::process::id(),
                std::thread::current().id()
            );
        }
    }
}
// HEPTA_A_LOOKUP_OBSERVATION_END

// HEPTA_A_PROGRESS_ERROR_OBSERVATION_BEGIN
// Diagnostic only: preserve the original error while identifying where it is
// later collapsed to Unavailable. No successful path calls this helper.
pub(crate) fn original_a_progress_error(phase: &'static str, error: &impl std::fmt::Display) {
    static TOTAL: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    let event = TOTAL.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    if event < 64 {
        let detail: String = error.to_string().chars().take(256).collect();
        let _ = std::io::Write::write_fmt(
            &mut std::io::stderr().lock(),
            format_args!(
                "HEPTA_A_PROGRESS_ERROR phase={phase} event={event} error={detail:?} pid={} thread={:?}\n",
                std::process::id(),
                std::thread::current().id(),
            ),
        );
    }
}
// HEPTA_A_PROGRESS_ERROR_OBSERVATION_END

fn invalid(error: impl std::fmt::Display) -> AgentdError {
    AgentdError::Invalid(error.to_string())
}
