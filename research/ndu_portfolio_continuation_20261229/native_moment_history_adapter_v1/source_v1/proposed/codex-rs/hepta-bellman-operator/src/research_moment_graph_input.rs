use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::MomentNduProfileV1;
use crate::StochasticFiniteNduErrorV1 as E;
use crate::WorkControlV1;
use crate::research_moment_history_types::ResearchMomentTaskV1;

use super::charge;

const MAX_TICKS: u64 = 40_000_000_000;
const MAX_TOTAL_COUNT: u64 = 1_000_000_000;

pub(super) struct Layout {
    pub second_nodes: usize,
    pub terminal_nodes: usize,
    pub actions: usize,
    pub outcomes: usize,
    pub digest: Digest32,
}

fn unique_ids<'a>(ids: impl Iterator<Item = &'a StableId>) -> Result<(), E> {
    let mut seen = BTreeSet::new();
    for id in ids {
        let text = id.as_str();
        if text.is_empty() || text.len() > 64 || !text.is_ascii() || !seen.insert(id) {
            return Err(E::InvalidInput("history label bound or duplicate"));
        }
    }
    Ok(())
}

fn label(bytes: &mut Vec<u8>, id: &StableId) {
    let text = id.as_str().as_bytes();
    bytes.extend_from_slice(&(text.len() as u32).to_be_bytes());
    bytes.extend_from_slice(text);
}

fn ticks(value: u64) -> Result<(), E> {
    if value > MAX_TICKS {
        return Err(E::InvalidInput("history tick bound"));
    }
    Ok(())
}

fn add_count(total: &mut u64, count: u32) -> Result<(), E> {
    *total += u64::from(count);
    if *total > MAX_TOTAL_COUNT {
        return Err(E::InvalidInput("history total count bound"));
    }
    Ok(())
}

fn width(value: usize) -> Result<(), E> {
    if !(1..=4).contains(&value) {
        return Err(E::InvalidInput("history local width bound"));
    }
    Ok(())
}

fn digest(bytes: &mut Vec<u8>, value: Digest32) -> Result<(), E> {
    if value.is_zero() {
        return Err(E::InvalidInput("history empty semantic binding"));
    }
    bytes.extend_from_slice(value.as_array());
    Ok(())
}

pub(super) fn validate(
    task: &ResearchMomentTaskV1,
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<Layout, E> {
    charge(control, completed)?;
    MomentNduProfileV1::new_monotone_range_v2(task.parameters).map_err(E::Backup)?;
    if task.parameters.bound > 4.0 {
        return Err(E::InvalidInput("history scalar enclosure domain"));
    }
    width(task.actions.len())?;
    unique_ids(task.actions.iter().map(|a| &a.action_id))?;
    let mut bytes = b"hepta.research.moment-history.layout.v1\0".to_vec();
    for value in [
        task.objective_digest,
        task.generator_digest,
        task.observation_schema_digest,
        task.cost_contract_digest,
        task.initial_context,
    ] {
        digest(&mut bytes, value)?;
    }
    bytes.extend_from_slice(&(task.actions.len() as u32).to_be_bytes());
    let mut shape = Layout {
        second_nodes: 0,
        terminal_nodes: 0,
        actions: task.actions.len(),
        outcomes: 0,
        digest: Digest32::ZERO,
    };
    for action in &task.actions {
        charge(control, completed)?;
        width(action.observations.len())?;
        unique_ids(action.observations.iter().map(|o| &o.observation_id))?;
        ticks(action.loss_rate_ticks)?;
        bytes.push(b'A');
        label(&mut bytes, &action.action_id);
        bytes.extend_from_slice(&action.loss_rate_ticks.to_be_bytes());
        bytes.extend_from_slice(&(action.observations.len() as u32).to_be_bytes());
        let mut first_total = 0;
        for observation in &action.observations {
            charge(control, completed)?;
            add_count(&mut first_total, observation.count)?;
            width(observation.actions.len())?;
            unique_ids(observation.actions.iter().map(|a| &a.action_id))?;
            shape.second_nodes += 1;
            shape.actions += observation.actions.len();
            shape.outcomes += 1;
            bytes.push(b'O');
            label(&mut bytes, &observation.observation_id);
            bytes.extend_from_slice(&observation.count.to_be_bytes());
            digest(&mut bytes, observation.context_digest)?;
            bytes.extend_from_slice(&(observation.actions.len() as u32).to_be_bytes());
            for next_action in &observation.actions {
                charge(control, completed)?;
                width(next_action.outcomes.len())?;
                unique_ids(next_action.outcomes.iter().map(|o| &o.observation_id))?;
                ticks(next_action.loss_rate_ticks)?;
                bytes.push(b'B');
                label(&mut bytes, &next_action.action_id);
                bytes.extend_from_slice(&next_action.loss_rate_ticks.to_be_bytes());
                bytes.extend_from_slice(&(next_action.outcomes.len() as u32).to_be_bytes());
                let mut next_total = 0;
                for terminal in &next_action.outcomes {
                    charge(control, completed)?;
                    add_count(&mut next_total, terminal.count)?;
                    ticks(terminal.terminal_loss_ticks)?;
                    shape.terminal_nodes += 1;
                    shape.outcomes += 1;
                    if shape.terminal_nodes > 128 {
                        return Err(E::InvalidInput("history terminal layer bound"));
                    }
                    bytes.push(b'T');
                    label(&mut bytes, &terminal.observation_id);
                    bytes.extend_from_slice(&terminal.count.to_be_bytes());
                    bytes.extend_from_slice(&terminal.terminal_loss_ticks.to_be_bytes());
                    digest(&mut bytes, terminal.output_contract_digest)?;
                }
                if next_total == 0 {
                    return Err(E::InvalidInput("history zero total count"));
                }
            }
        }
        if first_total == 0 {
            return Err(E::InvalidInput("history zero total count"));
        }
    }
    if bytes.len() > 65_536 {
        return Err(E::InvalidInput("history binding byte bound"));
    }
    shape.digest = Digest32::of_bytes(&bytes);
    charge(control, completed)?;
    Ok(shape)
}

