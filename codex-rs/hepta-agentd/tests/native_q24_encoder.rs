#![cfg(unix)]
//! Real artifact/source/FinalUse owners and actual two-stage affine arithmetic.
//! Parameter tensors, teacher response and authority keys are explicit fixtures;
//! there is no pretrained model, independent quality result or default deployment.
type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[allow(dead_code)]
#[path = "support/cell_head_publication_fixture.rs"]
mod cell_support;
#[allow(dead_code)]
#[path = "support/terminal_publication_owner.rs"]
mod support;
#[allow(dead_code)]
#[path = "support/cell_head_semantic_selection.rs"]
mod selection_support;
#[allow(dead_code)]
#[path = "support/native_q24_publication_fixture.rs"]
mod q24_publication;
#[allow(dead_code)]
#[path = "support/native_q24_artifact_fixture.rs"]
mod q24_artifacts;
#[path = "native_q24_encoder/owner_tests.rs"]
mod owner_tests;

#[cfg(target_os = "linux")]
#[path = "support/native_capture_effect.rs"]
mod effect;
#[cfg(target_os = "linux")]
#[allow(dead_code)]
#[path = "support/native_capture_driver_host.rs"]
mod host;
#[cfg(target_os = "linux")]
#[allow(dead_code)]
#[path = "support/native_capture_observer.rs"]
mod observer;
#[cfg(target_os = "linux")]
#[allow(dead_code)]
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[cfg(target_os = "linux")]
#[path = "support/native_q24_live_fixture.rs"]
mod live;
#[cfg(target_os = "linux")]
#[path = "support/native_q24_final_use_fixture.rs"]
mod final_use;
#[cfg(target_os = "linux")]
#[path = "support/native_q24_source_changes.rs"]
mod source_changes;
#[cfg(target_os = "linux")]
#[path = "support/native_q24_physical_checks.rs"]
mod physical_checks;
#[cfg(target_os = "linux")]
#[allow(dead_code)]
#[path = "support/native_cell_artifact_fixture.rs"]
mod artifact_support;
#[cfg(target_os = "linux")]
#[allow(dead_code)]
#[path = "support/native_cell_owner_fixture.rs"]
mod state_support;
#[cfg(target_os = "linux")]
#[path = "support/native_q24_learning_fixture.rs"]
mod q24_learning;
#[cfg(target_os = "linux")]
#[path = "support/native_q24_observed_publication.rs"]
mod observed_publication;
#[cfg(target_os = "linux")]
#[path = "native_q24_encoder/strict_combination.rs"]
mod strict_combination;
#[cfg(target_os = "linux")]
#[path = "native_q24_encoder/physical_tests.rs"]
mod physical_tests;

#[cfg(target_os = "linux")]
#[path = "support/native_q24_adoption_fixture.rs"]
mod adoption_fixture;
#[cfg(target_os = "linux")]
#[path = "support/native_q24_adoption_controls.rs"]
mod adoption_controls;
#[cfg(target_os = "linux")]
#[path = "support/native_q24_adoption_next_request.rs"]
mod adoption_next_request;
#[cfg(target_os = "linux")]
#[path = "native_q24_encoder/adoption_tests.rs"]
mod adoption_tests;

#[cfg(not(target_os = "linux"))]
#[test]
fn physical_profile_rejects_unsupported_host_without_a_source_only_fallback() {
    std::assert_eq!(
        codex_hepta_infer_worker_host::native_app_server::NativeQ24EncoderRuntimeV1::bootstrap(
            codex_hepta_types::Digest32::of_bytes(b"fixture:unsupported-process")),
        Err(codex_hepta_infer_worker_host::SequenceRuntimeErrorV1::UnsupportedPlatform));
}

#[cfg(target_os = "linux")]
#[allow(dead_code)]
#[path = "support/native_public_mcp_fixture.rs"]
mod mcp_support;
#[cfg(target_os = "linux")]
#[path = "native_q24_encoder/mcp_training_tests.rs"]
mod mcp_training_tests;
