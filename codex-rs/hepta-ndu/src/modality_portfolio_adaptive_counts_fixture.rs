//! A NEW order-independent synthetic task; the old first-action tree is unchanged.
//! Counts quotient the declared task law, not arbitrary encoder/provenance state.
//! Model fitting and fixture construction precede the admitted episode boundary.
use super::*;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;

const INITIAL_MACS: u64 = 347_648;
const REFINE_MACS: u64 = 8_704;
const EMIT_MACS: u64 = 330_240;

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
enum Phase {
    Plan,
    Ready,
    Terminal,
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct Key {
    phase: Phase,
    counts: [u8; 4],
}

impl Key {
    fn new(phase: Phase, history: &[usize]) -> Self {
        let mut counts = [0; 4];
        for &modality in history {
            counts[modality] += 1;
        }
        Self { phase, counts }
    }

    fn depth(self) -> u8 {
        self.counts.iter().sum()
    }

    fn clock(self) -> u8 {
        let r = self.depth();
        match self.phase {
            Phase::Plan => 2 * r,
            Phase::Ready => 2 * r + 1,
            Phase::Terminal => 2 * r + 2,
        }
    }

    fn cost(self) -> i64 {
        let r = i64::from(self.depth());
        let plans = if self.phase == Phase::Plan { r } else { r + 1 };
        let services = if self.phase == Phase::Terminal {
            r + 1
        } else {
            r
        };
        PREFIX + plans * PLAN_FEE + services * SERVICE_FEE
    }

    fn macs(self) -> u64 {
        INITIAL_MACS
            - REFINE_MACS * u64::from(self.depth())
            - if self.phase == Phase::Terminal {
                EMIT_MACS
            } else {
                0
            }
    }

    fn gross(self) -> Option<i64> {
        if self.phase != Phase::Terminal {
            return None;
        }
        Some(match self.depth() {
            0 => -2 * UNIT,
            1 if self.counts[2] == 1 => -UNIT / 2,
            1 => -3 * UNIT / 2,
            2 if self.counts[2] > 0 => -UNIT,
            2 => -2 * UNIT,
            _ => panic!("fixed two-refinement task"),
        })
    }

    fn model_key(self) -> String {
        let kind = if self.phase == Phase::Terminal {
            "terminal"
        } else {
            "event"
        };
        let [text, audio, image, video] = self.counts;
        format!("adaptive-counts-{kind}-{text}-{audio}-{image}-{video}")
    }
}

#[derive(Clone, Copy, Debug)]
struct SourceEdge {
    from: usize,
    slot: usize,
    to: usize,
}

struct SourceTree {
    graph: RiccatiGraphV1,
    keys: Vec<Key>,
    samples: Vec<WorldModelSampleV1>,
    edges: Vec<SourceEdge>,
}

impl SourceTree {
    fn node(
        &mut self,
        phase: Phase,
        history: &[usize],
        first: &NduPreferencePayloadV1,
        next: &NduPreferencePayloadV1,
    ) -> usize {
        let key = Key::new(phase, history);
        let mut name = if phase == Phase::Terminal {
            "adaptive-tree-terminal".to_owned()
        } else {
            "adaptive-tree-event".to_owned()
        };
        for modality in history {
            name.push_str(&format!("-{modality}"));
        }
        let p = if history.is_empty() { first } else { next };
        let mut node = point(&name, key.clock(), key.cost(), p, key.gross());
        node.pending_digest = hash(&format!("adaptive-phase:{phase:?}"));
        node.eligibility_digest = hash(&format!("adaptive-menu:{phase:?}:{}", key.macs()));
        let index = self.graph.nodes.len();
        self.graph.nodes.push(node);
        self.keys.push(key);
        index
    }

