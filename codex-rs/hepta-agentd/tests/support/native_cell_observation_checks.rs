//! Targeted real-owner rejection controls around the Native observation bridge.
use std::collections::BTreeMap;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::{AtomicUsize, Ordering};

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Generation;

use crate::TestResult;
use crate::cell_support::{digest, id};
use crate::state_support::PARAMETER_SCOPE;

#[derive(Clone, Default)]
pub struct EncoderLog {
    pub calls: Arc<AtomicUsize>,
    pub requests: Arc<Mutex<Vec<SharedEncoderRequestV1>>>,
}

pub struct RecordingByteMean {
    pub log: EncoderLog,
    pub reject: bool,
}

impl SharedEncoderDriver for RecordingByteMean {
    fn encode(&mut self, request: &SharedEncoderRequestV1)
        -> Result<SharedEncoderOutputV1, SharedEncoderDriverError>
    {
        self.log.calls.fetch_add(1, Ordering::SeqCst);
        self.log.requests.lock().map_err(|_| SharedEncoderDriverError::Unavailable)?
            .push(request.clone());
        if self.reject { return Err(SharedEncoderDriverError::Rejected); }
        let sum: i128 = request.input_features_q24.iter().map(|value| i128::from(*value)).sum();
        let mean = i64::try_from(sum / request.input_features_q24.len() as i128)
            .map_err(|_| SharedEncoderDriverError::Rejected)?;
        let output = vec![mean];
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(), generation: request.generation,
            encoder_digest: request.encoder_digest, input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&output),
            feature_vector_q24: output,
        })
    }
}

pub fn profile(consumer: &FederationConsumerAccess, scope: &str) -> TestResult<NativeCellReplayProfileV1> {
    Ok(NativeCellReplayProfileV1::new(consumer.clone(), scope.into(),
        digest("fixture:Native-capture-namespace"), digest("fixture:declared-teacher-version"),
        TrajectoryActionMapV1 {
            source_schema_digest: native_cell_observation_schema_v1(),
            label_to_action: BTreeMap::from([("left".into(), id("left")), ("right".into(), id("right"))]),
        })?)
}

pub async fn grant(
    saved: &NativeStoredTurnV1,
    store: &CognitiveStore,
    consumer: &FederationConsumerAccess,
    scope: &str,
    expires: i64,
) -> TestResult<(NativeReplayTurnV1, SharedExperienceUseV1)> {
    let owner = CognitiveAccess::agent_private(store.owner_agent_id().clone());
    let purpose = SharedExperiencePurposeV1::Replay {
        parameter_scope: scope.into(), artifact_consumer: consumer.agent_id().clone(),
    };
    let granted = store.grant_shared_experience(&owner, &SharedExperienceGrantV1 {
        memory_id: saved.memory().id.memory_id.clone(), memory_revision: saved.memory().id.revision,
        consumer: consumer.clone(), purpose: purpose.clone(), expires_at_unix_seconds: expires,
    }, 0).await?;
    let replay = saved.admit_replay(store, consumer, granted.policy_id(), &purpose).await?;
    Ok((replay, granted))
}

