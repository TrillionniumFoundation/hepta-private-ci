#![cfg(unix)]
//! Actual Native driver and settled record -> selected semantic contract -> row.
//! The response server, numeric head and Echo feature driver are test fixtures;
//! this proves unit compatibility, not model quality or source/training authority.
use std::collections::BTreeMap;
use std::sync::Arc;

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use core_test_support::responses;
use tokio_util::sync::CancellationToken;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[path = "support/native_capture_effect.rs"]
mod effect;
#[allow(dead_code)]
#[path = "support/native_capture_driver_host.rs"]
mod host;
#[allow(dead_code)]
#[path = "support/native_capture_observer.rs"]
mod observer;
#[allow(dead_code)]
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[path = "support/cell_head_publication_fixture.rs"]
mod cell_support;
#[path = "support/terminal_publication_owner.rs"]
mod support;
#[path = "support/cell_head_semantic_selection.rs"]
mod selection_support;
#[path = "support/cell_head_semantic_fixture.rs"]
mod semantic_support;

use cell_support::digest;
use cell_support::id;
use semantic_support::Q;
use semantic_support::SemanticFixture;
use support::FixtureValue;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_native_terminal_consumes_the_selected_canonical_one_hot_contract() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut host = host::DriverHost::start(&server.uri()).await?;
    let root = host.root.path().canonicalize()?;
    let capture = Arc::new(NativeTurnObservationOwnerV1::new(
        host.identity.agent_id.clone(),
        host.identity.spawn_generation,
        "mock-model".into(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 1,
            maximum_payload_bytes: 1024 * 1024,
        },
    )?);
    let (authorizer, issuer) = effect::start(
        &root.join("trajectory-effect"),
        host.identity.agent_id.to_string(),
        1,
    ).await?;
    host.driver = host.driver
        .with_turn_start_authorizer(Arc::new(authorizer))
        .with_observation_owner(Arc::clone(&capture))?;
    let mut control = DurableInferenceControl::open(root.join("trajectory.journal"), 8)?;
    let request_id = "native-trajectory.units";
    let response = responses::mount_sse_once(&server, responses::sse(vec![
        responses::ev_response_created(request_id),
        responses::ev_message_item_added(request_id, ""),
        responses::ev_output_text_delta("left"),
        responses::ev_assistant_message(request_id, "left"),
        responses::ev_completed(request_id),
    ])).await;
    let output = host.driver.run(
        &mut control,
        NativeAdmission { request_id: request_id.into(), maximum_in_flight: 1 },
        "Return left.".into(),
        None,
        &CancellationToken::new(),
    ).await?;
    assert!(output.succeeded(), "{output:?}");
    pretty_assertions::assert_eq!(response.requests().len(), 1);
    let captured = capture.get(request_id)?.ok_or("missing live capture")?;
    pretty_assertions::assert_eq!(serde_json::from_slice::<NativeRunOutput>(captured.output_payload())?, output);
    let record = control.native_record(request_id).ok_or("missing actual settled record")?;
    pretty_assertions::assert_eq!(record.observation.as_ref(), Some(&output));
    let dispatch = record.dispatch.as_ref().ok_or("missing actual dispatch")?;

    let mut fixture = SemanticFixture::new(/*canonical_profile*/ true);
    let semantic = fixture.declare().fixture();
    let semantic_id = "artifact:native-trajectory-semantics";
    fixture.publish_record(&semantic, semantic_id);
    let mut loaded = fixture.load_record(semantic_id).fixture();
    let features = cell_support::batch(fixture.candidate.head());
    let declaration = fixture.resolve(&mut loaded, semantic_id, &features).fixture();
    let source = TrajectorySourceV1 {
        namespace_digest: Digest32::of_parts(&[
            b"fixture.actual-native-capture-owner",
            captured.owner().as_str().as_bytes(),
            &captured.generation().to_be_bytes(),
        ]),
        schema_digest: digest("fixture:declared-native-record-schema"),
        host_version_digest: digest(dispatch.app_server_version.as_deref()
            .ok_or("missing actual server version")?),
        teacher_id: id(&record.request.principal_id),
        teacher_provider: id(&output.model_provider),
        teacher_model: id(&output.model),
        // Explicit fixture metadata; this is not a provider weight attestation.
        teacher_version_digest: digest("fixture:mock-provider-version"),
        episode_id: id(&output.thread_id),
        occurrence_id: id(request_id),
    };
    let mapping = TrajectoryActionMapV1 {
        source_schema_digest: source.schema_digest,
        label_to_action: BTreeMap::from([
            (output.output.clone(), declaration.contract.action_ids[0].clone()),
        ]),
    };
    let projection = TrajectoryProjectionV1 {
        source_record_digest: native_capture_record_digest_v1(record)?,
        input_digest: features.input_digest(),
        feature_digest: features.feature_digest(),
        profile_digest: digest("fixture:explicit-one-coordinate-projection"),
    };
    let observed = TrajectoryHeadObservationV1 {
        source: &source, action_map: &mapping, projection: &projection,
        contract: &declaration.contract, features: &features,
        cell_id: fixture.candidate.head().cell_id(),
    };
    let sample = TrajectoryHeadSampleV1::from_native(&observed, record)?;
    let batch = TrajectoryHeadBatchV1::from_samples(
        &declaration.contract, std::slice::from_ref(&sample),
    )?;
    pretty_assertions::assert_eq!(batch.authority(), AuthorityPosture::DENY_ALL);
    pretty_assertions::assert_eq!(sample.provenance().source_record_digest, projection.source_record_digest);
    pretty_assertions::assert_eq!(sample.provenance().action_id, declaration.contract.action_ids[0]);
    let next = propose_cell_head_ridge_v1(
        fixture.candidate.head(), &declaration, batch.statistics(), Q, 8 * Q as u64,
    )?;
    pretty_assertions::assert_eq!(next.head().generation().get(), declaration.contract.generation.get() + 1);

    // Equal numerical units do not permit silent aliasing of an old wrong pin.
    let mut wrong = declaration.contract.clone();
    wrong.target_units_digest = Digest32::of_bytes(b"hepta.cell-head.target.one-hot-q24.v1\0");
    let rejected = TrajectoryHeadObservationV1 { contract: &wrong, ..observed };
    pretty_assertions::assert_eq!(TrajectoryHeadSampleV1::from_native(&rejected, record),
        Err(TrajectoryHeadErrorV1::ContractMismatch));
    host.shutdown().await;
    issuer.abort();
    let _ = issuer.await;
    Ok(())
}
