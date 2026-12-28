use crate::episode_work_meter::WorkMeter;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use super::RiccatiGraphErrorV1;
use super::RiccatiGraphNodeKindV1;
use super::RiccatiGraphNodeResultV1;
use super::RiccatiGraphProgressV1;
use super::RiccatiGraphRowReceiptV1;
use super::RiccatiGraphSolutionV1;
use super::RiccatiGraphV1;
use super::riccati_graph_profile_digest_v1;
use super::validate;
use crate::CountedPortfolioContextV1;
use crate::CountedRiccatiContextV1;
use crate::JointCountedContinuationV1;
use crate::JointCountedRequestV1;
use crate::RiccatiIntervalV1;
use crate::riccati_common_clock::evaluate_joint_counted_riccati_metered_v1;
use crate::riccati_terminal_assessment_v1;

pub(super) fn run(
    model: &JointWorldModelV1,
    graph: &RiccatiGraphV1,
    meter: &mut dyn WorkMeter,
    progress: &mut RiccatiGraphProgressV1,
    mut numeric_port: Option<&mut dyn crate::CountedRiccatiNumericPortV1>,
) -> Result<RiccatiGraphSolutionV1, RiccatiGraphErrorV1> {
    let initial_work = progress.cumulative_work_units;
    let (graph_digest, row_count) =
        validate::check(graph, meter, &mut progress.cumulative_work_units)?;
    progress.graph_digest = Some(graph_digest);
    progress.nodes.resize(graph.nodes.len(), None);
    progress.rows.reserve(row_count);
    for (index, node) in graph.nodes.iter().enumerate().rev() {
        charge(
            meter,
            &mut progress.cumulative_work_units,
            /*units*/ 512,
        )?;
        let mut evidence = b"hepta.ndu.public-event-dag.node-value.v1\0".to_vec();
        evidence.extend_from_slice(graph_digest.as_array());
        evidence.extend_from_slice(&(index as u32).to_be_bytes());
        let (value, selected_catalog_index, strict_first_action) =
            match &node.kind {
                RiccatiGraphNodeKindV1::Terminal {
                    gross_assessment_q32,
                    evidence_digest,
                } => {
                    evidence.extend_from_slice(evidence_digest.as_array());
                    (
                        riccati_terminal_assessment_v1(
                            *gross_assessment_q32,
                            node.accumulated_cost_q32,
                        )
                        .map_err(RiccatiGraphErrorV1::Numeric)?,
                        None,
                        false,
                    )
                }
                RiccatiGraphNodeKindV1::Decision { actions, .. } => {
                    let first_row = progress.rows.len();
                    for (action_index, action) in actions.iter().enumerate() {
                        progress.active_row = Some((index as u16, action_index as u8));
                        charge(
                            meter,
                            &mut progress.cumulative_work_units,
                            512 + 256 * action.children.len() as u64,
                        )?;
                        let mut continuations = Vec::with_capacity(action.children.len());
                        for edge in &action.children {
                            let child_node = &graph.nodes[edge.child];
                            let child = progress.nodes[edge.child]
                                .as_ref()
                                .ok_or(RiccatiGraphErrorV1::EdgeOrder)?;
                            continuations.push(JointCountedContinuationV1 {
                                next_state_id: child_node.state_id.clone(),
                                outcome: edge.outcome,
                                value: child.value,
                                child_clock: child_node.clock,
                                child_accumulated_cost_q32: child_node.accumulated_cost_q32,
                                evidence_digest: child.evidence_digest,
                            });
                        }
                        let request = JointCountedRequestV1 {
                            model_id: graph.model_id.clone(),
                            dataset_digest: graph.dataset_digest,
                            state_id: node.state_id.clone(),
                            action_id: action.action_id.clone(),
                            context: CountedRiccatiContextV1 {
                                objective_digest: graph.objective_digest,
                                units_digest: graph.units_digest,
                                conditional_law_digest: action.conditional_law_digest,
                                source_counts_digest: graph.model_digest,
                                continuation_digest: graph_digest,
                                preference_digest: node.preference_digest,
                                preference_axes_q32: node.preference_axes_q32,
                                clock: node.clock,
                                deadline: graph.deadline,
                                accumulated_cost_q32: node.accumulated_cost_q32,
                            },
                            duration: action.duration,
                            terminal_fee_q32: action.terminal_fee_q32,
                            continuations,
                        };
                        let receipt = if let Some(port) = numeric_port.as_deref_mut() {
                        crate::riccati_numeric_port::evaluate_joint_counted_with_port_metered_v1(
                            model, &request, meter, &mut progress.cumulative_work_units, port,
                        )
                    } else {
                        evaluate_joint_counted_riccati_metered_v1(
                            model, &request, meter, &mut progress.cumulative_work_units,
                        )
                    }
                    .map_err(RiccatiGraphErrorV1::Joint)?;
                        let actual_count = receipt.prediction.sample_count;
                        evidence.extend_from_slice(receipt.numeric.evidence_digest.as_array());
                        progress.rows.push(RiccatiGraphRowReceiptV1 {
                            node_index: index as u16,
                            action_index: action_index as u8,
                            request,
                            receipt,
                        });
                        // Even a completed prediction with a false declared bound is
                        // retained. At most one such original bounded row is admitted.
                        if actual_count != action.sample_count {
                            return Err(RiccatiGraphErrorV1::SampleCount);
                        }
                    }
                    let rows = &progress.rows[first_row..];
                    let mut selected = 0;
                    let mut upper = rows[0].receipt.numeric.value.upper;
                    for (i, row) in rows.iter().enumerate().skip(1) {
                        if row.receipt.numeric.value.lower
                            > rows[selected].receipt.numeric.value.lower
                        {
                            selected = i;
                        }
                        upper = upper.max(row.receipt.numeric.value.upper);
                    }
                    let lower = rows[selected].receipt.numeric.value.lower;
                    let strict = rows
                        .iter()
                        .enumerate()
                        .all(|(i, row)| i == selected || lower > row.receipt.numeric.value.upper);
                    (
                        RiccatiIntervalV1 { lower, upper },
                        Some(selected as u8),
                        strict,
                    )
                }
            };
        evidence.extend_from_slice(&value.lower.raw().to_be_bytes());
        evidence.extend_from_slice(&value.upper.raw().to_be_bytes());
        evidence.push(selected_catalog_index.unwrap_or(u8::MAX));
        evidence.push(u8::from(strict_first_action));
        progress.nodes[index] = Some(RiccatiGraphNodeResultV1 {
            value,
            selected_catalog_index,
            strict_first_action,
            evidence_digest: Digest32::of_bytes(&evidence),
        });
        progress.active_row = None;
    }
    let root = progress.nodes[0]
        .as_ref()
        .ok_or(RiccatiGraphErrorV1::Shape)?
        .clone();
    let root_edges: usize = progress
        .rows
        .iter()
        .filter(|r| r.node_index == 0)
        .map(|r| r.request.continuations.len())
        .sum();
    charge(
        meter,
        &mut progress.cumulative_work_units,
        256 * root_edges as u64 + progress.rows.len() as u64,
    )?;
    let root_requests = progress
        .rows
        .iter()
        .filter(|r| r.node_index == 0)
        .map(|r| r.request.clone())
        .collect();
    let node = &graph.nodes[0];
    let root_context = CountedPortfolioContextV1 {
        model_id: graph.model_id.clone(),
        dataset_digest: graph.dataset_digest,
        model_digest: graph.model_digest,
        state_id: node.state_id.clone(),
        objective_digest: graph.objective_digest,
        units_digest: graph.units_digest,
        continuation_digest: graph_digest,
        preference_digest: node.preference_digest,
        preference_axes_q32: node.preference_axes_q32,
        clock: node.clock,
        deadline: graph.deadline,
        accumulated_cost_q32: node.accumulated_cost_q32,
    };
    meter
        .checkpoint(progress.cumulative_work_units)
        .map_err(meter_error)?;
    Ok(RiccatiGraphSolutionV1 {
        profile_digest: riccati_graph_profile_digest_v1(),
        graph_digest,
        regret_upper_q32: FixedQ32::from_raw(
            root.value
                .upper
                .raw()
                .checked_sub(root.value.lower.raw())
                .ok_or(RiccatiGraphErrorV1::Arithmetic)?,
        ),
        root,
        computed_nodes: graph.nodes.len() as u32,
        computed_rows: progress.rows.len() as u32,
        charged_work_units: progress.cumulative_work_units - initial_work,
        cumulative_work_units: progress.cumulative_work_units,
        authority: AuthorityPosture::DENY_ALL,
        root_query_digest: graph.query_digest,
        root_context,
        root_requests,
    })
}

pub(super) fn charge(
    meter: &mut dyn WorkMeter,
    work: &mut u64,
    units: u64,
) -> Result<(), RiccatiGraphErrorV1> {
    meter.charge(work, units).map_err(meter_error)
}

pub(super) fn meter_error(error: crate::episode_work_meter::WorkMeterError) -> RiccatiGraphErrorV1 {
    use crate::episode_work_meter::WorkMeterError;
    match error {
        WorkMeterError::Control(error) => RiccatiGraphErrorV1::Work(error),
        WorkMeterError::Arithmetic => RiccatiGraphErrorV1::Arithmetic,
        WorkMeterError::Episode(error) => RiccatiGraphErrorV1::Episode(error),
    }
}