pub async fn pre_encoder_rejections(
    root: &std::path::Path,
    replay: &NativeReplayTurnV1,
    store: &CognitiveStore,
    control: &DurableInferenceControl,
    consumer: &FederationConsumerAccess,
    contract: &HeadLearningContractV1,
    cell: &codex_hepta_types::StableId,
) -> TestResult<()> {
    let valid = profile(consumer, PARAMETER_SCOPE)?;
    let log = EncoderLog::default();
    let mut encoder = SharedEncoderOwnerV1::new(contract.encoder_digest, contract.generation,
        RecordingByteMean { log: log.clone(), reject: false })?;
    let request_id = replay.read_observation(store).await?.binding().app_server_binding.as_ref()
        .ok_or("missing actual binding")?.client_user_message_id.to_string();
    let original = control.native_record(&request_id).ok_or("missing actual record")?;
    // A real second owner journal can have a syntactically valid same-id record
    // with another source admission. It cannot consume the original opaque cap.
    let mut changed_source = DurableInferenceControl::open(root.join("changed-source.journal"), 8)?;
    let mut request = original.request.clone();
    request.payload_digest = digest("fixture:other-native-source").to_string();
    changed_source.reserve_native(request, 1)?;
    changed_source.dispatch_native(&request_id, original.dispatch.clone().ok_or("dispatch")?)?;
    changed_source.native_started(&request_id, original.turn_id.clone().ok_or("turn")?)?;
    changed_source.settle_native(&request_id, original.observation.clone().ok_or("output")?)?;
    let result = replay.observe_cell_head(store, &changed_source, &valid, &mut encoder,
        NativeCellObservationTargetV1 { contract, cell_id: cell }).await;
    assert!(matches!(result, Err(NativeCellObservationErrorV1::Binding(_))));

    // The actual settle owner already forbids a dispatch/provider-output drift.
    // A consistently different provider is also not the original captured turn.
    let mut changed_provider = DurableInferenceControl::open(root.join("changed-provider.journal"), 8)?;
    changed_provider.reserve_native(original.request.clone(), 1)?;
    let mut dispatch = original.dispatch.clone().ok_or("dispatch")?;
    dispatch.model_provider = "fixture-other-provider".into();
    changed_provider.dispatch_native(&request_id, dispatch)?;
    changed_provider.native_started(&request_id, original.turn_id.clone().ok_or("turn")?)?;
    let mut output = original.observation.clone().ok_or("output")?;
    assert!(changed_provider.settle_native(&request_id, output.clone()).is_err());
    output.model_provider = "fixture-other-provider".into();
    changed_provider.settle_native(&request_id, output)?;
    assert!(replay.observe_cell_head(store, &changed_provider, &valid, &mut encoder,
        NativeCellObservationTargetV1 { contract, cell_id: cell }).await.is_err());

    let wrong = FederationConsumerAccess::new(consumer.agent_id().clone(),
        codex_hepta_contracts::Sha256Digest::for_bytes(b"wrong actual workspace"));
    for denied in [profile(&wrong, PARAMETER_SCOPE)?, profile(consumer, "wrong-parameter-scope")?] {
        assert!(replay.observe_cell_head(store, control, &denied, &mut encoder,
            NativeCellObservationTargetV1 { contract, cell_id: cell }).await.is_err());
    }
    let mut old = SharedEncoderOwnerV1::new(contract.encoder_digest,
        Generation::new(contract.generation.get() - 1)?,
        RecordingByteMean { log: log.clone(), reject: false })?;
    assert!(replay.observe_cell_head(store, control, &valid, &mut old,
        NativeCellObservationTargetV1 { contract, cell_id: cell }).await.is_err());
    std::assert_eq!(log.calls.load(Ordering::SeqCst), 0);
    Ok(())
}

pub async fn post_encoder_failures(
    replay: &NativeReplayTurnV1,
    store: &CognitiveStore,
    control: &DurableInferenceControl,
    consumer: &FederationConsumerAccess,
    contract: &HeadLearningContractV1,
    cell: &codex_hepta_types::StableId,
) -> TestResult<()> {
    let log = EncoderLog::default();
    let mut encoder = SharedEncoderOwnerV1::new(contract.encoder_digest, contract.generation,
        RecordingByteMean { log: log.clone(), reject: true })?;
    let error = match replay.observe_cell_head(store, control, &profile(consumer, PARAMETER_SCOPE)?,
        &mut encoder, NativeCellObservationTargetV1 { contract, cell_id: cell }).await
    {
        Err(error) => error,
        Ok(_) => return Err("rejecting fixture driver produced a sample".into()),
    };
    std::assert_eq!(error.encoder_attempt().ok_or("lost encoder failure cost")?.owner_calls, 1);
    std::assert_eq!(log.calls.load(Ordering::SeqCst), 1);
    let unknown = NativeCellReplayProfileV1::new(consumer.clone(), PARAMETER_SCOPE.into(),
        digest("fixture:Native-capture-namespace"), digest("fixture:declared-teacher-version"),
        TrajectoryActionMapV1 { source_schema_digest: native_cell_observation_schema_v1(),
            label_to_action: BTreeMap::from([("unobserved".into(), id("left"))]) })?;
    let mut encoder = SharedEncoderOwnerV1::new(contract.encoder_digest, contract.generation,
        RecordingByteMean { log: log.clone(), reject: false })?;
    let error = match replay.observe_cell_head(store, control, &unknown, &mut encoder,
        NativeCellObservationTargetV1 { contract, cell_id: cell }).await
    {
        Err(error) => error,
        Ok(_) => return Err("unknown exact terminal label became a sample".into()),
    };
    assert!(matches!(&error, NativeCellObservationErrorV1::AfterEncoder { source, .. }
        if matches!(source.as_ref(), NativeCellObservationErrorV1::Trajectory(TrajectoryHeadErrorV1::UnknownAction))));
    std::assert_eq!(error.encoder_attempt().ok_or("lost parser failure cost")?.owner_calls, 1);
    std::assert_eq!(log.calls.load(Ordering::SeqCst), 2);
    Ok(())
}
