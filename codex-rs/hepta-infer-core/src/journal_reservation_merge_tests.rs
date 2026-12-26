//! Combined capture, feature and ordinary/native completion journal checks.
//! Every observation is a local fixture; no provider or native model is invoked.

use super::tests::held_journal_bytes;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::fs;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::Assignment;
use super::DurableInferenceControl;
use super::Error;
use super::InferenceRequest;
use super::MAX_JOURNAL_BYTES;
use super::NeuronFeatureJournalRecordV1;
use super::RequestRecord;
use super::RequestState;
use super::Reservation;
use super::TerminalObservation;
use super::capture;
use super::local_candidate;
use super::native;
use super::native_candidate;
use crate::NeuronFeatureObservationV1;
use crate::NeuronFeatureRequestV1;
use crate::NeuronFeatureTerminalStatusV1;
use crate::NeuronModelRuntimeTupleV1;
use crate::neuron_feature_request_digest_v1;

static NEXT: AtomicU64 = AtomicU64::new(0);
const Q: i64 = 1 << 24;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    result.unwrap_or_else(|error| panic!("{error:?}"))
}

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let directory = std::env::temp_dir().join(format!(
            "hepta-journal-merge-{}-{serial}",
            std::process::id()
        ));
        checked(fs::create_dir(&directory));
        Self(directory.join("control"))
    }

    fn open(&self) -> DurableInferenceControl {
        checked(DurableInferenceControl::open(&self.0, /*capacity*/ 16))
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(self.0.parent().expect("fixture directory"));
    }
}

fn assign(control: &mut DurableInferenceControl, request: InferenceRequest) -> RequestRecord {
    let id = request.request_id.clone();
    let submitted = checked(control.submit(/*now_ms*/ 10, request));
    let reserved = checked(control.reserve(
        /*now_ms*/ 10,
        &id,
        submitted.revision,
        Reservation {
            reservation_id: format!("reservation:{id}"),
            quota_units: 100,
            maximum_tokens: 32,
            authority_epoch: 1,
            valid_until_ms: 100,
        },
    ));
    checked(control.assign(
        &id,
        reserved.revision,
        Assignment {
            worker_id: "mixed-worker".into(),
            worker_generation: 1,
            assignment_digest: digest("assignment").to_string(),
        },
    ));
    control.get(&id).expect("assigned request").clone()
}

fn feature_request(id: &str) -> NeuronFeatureRequestV1 {
    NeuronFeatureRequestV1 {
        request_id: checked(StableId::new(id)),
        generation: checked(Generation::new(/*value*/ 1)),
        model_id: checked(StableId::new("mixed-feature-model")),
        encoder_digest: digest("encoder"),
        head_digest: digest("head"),
        weights_digest: digest("weights"),
        input_digest: digest("feature-input"),
        feature_vector_q24: vec![Q, Q / 2],
        expected_output_width: 2,
    }
}

fn native_request(id: &str) -> native::NativeRequest {
    native::NativeRequest {
        request_id: id.into(),
        principal_id: "mixed-principal".into(),
        worker_generation: 1,
        model: "mixed-native-model".into(),
        payload_digest: digest("native-payload").to_string(),
    }
}

fn native_dispatch() -> native::NativeDispatch {
    native::NativeDispatch {
        thread_id: "mixed-thread".into(),
        model_provider: "mixed-provider".into(),
        context_digest: digest("context").to_string(),
        owner_context_digest: None,
        codex_payload_digest: Some(digest("codex-payload").to_string()),
        codex_request_digest: Some(digest("codex-request").to_string()),
        app_server_version: Some("fixture-version".into()),
        protocol_id: Some("codex.app-server.v2".into()),
        codex_source_admission_digest: Some(digest("fixture-admission").to_string()),
        codex_home_digest: Some(digest("fixture-home").to_string()),
        codex_connection_id: Some(1),
        codex_session_id: Some("mixed-session".into()),
        codex_deadline_ms: Some(100),
        codex_authority_epoch: Some(1),
        codex_revocation_revision: Some(1),
        codex_revocation_head_sha256: Some(digest("fixture-frontier").to_string()),
        codex_authority_witness_sha256: Some(digest("fixture-witness").to_string()),
    }
}

