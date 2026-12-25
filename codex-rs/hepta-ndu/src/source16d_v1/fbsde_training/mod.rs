//! Bounded, time-discretized FBSDE candidate training.
//!
//! This module owns a deterministic linear pilot only. It validates an
//! immutable trajectory snapshot and its filtration boundary, fits a
//! fixed-horizon backward value model, estimates every time-slice Z head with
//! the existing covariance kernel, emits canonical coefficient bytes, and
//! supports an independent replay. Every result is DENY_ALL: artifact
//! registration, independent acceptance, selection and activation remain
//! separate owner boundaries.

use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::AdmittedCovarianceProfileV1;
use crate::ConditionalMomentSampleV1;
use crate::CovarianceError;
use crate::ZEstimateV1;
use crate::estimate_conditional_moments;
use crate::solve_backward_regression;
use crate::source16d_v1::AdmittedNduCoefficientProfileV1;
use crate::source16d_v1::AdmittedZConversionProfileV1;
use crate::source16d_v1::NduCoefficientProfileError;
use crate::source16d_v1::NduCoefficientProjectionV1;
use crate::source16d_v1::project_z_estimate_to_coefficient_q24;

mod api;
mod codec;
mod math;
mod types;
mod validation;

pub use api::admit_ndu_fbsde_training_policy_v1;
pub use api::bind_ndu_fbsde_publication_v1;
pub use api::evaluate_ndu_fbsde_shadow_gate_v1;
pub use api::reference_evaluate_ndu_fbsde_v1;
pub use api::seal_ndu_fbsde_dataset_v1;
pub use api::train_discrete_ndu_fbsde_v1;
pub use types::AdmittedNduFbsdeTrainingPolicyV1;
pub use types::NduFbsdeDatasetSnapshotV1;
pub use types::NduFbsdeFoldV1;
pub use types::NduFbsdeMetricsV1;
pub use types::NduFbsdePublicationBindingV1;
pub use types::NduFbsdeReferenceReceiptV1;
pub use types::NduFbsdeShadowEvidenceV1;
pub use types::NduFbsdeShadowGateReceiptV1;
pub use types::NduFbsdeShadowPolicyV1;
pub use types::NduFbsdeShadowStageV1;
pub use types::NduFbsdeStepV1;
pub use types::NduFbsdeTimeSliceV1;
pub use types::NduFbsdeTrainingCandidateV1;
pub use types::NduFbsdeTrainingError;
pub use types::NduFbsdeTrainingPolicyV1;
pub use types::NduFbsdeTrajectoryV1;

use types::FittedSlice;
use types::MetricAccumulator;

use codec::*;
use math::*;
use validation::*;

#[cfg(test)]
mod tests;

const Q24_SCALE: f64 = 16_777_216.0;
const MAX_TRAJECTORIES: usize = 512;
const MAX_HORIZON: usize = 64;
const MAX_FEATURES: usize = 32;
const MAX_DRIVERS: usize = 32;
const MAX_UTILITIES: usize = 8;
const MAX_EPOCHS: usize = 200;
const MIN_TRAIN_TRAJECTORIES: usize = 4;
const MIN_HOLDOUT_TRAJECTORIES: usize = 2;
