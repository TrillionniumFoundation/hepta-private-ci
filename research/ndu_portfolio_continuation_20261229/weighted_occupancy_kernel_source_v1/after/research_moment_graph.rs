//! Compile observable two-step histories into the existing recursive NDU solver.
//! Semantic inputs are declarations; predicted branches are not execution acks.
use crate::StochasticFiniteNduErrorV1 as E;
use crate::WorkControlV1;
use crate::moment_ndu;
use crate::research_moment_history_types::ResearchMomentActionBindingV1;
use crate::research_moment_history_types::ResearchMomentObservationEdgeV1;
use crate::research_moment_history_types::ResearchMomentPlanV1;
use crate::research_moment_history_types::ResearchMomentTaskV1;
use crate::stochastic_finite_ndu;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::fmt::Arguments;
use std::fmt::Write as _;
use std::time::Instant;

fn charge(control: &WorkControlV1, completed: &mut u64) -> Result<(), E> {
    moment_ndu::tick(control, completed).map_err(E::Backup)
}
fn hex(value: Digest32) -> String {
    value
        .as_array()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect()
}
fn row(
    text: &mut String,
    args: Arguments<'_>,
    control: &WorkControlV1,
    work: &mut u64,
) -> Result<(), E> {
    charge(control, work)?;
    text.write_fmt(args)
        .map_err(|_| E::InvalidInput("history formatting"))?;
    text.push('\n');
    if text.len() > 65_536 {
        return Err(E::InvalidInput("history graph byte bound"));
    }
    Ok(())
}

