//! Type-check only. This consumer never opens a file, executes a model or changes authority.
#![forbid(unsafe_code)]

pub extern crate codex_hepta_agentd as agent;
pub extern crate codex_hepta_bellman_operator as bellman;
pub extern crate codex_hepta_fleet as fleet;
pub extern crate codex_hepta_infer_worker_host as infer;
pub extern crate codex_hepta_learning_artifacts as artifacts;
pub extern crate codex_hepta_learning_ledger as ledger;
pub extern crate codex_hepta_ndu as ndu;
pub extern crate codex_hepta_neuron as neuron;
pub extern crate codex_hepta_types as types;
pub extern crate trnm_crypto_primitives;
pub extern crate trnm_protocol;
pub extern crate trnm_release_bundle;

pub use agent::{
    RetainedSelectionErrorV1, RetainedSelectionPinsV1, RetainedSelectionReadbackV1,
    read_retained_selection_v1, recheck_retained_selection_v1,
};
pub use bellman::{FrozenJointEntropicTargetV1, JointWorldModelV1};
pub use ndu::{FeedbackGenerationSessionV1, FeedbackSnapshotV1};
pub use types::{Digest32, StableId};

pub type Retained<T> = fn(
    std::fs::File,
    &RetainedSelectionPinsV1<'_>,
    &artifacts::SignedArtifactSelectionV1,
    &ledger::SignedLearningEvidenceV1,
    u64,
) -> Result<T, RetainedSelectionErrorV1>;

pub const READ: Retained<RetainedSelectionReadbackV1> = read_retained_selection_v1;
pub const RECHECK: Retained<artifacts::RetainedUseWaitV1> = recheck_retained_selection_v1;