    fn edge(&mut self, from: usize, action: &str, to: usize, fee: i64) {
        let slot = match &self.graph.nodes[from].kind {
            RiccatiGraphNodeKindV1::Decision { actions, .. } => actions.len(),
            _ => panic!("source decision"),
        };
        edge(&mut self.graph, &mut self.samples, from, action, to, fee);
        self.edges.push(SourceEdge { from, slot, to });
    }
}

/// Original observations plus an explicit pushforward; no observations are cut.
pub(super) struct CountsFixture {
    pub(super) model: JointWorldModelV1,
    pub(super) graph: RiccatiGraphV1,
    pub(super) image_plan: usize,
    pub(super) image_ready: usize,
    pub(super) image_terminal: usize,
    source: SourceTree,
    keys: Vec<Key>,
    source_to_node: Vec<usize>,
    row_origins: Vec<Vec<Vec<usize>>>,
    mapped_samples: Vec<WorldModelSampleV1>,
    terminal_origins: Vec<Vec<Digest32>>,
}

fn expanded_tree(first: &NduPreferencePayloadV1, next: &NduPreferencePayloadV1) -> SourceTree {
    let mut tree = SourceTree {
        graph: RiccatiGraphV1 {
            model_id: id("adaptive-order-free-source-tree"),
            dataset_digest: hash("unfitted-expanded-synthetic-task"),
            model_digest: hash("expanded-tree-is-not-evaluated"),
            objective_digest: first.objective_digest,
            units_digest: mapping(first).units_digest,
            query_digest: parameters().q_digest,
            information_contract_digest: hash("order-free-two-refinement-source-task-v1"),
            deadline: 6,
            nodes: Vec::new(),
        },
        keys: Vec::new(),
        samples: Vec::new(),
        edges: Vec::new(),
    };
    let root = tree.node(Phase::Ready, &[], first, next);
    let terminal = tree.node(Phase::Terminal, &[], first, next);
    tree.edge(root, "emit", terminal, SERVICE_FEE);
    let mut first_level = Vec::new();
    for modality in 0..4 {
        let history = vec![modality];
        let plan = tree.node(Phase::Plan, &history, first, next);
        let ready = tree.node(Phase::Ready, &history, first, next);
        tree.edge(plan, "plan", ready, PLAN_FEE);
        tree.edge(root, ACTIONS[modality + 1], plan, SERVICE_FEE);
        first_level.push((history, ready));
    }
    let mut second_level = Vec::new();
    for (history, parent) in first_level {
        let terminal = tree.node(Phase::Terminal, &history, first, next);
        tree.edge(parent, "emit", terminal, SERVICE_FEE);
        for modality in 0..4 {
            let mut history = history.clone();
            history.push(modality);
            let plan = tree.node(Phase::Plan, &history, first, next);
            let ready = tree.node(Phase::Ready, &history, first, next);
            tree.edge(plan, "plan", ready, PLAN_FEE);
            tree.edge(parent, ACTIONS[modality + 1], plan, SERVICE_FEE);
            second_level.push((history, ready));
        }
    }
    for (history, parent) in second_level {
        let terminal = tree.node(Phase::Terminal, &history, first, next);
        tree.edge(parent, "emit", terminal, SERVICE_FEE);
    }
    assert_eq!(
        (tree.graph.nodes.len(), tree.edges.len(), tree.samples.len()),
        (62, 61, 61)
    );
    tree
}

fn put_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(&(value.as_str().len() as u32).to_be_bytes());
    bytes.extend_from_slice(value.as_str().as_bytes());
}

fn put_sample(bytes: &mut Vec<u8>, sample: &WorldModelSampleV1) {
    for id in [
        &sample.sample_id,
        &sample.state_id,
        &sample.action_id,
        &sample.next_state_id,
    ] {
        put_id(bytes, id);
    }
    bytes.extend_from_slice(&sample.outcome.raw().to_be_bytes());
    bytes.extend_from_slice(sample.evidence_digest.as_array());
}

