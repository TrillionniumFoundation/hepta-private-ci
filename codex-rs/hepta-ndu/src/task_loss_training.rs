//! One controlled Head proposal under a fixed empirical task-loss objective.
//! Dataset bindings authenticate byte identity, not iid sampling, encoder quality,
//! physical law, or publication authority. Heldout rows never supply a gradient.

use super::EpisodeRiccatiGraphV1;
use super::RiccatiGraphErrorV1;
use super::RiccatiGraphV1;
use crate::episode_work::EpisodeCounter;
use crate::episode_work::EpisodeWorkAccountV1;
use crate::episode_work::EpisodeWorkFailureV1;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_neuron::LoadedTaskHeadV1;
use codex_hepta_neuron::TaskFeatureIdentityV1;
use codex_hepta_neuron::TaskHeadLossErrorV1;
use codex_hepta_neuron::TaskHeadLossProgressV1;
use codex_hepta_neuron::TaskHeadStepV1;
use codex_hepta_neuron::TaskHeadUpdateErrorV1;
use codex_hepta_neuron::TaskHeadUpdateProgressV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::error::Error;
use std::fmt;

#[path = "task_loss_dataset.rs"]
mod dataset;
pub use dataset::task_loss_placeholder_digest_v1;
#[path = "task_loss_assessment.rs"]
mod assessment;
#[path = "task_loss_training_run.rs"]
mod run;

pub const TASK_LOSS_MAX_ROWS_V1: usize = 16;

/// Every listed semantic component is fixed across baseline and candidate.
/// The same task objective may use different immutable train/heldout datasets.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TaskLossContextV1 {
    pub goal_digest: Digest32,
    pub actor_contract_digest: Digest32,
    pub control_contract_digest: Digest32,
    pub state_schema_digest: Digest32,
    pub units_digest: Digest32,
    pub query_digest: Digest32,
    pub information_contract_digest: Digest32,
}

