//! Registered original-result controls on Unix cooperative file owners.
use super::*;

#[path = "original_result_admission_tests.rs"]
mod admission;
#[path = "original_result_artifact_tests.rs"]
mod artifact;
#[path = "original_result_codec_tests.rs"]
mod codec;
#[path = "original_result_fencing_tests.rs"]
mod fencing;
#[path = "original_result_control_fixture.rs"]
mod fixture;
#[path = "original_result_persistence_tests.rs"]
mod persistence;
#[path = "original_result_process_fixture.rs"]
mod process_fixture;

#[test]
#[ignore = "owned subprocess helper; invoked only by the registered parent controls"]
fn control_child() {
    fixture::child_main();
}
