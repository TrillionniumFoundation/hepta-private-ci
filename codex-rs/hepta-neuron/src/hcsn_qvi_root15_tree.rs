//! A fully admitted finite tree over the frozen root15 feature profile.
use crate::HcsnQviAllBoundaryControlBindingV2;
use codex_hepta_types::Digest32;

pub const HCSN_QVI_ROOT15_TREE_FEATURE_PROFILE_V1: &str =
    "hepta.hcsn.qvi.root15.v1.boundary8.encoded5.zero.remaining37over38";
pub const HCSN_QVI_ROOT15_TREE_MAX_TESTS_V1: usize = 4;
pub const HCSN_QVI_ROOT15_TREE_MAX_NODES_V1: usize = 31;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum HcsnQviRoot15TreeNodeV1 {
    Leaf {
        route_index: u8,
    },
    Test {
        feature: u8,
        threshold_bits: u64,
        left: usize,
        right: usize,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnQviRoot15TreeParametersV1 {
    pub feature_profile: String,
    pub control_digest: Digest32,
    pub model_binding: HcsnQviAllBoundaryControlBindingV2,
    pub nodes: Vec<HcsnQviRoot15TreeNodeV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviRoot15TreeErrorV1 {
    Envelope,
    Profile,
    Binding,
    NodeCount,
    Route,
    Feature,
    Threshold,
    Edge,
    Shape,
    Depth,
}

impl std::fmt::Display for HcsnQviRoot15TreeErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "root15 tree rejected: {self:?}")
    }
}
impl std::error::Error for HcsnQviRoot15TreeErrorV1 {}

/// Immutable validated content. The digest binds words, structure and model IDs;
/// it is not an authenticity certificate for an external training artifact.
pub struct HcsnQviRoot15TreeV1 {
    parameters: HcsnQviRoot15TreeParametersV1,
    digest: Digest32,
}

impl HcsnQviRoot15TreeV1 {
    pub fn from_parameters(
        parameters: HcsnQviRoot15TreeParametersV1,
    ) -> Result<Self, HcsnQviRoot15TreeErrorV1> {
        use HcsnQviRoot15TreeErrorV1 as E;
        if parameters.feature_profile != HCSN_QVI_ROOT15_TREE_FEATURE_PROFILE_V1 {
            return Err(E::Profile);
        }
        let binding = parameters.model_binding;
        if [
            parameters.control_digest,
            binding.checkpoint_digest,
            binding.previous_checkpoint_digest,
            binding.run_identity_digest,
            binding.output_model_digest,
        ]
        .iter()
        .any(|digest| digest.is_zero())
        {
            return Err(E::Binding);
        }
        let count = parameters.nodes.len();
        if count == 0 || count > HCSN_QVI_ROOT15_TREE_MAX_NODES_V1 {
            return Err(E::NodeCount);
        }
        for node in &parameters.nodes {
            match node {
                HcsnQviRoot15TreeNodeV1::Leaf { route_index } => {
                    if *route_index > 6 {
                        return Err(E::Route);
                    }
                }
                HcsnQviRoot15TreeNodeV1::Test {
                    feature,
                    threshold_bits,
                    left,
                    right,
                } => {
                    if *feature >= 15 {
                        return Err(E::Feature);
                    }
                    if !f64::from_bits(*threshold_bits).is_finite() {
                        return Err(E::Threshold);
                    }
                    if *left >= count || *right >= count || left == right {
                        return Err(E::Edge);
                    }
                }
            }
        }
        let mut visited = [false; HCSN_QVI_ROOT15_TREE_MAX_NODES_V1];
        visit(&parameters.nodes, 0, 0, &mut visited)?;
        if visited[..count].iter().any(|seen| !seen) {
            return Err(E::Shape);
        }
        let digest = Digest32::of_bytes(&parameters.encode());
        Ok(Self { parameters, digest })
    }

    pub fn parameters(&self) -> &HcsnQviRoot15TreeParametersV1 {
        &self.parameters
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn encode(&self) -> Vec<u8> {
        self.parameters.encode()
    }
}

fn visit(
    nodes: &[HcsnQviRoot15TreeNodeV1],
    index: usize,
    depth: usize,
    visited: &mut [bool; HCSN_QVI_ROOT15_TREE_MAX_NODES_V1],
) -> Result<(), HcsnQviRoot15TreeErrorV1> {
    if visited[index] {
        return Err(HcsnQviRoot15TreeErrorV1::Shape);
    }
    visited[index] = true;
    if let HcsnQviRoot15TreeNodeV1::Test { left, right, .. } = &nodes[index] {
        if depth >= HCSN_QVI_ROOT15_TREE_MAX_TESTS_V1 {
            return Err(HcsnQviRoot15TreeErrorV1::Depth);
        }
        visit(nodes, *left, depth + 1, visited)?;
        visit(nodes, *right, depth + 1, visited)?;
    }
    Ok(())
}

#[path = "hcsn_qvi_root15_tree_codec.rs"]
mod codec;
