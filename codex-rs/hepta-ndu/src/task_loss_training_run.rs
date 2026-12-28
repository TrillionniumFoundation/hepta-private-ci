//! Fixed-target training, one actual stored-f32 proposal, then heldout forwards.

use super::*;
use std::collections::BTreeSet;

pub(super) fn propose(
    counter: &mut EpisodeCounter,
    initial: u64,
    datasets: &(FrozenTaskLossDatasetV1, FrozenTaskLossDatasetV1),
    base: &LoadedTaskHeadV1,
    training_model: &JointWorldModelV1,
    heldout_model: &JointWorldModelV1,
    output: &mut TaskLossTrainingProgressV1,
) -> Result<(), TaskLossTrainingErrorV1> {
    use TaskLossTrainingErrorV1 as Failure;
    super::charge(counter, initial, 1024, &mut output.local_work_units)?;
    let contract = output.contract.clone().ok_or(Failure::Context)?;
    let (training, heldout) = datasets;
    if !training.account.same(counter.account()) || !heldout.account.same(counter.account()) {
        return Err(Failure::Context);
    }
    if training.split != TaskLossSplitV1::Training || heldout.split != TaskLossSplitV1::Heldout {
        return Err(Failure::Split);
    }
    if training.binding_digest != contract.training_binding_digest
        || heldout.binding_digest != contract.heldout_binding_digest
        || contract.training_binding_digest == contract.heldout_binding_digest
    {
        return Err(Failure::Dataset);
    }
    if training.context != heldout.context
        || contract.objective_digest != training.context.objective_digest()?
    {
        return Err(Failure::Context);
    }
    if contract.base_manifest_digest != base.manifest_sha256() {
        return Err(Failure::Payload);
    }
    if &training.identity != base.feature_identity() || &heldout.identity != base.feature_identity()
    {
        return Err(Failure::Feature);
    }
    let sample_ids: BTreeSet<_> = training
        .rows
        .iter()
        .map(|row| row.sample_id.as_str())
        .collect();
    let source_ids: BTreeSet<_> = training.rows.iter().map(|row| row.source_digest).collect();
    if heldout.rows.iter().any(|row| {
        sample_ids.contains(row.sample_id.as_str()) || source_ids.contains(&row.source_digest)
    }) {
        return Err(Failure::Split);
    }
    super::assessment::evaluate(
        counter,
        initial,
        base,
        training,
        training_model,
        &mut output.training_losses,
        &mut output.training_graph,
        &mut output.local_work_units,
    )?;
    let graph = output.training_graph.as_mut().ok_or(Failure::Dataset)?;
    graph
        .continuous_value_pullback(&mut output.credit)
        .map_err(Failure::Credit)?;
    // The graph/target join, terminal lookup and seed arrays are paid before
    // scanning. No caller credit or detached prediction enters this path.
    let shape = base.continuous_pullback_shape_v1();
    let join_units = 1024
        + 16 * training.rows.len() as u64 * training.graph.nodes.len() as u64
        + 128 * training.rows.len() as u64 * shape.tasks as u64;
    super::charge(counter, initial, join_units, &mut output.local_work_units)?;
    output.pullback_rows.reserve(training.rows.len());
    output.pullbacks.reserve(training.rows.len());
    for (row, loss) in training.rows.iter().zip(&output.training_losses) {
        counter.checkpoint().map_err(Failure::Work)?;
        let Some(credit) = super::assessment::validate_terminal_credit(
            training,
            row,
            loss,
            graph,
            &output.credit,
        )?
        else {
            continue;
        };
        let seed = base
            .task_loss_seed_v1(loss, credit.lower_raw, credit.upper_raw, row.present_mask)
            .map_err(Failure::HeadLoss)?;
        output.pullback_rows.push(row.node_index);
        output
            .pullbacks
            .push(crate::RiccatiTaskHeadPullbackProgressV1::default());
        let pullback = output.pullbacks.last_mut().ok_or(Failure::Dataset)?;
        graph
            .continuous_native_task_head_pullback(
                base,
                &row.feature_words,
                &training.identity,
                row.present_mask,
                &seed,
                pullback,
            )
            .map_err(Failure::HeadPullback)?;
        if !pullback.completed() || pullback.graph_digest() != graph.progress().graph_digest() {
            return Err(Failure::Context);
        }
        let original = loss.native_prediction().ok_or(Failure::Feature)?;
        let replay = pullback
            .numeric_progress()
            .native_prediction()
            .ok_or(Failure::Feature)?;
        if original != replay
            || !original
                .task_logits
                .iter()
                .zip(&replay.task_logits)
                .all(|(a, b)| a.to_bits() == b.to_bits())
            || !original
                .task_probabilities
                .iter()
                .zip(&replay.task_probabilities)
                .all(|(a, b)| a.to_bits() == b.to_bits())
        {
            return Err(Failure::Payload);
        }
    }
    if output.pullbacks.is_empty() {
        return Err(Failure::NoTrainingTerminal);
    }
    let update_units =
        131_072 + 256 * shape.parameters as u64 * (output.pullbacks.len() as u64 + 2);
    super::charge(counter, initial, update_units, &mut output.local_work_units)?;
    let pullbacks: Vec<_> = output
        .pullbacks
        .iter()
        .map(crate::RiccatiTaskHeadPullbackProgressV1::numeric_progress)
        .collect();
    let mut work_failure = None;
    let update_result = {
        let mut checkpoint = || match counter.checkpoint() {
            Ok(()) => true,
            Err(error) => {
                work_failure.get_or_insert(error);
                false
            }
        };
        base.propose_parameter_step_v1(
            &pullbacks,
            contract.step,
            &mut output.update,
            &mut checkpoint,
        )
    };
    if let Some(error) = work_failure {
        return Err(Failure::Work(error));
    }
    update_result.map_err(Failure::Update)?;
    let Some(artifact) = output.update.candidate() else {
        counter.checkpoint().map_err(Failure::Work)?;
        output.decision = Some(TaskLossDecisionV1::NoParameterChange);
        return Ok(());
    };
    // Reload from the actual serialized manifest and LE f32 payload. Neither
    // a real-valued proposed parameter vector nor its old forward is evaluated.
    super::charge(
        counter,
        initial,
        131_072 + 32 * shape.parameters as u64,
        &mut output.local_work_units,
    )?;
    let candidate = artifact
        .load()
        .map_err(|error| Failure::Update(TaskHeadUpdateErrorV1::Native(error)))?;
    super::assessment::evaluate(
        counter,
        initial,
        base,
        heldout,
        heldout_model,
        &mut output.baseline_heldout_losses,
        &mut output.baseline_heldout_graph,
        &mut output.local_work_units,
    )?;
    super::assessment::evaluate(
        counter,
        initial,
        &candidate,
        heldout,
        heldout_model,
        &mut output.candidate_heldout_losses,
        &mut output.candidate_heldout_graph,
        &mut output.local_work_units,
    )?;
    super::charge(
        counter,
        initial,
        1024 + 128 * heldout.rows.len() as u64,
        &mut output.local_work_units,
    )?;
    let baseline = output
        .baseline_heldout_graph
        .as_ref()
        .and_then(EpisodeRiccatiGraphV1::solution)
        .ok_or(Failure::Dataset)?
        .root
        .value;
    let candidate_value = output
        .candidate_heldout_graph
        .as_ref()
        .and_then(EpisodeRiccatiGraphV1::solution)
        .ok_or(Failure::Dataset)?
        .root
        .value;
    let mut comparison = TaskLossHeldoutComparisonV1 {
        baseline,
        candidate: candidate_value,
        row_count: heldout.rows.len() as u32,
        baseline_class_errors: 0,
        candidate_class_errors: 0,
        baseline_accepted: 0,
        candidate_accepted: 0,
    };
    if output.baseline_heldout_losses.len() != heldout.rows.len()
        || output.candidate_heldout_losses.len() != heldout.rows.len()
    {
        return Err(Failure::Dataset);
    }
    for ((row, before), after) in heldout
        .rows
        .iter()
        .zip(&output.baseline_heldout_losses)
        .zip(&output.candidate_heldout_losses)
    {
        let before = before.native_prediction().ok_or(Failure::Feature)?;
        let after = after.native_prediction().ok_or(Failure::Feature)?;
        comparison.baseline_class_errors +=
            u32::from(before.predicted_class != usize::from(row.target_class));
        comparison.candidate_class_errors +=
            u32::from(after.predicted_class != usize::from(row.target_class));
        comparison.baseline_accepted += u32::from(before.accepted);
        comparison.candidate_accepted += u32::from(after.accepted);
    }
    let eligible = comparison.candidate.lower > comparison.baseline.upper
        && comparison.candidate_class_errors <= comparison.baseline_class_errors
        && comparison.candidate_accepted >= comparison.baseline_accepted;
    output.comparison = Some(comparison);
    counter.checkpoint().map_err(Failure::Work)?;
    output.decision = Some(if eligible {
        TaskLossDecisionV1::EligibleShadowCandidate
    } else {
        TaskLossDecisionV1::RetainIncumbent
    });
    Ok(())
}
