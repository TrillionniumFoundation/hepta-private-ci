//! Synthetic fixtures only; no dataset, trained-tree choice or oracle target.
use crate::*;
use codex_hepta_types::Digest32;

pub(crate) type TestResult = Result<(), Box<dyn std::error::Error>>;

pub(crate) fn output_model() -> Result<HcsnQviBoundaryOutputModelV2, HcsnQviBoundaryOutputErrorV2> {
    HcsnQviBoundaryOutputModelV2::from_parameters(HcsnQviBoundaryOutputParametersV2 {
        checkpoint_digest: Digest32::of_bytes(b"tree400-synthetic-checkpoint"),
        source_checkpoint_digest: Digest32::of_bytes(b"tree400-synthetic-parent"),
        observed_fit_mean: [0.0; 64],
        encoder_weights: std::array::from_fn(|i| {
            std::array::from_fn(|j| (i + j + 1) as f64 / 1024.0)
        }),
        encoder_bias: [0.1, -0.1, 0.2, -0.2, 0.05],
        body: std::array::from_fn(|i| if i < 20 { 0.7 } else { 0.0 }),
        initial_boundary: std::array::from_fn(|i| {
            std::array::from_fn(|j| (i + j + 1) as f64 / 128.0)
        }),
        head_weights: std::array::from_fn(|i| std::array::from_fn(|j| (i + j + 1) as f64 / 64.0)),
        head_bias: [0.0; 42],
    })
}

pub(crate) fn control(
    output: HcsnQviBoundaryOutputModelV2,
) -> Result<HcsnQviAllBoundaryControlModelV2, HcsnQviAllBoundaryControlErrorV2> {
    let binding = HcsnQviAllBoundaryControlBindingV2 {
        checkpoint_digest: output.parameters().checkpoint_digest,
        previous_checkpoint_digest: output.parameters().source_checkpoint_digest,
        run_identity_digest: Digest32::of_bytes(b"tree400-synthetic-run"),
        output_model_digest: output.digest(),
    };
    HcsnQviAllBoundaryControlModelV2::from_parameters(
        output,
        HcsnQviAllBoundaryControlParametersV2 {
            binding,
            driver_raw: [[0.7, -0.3, 0.2, 0.1, -0.2], [-0.6, 0.2, -0.1, 0.3, 0.1]],
            actor_weights: [[0.0; 3]; 15],
            actor_bias: [0.0, 1.0, 0.0],
        },
        binding,
    )
}

pub(crate) fn observed() -> HcsnQviObservedImageV1 {
    let mut pixels = [0.0; 64];
    pixels[0] = 0.75;
    pixels[2] = 0.25;
    HcsnQviObservedImageV1 {
        source_digest: Digest32::of_bytes(b"tree400-observed"),
        pixels,
    }
}

pub(crate) fn flat_words(state: &hcsn_qvi::State) -> Vec<u64> {
    state
        .boundary
        .iter()
        .chain(state.active.iter().flatten())
        .chain(state.age.iter().flatten())
        .chain(&state.escape)
        .map(|x| x.to_bits())
        .collect()
}

pub(crate) fn chain(depth: usize, route_index: u8) -> Vec<HcsnQviRoot15TreeNodeV1> {
    use HcsnQviRoot15TreeNodeV1::Leaf;
    use HcsnQviRoot15TreeNodeV1::Test;
    fn append(nodes: &mut Vec<HcsnQviRoot15TreeNodeV1>, depth: usize, route: u8) -> usize {
        let index = nodes.len();
        nodes.push(Leaf { route_index: route });
        if depth > 0 {
            let deeper = append(nodes, depth - 1, route);
            let other = nodes.len();
            nodes.push(Leaf { route_index: 0 });
            let go_left = depth.is_multiple_of(2);
            nodes[index] = Test {
                feature: 13,
                threshold_bits: if go_left {
                    (-0.0_f64).to_bits()
                } else {
                    (-1.0_f64).to_bits()
                },
                left: if go_left { deeper } else { other },
                right: if go_left { other } else { deeper },
            };
        }
        index
    }
    let mut nodes = Vec::new();
    append(&mut nodes, depth, route_index);
    nodes
}

pub(crate) fn parameters(
    model: &HcsnQviAllBoundaryControlModelV2,
    nodes: Vec<HcsnQviRoot15TreeNodeV1>,
) -> HcsnQviRoot15TreeParametersV1 {
    HcsnQviRoot15TreeParametersV1 {
        feature_profile: HCSN_QVI_ROOT15_TREE_FEATURE_PROFILE_V1.to_owned(),
        control_digest: model.digest(),
        model_binding: model.parameters().binding,
        nodes,
    }
}
