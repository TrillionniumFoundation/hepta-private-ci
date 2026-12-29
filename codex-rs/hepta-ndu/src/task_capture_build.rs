//! Fixed empirical graph construction and a layout-checked whole-work bound.
//! This graph is a one-action evaluation functional, not a physical world model.

use super::Run;
use super::TaskCaptureRunErrorV1;
use crate::FrozenTaskLossDatasetV1;
use crate::RiccatiGraphActionV1;
use crate::RiccatiGraphEdgeV1;
use crate::RiccatiGraphNodeKindV1;
use crate::RiccatiGraphNodeResultV1;
use crate::RiccatiGraphNodeV1;
use crate::RiccatiGraphRowReceiptV1;
use crate::RiccatiGraphV1;
use crate::TaskLossContextV1;
use crate::TaskLossSplitV1;
use crate::TaskLossTerminalInputV1;
use crate::task_loss_placeholder_digest_v1;
use codex_hepta_bellman_operator::JointSampleSourceV1;
use codex_hepta_bellman_operator::JointTransitionAtomV1;
use codex_hepta_bellman_operator::JointWorldModelPredictionV1;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_joint_transition_model_controlled_v1;
use codex_hepta_bellman_operator::predict_joint_transition;
use codex_hepta_neuron::TaskFeatureCaptureSplitV1;
use codex_hepta_neuron::TaskFeatureCaptureV1;
use codex_hepta_neuron::TaskHeadStepV1;
use codex_hepta_neuron::TaskHeadTrainableV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use std::collections::BTreeSet;
use std::mem::size_of;

