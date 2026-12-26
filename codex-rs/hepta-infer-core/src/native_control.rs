//! Hosted runs share the control owner's journal and exclusive writer lock.
//! A reservation is one local in-flight slot, not a token or payment grant.
//! Unknown execution retains that slot; unknown token usage remains `None`.
//!
//! The implementation is split by concern so checkpoint/reconciliation code can
//! be reviewed independently while compiling as this single module.

#[path = "native_ndu_evidence.rs"]
mod ndu_evidence;
pub use ndu_evidence::MAX_NATIVE_NDU_EVIDENCE_BYTES_V1;
pub use ndu_evidence::NativeNduFinalUseEvidenceV1;
pub use ndu_evidence::native_ndu_record_digest_v1;

#[path = "native_prepared_input_v2.rs"]
mod prepared_input_v2;
pub use prepared_input_v2::NativeIntelligenceInputBindingV2;
pub use prepared_input_v2::NativePreparedInputV2;
pub use prepared_input_v2::NativeRunSnapshotV2;

#[path = "native_checkpoint.rs"]
mod checkpoint;
use checkpoint::legacy_journal_lines;

include!("native_control_v2_types.rs");
include!("native_liability.rs");
include!("native_control_v2_control_a.rs");
include!("native_control_v2_control_b.rs");
include!("native_control_v2_control_c.rs");
include!("native_control_v2_host.rs");
include!("native_control_v2_recovery.rs");
include!("native_control_v2_journal.rs");
include!("native_control_v2_helpers.rs");
include!("native_prefix_checkpoint.rs");

#[cfg(test)]
#[path = "native_control_v2_tests.rs"]
mod v2_tests;

#[cfg(test)]
#[path = "native_control_v2_economic_tests.rs"]
mod economic_tests;

#[cfg(test)]
#[path = "native_control_tests.rs"]
mod tests;
