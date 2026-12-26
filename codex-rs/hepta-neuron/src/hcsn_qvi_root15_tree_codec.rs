//! Exact bounded HCSNT400 encoding; no JSON re-parsing of threshold words.
use super::*;

const MAGIC: &[u8; 8] = b"HCSNT400";
const HEADER: usize = 184;
const NODE: usize = 24;

impl HcsnQviRoot15TreeParametersV1 {
    pub(super) fn encode(&self) -> Vec<u8> {
        let mut bytes = MAGIC.to_vec();
        bytes.extend_from_slice(&1_u32.to_be_bytes());
        bytes.extend_from_slice(&1_u32.to_be_bytes());
        for digest in [
            self.control_digest,
            self.model_binding.checkpoint_digest,
            self.model_binding.previous_checkpoint_digest,
            self.model_binding.run_identity_digest,
            self.model_binding.output_model_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&(self.nodes.len() as u32).to_be_bytes());
        bytes.extend_from_slice(&[0; 4]);
        for node in &self.nodes {
            let mut record = [0; NODE];
            match node {
                HcsnQviRoot15TreeNodeV1::Leaf { route_index } => {
                    record[1] = *route_index;
                }
                HcsnQviRoot15TreeNodeV1::Test {
                    feature,
                    threshold_bits,
                    left,
                    right,
                } => {
                    record[0] = 1;
                    record[1] = *feature;
                    record[4..8].copy_from_slice(&(*left as u32).to_be_bytes());
                    record[8..12].copy_from_slice(&(*right as u32).to_be_bytes());
                    record[16..24].copy_from_slice(&threshold_bits.to_le_bytes());
                }
            }
            bytes.extend_from_slice(&record);
        }
        bytes
    }
}

impl HcsnQviRoot15TreeV1 {
    pub fn decode(bytes: &[u8]) -> Result<Self, HcsnQviRoot15TreeErrorV1> {
        let error = HcsnQviRoot15TreeErrorV1::Envelope;
        if bytes.len() < HEADER
            || &bytes[..8] != MAGIC
            || bytes[8..12] != 1_u32.to_be_bytes()
            || bytes[12..16] != 1_u32.to_be_bytes()
            || bytes[180..184] != [0; 4]
        {
            return Err(error);
        }
        let u32_at = |offset: usize| {
            let mut word = [0; 4];
            word.copy_from_slice(&bytes[offset..offset + 4]);
            u32::from_be_bytes(word) as usize
        };
        let count = u32_at(176);
        if count == 0
            || count > HCSN_QVI_ROOT15_TREE_MAX_NODES_V1
            || bytes.len() != HEADER + count * NODE
        {
            return Err(error);
        }
        let digest_at = |offset: usize| {
            let mut word = [0; 32];
            word.copy_from_slice(&bytes[offset..offset + 32]);
            Digest32::from_array(word)
        };
        let mut nodes = Vec::with_capacity(count);
        for record in bytes[HEADER..].chunks_exact(NODE) {
            if record[2..4] != [0; 2] || record[12..16] != [0; 4] {
                return Err(error);
            }
            let node = match record[0] {
                0 => {
                    if record[4..24].iter().any(|byte| *byte != 0) {
                        return Err(error);
                    }
                    HcsnQviRoot15TreeNodeV1::Leaf {
                        route_index: record[1],
                    }
                }
                1 => {
                    let mut left = [0; 4];
                    left.copy_from_slice(&record[4..8]);
                    let mut right = [0; 4];
                    right.copy_from_slice(&record[8..12]);
                    let mut threshold = [0; 8];
                    threshold.copy_from_slice(&record[16..24]);
                    HcsnQviRoot15TreeNodeV1::Test {
                        feature: record[1],
                        threshold_bits: u64::from_le_bytes(threshold),
                        left: u32::from_be_bytes(left) as usize,
                        right: u32::from_be_bytes(right) as usize,
                    }
                }
                _ => return Err(error),
            };
            nodes.push(node);
        }
        Self::from_parameters(HcsnQviRoot15TreeParametersV1 {
            feature_profile: HCSN_QVI_ROOT15_TREE_FEATURE_PROFILE_V1.to_owned(),
            control_digest: digest_at(16),
            model_binding: HcsnQviAllBoundaryControlBindingV2 {
                checkpoint_digest: digest_at(48),
                previous_checkpoint_digest: digest_at(80),
                run_identity_digest: digest_at(112),
                output_model_digest: digest_at(144),
            },
            nodes,
        })
    }
}
