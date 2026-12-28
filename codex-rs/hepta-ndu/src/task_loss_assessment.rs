//! Actual forward-to-terminal bridge. Every terminal is generated internally.

use super::*;
use codex_hepta_neuron::TASK_HEAD_PULLBACK_METADATA_UNITS_V1;
use codex_hepta_types::FixedQ32;

pub(super) fn evaluate(
    counter: &mut EpisodeCounter,
    initial: u64,
    head: &LoadedTaskHeadV1,
    dataset: &FrozenTaskLossDatasetV1,
    model: &JointWorldModelV1,
    losses: &mut Vec<TaskHeadLossProgressV1>,
    graph_owner: &mut Option<EpisodeRiccatiGraphV1>,
    local_work: &mut u64,
) -> Result<(), TaskLossTrainingErrorV1> {
    use TaskLossTrainingErrorV1 as Failure;
    if !losses.is_empty() || graph_owner.is_some() {
        return Err(Failure::ReusedAttempt);
    }
    super::charge(
        counter,
        initial,
        1024 + 512 * dataset.rows.len() as u64,
        local_work,
    )?;
    losses.reserve(dataset.rows.len());
    let forward_units = TASK_HEAD_PULLBACK_METADATA_UNITS_V1
        .checked_add(head.continuous_pullback_vector_units_v1())
        .ok_or(Failure::Feature)?;
    for row in &dataset.rows {
        super::charge(counter, initial, forward_units, local_work)?;
        losses.push(TaskHeadLossProgressV1::default());
        head.task_loss_v1(
            &row.feature_words,
            &dataset.identity,
            row.present_mask,
            usize::from(row.target_class),
            losses.last_mut().ok_or(Failure::Dataset)?,
        )
        .map_err(Failure::HeadLoss)?;
        counter.checkpoint().map_err(Failure::Work)?;
    }
    super::charge(counter, initial, dataset.clone_units, local_work)?;
    let mut graph = dataset.graph.clone();
    for (row, loss) in dataset.rows.iter().zip(losses.iter()) {
        let node = graph
            .nodes
            .get_mut(usize::from(row.node_index))
            .ok_or(Failure::Dataset)?;
        let gross = loss.gross_q32().ok_or(Failure::Feature)?;
        let evidence = terminal_evidence(dataset.binding_digest, row, loss)?;
        node.kind = super::super::RiccatiGraphNodeKindV1::Terminal {
            gross_assessment_q32: FixedQ32::from_raw(gross),
            evidence_digest: evidence,
        };
    }
    *graph_owner = Some(EpisodeRiccatiGraphV1::new(counter.account()).map_err(Failure::Graph)?);
    graph_owner
        .as_mut()
        .ok_or(Failure::Dataset)?
        .solve(model, &graph)
        .map_err(Failure::Graph)?;
    counter.checkpoint().map_err(Failure::Work)
}

fn terminal_evidence(
    dataset: Digest32,
    row: &TaskLossTerminalInputV1,
    loss: &TaskHeadLossProgressV1,
) -> Result<Digest32, TaskLossTrainingErrorV1> {
    let mut bytes = b"hepta.ndu.task-loss.assessed-terminal.v1\0".to_vec();
    bytes.extend_from_slice(dataset.as_array());
    bytes.extend_from_slice(&row.node_index.to_be_bytes());
    bytes.extend_from_slice(row.source_digest.as_array());
    bytes.extend_from_slice(
        loss.evidence_digest()
            .ok_or(TaskLossTrainingErrorV1::Feature)?
            .as_array(),
    );
    Ok(Digest32::of_bytes(&bytes))
}

pub(super) fn validate_terminal_credit(
    dataset: &FrozenTaskLossDatasetV1,
    row: &TaskLossTerminalInputV1,
    loss: &TaskHeadLossProgressV1,
    graph: &EpisodeRiccatiGraphV1,
    credit: &crate::RiccatiGraphCreditProgressV1,
) -> Result<Option<crate::RiccatiCotangentQ32V1>, TaskLossTrainingErrorV1> {
    use TaskLossTrainingErrorV1 as Failure;
    if !credit.completed()
        || credit.first_error().is_some()
        || credit.graph_digest() != graph.progress().graph_digest()
    {
        return Err(Failure::Context);
    }
    let index = usize::from(row.node_index);
    let node = graph
        .progress()
        .nodes()
        .get(index)
        .and_then(Option::as_ref)
        .ok_or(Failure::Dataset)?;
    let gross = loss.gross_q32().ok_or(Failure::Feature)?;
    let cost = dataset.graph.nodes[index].accumulated_cost_q32.raw();
    let net = gross.checked_sub(cost).ok_or(Failure::Dataset)?;
    if node.selected_catalog_index.is_some()
        || node.value.lower.raw() != net
        || node.value.upper.raw() != net
    {
        return Err(Failure::Context);
    }
    // Reconstruct the original solver's terminal evidence from the current
    // private graph digest, this target/source binding and actual forward value.
    let mut evidence = b"hepta.ndu.public-event-dag.node-value.v1\0".to_vec();
    evidence.extend_from_slice(
        graph
            .progress()
            .graph_digest()
            .ok_or(Failure::Context)?
            .as_array(),
    );
    evidence.extend_from_slice(&(index as u32).to_be_bytes());
    evidence.extend_from_slice(terminal_evidence(dataset.binding_digest, row, loss)?.as_array());
    evidence.extend_from_slice(&net.to_be_bytes());
    evidence.extend_from_slice(&net.to_be_bytes());
    evidence.push(u8::MAX);
    evidence.push(0);
    if Digest32::of_bytes(&evidence) != node.evidence_digest {
        return Err(Failure::Context);
    }
    let Some(item) = credit
        .nodes()
        .iter()
        .find(|item| usize::from(item.node_index) == index)
    else {
        // A terminal outside the selected policy has exactly zero transported
        // credit; its actual forward is still retained and assessed above.
        return Ok(None);
    };
    if !item.terminal || item.evidence_digest != node.evidence_digest || item.value != node.value {
        return Err(Failure::Context);
    }
    Ok(Some(item.cotangent))
}
