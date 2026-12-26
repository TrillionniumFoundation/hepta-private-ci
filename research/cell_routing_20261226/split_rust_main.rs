//! Bounded offline split qualification. This binary cannot select or deploy a topology.
#![forbid(unsafe_code)]

mod proposal;
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use serde::{Deserialize, Serialize};
use std::{
    error::Error,
    io::{self, Read},
};

type R<T> = Result<T, Box<dyn Error>>;
const Q: i64 = 1 << 24;
fn d(t: &str) -> Digest32 {
    Digest32::of_bytes(t.as_bytes())
}
fn id(t: &str) -> StableId {
    match StableId::new(t) {
        Ok(v) => v,
        Err(e) => panic!("invalid fixture id {e}"),
    }
}
fn word(x: u64, j: usize) -> usize {
    ((x >> j) & 1) as usize
}
fn sha(w: &[i64]) -> Digest32 {
    Digest32::of_bytes(&w.iter().flat_map(|v| v.to_le_bytes()).collect::<Vec<_>>())
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Node {
    index: usize,
    bit: i32,
    n: usize,
    key: String,
    stats: String,
    weight: String,
    w: Vec<i64>,
    probe: Vec<u64>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Panel {
    name: String,
    encoder: String,
    actions: usize,
    nodes: Vec<Node>,
    development: Vec<u64>,
    test: Vec<u64>,
}
#[derive(Serialize)]
struct Review {
    node: usize,
    head: String,
    dev: (usize, String),
    test: (usize, String),
    proposal: Option<proposal::Proof>,
}
struct PassThrough(usize);

impl SharedEncoderDriver for PassThrough {
    fn encode(
        &mut self,
        req: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.0 += 1;
        Ok(SharedEncoderOutputV1 {
            request_id: req.request_id.clone(),
            generation: req.generation,
            encoder_digest: req.encoder_digest,
            input_digest: req.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&req.input_features_q24),
            feature_vector_q24: req.input_features_q24.clone(),
        })
    }
}

impl Panel {
    fn node(&self, i: usize) -> &Node {
        &self.nodes[self
            .nodes
            .binary_search_by_key(&i, |v| v.index)
            .unwrap_or_else(|_| panic!("unknown node"))]
    }
    fn included(&self, mut i: usize, x: u64) -> bool {
        while i > 1 {
            let split = self.node(i / 2).bit;
            assert!((0..64).contains(&split));
            if word(x, split as usize) != i % 2 {
                return false;
            }
            i /= 2;
        }
        true
    }
    fn head(&self, node: &Node) -> R<CellHeadV1> {
        let width = self.actions;
        let name = id(&format!("cell:{:02}", node.index));
        let gen_no = Generation::new(u64::from(node.index.ilog2() + 1))?;
        let encoder = self.encoder.parse()?;
        assert_eq!(node.w.len(), 65 * width);
        assert_eq!(sha(&node.w).to_string(), node.weight);
        let mut weights = vec![0; 64 * (width + 2)];
        let mut bias = vec![0; width + 2];
        for j in 0..width {
            for k in 0..64 {
                weights[j * 64 + k] = node.w[k * width + j];
            }
            bias[j] = node.w[64 * width + j];
        }
        let digest =
            canonical_cell_head_digest_v1(&name, gen_no, encoder, 64, width, &weights, &bias, 0);
        Ok(CellHeadV1::new(
            name, gen_no, encoder, digest, 64, width, weights, bias, 0,
        )?)
    }
    fn logits(&self, node: &Node, h: &CellHeadV1, xs: &[u64], kind: &str) -> R<Vec<i64>> {
        let mut enc =
            SharedEncoderOwnerV1::new(h.encoder_digest(), h.generation(), PassThrough(0))?;
        let mut out = Vec::new();
        for (i, &x) in xs.iter().enumerate() {
            if !self.included(node.index, x) {
                continue;
            }
            let f: Vec<i64> = (0..64).map(|j| word(x, j) as i64 * Q).collect();
            let request = SharedEncoderRequestV1 {
                request_id: id(&format!("{}:{kind}:{}:{i}", self.name, node.index)),
                generation: h.generation(),
                encoder_digest: h.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(&f),
                input_features_q24: f,
            };
            let features = enc.encode_for_cells(&request, std::slice::from_ref(h.cell_id()))?;
            let result = h.evaluate(&features)?;
            assert!(!result.abstain && result.value_q24 == 0 && result.uncertainty_q24 == 0);
            out.extend_from_slice(&result.action_logits_q24);
        }
        Ok(out)
    }
    fn review(&self, node: &Node) -> R<Review> {
        let head = self.head(node)?;
        let dev = self.logits(node, &head, &self.development, "development")?;
        let dev_hash = sha(&dev);
        let proposal = if node.bit < 0 {
            None
        } else {
            Some(proposal::assess(
                self,
                node,
                &head,
                dev_hash,
                dev.len() / self.actions,
            )?)
        };
        let test = self.logits(node, &head, &self.test, "test")?;
        Ok(Review {
            node: node.index,
            head: head.head_digest().to_string(),
            dev: (dev.len() / self.actions, dev_hash.to_string()),
            test: (test.len() / self.actions, sha(&test).to_string()),
            proposal,
        })
    }
}

fn main() -> R<()> {
    let mut raw = Vec::new();
    io::stdin().take(1024 * 1024 + 1).read_to_end(&mut raw)?;
    assert!(raw.len() <= 1024 * 1024);
    let panel: Panel = serde_json::from_slice(&raw)?;
    assert!((5..=16).contains(&panel.actions) && panel.nodes.len() <= 31);
    assert!(
        !panel.development.is_empty()
            && panel.development.len() <= 8192
            && panel.test.len() <= 8192
    );
    let mut seen = std::collections::BTreeSet::new();
    for v in &panel.nodes {
        assert!((1..=31).contains(&v.index) && seen.insert(v.index) && (-1..64).contains(&v.bit));
        assert!((1..=65_536).contains(&v.n) && v.probe.len() <= 2);
    }
    assert!(seen.contains(&1) && panel.nodes.windows(2).all(|z| z[0].index < z[1].index));
    for n in &panel.nodes {
        assert!(n.index == 1 || seen.contains(&(n.index / 2)));
        for i in 2 * n.index..=2 * n.index + 1 {
            assert_eq!(seen.contains(&i), n.bit >= 0);
        }
    }
    let output = panel
        .nodes
        .iter()
        .map(|n| panel.review(n))
        .collect::<R<Vec<_>>>()?;
    serde_json::to_writer(io::stdout().lock(), &output)?;
    Ok(())
}
