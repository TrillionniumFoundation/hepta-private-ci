//! Separately versioned complete-path Q32 measurement, separate from HWPSME02.
//! Integer-mass aggregation is exact on the declared finite path measure.
//! Population validity, global NDU comparison, native execution authenticity,
//! and model adoption remain outside this authority-free measurement layer.

mod aggregate;
mod binding;
mod owner;
mod scalar;
mod types;

pub use aggregate::ExactRecursiveQ32MeanV1;
pub use aggregate::RecursiveCohortReceiptV1;
pub use aggregate::RecursiveDirectedRawBandV1;
pub use aggregate::RecursiveRootReceiptV1;
pub use aggregate::RecursiveShardReceiptV1;
pub use aggregate::make_recursive_shard_v1;
pub use aggregate::merge_recursive_shards_v1;
pub use binding::prepare_recursive_measure_v1;
pub use owner::RecursiveMeasureContextSourceV1;
pub use owner::RegisteredRecursiveContextV1;
pub use owner::ResolvedRecursiveContextV1;
pub use owner::resolve_recursive_measure_context_v1;
pub use scalar::HiaRecursiveObservationV1;
pub use scalar::HiaRecursiveRequestV1;
pub use scalar::RecursiveHiaOwnerPortV1;
pub use scalar::RecursivePairReceiptV1;
pub use scalar::RecursivePathPairInputV1;
pub use scalar::RecursiveScalarReferenceV1;
pub use scalar::bind_hia_recursive_pair_v1;
pub use scalar::check_hia_recursive_numeric_output_v1;
pub use scalar::evaluate_recursive_path_pair_reference_v1;
pub use scalar::recursive_path_input_digest_v1;
pub use scalar::reference_recursive_scalar_v1;
pub use scalar::reference_recursive_single_step_v1;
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

#[cfg(test)]
#[path = "wsp_recursive_measure_tests.rs"]
mod tests;
