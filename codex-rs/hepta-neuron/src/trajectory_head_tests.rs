use std::collections::BTreeMap;
use std::fmt::Debug;

use codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1;
use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_infer_core::durable_control::native::NativeRunStatus;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use serde_json::json;

use crate::*;

pub(crate) const Q: i64 = 1 << 24;
pub(crate) fn must<T, E: Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}
pub(crate) fn id(value: &str) -> StableId {
    must(StableId::new(value))
}
pub(crate) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(crate) struct Echo;
impl SharedEncoderDriver for Echo {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

pub(crate) struct Fixture {
    pub head: CellHeadV1,
    pub contract: HeadLearningContractV1,
    pub source: TrajectorySourceV1,
    pub map: TrajectoryActionMapV1,
    pub features: SharedFeatureBatchV1,
    pub record: NativeRunRecord,
    pub projection: TrajectoryProjectionV1,
}

impl Fixture {
    pub fn observed(&self) -> TrajectoryHeadObservationV1<'_> {
        TrajectoryHeadObservationV1 {
            source: &self.source,
            action_map: &self.map,
            projection: &self.projection,
            contract: &self.contract,
            features: &self.features,
            cell_id: self.head.cell_id(),
        }
    }
    pub fn sample(&self) -> TrajectoryHeadSampleV1 {
        must(TrajectoryHeadSampleV1::from_native(
            &self.observed(),
            &self.record,
        ))
    }
}

pub(crate) fn fixture(tag: &str, x: i64, label: &str) -> Fixture {
    let cell = id("cell:trajectory");
    let generation = must(Generation::new(7));
    let encoder = digest("fixture:encoder");
    let weights = vec![0; 4];
    let bias = vec![0, 0, Q / 8, Q / 4];
    let head_digest =
        canonical_cell_head_digest_v1(&cell, generation, encoder, 1, 2, &weights, &bias, Q / 2);
    let head = must(CellHeadV1::new(
        cell.clone(),
        generation,
        encoder,
        head_digest,
        1,
        2,
        weights,
        bias,
        Q / 2,
    ));
    let action_ids = vec![id("left"), id("right")];
    let prior = must(AnchoredHeadPriorV1::from_cell_head(
        &head,
        action_ids.clone(),
        Q,
    ));
    let contract = HeadLearningContractV1 {
        encoder_digest: encoder,
        feature_schema_digest: digest("fixture:feature"),
        normalization_digest: digest("fixture:normalization"),
        target_units_digest: trajectory_head_target_units_v1(),
        objective_digest: anchored_head_ridge_objective_v1(),
        prior_digest: prior.digest(),
        generation,
        feature_width: 1,
        action_ids,
    };
    let source = TrajectorySourceV1 {
        namespace_digest: digest("fixture:native-capture-owner"),
        schema_digest: digest("fixture:native-schema"),
        host_version_digest: digest("app-server.fixture.1"),
        teacher_id: id(&format!("teacher:{tag}")),
        teacher_provider: id(&format!("provider:{tag}")),
        teacher_model: id(&format!("model:{tag}")),
        teacher_version_digest: digest(&format!("teacher-version:{tag}")),
        episode_id: id(&format!("episode:{tag}")),
        occurrence_id: id(&format!("occurrence:{tag}")),
    };
    let record: NativeRunRecord = must(serde_json::from_value(json!({
        "request": { "request_id": source.occurrence_id.as_str(), "principal_id": source.teacher_id.as_str(),
            "worker_generation": 7, "model": source.teacher_model.as_str(), "payload_digest": digest("payload").to_string() },
        "revision": 4, "state": "released",
        "dispatch": { "thread_id": source.episode_id.as_str(), "model_provider": source.teacher_provider.as_str(),
            "context_digest": digest("context").to_string(), "codex_payload_digest": digest("payload").to_string(),
            "codex_request_digest": digest("request").to_string(), "app_server_version": "app-server.fixture.1",
            "protocol_id": "codex.app-server.v2", "codex_source_admission_digest": digest("admission").to_string(),
            "codex_home_digest": digest("home").to_string(), "codex_connection_id": 1,
            "codex_session_id": "fixture:session", "codex_deadline_ms": 1000,
            "codex_authority_epoch": 1, "codex_revocation_revision": 1,
            "codex_revocation_head_sha256": digest("revocation").to_string(),
            "codex_authority_witness_sha256": digest("fixture-witness").to_string() },
        "turn_id": "fixture:turn", "cancel_requested": false, "pre_dispatch_stop": null,
        "dispatch_rejection": null,
        "observation": { "thread_id": source.episode_id.as_str(), "turn_id": "fixture:turn",
            "model": source.teacher_model.as_str(), "model_provider": source.teacher_provider.as_str(),
            "status": "completed", "boundary_status": "succeeded", "output": label,
            "observed_output_tokens": null, "terminal_observed": true, "stop_reason": null,
            "owner_authority": { "state": "observed_ready" },
            "codex_terminal_correlation_digest": digest("terminal").to_string() }
    })));
    let mut encoder_owner = must(SharedEncoderOwnerV1::new(encoder, generation, Echo));
    let features = must(encoder_owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: id(&format!("encoder:{tag}")),
            generation,
            encoder_digest: encoder,
            input_digest: canonical_shared_encoder_input_digest_v1(&[x]),
            input_features_q24: vec![x],
        },
        &[cell],
    ));
    let projection = TrajectoryProjectionV1 {
        source_record_digest: must(native_capture_record_digest_v1(&record)),
        input_digest: features.input_digest(),
        feature_digest: features.feature_digest(),
        profile_digest: digest("fixture:projection"),
    };
    let map = TrajectoryActionMapV1 {
        source_schema_digest: source.schema_digest,
        label_to_action: BTreeMap::from([
            ("left".to_owned(), id("left")),
            ("right".to_owned(), id("right")),
        ]),
    };
    Fixture {
        head,
        contract,
        source,
        map,
        features,
        record,
        projection,
    }
}