pub(super) fn counts_fixture(
    first: &NduPreferencePayloadV1,
    next: &NduPreferencePayloadV1,
) -> CountsFixture {
    assert_eq!(first.objective_digest, next.objective_digest);
    assert_eq!(mapping(first).units_digest, mapping(next).units_digest);
    let mut source = expanded_tree(first, next);
    let mut graph = source.graph.clone();
    graph.model_id = id("adaptive-counts-quotient-model");
    graph.information_contract_digest =
        hash("order-free-task-v1:rank-clock-C-P-MAC:full-menu:all-source-evidence");
    graph.nodes.clear();
    let mut keys = Vec::new();
    let mut source_to_node = Vec::new();
    let mut terminal_origins: Vec<Vec<Digest32>> = Vec::new();
    let mut by_key = BTreeMap::new();
    for (i, key) in source.keys.iter().copied().enumerate() {
        let index = *by_key.entry(key).or_insert_with(|| {
            let index = graph.nodes.len();
            let mut node = source.graph.nodes[i].clone();
            node.state_id = id(&key.model_key());
            node.public_information_digest = hash(&format!(
                "adaptive-counts-public:{:?}:{}:{}",
                key,
                key.clock(),
                key.cost(),
            ));
            if let RiccatiGraphNodeKindV1::Decision {
                legal_catalog,
                actions,
            } = &mut node.kind
            {
                legal_catalog.clear();
                actions.clear();
            }
            graph.nodes.push(node);
            keys.push(key);
            terminal_origins.push(Vec::new());
            index
        });
        source_to_node.push(index);
        if let RiccatiGraphNodeKindV1::Terminal {
            evidence_digest, ..
        } = &source.graph.nodes[i].kind
        {
            terminal_origins[index].push(*evidence_digest);
        }
    }
    for (node, origins) in graph.nodes.iter_mut().zip(&mut terminal_origins) {
        if let RiccatiGraphNodeKindV1::Terminal {
            evidence_digest, ..
        } = &mut node.kind
        {
            origins.sort_by(|a, b| a.as_array().cmp(b.as_array()));
            let mut bytes = b"hepta.test.adaptive-counts.terminal-origins.v1\0".to_vec();
            for digest in origins {
                bytes.extend_from_slice(digest.as_array());
            }
            *evidence_digest = Digest32::of_bytes(&bytes);
        }
    }
    let mut row_origins: Vec<Vec<Vec<usize>>> = vec![Vec::new(); graph.nodes.len()];
    let mut mapped_samples = Vec::new();
    for (i, original) in source.edges.iter().enumerate() {
        let from = source_to_node[original.from];
        let to = source_to_node[original.to];
        let RiccatiGraphNodeKindV1::Decision {
            actions: source_actions,
            ..
        } = &source.graph.nodes[original.from].kind
        else {
            panic!("source decision")
        };
        let original_action = &source_actions[original.slot];
        let RiccatiGraphNodeKindV1::Decision {
            legal_catalog,
            actions,
        } = &mut graph.nodes[from].kind
        else {
            panic!("quotient decision")
        };
        let slot = actions
            .iter()
            .position(|row| row.action_id == original_action.action_id)
            .unwrap_or_else(|| {
                let mut row = original_action.clone();
                row.sample_count = 0;
                row.children[0].child = to;
                legal_catalog.push(row.action_id.clone());
                actions.push(row);
                row_origins[from].push(Vec::new());
                actions.len() - 1
            });
        assert_eq!(actions[slot].children[0].child, to);
        assert_eq!(actions[slot].duration, original_action.duration);
        assert_eq!(
            actions[slot].terminal_fee_q32,
            original_action.terminal_fee_q32
        );
        actions[slot].sample_count += 1;
        row_origins[from][slot].push(i);
        let mut sample = source.samples[i].clone();
        sample.state_id = graph.nodes[from].state_id.clone();
        sample.next_state_id = graph.nodes[to].state_id.clone();
        mapped_samples.push(sample);
    }
    let mut source_bytes = b"hepta.test.adaptive-order-free.source.v1\0".to_vec();
    for sample in &source.samples {
        put_sample(&mut source_bytes, sample);
    }
    for (node, key) in source.graph.nodes.iter().zip(&source.keys) {
        source_bytes.extend_from_slice(&key.counts);
        source_bytes.push(key.clock());
        source_bytes.extend_from_slice(&key.cost().to_be_bytes());
        source_bytes.extend_from_slice(&key.macs().to_be_bytes());
        source_bytes.extend_from_slice(node.preference_digest.as_array());
        if let RiccatiGraphNodeKindV1::Terminal {
            gross_assessment_q32,
            evidence_digest,
        } = &node.kind
        {
            source_bytes.extend_from_slice(&gross_assessment_q32.raw().to_be_bytes());
            source_bytes.extend_from_slice(evidence_digest.as_array());
        }
    }
    source.graph.dataset_digest = Digest32::of_bytes(&source_bytes);
    let mut mapped_bytes = b"hepta.test.adaptive-counts.pushforward.v1\0".to_vec();
    mapped_bytes.extend_from_slice(source.graph.dataset_digest.as_array());
    for (&target, node) in source_to_node.iter().zip(&source.graph.nodes) {
        mapped_bytes.extend_from_slice(&(target as u32).to_be_bytes());
        put_id(&mut mapped_bytes, &node.state_id);
    }
    for sample in &mapped_samples {
        put_sample(&mut mapped_bytes, sample);
    }
    graph.dataset_digest = Digest32::of_bytes(&mapped_bytes);
    let model = must(fit_joint_transition_model_controlled_v1(
        graph.model_id.clone(),
        graph.dataset_digest,
        mapped_samples.clone(),
        &graph_control(),
    ));
    for node in &mut graph.nodes {
        if let RiccatiGraphNodeKindV1::Decision { actions, .. } = &mut node.kind {
            for action in actions {
                let prediction = must(predict_joint_transition(
                    &model,
                    &node.state_id,
                    &action.action_id,
                ));
                graph.model_digest = prediction.model_digest;
                action.conditional_law_digest = prediction.estimate_digest;
                assert_eq!(prediction.sample_count, action.sample_count);
                assert_eq!(prediction.atoms.len(), 1);
            }
        }
    }
    let image = [0, 0, 1, 0];
    let find = |phase| {
        keys.iter()
            .position(|key| key.phase == phase && key.counts == image)
            .unwrap()
    };
    let image_plan = find(Phase::Plan);
    let image_ready = find(Phase::Ready);
    let image_terminal = find(Phase::Terminal);
    let result = CountsFixture {
        model,
        image_plan,
        image_ready,
        image_terminal,
        graph,
        source,
        keys,
        source_to_node,
        row_origins,
        mapped_samples,
        terminal_origins,
    };
    result.assert_structure_and_provenance();
    result
}