struct Mixed {
    capture: capture::NativeCaptureRequestV1,
    local: local_candidate::LocalCandidateRecordV1,
    native_candidate: native_candidate::NativeCandidateRecordV1,
    feature: NeuronFeatureRequestV1,
    next_feature: NeuronFeatureRequestV1,
    runtime: NeuronModelRuntimeTupleV1,
    feature_begin_bytes: u64,
}

impl Mixed {
    fn prepare(control: &mut DurableInferenceControl) -> Self {
        let output = b"already observed candidate".to_vec();
        let source = assign(
            control,
            InferenceRequest {
                request_id: "mixed-source".into(),
                principal_id: "mixed-principal".into(),
                model_digest: digest("generation-model").to_string(),
                payload_digest: digest("source-payload").to_string(),
                maximum_tokens: 32,
                deadline_ms: 100,
                semantic_digest: digest("task").to_string(),
            },
        );
        let reservation = source.reservation.as_ref().expect("source reservation");
        let assignment = source.assignment.as_ref().expect("source assignment");
        let output_digest = Digest32::of_bytes(&output).to_string();
        let observation_digest = digest("source-observation").to_string();
        let settled = checked(control.settle(
            &source.request.request_id,
            source.revision,
            observation_digest.clone(),
            TerminalObservation {
                request_id: source.request.request_id.clone(),
                reservation_id: reservation.reservation_id.clone(),
                worker_id: assignment.worker_id.clone(),
                worker_generation: assignment.worker_generation,
                model_digest: source.request.model_digest.clone(),
                payload_digest: source.request.payload_digest.clone(),
                terminal_observed: true,
                terminal_status: Some(RequestState::Completed),
                output_digest: Some(output_digest.clone()),
                consumed_tokens: 3,
                usage_units: 7,
            },
        ));
        let local = checked(control.prepare_local_candidate(
            local_candidate::LocalCandidateBindingV1 {
                run_id: "mixed-candidate".into(),
                principal_id: source.request.principal_id.clone(),
                session_id: 1,
                decision_version: 1,
                decision_digest: digest("decision").to_string(),
                task_digest: source.request.semantic_digest.clone(),
                profile_digest: digest("profile").to_string(),
                model_digest: source.request.model_digest.clone(),
                model_manifest_digest: digest("generation-manifest").to_string(),
                worker_id: assignment.worker_id.clone(),
                worker_generation: assignment.worker_generation,
                source_request_id: source.request.request_id.clone(),
                source_reservation_id: reservation.reservation_id.clone(),
                source_payload_digest: source.request.payload_digest.clone(),
                source_revision: settled.revision,
                source_observation_digest: observation_digest,
                source_consumed_tokens: 3,
                source_usage_units: 7,
                output_digest,
            },
            output,
        ));
        let feature = feature_request("mixed-feature:1");
        let next_feature = feature_request("mixed-feature:2");
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: feature.model_id.clone(),
            model_manifest_digest: digest("feature-manifest"),
            weights_digest: feature.weights_digest,
            tokenizer_digest: digest("tokenizer"),
            preprocessor_digest: digest("preprocessor"),
            quantization_digest: digest("quantization"),
            runtime_digest: digest("runtime"),
            device_digest: digest("device"),
        };
        for request in [&feature, &next_feature] {
            assign(
                control,
                InferenceRequest {
                    request_id: request.request_id.to_string(),
                    principal_id: "mixed-principal".into(),
                    model_digest: runtime.model_manifest_digest.to_string(),
                    payload_digest: checked(neuron_feature_request_digest_v1(request)).to_string(),
                    maximum_tokens: 1,
                    deadline_ms: 100,
                    semantic_digest: digest("feature-task").to_string(),
                },
            );
        }
        let before = control.journal_bytes;
        checked(control.begin_neuron_feature(/*now_ms*/ 10, feature.clone(), runtime.clone()));
        let feature_begin_bytes = control.journal_bytes - before;

