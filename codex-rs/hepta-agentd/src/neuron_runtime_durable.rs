//! Durable production composition for the existing Agentd Neuron owner.
//! The parent module retains its host-owned preparation and snapshot APIs.

use super::*;
use codex_hepta_neuron::NeuronDurableTickAdmissionV1;
use codex_hepta_neuron::NeuronEffectIntentStatusV1;
use codex_hepta_types::PhaseMetricEventV1;
use codex_hepta_types::PhaseMetricKindV1;
use codex_hepta_types::PhaseMetricSinkV1;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

/// The production bootstrap retains the opened objects, so later path or
/// permission changes withhold readiness before another model invocation.
#[cfg(unix)]
pub(super) struct NeuronMetricPathV1 {
    path: std::path::PathBuf,
    file: File,
    directory: File,
}

#[cfg(unix)]
impl NeuronMetricPathV1 {
    fn valid(&self) -> bool {
        crate::neuron_effect_bootstrap::verify_owned_neuron_journal_v1(
            &self.path,
            &self.file,
            &self.directory,
        )
        .is_ok()
    }
}

impl<W, P> AgentdNeuronOwner<W, P>
where
    W: AnchorWitnessStore,
    P: NeuronInferenceControlPort,
{
    /// Compose the production mode with its independently opened business-tick
    /// intent. The mode has no fallback to snapshot-only execution.
    pub fn new_authorized_durable(
        runtime: NeuronRuntime<W>,
        inference_control: P,
        neuron_owner_id: StableId,
        final_use: FinalUseAuthority,
        ndu_read_verifier: NduReadVerifierV1,
        effect_intent: DurableNeuronEffectIntentV1,
    ) -> Self {
        let mut owner = Self::new_authorized(
            runtime,
            inference_control,
            neuron_owner_id,
            final_use,
            ndu_read_verifier,
        );
        owner.effect_intent = Some(effect_intent);
        owner
    }

    /// Open and sync the exact runtime scope/generation intent before serving.
    pub fn new_authorized_durable_from_path(
        runtime: NeuronRuntime<W>,
        inference_control: P,
        neuron_owner_id: StableId,
        final_use: FinalUseAuthority,
        ndu_read_verifier: NduReadVerifierV1,
        path: &std::path::Path,
        max_records: usize,
    ) -> Result<Self, crate::neuron_effect_bootstrap::NeuronEffectBootstrapErrorV1> {
        let intent = crate::neuron_effect_bootstrap::bootstrap_durable_neuron_effect_intent_v1(
            path,
            runtime.journal_scope(),
            runtime.generation(),
            max_records,
        )?;
        Ok(Self::new_authorized_durable(
            runtime,
            inference_control,
            neuron_owner_id,
            final_use,
            ndu_read_verifier,
            intent,
        ))
    }

    /// Attach the actual Evidence-owned writer; an arbitrary healthy trait
    /// implementation cannot satisfy this production boundary.
    pub fn with_metric_sink(mut self, sink: Arc<DurablePhaseMetricSinkV1>) -> Self {
        // The production observation owner is fixed for this runtime.
        if self.metric_sink.is_some() {
            self.failed_metrics.fetch_add(/*val*/ 1, Ordering::Release);
            return self;
        }
        self.metric_sink = Some(sink);
        self
    }

    #[cfg(unix)]
    pub(crate) fn with_bound_metric_sink(
        mut self,
        sink: Arc<DurablePhaseMetricSinkV1>,
        path: std::path::PathBuf,
        file: File,
        directory: File,
    ) -> Self {
        self.metric_path = Some(NeuronMetricPathV1 {
            path,
            file,
            directory,
        });
        self.with_metric_sink(sink)
    }

    /// Metrics readiness is necessary, and is only advertised for durable mode.
    pub fn production_metrics_ready(&self) -> bool {
        #[cfg(unix)]
        if self
            .metric_path
            .as_ref()
            .is_some_and(|owner| !owner.valid())
        {
            self.failed_metrics.fetch_add(/*val*/ 1, Ordering::Release);
            return false;
        }
        self.effect_intent.is_some()
            && self.metric_sink.as_ref().is_some_and(|sink| sink.healthy())
            && self.failed_metrics.load(Ordering::Acquire) == 0
    }

    /// Flush only observations; this never retries a model effect.
    pub fn flush_production_metrics(&self) -> bool {
        if !self.production_metrics_ready() {
            return false;
        }
        let Some(sink) = &self.metric_sink else {
            return false;
        };
        if sink.flush().is_err() {
            self.failed_metrics.fetch_add(/*val*/ 1, Ordering::Release);
            return false;
        }
        self.production_metrics_ready()
    }

    pub fn effect_intent_status(&self) -> Option<NeuronEffectIntentStatusV1> {
        self.effect_intent
            .as_ref()
            .map(DurableNeuronEffectIntentV1::status)
    }

    /// Execute only with a durable intent, live Control publisher and actual
    /// Evidence writer. Any failure stays in this mode and cannot trigger a
    /// snapshot-only model invocation.
    pub fn tick_bound_durable(
        &mut self,
        input: NeuronTickInputV1,
        signed_read: &SignedNduSnapshotReadV1,
        signed_grant: &SignedFinalUseGrant,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        // No product-serving model effect may enter without an Evidence-owned
        // healthy durable metric sink. Telemetry grants no Final-use authority;
        // loss of observability withholds readiness and never causes replay.
        if !self.production_metrics_ready() {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        // Avoid rematerializing the semantic digest or reading the clock when
        // no Evidence sink is configured. This metric is the real wall-clock
        // duration of the signed tick, never a simulated NDU/WAL phase.
        let started = self.metric_sink.as_ref().map(|_| Instant::now());
        let scope_digest =
            started.map(|_| Digest32::of_bytes(input.subject_id.as_str().as_bytes()));
        let operation_digest = started.and_then(|_| input.semantic_digest().ok());
        let result = self.tick_bound_durable_inner(input, signed_read, signed_grant);
        if let (Some(started), Some(scope_digest), Some(operation_digest)) =
            (started, scope_digest, operation_digest)
        {
            observe_phase_v1(
                self.metric_sink
                    .as_deref()
                    .map(|sink| sink as &dyn PhaseMetricSinkV1),
                &self.failed_metrics,
                scope_digest,
                operation_digest,
                PhaseMetricKindV1::NeuronFeature,
                started.elapsed(),
                result.is_ok(),
            );
        }
        result
    }

    fn tick_bound_durable_inner(
        &mut self,
        input: NeuronTickInputV1,
        signed_read: &SignedNduSnapshotReadV1,
        signed_grant: &SignedFinalUseGrant,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        let authorization = self
            .authorization
            .as_ref()
            .ok_or(NeuronRuntimeError::MissingFinalUseAuthorization)?;
        let read_verifier = &authorization.ndu_read_verifier;
        let authenticated_read_receipt_digest = read_verifier
            .verify(signed_read)
            .map_err(|_| NeuronRuntimeError::InvalidInput)?;
        let snapshot = &signed_read.snapshot;
        let authority = &authorization.final_use;
        let owner_id = &authorization.neuron_owner_id;
        if signed_grant.grant.authority_epoch != snapshot.revocation_epoch {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        // Read-only and unhealthy Control frontiers cannot run a model whose
        // checkpoint they would be unable to publish. This preflight grants
        // no authority; the final same-owner durable CAS remains mandatory.
        read_verifier
            .check_checkpoint_publisher(snapshot, input.checkpoint_digest)
            .map_err(|_| NeuronRuntimeError::PendingReconciliation)?;
        let binding = neuron_ndu_final_use_binding_v1(
            owner_id,
            &input,
            snapshot,
            authenticated_read_receipt_digest,
        )?;
        if signed_grant.grant.binding != binding {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        // This explicit durable entry never accepts the compatibility owner's
        // snapshot-only execution route. A separate business-tick Prepare is
        // required even when the issuer supplies a fresh signed grant.
        let effect_intent = self
            .effect_intent
            .as_mut()
            .ok_or(NeuronRuntimeError::PendingReconciliation)?;
        let mut model = InferenceControlModelPort::new(&mut self.inference_control);
        self.runtime.tick_with_durable_ndu_snapshot(
            &mut model,
            effect_intent,
            NeuronDurableTickAdmissionV1 {
                input,
                snapshot,
                admitted_read_receipt_digest: authenticated_read_receipt_digest,
                neuron_owner_id: owner_id,
                authority,
                signed_grant,
            },
            || {
                read_verifier
                    .verify(signed_read)
                    .map_err(|_| NeuronRuntimeError::InvalidInput)
            },
            |tick_digest, previous_checkpoint, next_checkpoint| {
                // This CAS serializes publications using the same durable
                // Control owner. Production CNS cutover must join that owner
                // separately; the independent legacy route controller is not
                // serialized here. A stale commit leaves the business intent
                // unresolved and is never retried automatically.
                read_verifier
                    .compare_and_publish_checkpoint(
                        signed_read,
                        tick_digest,
                        previous_checkpoint,
                        next_checkpoint,
                    )
                    .map(|_| ())
                    .map_err(|_| NeuronRuntimeError::NduStaleAfterEffect)
            },
        )
    }
}

/// Record elapsed wall time without changing the effect result or replaying it.
pub(super) fn observe_phase_v1(
    sink: Option<&dyn PhaseMetricSinkV1>,
    failed_metrics: &AtomicU64,
    scope_digest: Digest32,
    operation_digest: Digest32,
    phase: PhaseMetricKindV1,
    elapsed: Duration,
    succeeded: bool,
) {
    if let Some(sink) = sink
        && sink
            .record(PhaseMetricEventV1 {
                scope_digest,
                operation_digest,
                phase,
                latency_micros: u64::try_from(elapsed.as_micros()).unwrap_or(u64::MAX),
                succeeded,
            })
            .is_err()
    {
        failed_metrics.fetch_add(/*val*/ 1, Ordering::Release);
    }
}
