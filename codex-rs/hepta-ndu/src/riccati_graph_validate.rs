use std::collections::BTreeSet;

use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::RICCATI_GRAPH_MAX_EDGES_V1;
use super::RICCATI_GRAPH_MAX_NODES_V1;
use super::RICCATI_GRAPH_MAX_RETAINED_SAMPLES_V1;
use super::RICCATI_GRAPH_MAX_ROWS_V1;
use super::RiccatiGraphErrorV1;
use super::RiccatiGraphNodeKindV1;
use super::RiccatiGraphV1;
use super::riccati_graph_profile_digest_v1;
use super::solve::charge;
use crate::RICCATI_COUNTED_MAX_ATOMS_V1;
use crate::RICCATI_COUNTED_MAX_SAMPLES_V1;
use crate::RICCATI_MAX_CLOCK_V1;
use crate::riccati_terminal_assessment_v1;

const Q: i64 = 1_i64 << 32;

pub(super) fn check(
    graph: &RiccatiGraphV1,
    control: &WorkControlV1,
    work: &mut u64,
) -> Result<(Digest32, usize), RiccatiGraphErrorV1> {
    charge(control, work, /*units*/ 1)?;
    if graph.nodes.is_empty() || graph.nodes.len() > RICCATI_GRAPH_MAX_NODES_V1 {
        return Err(RiccatiGraphErrorV1::Shape);
    }
    let (mut rows, mut edges, mut samples) = (0_usize, 0_usize, 0_u64);
    // Shape limits precede allocation, hashing, prediction, or any cloned source.
    for node in &graph.nodes {
        charge(control, work, /*units*/ 1)?;
        if let RiccatiGraphNodeKindV1::Decision {
            legal_catalog,
            actions,
        } = &node.kind
        {
            if legal_catalog.is_empty()
                || legal_catalog.len() > 5
                || actions.len() != legal_catalog.len()
            {
                return Err(RiccatiGraphErrorV1::Catalog);
            }
            rows += actions.len();
            if rows > RICCATI_GRAPH_MAX_ROWS_V1 {
                return Err(RiccatiGraphErrorV1::Shape);
            }
            for action in actions {
                if action.children.is_empty()
                    || action.children.len() > RICCATI_COUNTED_MAX_ATOMS_V1
                    || action.sample_count == 0
                    || action.sample_count > RICCATI_COUNTED_MAX_SAMPLES_V1
                {
                    return Err(RiccatiGraphErrorV1::Shape);
                }
                edges += action.children.len();
                samples += u64::from(action.sample_count);
                if edges > RICCATI_GRAPH_MAX_EDGES_V1
                    || samples > RICCATI_GRAPH_MAX_RETAINED_SAMPLES_V1
                {
                    return Err(RiccatiGraphErrorV1::Shape);
                }
            }
        }
    }
    charge(
        control,
        work,
        (1024 + std::mem::size_of::<Option<super::RiccatiGraphNodeResultV1>>() as u64)
            * graph.nodes.len() as u64
            + (256 + std::mem::size_of::<super::RiccatiGraphRowReceiptV1>() as u64) * rows as u64
            + 128 * edges as u64
            + 16 * samples,
    )?;
    let global = [
        graph.dataset_digest,
        graph.model_digest,
        graph.objective_digest,
        graph.units_digest,
        graph.query_digest,
        graph.information_contract_digest,
    ];
    if global.into_iter().any(Digest32::is_zero) || graph.deadline > RICCATI_MAX_CLOCK_V1 {
        return Err(RiccatiGraphErrorV1::Identity);
    }
    let mut bytes = b"hepta.ndu.public-event-dag.source.v1\0".to_vec();
    bytes.extend_from_slice(riccati_graph_profile_digest_v1().as_array());
    append_id(&mut bytes, &graph.model_id);
    for digest in global {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.push(graph.deadline);
    bytes.extend_from_slice(&(graph.nodes.len() as u32).to_be_bytes());
    let mut reachable = vec![false; graph.nodes.len()];
    reachable[0] = true;
    let mut points = BTreeSet::new();
    for (index, node) in graph.nodes.iter().enumerate() {
        control
            .checkpoint(*work)
            .map_err(RiccatiGraphErrorV1::Work)?;
        if !reachable[index] {
            return Err(RiccatiGraphErrorV1::Unreachable);
        }
        let local = [
            node.public_information_digest,
            node.pending_digest,
            node.eligibility_digest,
            node.preference_digest,
        ];
        if local.into_iter().any(Digest32::is_zero)
            || node.clock > graph.deadline
            || node.accumulated_cost_q32.raw() < 0
            || node.accumulated_cost_q32.raw() > 4 * Q
            || node
                .preference_axes_q32
                .iter()
                .any(|p| !(-Q..=Q).contains(&p.raw()))
        {
            return Err(RiccatiGraphErrorV1::Identity);
        }
        // Query labels cannot split one otherwise identical public decision point.
        let mut point = Vec::with_capacity(/*capacity*/ 160);
        for digest in local {
            point.extend_from_slice(digest.as_array());
        }
        for p in node.preference_axes_q32 {
            point.extend_from_slice(&p.raw().to_be_bytes());
        }
        point.push(node.clock);
        point.extend_from_slice(&node.accumulated_cost_q32.raw().to_be_bytes());
        if !points.insert(Digest32::of_bytes(&point)) {
            return Err(RiccatiGraphErrorV1::PublicPointAlias);
        }
        bytes.extend_from_slice(&point);
        append_id(&mut bytes, &node.state_id);
        match &node.kind {
            RiccatiGraphNodeKindV1::Terminal {
                gross_assessment_q32,
                evidence_digest,
            } => {
                if evidence_digest.is_zero() {
                    return Err(RiccatiGraphErrorV1::Identity);
                }
                riccati_terminal_assessment_v1(*gross_assessment_q32, node.accumulated_cost_q32)
                    .map_err(RiccatiGraphErrorV1::Numeric)?;
                bytes.push(0);
                bytes.extend_from_slice(&gross_assessment_q32.raw().to_be_bytes());
                bytes.extend_from_slice(evidence_digest.as_array());
            }
            RiccatiGraphNodeKindV1::Decision {
                legal_catalog,
                actions,
            } => {
                bytes.extend_from_slice(&[1, actions.len() as u8]);
                let mut unique = BTreeSet::new();
                for (id, action) in legal_catalog.iter().zip(actions) {
                    if !unique.insert(id) || id != &action.action_id {
                        return Err(RiccatiGraphErrorV1::Catalog);
                    }
                    if action.conditional_law_digest.is_zero()
                        || action.duration > 9
                        || action.terminal_fee_q32.raw() < 0
                    {
                        return Err(RiccatiGraphErrorV1::Identity);
                    }
                    let clock = node
                        .clock
                        .checked_add(action.duration)
                        .ok_or(RiccatiGraphErrorV1::ChildBinding)?;
                    let cost = node
                        .accumulated_cost_q32
                        .raw()
                        .checked_add(action.terminal_fee_q32.raw())
                        .ok_or(RiccatiGraphErrorV1::Arithmetic)?;
                    if clock > graph.deadline || cost > 4 * Q {
                        return Err(RiccatiGraphErrorV1::ChildBinding);
                    }
                    append_id(&mut bytes, id);
                    bytes.extend_from_slice(action.conditional_law_digest.as_array());
                    bytes.extend_from_slice(&action.sample_count.to_be_bytes());
                    bytes.push(action.duration);
                    bytes.extend_from_slice(&action.terminal_fee_q32.raw().to_be_bytes());
                    bytes.extend_from_slice(&(action.children.len() as u16).to_be_bytes());
                    let mut previous = None;
                    for edge in &action.children {
                        if edge.child <= index || edge.child >= graph.nodes.len() {
                            return Err(RiccatiGraphErrorV1::EdgeOrder);
                        }
                        let child = &graph.nodes[edge.child];
                        if child.clock != clock
                            || child.accumulated_cost_q32.raw() != cost
                            || !(-Q..=Q).contains(&edge.outcome.raw())
                        {
                            return Err(RiccatiGraphErrorV1::ChildBinding);
                        }
                        let key = (&child.state_id, edge.outcome.raw());
                        if previous.is_some_and(|p| p >= key) {
                            return Err(RiccatiGraphErrorV1::EdgeOrder);
                        }
                        previous = Some(key);
                        reachable[edge.child] = true;
                        bytes.extend_from_slice(&(edge.child as u32).to_be_bytes());
                        bytes.extend_from_slice(&edge.outcome.raw().to_be_bytes());
                    }
                }
            }
        }
    }
    control
        .checkpoint(*work)
        .map_err(RiccatiGraphErrorV1::Work)?;
    Ok((Digest32::of_bytes(&bytes), rows))
}

pub(super) fn append_id(bytes: &mut Vec<u8>, id: &StableId) {
    let raw = id.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
}