        checked(control.reserve_native(native_request("mixed-native"), /*maximum_in_flight*/ 1));
        checked(control.dispatch_native("mixed-native", native_dispatch()));
        checked(control.native_started("mixed-native", "mixed-turn".into()));
        let physical = checked(control.settle_native(
            "mixed-native",
            native::NativeRunOutput {
                thread_id: "mixed-thread".into(),
                turn_id: "mixed-turn".into(),
                model: "mixed-native-model".into(),
                model_provider: "mixed-provider".into(),
                status: native::NativeRunStatus::Completed,
                boundary_status: native::NativeBoundaryStatus::Succeeded,
                output: "local physical fixture".into(),
                observed_output_tokens: None,
                terminal_observed: true,
                stop_reason: None,
                owner_authority: native::NativeOwnerAuthority::ObservedReady,
                codex_terminal_correlation_digest: Some(digest("correlation").to_string()),
            },
        ));
        let capture = checked(capture::native_capture_request_v1(
            &physical,
            digest("ledger"),
            digest("observer"),
            digest("predecessor"),
            r#"{"fixture":"local-only"}"#.into(),
        ));
        checked(control.begin_native_capture(capture.clone()));
        let native_output = physical
            .observation
            .as_ref()
            .expect("native observation")
            .output
            .as_bytes();
        let native_candidate = checked(control.prepare_native_candidate(
            native_candidate::NativeCandidateBindingV1 {
                run_id: "mixed-native-candidate".into(),
                principal_id: physical.request.principal_id.clone(),
                session_id: 1,
                decision_version: 1,
                decision_digest: digest("native-decision").to_string(),
                task_digest: digest("native-task").to_string(),
                profile_digest: digest("native-profile").to_string(),
                source_request_id: physical.request.request_id.clone(),
                source_revision: physical.revision,
                output_digest: Digest32::of_bytes(native_output).to_string(),
            },
            native_output.to_vec(),
        ));
        Self {
            capture,
            local,
            native_candidate,
            feature,
            next_feature,
            runtime,
            feature_begin_bytes,
        }
    }
}

fn reservations(control: &DurableInferenceControl) -> [u64; 4] {
    [
        control.capture.pending_response_bytes(),
        control.local_candidate.pending_commit_bytes(),
        control.neuron.pending_receipt_bytes(),
        control.native_candidate.pending_commit_bytes(),
    ]
}

// Match the current append predicate's complete responsibility, including the
// separately retained native per-run liability. No journal state is modified.
fn all_reserved_bytes(control: &DurableInferenceControl) -> Result<u64, Error> {
    control.required_append_bytes(/*next_bytes*/ 0, control.generation.reserved_bytes()?)
}

// This local probe measures the same production event serializer and confirms
// its actual byte cost fits the responsibility released by this transition.
fn actual_dispatch_bytes() -> u64 {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    checked(control.reserve_native(
        native_request("future-native"),
        /*maximum_in_flight*/ 1,
    ));
    let before_bytes = control.journal_bytes;
    let before_reserved = checked(control.native.required_headroom_bytes());
    checked(control.dispatch_native("future-native", native_dispatch()));
    let encoded_bytes = control.journal_bytes - before_bytes;
    let released = before_reserved - checked(control.native.required_headroom_bytes());
    assert!(encoded_bytes > 0 && encoded_bytes <= released);
    encoded_bytes
}

#[derive(Debug, Eq, PartialEq)]
struct Snapshot {
    requests: BTreeMap<String, RequestRecord>,
    native: BTreeMap<String, native::NativeRunRecord>,
    capture: BTreeMap<String, capture::NativeCaptureRecordV1>,
    local: BTreeMap<String, local_candidate::LocalCandidateRecordV1>,
    native_candidate: BTreeMap<String, native_candidate::NativeCandidateRecordV1>,
    neuron: BTreeMap<String, NeuronFeatureJournalRecordV1>,
    reservations: [u64; 4],
}

