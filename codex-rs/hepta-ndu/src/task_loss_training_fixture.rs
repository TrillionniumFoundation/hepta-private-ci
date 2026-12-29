//! Small synthetic fixed-law fixture; no real encoder or natural-data claim.
use super::super::*;
use crate::EpisodeWorkAccountV1;
use crate::RiccatiGraphActionV1;
use crate::RiccatiGraphEdgeV1;
use crate::RiccatiGraphNodeKindV1;
use crate::RiccatiGraphNodeV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_joint_transition_model;
use codex_hepta_bellman_operator::predict_joint_transition;
use codex_hepta_neuron::TaskHeadTrainableV1;
use codex_hepta_types::FixedQ32;

pub(super) const Q: i64 = 1_i64 << 32;

pub(super) fn must<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("task-loss graph fixture: {error:?}"),
    }
}
fn id(text: &str) -> StableId {
    must(StableId::new(text))
}
pub(super) fn hash(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
pub(super) fn account() -> EpisodeWorkAccountV1 {
    EpisodeWorkAccountV1::new_with_trusted_joint_shape_v2(
        must(WorkControlV1::new(
            /*max_duration_millis*/ 10_000,
            /*max_operations*/ 200_000_000,
        ))
        .0,
    )
}
pub(super) fn context() -> TaskLossContextV1 {
    TaskLossContextV1 {
        goal_digest: hash("fixed-quarter-brier-label-schema"),
        actor_contract_digest: hash("same-immutable-task-head-role"),
        control_contract_digest: hash("synthetic-fixed-single-assessment-action"),
        state_schema_digest: hash("synthetic-root-to-two-observed-terminals"),
        units_digest: hash("Q32-clock-cost"),
        query_digest: hash("task-loss-fixture-query"),
        information_contract_digest: hash("synthetic-observe-label-at-terminal"),
    }
}
pub(super) fn head(slope: f32) -> LoadedTaskHeadV1 {
    let mut weights = [0.0_f32; 29];
    weights[5] = 7.0;
    weights[17] = slope;
    weights[22] = -slope;
    let bytes: Vec<u8> = weights
        .iter()
        .flat_map(|value| value.to_le_bytes())
        .collect();
    let digest = hash("synthetic-declared-encoder-and-preprocess");
    let manifest = format!(
        r#"{{"schema":"hepta.native-task-head.v1","numeric_profile":"f32-io-f64-accum-gelu-erf-v1",
"state_contract":"zero_state_only","mode":"SHADOW_ONLY","authority":"DENY_ALL",
"feature_layout":"concat-text-image-product-absolute-difference-cosine-v1",
"feature_identity":{{"encoder_sha256":"{digest}","checkpoint_revision":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
"preprocess_sha256":"{digest}","generation":7,"scope_id":"synthetic-loss-test","purpose":"research","revocation_epoch":3}},
"width":5,"state_width":1,"adapter_rank":1,"task_count":2,"required_present_mask":3,
"temperature":1.0,"confidence_threshold":0.5,"source_head_manifest_sha256":"{digest}",
"source_head_weights_sha256":"{digest}","weights_sha256":"{}","weights_bytes":{}}}"#,
        Digest32::of_bytes(&bytes),
        bytes.len(),
    );
    must(LoadedTaskHeadV1::from_artifact(
        manifest.as_bytes(),
        &bytes,
        Digest32::of_bytes(manifest.as_bytes()),
    ))
}
fn node(name: &str, clock: u8, cost: i64) -> RiccatiGraphNodeV1 {
    RiccatiGraphNodeV1 {
        state_id: id(name),
        public_information_digest: hash(&format!("public:{name}")),
        pending_digest: hash("no-pending"),
        eligibility_digest: hash("single-assessment-catalog"),
        preference_digest: hash("fixed-P-zero"),
        preference_axes_q32: [FixedQ32::ZERO; 2],
        clock,
        accumulated_cost_q32: FixedQ32::from_raw(cost),
        kind: RiccatiGraphNodeKindV1::Terminal {
            gross_assessment_q32: FixedQ32::ZERO,
            evidence_digest: task_loss_placeholder_digest_v1(),
        },
    }
}
pub(super) fn parts(
    tag: &str,
    feature_scale: f32,
) -> (
    JointWorldModelV1,
    RiccatiGraphV1,
    Vec<TaskLossTerminalInputV1>,
) {
    let context = context();
    let nodes = vec![
        node(&format!("root-{tag}"), 0, 0),
        node(&format!("a-{tag}"), 1, Q / 32),
        node(&format!("b-{tag}"), 1, Q / 32),
    ];
    let samples: Vec<_> = (1..=2)
        .map(|child| WorldModelSampleV1 {
            sample_id: id(&format!("{tag}-model-sample-{child}")),
            state_id: nodes[0].state_id.clone(),
            action_id: id("assess"),
            next_state_id: nodes[child].state_id.clone(),
            outcome: FixedQ32::ZERO,
            evidence_digest: hash(&format!("{tag}-model-evidence-{child}")),
        })
        .collect();
    let model_id = id(&format!("model-{tag}"));
    let dataset_digest = hash(&format!("synthetic-model-dataset-{tag}"));
    let model = must(fit_joint_transition_model(
        model_id.clone(),
        dataset_digest,
        samples,
    ));
    let prediction = must(predict_joint_transition(
        &model,
        &nodes[0].state_id,
        &id("assess"),
    ));
    let mut graph = RiccatiGraphV1 {
        model_id,
        dataset_digest,
        model_digest: prediction.model_digest,
        objective_digest: must(context.objective_digest()),
        units_digest: context.units_digest,
        query_digest: context.query_digest,
        information_contract_digest: context.information_contract_digest,
        deadline: 1,
        nodes,
    };
    graph.nodes[0].kind = RiccatiGraphNodeKindV1::Decision {
        legal_catalog: vec![id("assess")],
        actions: vec![RiccatiGraphActionV1 {
            action_id: id("assess"),
            conditional_law_digest: prediction.estimate_digest,
            sample_count: 2,
            duration: 1,
            terminal_fee_q32: FixedQ32::from_raw(Q / 32),
            children: vec![
                RiccatiGraphEdgeV1 {
                    child: 1,
                    outcome: FixedQ32::ZERO,
                },
                RiccatiGraphEdgeV1 {
                    child: 2,
                    outcome: FixedQ32::ZERO,
                },
            ],
        }],
    };
    let rows = [feature_scale, -feature_scale]
        .into_iter()
        .enumerate()
        .map(|(i, value)| TaskLossTerminalInputV1 {
            node_index: (i + 1) as u16,
            sample_id: id(&format!("{tag}-feature-sample-{i}")),
            source_digest: hash(&format!("{tag}-feature-source-{i}")),
            feature_archive_digest: hash(&format!("{tag}-feature-archive")),
            target_class: i as u16,
            present_mask: 3,
            feature_words: vec![value, 0.0, 0.0, value.abs(), 0.0],
        })
        .collect();
    (model, graph, rows)
}
pub(super) fn freeze(
    account: &EpisodeWorkAccountV1,
    head: &LoadedTaskHeadV1,
    split: TaskLossSplitV1,
    tag: &str,
    scale: f32,
) -> (JointWorldModelV1, FrozenTaskLossDatasetV1) {
    let (model, graph, rows) = parts(tag, scale);
    let frozen = must(FrozenTaskLossDatasetV1::new(
        account,
        context(),
        split,
        head.feature_identity().clone(),
        graph,
        rows,
    ));
    (model, frozen)
}
pub(super) fn contract(
    head: &LoadedTaskHeadV1,
    training: &FrozenTaskLossDatasetV1,
    heldout: &FrozenTaskLossDatasetV1,
) -> TaskLossTrainingContractV1 {
    TaskLossTrainingContractV1 {
        base_manifest_digest: head.manifest_sha256(),
        objective_digest: must(context().objective_digest()),
        training_binding_digest: training.binding_digest(),
        heldout_binding_digest: heldout.binding_digest(),
        step: TaskHeadStepV1 {
            learning_rate: 0.5,
            maximum_coordinate_delta: 1.0,
            maximum_squared_l2_delta: 4.0,
            trainable: TaskHeadTrainableV1::AllLive,
        },
    }
}
