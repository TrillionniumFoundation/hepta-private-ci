//! Retained-completion V1 coordinator and witnessed TaskFlow profile.
//!
//! These entrypoints only observe durable effect-owner records. They do not
//! delegate to the separately named dispatch coordinator or the separate
//! WaitWithEvidence owner. The original csl1/csl2 bounds and full witnessed
//! payload resolution remain in this profile.

use std::fmt;
use std::str::FromStr;

use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::TaskFlowCommand;
use codex_hepta_automation::TaskFlowDefinition;
use codex_hepta_automation::TaskFlowEdgeSpec;
use codex_hepta_automation::TaskFlowError;
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_automation::TaskFlowNodeKind;
use codex_hepta_automation::TaskFlowNodeSpec;
use codex_hepta_automation::TaskFlowRun;
use codex_hepta_automation::TaskFlowRunState;
use codex_hepta_automation::TaskFlowTransition;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::CellSplitLifecycleRecordV1;
use codex_hepta_types::CellSplitV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::CELL_SPLIT_TASKFLOW_ID_V1;
use super::CellSplitAutomationErrorV1;
use super::CellSplitAutomationJournalOwnerV1;
use super::CellSplitLearningLedgerJournalOwnerV1;
use super::CellSplitProposalReceiptV1;
use super::ledger::learning_ledger_error;
use super::ledger::ledger_lifecycle_state_tag;
use super::ledger::lifecycle_record_id;
use super::ledger::lifecycle_support_digest;
use super::ledger::owner_event_digest;
use super::push_id;
use crate::CellRoleQualificationReplayV1;
use crate::CellSplitCanaryReceiptV1;
use crate::CellSplitLifecycleEventV1;
use crate::CellSplitLifecycleJournalV1;
use crate::CellSplitLifecycleStateV1;
use crate::CellSplitLongHorizonEvaluationReceiptV1;
use crate::cell_role_qualification_replay::MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES;

use observation::observation_result;
use observation::phase_request;
use observation::validate_observation_owner;
use observation_driver::lifecycle_prefix_before;
use observation_replay::*;
use role_ledger::*;
use taskflow::*;
use taskflow_codec::*;
use taskflow_read::same_taskflow_snapshot;
use taskflow_validation::*;

pub use observation::CellSplitAutomationExecutorV1;
pub use observation::CellSplitAutomationOutcomeV1;
pub use observation::CellSplitEffectObservationV1;
pub use observation::CellSplitEffectPhaseV1;
pub use observation::CellSplitEffectRequestV1;
pub use observation::CellSplitObservationStateV1;
pub use observation::CellSplitOwnerCompletionV1;
pub use observation::CellSplitRetirementReceiptV1;
pub use observation_driver::run_cell_split_automation_v1;
pub use taskflow::CellSplitTaskFlowJournalOwnerV1;

#[path = "cell_split_retained_taskflow.rs"]
mod taskflow;

#[path = "cell_split_retained_taskflow_read.rs"]
mod taskflow_read;

#[path = "cell_split_retained_taskflow_write.rs"]
mod taskflow_write;

#[path = "cell_split_retained_role_ledger.rs"]
mod role_ledger;

#[path = "cell_split_retained_taskflow_validation.rs"]
mod taskflow_validation;

#[path = "cell_split_retained_taskflow_codec.rs"]
mod taskflow_codec;

#[path = "cell_split_retained_observation.rs"]
mod observation;

#[path = "cell_split_retained_observation_driver.rs"]
mod observation_driver;

#[path = "cell_split_retained_observation_replay.rs"]
mod observation_replay;

#[cfg(test)]
use super::CellSplitInMemoryJournalOwnerV1;
#[cfg(test)]
use super::CellSplitProposalSignalV1;
#[cfg(test)]
use super::CellSplitProposalSourceV1;
#[cfg(test)]
use super::CellSplitProposalTriggerV1;

#[cfg(test)]
#[path = "cell_split_role_ledger_positive_tests.rs"]
mod role_ledger_positive_tests;
#[cfg(test)]
#[path = "cell_split_retained_automation_tests.rs"]
mod tests;