fn snapshot(control: &DurableInferenceControl) -> Snapshot {
    Snapshot {
        requests: control.records.clone(),
        native: control.native.records.clone(),
        capture: control.capture.records.clone(),
        local: control.local_candidate.records.clone(),
        native_candidate: control.native_candidate.records.clone(),
        neuron: control.neuron.records.clone(),
        reservations: reservations(control),
    }
}

#[derive(Clone, Copy)]
enum Completion {
    Capture,
    Local,
    Neuron,
    NativeCandidate,
}

fn finish(control: &mut DurableInferenceControl, mixed: &Mixed, completion: Completion) {
    match completion {
        Completion::Capture => {
            checked(control.record_native_capture_response(
                &mixed.capture.native_request_id,
                &mixed.capture.attempt_id,
                &mixed.capture.request_digest,
                "{}".into(),
            ));
        }
        Completion::Local => {
            checked(control.commit_local_candidate(
                &mixed.local.binding.run_id,
                &mixed.local.preparation_digest,
            ));
        }
        Completion::Neuron => {
            checked(control.record_neuron_feature_observation(
                &mixed.feature,
                mixed.runtime.clone(),
                NeuronFeatureObservationV1 {
                    encoder_digest: mixed.feature.encoder_digest,
                    head_digest: mixed.feature.head_digest,
                    drive_q24: vec![Q / 2, Q / 4],
                    prediction_q24: vec![0; 2],
                    observed_memory_bytes: 4096,
                    transient_allocation_bytes: 64,
                    queue_age_micros: 7,
                    latency_micros: 19,
                    status: NeuronFeatureTerminalStatusV1::Succeeded,
                },
            ));
        }
        Completion::NativeCandidate => {
            checked(control.commit_native_candidate(
                &mixed.native_candidate.binding.run_id,
                &mixed.native_candidate.preparation_digest,
            ));
        }
    }
}

#[test]
fn four_pending_journals_replay_and_release_only_their_own_reservations() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    let mixed = Mixed::prepare(&mut control);
    let original_requests = control.records.clone();
    let original_native = control.native.records.clone();
    let mut pending = reservations(&control);
    assert!(pending.iter().all(|bytes| *bytes > 0));
    let expected = snapshot(&control);
    let bytes = checked(held_journal_bytes(&control.file));
    drop(control);
    let mut control = fixture.open();
    assert_eq!(snapshot(&control), expected);
    assert_eq!(checked(held_journal_bytes(&control.file)), bytes);

    for (index, completion) in [
        Completion::Capture,
        Completion::Local,
        Completion::Neuron,
        Completion::NativeCandidate,
    ]
    .into_iter()
    .enumerate()
    {
        finish(&mut control, &mixed, completion);
        pending[index] = 0;
        assert_eq!(reservations(&control), pending);
        assert_eq!(control.records, original_requests);
        assert_eq!(control.native.records, original_native);
        let expected = snapshot(&control);
        let bytes = checked(held_journal_bytes(&control.file));
        finish(&mut control, &mixed, completion);
        assert_eq!(snapshot(&control), expected);
        assert_eq!(checked(held_journal_bytes(&control.file)), bytes);
        drop(control);
        control = fixture.open();
        assert_eq!(snapshot(&control), expected);
        assert_eq!(checked(held_journal_bytes(&control.file)), bytes);
    }
}