#[derive(Debug)]
pub(super) struct WorkQuote {
    pub sizes: Vec<(&'static str, usize)>,
    pub validation_units: u64,
    pub prediction_units: u64,
    pub graph_clone_units: u64,
    pub native_bridge_upper: u64,
    pub whole_upper: u64,
}
pub(super) fn work_quote() -> Result<WorkQuote, TaskCaptureRunErrorV1> {
    let sizes = vec![
        ("stable_id", size_of::<StableId>()),
        (
            "node_result_option",
            size_of::<Option<RiccatiGraphNodeResultV1>>(),
        ),
        ("row_receipt", size_of::<RiccatiGraphRowReceiptV1>()),
        ("sample_source", size_of::<JointSampleSourceV1>()),
        ("transition_atom", size_of::<JointTransitionAtomV1>()),
        ("prediction", size_of::<JointWorldModelPredictionV1>()),
        ("graph", size_of::<RiccatiGraphV1>()),
        ("node", size_of::<RiccatiGraphNodeV1>()),
        ("action", size_of::<RiccatiGraphActionV1>()),
        ("edge", size_of::<RiccatiGraphEdgeV1>()),
    ];
    if sizes[0].1 > 128 || sizes[1..].iter().any(|(_, bytes)| *bytes > 4096) {
        return Err(TaskCaptureRunErrorV1::Layout);
    }
    let sid = size_of::<StableId>() as u64;
    let validation_units = 10_634
        + 9 * size_of::<Option<RiccatiGraphNodeResultV1>>() as u64
        + size_of::<RiccatiGraphRowReceiptV1>() as u64;
    let prediction_units = 16_546
        + 2 * sid
        + 8 * size_of::<JointSampleSourceV1>() as u64
        + 8 * size_of::<JointTransitionAtomV1>() as u64
        + size_of::<JointWorldModelPredictionV1>() as u64;
    let graph_clone_units = 3840
        + 2 * size_of::<RiccatiGraphV1>() as u64
        + 18 * size_of::<RiccatiGraphNodeV1>() as u64
        + 2 * sid
        + 2 * size_of::<RiccatiGraphActionV1>() as u64
        + 16 * size_of::<RiccatiGraphEdgeV1>() as u64;
    let native_bridge_upper =
        138_416_946 + 5 * validation_units + 3 * prediction_units + 3 * graph_clone_units;
    let whole_upper = native_bridge_upper
        + 1
        + 2 * (1024 + 32 * super::MAX_FILE_BYTES as u64)
        + super::INITIALIZE_UNITS
        + super::MATERIALIZE_UNITS
        + super::OUTPUT_UNITS;
    Ok(WorkQuote {
        sizes,
        validation_units,
        prediction_units,
        graph_clone_units,
        native_bridge_upper,
        whole_upper,
    })
}

pub(super) fn fixed_step() -> TaskHeadStepV1 {
    TaskHeadStepV1 {
        learning_rate: 1.0 / 32.0,
        maximum_coordinate_delta: 1.0 / 32.0,
        maximum_squared_l2_delta: 1.0 / 16.0,
        trainable: TaskHeadTrainableV1::TaskOutput,
    }
}
fn hash(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
fn id(text: &str) -> Result<StableId, TaskCaptureRunErrorV1> {
    StableId::new(text).map_err(|_| TaskCaptureRunErrorV1::Binding)
}
pub(super) fn context() -> TaskLossContextV1 {
    TaskLossContextV1 {
        goal_digest: hash("captured-cat-dog-match:quarter-brier:class0-mismatch:class1-match:v1"),
        actor_contract_digest: hash("captured-head:zero-init:TaskOutput:one-step-eta1/32:v1"),
        control_contract_digest: hash("empirical-assess:one-action:duration1:fee0:P0:v1"),
        state_schema_digest: hash("capture-json-bound:root-plus-eight-observed-terminals:v1"),
        units_digest: hash("utility-quarter-brier:Q32:logical-tick:nominal-fee-zero:v1"),
        query_digest: hash("cat-dog-image-text-match-v1"),
        information_contract_digest: hash(
            "frozen-empirical-split:sample-at-terminal:no-intermediate-observation:v1",
        ),
    }
}
pub(super) fn check_pair(
    training: &TaskFeatureCaptureV1,
    heldout: &TaskFeatureCaptureV1,
) -> Result<(), TaskCaptureRunErrorV1> {
    if training.split() != TaskFeatureCaptureSplitV1::Training
        || heldout.split() != TaskFeatureCaptureSplitV1::Validation
        || training.feature_identity() != heldout.feature_identity()
        || training.recipe_digest() != heldout.recipe_digest()
        || training.source_archive_digest() != heldout.source_archive_digest()
        || training.batch_digest() == heldout.batch_digest()
        || training.json_digest() == heldout.json_digest()
    {
        return Err(TaskCaptureRunErrorV1::Split);
    }
    let groups: BTreeSet<_> = training
        .rows()
        .iter()
        .map(codex_hepta_neuron::TaskFeatureCaptureRowV1::image_group)
        .collect();
    let samples: BTreeSet<_> = training
        .rows()
        .iter()
        .map(codex_hepta_neuron::TaskFeatureCaptureRowV1::sample_id)
        .collect();
    let sources: BTreeSet<_> = training
        .rows()
        .iter()
        .map(codex_hepta_neuron::TaskFeatureCaptureRowV1::source_digest)
        .collect();
    if heldout.rows().iter().any(|row| {
        groups.contains(&row.image_group())
            || samples.contains(row.sample_id())
            || sources.contains(&row.source_digest())
    }) {
        return Err(TaskCaptureRunErrorV1::Split);
    }
    Ok(())
}
fn node(name: &str, clock: u8) -> Result<RiccatiGraphNodeV1, TaskCaptureRunErrorV1> {
    Ok(RiccatiGraphNodeV1 {
        state_id: id(name)?,
        public_information_digest: hash(&format!("capture-public:{name}")),
        pending_digest: hash("capture-no-pending:v1"),
        eligibility_digest: hash("capture-single-assessment-catalog:v1"),
        preference_digest: hash("capture-fixed-P-zero:v1"),
        preference_axes_q32: [FixedQ32::ZERO; 2],
        clock,
        accumulated_cost_q32: FixedQ32::ZERO,
        kind: RiccatiGraphNodeKindV1::Terminal {
            gross_assessment_q32: FixedQ32::ZERO,
            evidence_digest: task_loss_placeholder_digest_v1(),
        },
    })
}
pub(super) fn dataset(
    run: &mut Run,
    capture: TaskFeatureCaptureV1,
) -> Result<(JointWorldModelV1, FrozenTaskLossDatasetV1), TaskCaptureRunErrorV1> {
    use TaskCaptureRunErrorV1 as Failure;
    run.checkpoint()?;
    let dataset_digest = capture.json_digest();
    let archive_digest = capture.archive_digest();
    let identity = capture.feature_identity().clone();
    let split = match capture.split() {
        TaskFeatureCaptureSplitV1::Training => TaskLossSplitV1::Training,
        TaskFeatureCaptureSplitV1::Validation => TaskLossSplitV1::Heldout,
    };
    let tag = dataset_digest.to_string();
    let action_id = id("assess")?;
    let model_id = id(&format!("capture-model:{tag}"))?;
    let mut nodes = Vec::with_capacity(9);
    for index in 0..9 {
        nodes.push(node(
            &format!("capture:{tag}:{index}"),
            u8::from(index != 0),
        )?);
    }
    let mut samples = Vec::with_capacity(8);
    let mut rows = Vec::with_capacity(8);
    for (index, row) in capture.into_rows().into_iter().enumerate() {
        run.checkpoint()?;
        let sample_id = id(row.sample_id())?;
        let source_digest = row.source_digest();
        let target_class = row.target_class();
        samples.push(WorldModelSampleV1 {
            sample_id: sample_id.clone(),
            state_id: nodes[0].state_id.clone(),
            action_id: action_id.clone(),
            next_state_id: nodes[index + 1].state_id.clone(),
            outcome: FixedQ32::ZERO,
            evidence_digest: source_digest,
        });
        rows.push(TaskLossTerminalInputV1 {
            node_index: (index + 1) as u16,
            sample_id,
            source_digest,
            feature_archive_digest: archive_digest,
            target_class,
            present_mask: 3,
            feature_words: row.into_feature_words(),
        });
    }
    let model = fit_joint_transition_model_controlled_v1(
        model_id.clone(),
        dataset_digest,
        samples,
        run.counter.account().control(),
    )
    .map_err(Failure::Model)?;
    run.checkpoint()?;
    // This small actual owned prediction is included in the separate 4 Mi-unit
    // materialization precharge; graph evaluation retains its own original fee.
    let prediction =
        predict_joint_transition(&model, &nodes[0].state_id, &action_id).map_err(Failure::Model)?;
    if prediction.sample_count != 8 || prediction.atoms.len() != 8 || !prediction.synthetic {
        return Err(Failure::Binding);
    }
    nodes[0].kind = RiccatiGraphNodeKindV1::Decision {
        legal_catalog: vec![action_id.clone()],
        actions: vec![RiccatiGraphActionV1 {
            action_id,
            conditional_law_digest: prediction.estimate_digest,
            sample_count: 8,
            duration: 1,
            terminal_fee_q32: FixedQ32::ZERO,
            children: (1..9)
                .map(|child| RiccatiGraphEdgeV1 {
                    child,
                    outcome: FixedQ32::ZERO,
                })
                .collect(),
        }],
    };
    let context = context();
    let graph = RiccatiGraphV1 {
        model_id,
        dataset_digest,
        model_digest: prediction.model_digest,
        objective_digest: context.objective_digest().map_err(Failure::Training)?,
        units_digest: context.units_digest,
        query_digest: context.query_digest,
        information_contract_digest: context.information_contract_digest,
        deadline: 1,
        nodes,
    };
    let frozen = FrozenTaskLossDatasetV1::new(&run.account, context, split, identity, graph, rows)
        .map_err(Failure::Training)?;
    Ok((model, frozen))
}
