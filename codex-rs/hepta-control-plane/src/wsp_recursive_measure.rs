//! Separately versioned complete-path Q32 measurement, separate from HWPSME02.
//! Integer-mass aggregation is exact on the declared finite path measure.
//! Population validity, global NDU comparison, native execution authenticity,
//! and model adoption remain outside this authority-free measurement layer.

mod binding;
mod types;

pub use binding::prepare_recursive_measure_v1;
pub use types::HIA_RECURSIVE_ENTRY_V1;
pub use types::HIA_RECURSIVE_INPUT_MAGIC_V1;
pub use types::HIA_RECURSIVE_OUTPUT_MAGIC_V1;
pub use types::HIA_RECURSIVE_STEP_ENTRY_V1;
pub use types::MAX_RECURSIVE_EVENTS_PER_PATH_V1;
pub use types::MAX_RECURSIVE_INTEGER_MASS_V1;
pub use types::MAX_RECURSIVE_PATH_PAIRS_V1;
pub use types::MAX_RECURSIVE_ROOTS_V1;
pub use types::MAX_RECURSIVE_TOTAL_EVENTS_V1;
pub use types::PreparedRecursiveMeasureV1;
pub use types::RECURSIVE_PATH_ROOT_SCHEMA_V1;
pub use types::RecursiveContextBindingV1;
pub use types::RecursiveCostAccountV1;
pub use types::RecursiveCostArmV1;
pub use types::RecursiveCostLedgerBindingV1;
pub use types::RecursiveCostStageV1;
pub use types::RecursiveCostTreatmentV1;
pub use types::RecursiveExecutionPolicyV1;
pub use types::RecursiveHiaKernelV1;
pub use types::RecursiveHiaTargetV1;
pub use types::RecursiveMeasureErrorV1;
pub use types::RecursiveMeasureSpecV1;
pub use types::RecursivePathMeasureKindV1;
pub use types::RecursivePathPairSpecV1;
pub use types::RecursiveRootSpecV1;
pub use types::RecursiveRootWeightingV1;
pub use types::RecursiveSubjectProfileV1;