#[test]
fn mixed_reservations_bound_admission_but_allow_all_four_terminal_writes() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    let mixed = Mixed::prepare(&mut control);
    let [capture, local, neuron, native_candidate] = reservations(&control);
    assert!(capture > 0 && local > 0 && neuron > 0 && native_candidate > 0);
    let expected = snapshot(&control);
    let bytes = checked(held_journal_bytes(&control.file));

    // Both feature IDs have the same length and otherwise identical fields.
    // Use the actual first Begin length, not a duplicate journal serializer.
    // This accounting-only boundary fits the new feature if either equal-size
    // candidate commit reservation is incorrectly left out.
    let other_reserved =
        checked(all_reserved_bytes(&control)) - reservations(&control).iter().sum::<u64>();
    control.journal_bytes = MAX_JOURNAL_BYTES
        - other_reserved
        - capture
        - local
        - 2 * neuron
        - mixed.feature_begin_bytes;
    assert_eq!(
        control.begin_neuron_feature(
            /*now_ms*/ 10,
            mixed.next_feature.clone(),
            mixed.runtime.clone(),
        ),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(snapshot(&control), expected);
    assert_eq!(checked(held_journal_bytes(&control.file)), bytes);

    // Restore the actual accounting before preparing a new native intent.
    // No provider is contacted; dispatch only writes its local journal event.
    control.journal_bytes = bytes.len() as u64;
    checked(control.reserve_native(
        native_request("future-native"),
        /*maximum_in_flight*/ 1,
    ));
    let expected = snapshot(&control);
    let bytes = checked(held_journal_bytes(&control.file));
    // Measure the exact current Dispatch frame using a separate real owner.
    // Native and ordinary histories may retain already-admitted overcommitment.
    // Measure the other pending families separately; their strict byte bound
    // must not be financed by the native Dispatch release.
    let dispatch_bytes = actual_dispatch_bytes();
    let ordinary_reserved = control.ordinary_reserved_bytes;
    assert_eq!(ordinary_reserved, 2 * 8 * 1024);
    let independently_reserved = checked(all_reserved_bytes(&control))
        - checked(control.native.required_headroom_bytes())
        - ordinary_reserved;
    for omitted in reservations(&control) {
        control.journal_bytes =
            MAX_JOURNAL_BYTES - independently_reserved - dispatch_bytes + omitted;
        assert_eq!(
            control.dispatch_native("future-native", native_dispatch()),
            Err(Error::CapacityExceeded)
        );
        assert_eq!(snapshot(&control), expected);
        assert_eq!(checked(held_journal_bytes(&control.file)), bytes);
        assert_eq!(control.ordinary_reserved_bytes, ordinary_reserved);
    }

    // Paired positive control on the same admitted identity and pending set:
    // at the exact independent-family boundary, Dispatch may release its own
    // native liability. Ordinary responsibility remains fully charged.
    control.journal_bytes = MAX_JOURNAL_BYTES - independently_reserved - dispatch_bytes;
    let pending = reservations(&control);
    let dispatched = checked(control.dispatch_native("future-native", native_dispatch()));
    assert_eq!(
        dispatched.state,
        native::NativeReservationState::Dispatching
    );
    assert_eq!(reservations(&control), pending);
    assert_eq!(control.ordinary_reserved_bytes, ordinary_reserved);

    // Simulate earlier charged journal history without writing a 64 MiB file.
    // Each terminal event must consume its own reserve using the next state,
    // while the other outstanding categories remain fully protected.
    for completion in [
        Completion::Neuron,
        Completion::NativeCandidate,
        Completion::Local,
        Completion::Capture,
    ] {
        control.journal_bytes = MAX_JOURNAL_BYTES - checked(all_reserved_bytes(&control));
        let expected = snapshot(&control);
        let bytes = checked(held_journal_bytes(&control.file));
        assert_eq!(control.append("\n"), Err(Error::CapacityExceeded));
        assert_eq!(snapshot(&control), expected);
        assert_eq!(checked(held_journal_bytes(&control.file)), bytes);
        finish(&mut control, &mixed, completion);
        assert!(
            control.journal_bytes + reservations(&control).iter().sum::<u64>() <= MAX_JOURNAL_BYTES
        );
        assert!(control.journal_bytes + checked(all_reserved_bytes(&control)) <= MAX_JOURNAL_BYTES);
        assert!(!control.poisoned);
        assert_eq!(control.ordinary_reserved_bytes, ordinary_reserved);
    }
    assert_eq!(reservations(&control), [0; 4]);
}

#[path = "journal_prefix_compaction_tests.rs"]
mod prefix_compaction_tests;