/// Two decision slots and a terminal layer; no early-stop padding.
/// Each local menu has at most four entries; terminal layer at most 128.
/// Costs are rates in 1e-10 units; the existing solver applies delta.
/// One counter/deadline covers assembly and the complete recursive solve.
/// Allocation, hashing and formatting are bounded host overhead, not CPU
/// instructions represented by completed_operations. No decoder is invoked.
pub fn solve_research_moment_history_controlled_v1(
    task: &ResearchMomentTaskV1,
    control: &WorkControlV1,
) -> Result<ResearchMomentPlanV1, E> {
    let started = Instant::now();
    let mut completed = 0;
    let shape = input::validate(task, control, &mut completed)?;
    let mut text = String::new();
    row(
        &mut text,
        format_args!("HEPTA_STOCHASTIC_FINITE_NDU_V1"),
        control,
        &mut completed,
    )?;
    row(
        &mut text,
        format_args!(
            "BIND\t{}\t{}\t{}\t{}",
            hex(task.objective_digest),
            hex(task.generator_digest),
            hex(task.observation_schema_digest),
            hex(shape.digest)
        ),
        control,
        &mut completed,
    )?;
    let p = task.parameters;
    row(
        &mut text,
        format_args!(
            "PROFILE\t{:016x}\t{:016x}\t{:016x}\t{:016x}\t{:016x}\t{:016x}",
            p.delta.to_bits(),
            p.rho.to_bits(),
            p.lambda.to_bits(),
            p.beta.to_bits(),
            p.bound.to_bits(),
            p.reward_bound.to_bits()
        ),
        control,
        &mut completed,
    )?;
    row(
        &mut text,
        format_args!(
            "GRAPH\t3\t{}\t{}\t{}\t0\t10000000000",
            1 + shape.second_nodes + shape.terminal_nodes,
            shape.actions,
            shape.outcomes
        ),
        control,
        &mut completed,
    )?;
    row(
        &mut text,
        format_args!("NODE\t0\t0\t{}", task.actions.len()),
        control,
        &mut completed,
    )?;
    let mut actions = Vec::with_capacity(shape.actions);
    let mut edges = Vec::with_capacity(shape.outcomes);
    let mut contexts = vec![(0, task.initial_context)];
    let mut second = Vec::with_capacity(shape.second_nodes);
    for (action_index, action) in task.actions.iter().enumerate() {
        row(
            &mut text,
            format_args!(
                "ACTION\t0\t{action_index}\t{}\t{}",
                action.loss_rate_ticks,
                action.observations.len()
            ),
            control,
            &mut completed,
        )?;
        actions.push(ResearchMomentActionBindingV1 {
            node: 0,
            action_index,
            action_id: action.action_id.clone(),
        });
        for (ordinal, observation) in action.observations.iter().enumerate() {
            let next_node = second.len() + 1;
            row(
                &mut text,
                format_args!(
                    "OUTCOME\t0\t{action_index}\t{ordinal}\t{}\t{next_node}",
                    observation.count
                ),
                control,
                &mut completed,
            )?;
            edges.push(ResearchMomentObservationEdgeV1 {
                node: 0,
                action_index,
                observation_id: observation.observation_id.clone(),
                next_node,
                count: observation.count,
            });
            contexts.push((next_node, observation.context_digest));
            second.push((next_node, observation));
        }
    }
    let mut terminals = Vec::with_capacity(shape.terminal_nodes);
    let mut contracts = Vec::with_capacity(shape.terminal_nodes);
    for (node, observation) in second {
        row(
            &mut text,
            format_args!("NODE\t{node}\t1\t{}", observation.actions.len()),
            control,
            &mut completed,
        )?;
        for (action_index, action) in observation.actions.iter().enumerate() {
            row(
                &mut text,
                format_args!(
                    "ACTION\t{node}\t{action_index}\t{}\t{}",
                    action.loss_rate_ticks,
                    action.outcomes.len()
                ),
                control,
                &mut completed,
            )?;
            actions.push(ResearchMomentActionBindingV1 {
                node,
                action_index,
                action_id: action.action_id.clone(),
            });
            for (ordinal, terminal) in action.outcomes.iter().enumerate() {
                let next_node = 1 + shape.second_nodes + terminals.len();
                row(
                    &mut text,
                    format_args!(
                        "OUTCOME\t{node}\t{action_index}\t{ordinal}\t{}\t{next_node}",
                        terminal.count
                    ),
                    control,
                    &mut completed,
                )?;
                edges.push(ResearchMomentObservationEdgeV1 {
                    node,
                    action_index,
                    observation_id: terminal.observation_id.clone(),
                    next_node,
                    count: terminal.count,
                });
                terminals.push((next_node, terminal.terminal_loss_ticks));
                contracts.push((next_node, terminal.output_contract_digest));
            }
        }
    }
    for (node, loss) in terminals {
        row(
            &mut text,
            format_args!("NODE\t{node}\t2\t0"),
            control,
            &mut completed,
        )?;
        if loss == 0 {
            row(
                &mut text,
                format_args!("TERMINAL\t{node}\t0"),
                control,
                &mut completed,
            )?;
        } else {
            row(
                &mut text,
                format_args!("TERMINAL\t{node}\t-{loss}"),
                control,
                &mut completed,
            )?;
        }
    }
    let graph_bytes = text.into_bytes();
    let assembly_operations = completed;
    let finite_plan =
        stochastic_finite_ndu::solve_with_counter(&graph_bytes, control, &mut completed)?;
    charge(control, &mut completed)?;
    let result = ResearchMomentPlanV1 {
        finite_plan,
        graph_bytes,
        action_bindings: actions,
        observation_edges: edges,
        node_contexts: contexts,
        terminal_contracts: contracts,
        assembly_operations,
        completed_operations: completed,
        planning_elapsed: started.elapsed(),
        authority: AuthorityPosture::DENY_ALL,
    };
    control
        .checkpoint(completed)
        .map_err(|error| E::Backup(crate::MomentNduError::WorkControl(error)))?;
    Ok(result)
}

/// Shared bounded identity validation, without constructing or solving the graph.
pub(crate) fn validated_research_moment_identity_v1(
    task: &ResearchMomentTaskV1,
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<Digest32, E> {
    input::validate(task, control, completed).map(|layout| layout.digest)
}

#[path = "research_moment_graph_input.rs"]
mod input;

#[cfg(test)]
#[path = "research_moment_graph_tests.rs"]
mod tests;