#[test]
fn trajectory_head_two_declared_teachers_merge_into_real_ridge_candidate() {
    let first = fixture("a", Q, "left");
    let second = fixture("b", -Q, "right");
    let samples = [first.sample(), second.sample()];
    let joined = must(TrajectoryHeadBatchV1::from_samples(
        &first.contract,
        &samples,
    ));
    let reverse = must(TrajectoryHeadBatchV1::from_samples(
        &first.contract,
        &[samples[1].clone(), samples[0].clone()],
    ));
    let a = must(TrajectoryHeadBatchV1::from_samples(
        &first.contract,
        &samples[..1],
    ));
    let b = must(TrajectoryHeadBatchV1::from_samples(
        &first.contract,
        &samples[1..],
    ));
    assert_eq!(
        must(a.statistics().merge_exact(b.statistics())),
        *joined.statistics()
    );
    assert_eq!(joined.digest(), reverse.digest());
    assert_eq!(joined.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(joined.provenance().len(), 2);
    assert_ne!(
        joined.provenance()[0].source.teacher_version_digest,
        joined.provenance()[1].source.teacher_version_digest
    );
    let declaration = CellHeadLearningDeclarationV1 {
        semantic_owner_record_digest: digest("fixture:semantic-owner"),
        source_head_digest: first.head.head_digest(),
        contract: first.contract.clone(),
    };
    let candidate = must(propose_cell_head_ridge_v1(
        &first.head,
        &declaration,
        joined.statistics(),
        Q,
        8 * Q as u64,
    ));
    assert_eq!(candidate.head().generation(), must(Generation::new(8)));
    assert_eq!(
        candidate.solution().statistics_digest,
        must(joined.statistics().digest())
    );
    assert_eq!(candidate.head().weights_q24()[..2], [5_592_405, -5_592_405]);
    assert_eq!(candidate.head().bias_q24()[..2], [5_592_405, 5_592_405]);
    assert_eq!(candidate.authority(), AuthorityPosture::DENY_ALL);
}

#[test]
fn trajectory_head_teacher_relabel_keeps_occurrence_id_and_is_not_new_data() {
    let first = fixture("same", Q, "left");
    let original = first.sample();
    let mut edited = first;
    edited.source.teacher_version_digest = digest("changed-teacher-version");
    let changed = edited.sample();
    assert_eq!(
        original.provenance().sample_id,
        changed.provenance().sample_id
    );
    let a = must(TrajectoryHeadBatchV1::from_samples(
        &edited.contract,
        &[original.clone()],
    ));
    let b = must(TrajectoryHeadBatchV1::from_samples(
        &edited.contract,
        &[changed.clone()],
    ));
    assert_eq!(a.statistics(), b.statistics());
    assert_ne!(a.digest(), b.digest());
    assert_eq!(
        TrajectoryHeadBatchV1::from_samples(&edited.contract, &[original, changed]),
        Err(TrajectoryHeadErrorV1::Statistics(
            HeadLearningErrorV1::DuplicateSample
        ))
    );
    assert_eq!(
        a.statistics().merge_exact(b.statistics()),
        Err(HeadLearningErrorV1::DuplicateSample)
    );
}

#[test]
fn trajectory_head_native_missing_failed_and_unknown_states_stay_visible() {
    let mut value = fixture("states", Q, "left");
    let original = value.record.observation.take();
    assert_eq!(
        TrajectoryHeadSampleV1::from_native(&value.observed(), &value.record),
        Err(TrajectoryHeadErrorV1::MissingObservation)
    );
    value.record.observation = original;
    for (status, boundary) in [
        (NativeRunStatus::Failed, NativeBoundaryStatus::Failed),
        (
            NativeRunStatus::Interrupted,
            NativeBoundaryStatus::Interrupted,
        ),
        (
            NativeRunStatus::Indeterminate,
            NativeBoundaryStatus::Indeterminate,
        ),
    ] {
        if let Some(output) = &mut value.record.observation {
            output.status = status;
            output.boundary_status = boundary;
        }
        assert_eq!(
            TrajectoryHeadSampleV1::from_native(&value.observed(), &value.record),
            Err(TrajectoryHeadErrorV1::UnsuccessfulNative { status, boundary })
        );
    }
}

#[test]
fn trajectory_head_rejects_projection_source_mapping_and_target_drift() {
    let mut value = fixture("bindings", Q, "left");
    value.source.teacher_provider = id("wrong:provider");
    assert_eq!(
        TrajectoryHeadSampleV1::from_native(&value.observed(), &value.record),
        Err(TrajectoryHeadErrorV1::SourceBindingMismatch)
    );
    value.source.teacher_provider = id("provider:bindings");
    value.projection.source_record_digest = digest("stale:record");
    assert_eq!(
        TrajectoryHeadSampleV1::from_native(&value.observed(), &value.record),
        Err(TrajectoryHeadErrorV1::ProjectionMismatch)
    );
    value.projection.source_record_digest = must(native_capture_record_digest_v1(&value.record));
    value.map.source_schema_digest = digest("wrong:schema");
    assert_eq!(
        TrajectoryHeadSampleV1::from_native(&value.observed(), &value.record),
        Err(TrajectoryHeadErrorV1::InvalidMapping)
    );
    value.map.source_schema_digest = value.source.schema_digest;
    value.contract.target_units_digest = digest("reward:is-not-choice");
    assert_eq!(
        TrajectoryHeadSampleV1::from_native(&value.observed(), &value.record),
        Err(TrajectoryHeadErrorV1::ContractMismatch)
    );
    let exact = fixture("whitespace", Q, " left ");
    assert_eq!(
        TrajectoryHeadSampleV1::from_native(&exact.observed(), &exact.record),
        Err(TrajectoryHeadErrorV1::UnknownAction)
    );
}

#[test]
fn trajectory_head_bounds_source_and_batch_before_statistics() {
    let mut value = fixture("size", Q, "left");
    let sample = value.sample();
    if let Some(output) = &mut value.record.observation {
        output.output = "x".repeat(256 * 1024);
    }
    assert_eq!(
        TrajectoryHeadSampleV1::from_native(&value.observed(), &value.record),
        Err(TrajectoryHeadErrorV1::Capacity)
    );
    assert_eq!(
        TrajectoryHeadBatchV1::from_samples(&value.contract, &[]),
        Err(TrajectoryHeadErrorV1::Capacity)
    );
    assert_eq!(
        TrajectoryHeadBatchV1::from_samples(
            &value.contract,
            &vec![sample; MAX_TRAJECTORY_HEAD_SAMPLES_V1 + 1]
        ),
        Err(TrajectoryHeadErrorV1::Capacity)
    );
}