impl TaskLossContextV1 {
    pub fn objective_digest(&self) -> Result<Digest32, TaskLossTrainingErrorV1> {
        let values = [
            self.goal_digest,
            self.actor_contract_digest,
            self.control_contract_digest,
            self.state_schema_digest,
            self.units_digest,
            self.query_digest,
            self.information_contract_digest,
        ];
        if values.iter().copied().any(Digest32::is_zero) {
            return Err(TaskLossTrainingErrorV1::Context);
        }
        let mut bytes = b"hepta.ndu.task-loss.quarter-brier.anchor.v1\0".to_vec();
        for value in values {
            bytes.extend_from_slice(value.as_array());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskLossSplitV1 {
    Training,
    Heldout,
}

/// An admitted capture reader supplies these words and source identities.
/// This data type does not turn a handwritten feature vector into an encoder
/// receipt. The host must retain the actual encoder/preprocessing artifact.
#[derive(Clone, Debug, PartialEq)]
pub struct TaskLossTerminalInputV1 {
    pub node_index: u16,
    pub sample_id: StableId,
    pub source_digest: Digest32,
    pub feature_archive_digest: Digest32,
    pub target_class: u16,
    pub present_mask: u8,
    pub feature_words: Vec<f32>,
}

/// Private immutable dataset. No public mutable graph, labels or source fields.
#[derive(Debug)]
pub struct FrozenTaskLossDatasetV1 {
    account: EpisodeWorkAccountV1,
    context: TaskLossContextV1,
    split: TaskLossSplitV1,
    identity: TaskFeatureIdentityV1,
    graph: RiccatiGraphV1,
    rows: Vec<TaskLossTerminalInputV1>,
    binding_digest: Digest32,
    clone_units: u64,
    charged_work_units: u64,
}

impl FrozenTaskLossDatasetV1 {
    pub fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }
    pub fn split(&self) -> TaskLossSplitV1 {
        self.split
    }
    pub fn row_count(&self) -> usize {
        self.rows.len()
    }
    pub fn charged_work_units(&self) -> u64 {
        self.charged_work_units
    }
}

/// Expected bindings must be frozen before this attempt starts. A new target,
/// actor, feature source, split or base artifact requires a new contract.
#[derive(Clone, Debug, PartialEq)]
pub struct TaskLossTrainingContractV1 {
    pub base_manifest_digest: Digest32,
    pub objective_digest: Digest32,
    pub training_binding_digest: Digest32,
    pub heldout_binding_digest: Digest32,
    pub step: TaskHeadStepV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum TaskLossTrainingErrorV1 {
    ReusedAttempt,
    Unwound,
    Context,
    Dataset,
    Split,
    Feature,
    Payload,
    NoTrainingTerminal,
    Graph(RiccatiGraphErrorV1),
    HeadLoss(TaskHeadLossErrorV1),
    HeadPullback(crate::RiccatiTaskHeadPullbackErrorV1),
    Credit(crate::RiccatiGraphCreditErrorV1),
    Update(TaskHeadUpdateErrorV1),
    Work(EpisodeWorkFailureV1),
}

impl fmt::Display for TaskLossTrainingErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for TaskLossTrainingErrorV1 {}

/// A finite empirical comparison. EligibleShadowCandidate is advisory only;
/// it is neither a statistical generalization claim nor a deployment grant.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskLossDecisionV1 {
    NoParameterChange,
    RetainIncumbent,
    EligibleShadowCandidate,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TaskLossHeldoutComparisonV1 {
    pub baseline: crate::RiccatiIntervalV1,
    pub candidate: crate::RiccatiIntervalV1,
    pub row_count: u32,
    pub baseline_class_errors: u32,
    pub candidate_class_errors: u32,
    pub baseline_accepted: u32,
    pub candidate_accepted: u32,
}

/// Completed outputs and actual predictions are retained even after a later
/// error. Successful graph phases are never relabeled as a successful update.
#[derive(Debug, Default)]
pub struct TaskLossTrainingProgressV1 {
    started: bool,
    in_flight: bool,
    completed: bool,
    contract: Option<TaskLossTrainingContractV1>,
    training_graph: Option<EpisodeRiccatiGraphV1>,
    training_losses: Vec<TaskHeadLossProgressV1>,
    credit: crate::RiccatiGraphCreditProgressV1,
    pullback_rows: Vec<u16>,
    pullbacks: Vec<crate::RiccatiTaskHeadPullbackProgressV1>,
    update: TaskHeadUpdateProgressV1,
    baseline_heldout_graph: Option<EpisodeRiccatiGraphV1>,
    candidate_heldout_graph: Option<EpisodeRiccatiGraphV1>,
    baseline_heldout_losses: Vec<TaskHeadLossProgressV1>,
    candidate_heldout_losses: Vec<TaskHeadLossProgressV1>,
    comparison: Option<TaskLossHeldoutComparisonV1>,
    decision: Option<TaskLossDecisionV1>,
    local_work_units: u64,
    first_error: Option<TaskLossTrainingErrorV1>,
}

impl TaskLossTrainingProgressV1 {
    pub fn completed(&self) -> bool {
        self.completed
    }
    pub fn first_error(&self) -> Option<&TaskLossTrainingErrorV1> {
        self.first_error
            .as_ref()
            .or(self.in_flight.then_some(&TaskLossTrainingErrorV1::Unwound))
    }
    pub fn contract(&self) -> Option<&TaskLossTrainingContractV1> {
        self.contract.as_ref()
    }
    pub fn training_losses(&self) -> &[TaskHeadLossProgressV1] {
        &self.training_losses
    }
    pub fn credit(&self) -> &crate::RiccatiGraphCreditProgressV1 {
        &self.credit
    }
    pub fn training_graph(&self) -> Option<&EpisodeRiccatiGraphV1> {
        self.training_graph.as_ref()
    }
    pub fn baseline_heldout_graph(&self) -> Option<&EpisodeRiccatiGraphV1> {
        self.baseline_heldout_graph.as_ref()
    }
    pub fn candidate_heldout_graph(&self) -> Option<&EpisodeRiccatiGraphV1> {
        self.candidate_heldout_graph.as_ref()
    }
    pub fn pullbacks(&self) -> &[crate::RiccatiTaskHeadPullbackProgressV1] {
        &self.pullbacks
    }
    pub fn update(&self) -> &TaskHeadUpdateProgressV1 {
        &self.update
    }
    pub fn baseline_heldout_losses(&self) -> &[TaskHeadLossProgressV1] {
        &self.baseline_heldout_losses
    }
    pub fn candidate_heldout_losses(&self) -> &[TaskHeadLossProgressV1] {
        &self.candidate_heldout_losses
    }
    pub fn comparison(&self) -> Option<&TaskLossHeldoutComparisonV1> {
        self.comparison.as_ref()
    }
    pub fn decision(&self) -> Option<TaskLossDecisionV1> {
        self.decision
    }
    pub fn local_work_units(&self) -> u64 {
        self.local_work_units
    }
}

/// One non-Clone owner with the original private episode account. It does not
/// mutate the base Head, encoder, data, live policy or publication owner.
#[derive(Debug)]
pub struct TaskLossTrainingOwnerV1 {
    counter: EpisodeCounter,
    progress: TaskLossTrainingProgressV1,
    datasets: Option<(FrozenTaskLossDatasetV1, FrozenTaskLossDatasetV1)>,
}

struct AttemptGuard {
    account: EpisodeWorkAccountV1,
    returned: bool,
}
impl Drop for AttemptGuard {
    fn drop(&mut self) {
        if !self.returned {
            self.account
                .reject(EpisodeWorkFailureV1::Consumer("unwound task-loss training"));
        }
    }
}

impl TaskLossTrainingOwnerV1 {
    pub fn new(account: &EpisodeWorkAccountV1) -> Result<Self, TaskLossTrainingErrorV1> {
        Ok(Self {
            counter: account.counter().map_err(TaskLossTrainingErrorV1::Work)?,
            progress: TaskLossTrainingProgressV1::default(),
            datasets: None,
        })
    }
    pub fn progress(&self) -> &TaskLossTrainingProgressV1 {
        &self.progress
    }
    pub fn work_snapshot(&self) -> crate::EpisodeWorkSnapshotV1 {
        self.counter.account().snapshot()
    }

    pub fn propose(
        &mut self,
        base: &LoadedTaskHeadV1,
        training_model: &JointWorldModelV1,
        heldout_model: &JointWorldModelV1,
        training: FrozenTaskLossDatasetV1,
        heldout: FrozenTaskLossDatasetV1,
        contract: TaskLossTrainingContractV1,
    ) -> Result<(), TaskLossTrainingErrorV1> {
        use TaskLossTrainingErrorV1 as Failure;
        if self.progress.started {
            return Err(Failure::ReusedAttempt);
        }
        self.progress.started = true;
        self.progress.in_flight = true;
        self.progress.contract = Some(contract);
        self.datasets = Some((training, heldout));
        let initial = self.counter.spent();
        let mut guard = AttemptGuard {
            account: self.counter.account().clone(),
            returned: false,
        };
        let result = match self.datasets.as_ref() {
            Some(datasets) => run::propose(
                &mut self.counter,
                initial,
                datasets,
                base,
                training_model,
                heldout_model,
                &mut self.progress,
            ),
            None => Err(Failure::Dataset),
        };
        guard.returned = true;
        self.progress.in_flight = false;
        self.progress.local_work_units = self.counter.spent() - initial;
        match result {
            Ok(()) => self.progress.completed = true,
            Err(ref error) => {
                self.progress.first_error = Some(error.clone());
                self.counter
                    .reject(EpisodeWorkFailureV1::Consumer("task-loss training"));
            }
        }
        result
    }
}

fn charge(
    counter: &mut EpisodeCounter,
    initial: u64,
    units: u64,
    local_work: &mut u64,
) -> Result<(), TaskLossTrainingErrorV1> {
    counter
        .charge(units)
        .map_err(TaskLossTrainingErrorV1::Work)?;
    *local_work = counter.spent() - initial;
    Ok(())
}

#[cfg(test)]
#[path = "task_loss_training_tests.rs"]
mod tests;
