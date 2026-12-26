use super::CellHeadTrainingAuthorizationOwnerV1;
use super::CellHeadTrainingInputsV1;
use super::CellHeadTrainingJournalV1;
use super::CellHeadTrainingOwnerBindingV1;
use super::CellHeadTrainingStatusV1;
use super::CellHeadTrainingUseV1;
use super::*;
use crate::*;
use std::fs;

#[path = "cell_head_training_budgeted_test_support.rs"]
mod support;
use support::*;
#[path = "cell_head_training_budgeted_boundary_tests.rs"]
mod boundary;
#[path = "cell_head_training_budgeted_crash_tests.rs"]
mod crash;
#[path = "cell_head_training_budgeted_lock_tests.rs"]
mod lock_owner;
#[path = "cell_head_training_budgeted_original_tests.rs"]
mod original;
#[path = "cell_head_training_budgeted_budget_tests.rs"]
mod owner_budget;
#[path = "cell_head_training_compatibility_tests.rs"]
mod compatibility;
