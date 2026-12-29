//! Synthetic public graph plus the original artifact loader and Head pullback.
use super::*;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_joint_transition_model;
use codex_hepta_bellman_operator::predict_joint_transition;
use codex_hepta_neuron::LoadedTaskHeadV1;
use codex_hepta_neuron::TaskHeadPullbackSeedV1;
use codex_hepta_neuron::task_head_pullback_feature_digest_v1;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

pub(super) fn must<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("same-account layout fixture: {error:?}"),
    }
}
fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}
fn id(value: &str) -> StableId {
    must(StableId::new(value))
}
pub(super) fn graph() -> (JointWorldModelV1, crate::RiccatiGraphV1) {
    use crate::RiccatiGraphActionV1;
    use crate::RiccatiGraphEdgeV1;
    use crate::RiccatiGraphNodeKindV1;
    use crate::RiccatiGraphNodeV1;
    let h = digest(b"synthetic-layout-law");
    let model = must(fit_joint_transition_model(
        id("layout-model"),
        h,
        vec![WorldModelSampleV1 {
            sample_id: id("sample-0"),
            state_id: id("root"),
            action_id: id("wait"),
            next_state_id: id("terminal"),
            outcome: FixedQ32::ZERO,
            evidence_digest: h,
        }],
    ));
    let prediction = must(predict_joint_transition(&model, &id("root"), &id("wait")));
    let node = |name: &str, kind| RiccatiGraphNodeV1 {
        state_id: id(name),
        public_information_digest: digest(name.as_bytes()),
        pending_digest: h,
        eligibility_digest: h,
        preference_digest: h,
        preference_axes_q32: [FixedQ32::ZERO; 2],
        clock: 0,
        accumulated_cost_q32: FixedQ32::ZERO,
        kind,
    };
    let graph = crate::RiccatiGraphV1 {
        model_id: id("layout-model"),
        dataset_digest: h,
        model_digest: prediction.model_digest,
        objective_digest: h,
        units_digest: h,
        query_digest: h,
        information_contract_digest: h,
        deadline: 1,
        nodes: vec![
            node(
                "root",
                RiccatiGraphNodeKindV1::Decision {
                    legal_catalog: vec![id("wait")],
                    actions: vec![RiccatiGraphActionV1 {
                        action_id: id("wait"),
                        conditional_law_digest: prediction.estimate_digest,
                        sample_count: 1,
                        duration: 0,
                        terminal_fee_q32: FixedQ32::ZERO,
                        children: vec![RiccatiGraphEdgeV1 {
                            child: 1,
                            outcome: FixedQ32::ZERO,
                        }],
                    }],
                },
            ),
            node(
                "terminal",
                RiccatiGraphNodeKindV1::Terminal {
                    gross_assessment_q32: FixedQ32::from_raw(-(1_i64 << 32)),
                    evidence_digest: h,
                },
            ),
        ],
    };
    (model, graph)
}

fn head(zero_task_output: bool) -> LoadedTaskHeadV1 {
    let mut words = vec![0.0_f32; 10249];
    if !zero_task_output {
        for (column, value) in [
            (0, 2.0),
            (512, -3.0),
            (1024, 5.0),
            (1536, 7.0),
            (2048, 11.0),
        ] {
            words[6149 + column] = value;
        }
    }
    let bytes: Vec<u8> = words.iter().flat_map(|word| word.to_le_bytes()).collect();
    let h = digest(b"authored-native-layout-head");
    let manifest = format!(
        r#"{{"schema":"hepta.native-task-head.v1","numeric_profile":"f32-io-f64-accum-gelu-erf-v1",
"state_contract":"zero_state_only","mode":"SHADOW_ONLY","authority":"DENY_ALL",
"feature_layout":"concat-text-image-product-absolute-difference-cosine-v1",
"feature_identity":{{"encoder_sha256":"{h}","checkpoint_revision":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
"preprocess_sha256":"{h}","generation":1,"scope_id":"layout-test","purpose":"research","revocation_epoch":0}},
"width":2049,"state_width":1,"adapter_rank":1,"task_count":2,"required_present_mask":3,
"temperature":1.0,"confidence_threshold":0.75,"source_head_manifest_sha256":"{h}",
"source_head_weights_sha256":"{h}","weights_sha256":"{}","weights_bytes":{}}}"#,
        Digest32::of_bytes(&bytes),
        bytes.len(),
    );
    must(LoadedTaskHeadV1::from_artifact(
        manifest.as_bytes(),
        &bytes,
        digest(manifest.as_bytes()),
    ))
}

pub(super) fn prepare_with(
    account: &EpisodeWorkAccountV1,
    zero: bool,
) -> (
    EpisodeRiccatiGraphV1,
    RiccatiTaskHeadPullbackProgressV1,
    TaskFeatureLayoutRequestV1,
) {
    let (model, graph) = graph();
    let mut owner = must(EpisodeRiccatiGraphV1::new(account));
    must(owner.solve(&model, &graph));
    let head = head(zero);
    let mut words = vec![0.0_f32; 2049];
    words[0] = 1.0;
    words[513] = 1.0;
    words[1536] = 1.0;
    words[1537] = 1.0;
    let seed = TaskHeadPullbackSeedV1 {
        manifest_sha256: head.manifest_sha256(),
        feature_words_digest: must(task_head_pullback_feature_digest_v1(
            &words, /*present_mask*/ 3,
        )),
        present_mask: 3,
        logits: vec![must(Interval::point(/*value*/ 1.0)), Interval::zero()],
        probabilities: vec![Interval::zero(); 2],
    };
    let mut parent = RiccatiTaskHeadPullbackProgressV1::default();
    must(owner.continuous_native_task_head_pullback(
        &head,
        &words,
        head.feature_identity(),
        /*present_mask*/ 3,
        &seed,
        &mut parent,
    ));
    let binding = parent.numeric_progress().binding().unwrap();
    let h = digest(b"declared-layout-training-row");
    let request = TaskFeatureLayoutRequestV1 {
        producer_receipt_digest: h,
        source_split_digest: h,
        pair_digest: h,
        text_record_digest: h,
        image_record_digest: h,
        split: TaskFeatureLayoutSplitV1::Training,
        head_manifest_digest: binding.manifest_sha256,
        head_seed_digest: binding.seed_digest,
        feature_words_digest: binding.feature_words_digest,
    };
    (owner, parent, request)
}

pub(super) fn prepare(
    zero: bool,
) -> (
    EpisodeWorkAccountV1,
    EpisodeRiccatiGraphV1,
    RiccatiTaskHeadPullbackProgressV1,
    TaskFeatureLayoutRequestV1,
) {
    let control = must(WorkControlV1::new(
        /*max_duration_millis*/ 10_000,
        /*max_operations*/ 200_000_000,
    ))
    .0;
    let account = EpisodeWorkAccountV1::new(control);
    let (owner, parent, request) = prepare_with(&account, zero);
    (account, owner, parent, request)
}
