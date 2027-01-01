//! MP1 bounded empirical joint-law choice, using the original Bellman operator.
//! NET rewards include utility fees once; the owner still charges registered MACs.
//! Input digests are declarations, not authentication or calibrated population law.
//! The 4 KiB outer line cap, 32 rows and 16 continuations bound assembly; the
//! cooperative control excludes allocation/hash/clone costs and is not a MAC meter.

use std::fmt;

use codex_hepta_bellman_operator::FrozenJointEntropicTargetV1;
use codex_hepta_bellman_operator::JointActionTableError;
use codex_hepta_bellman_operator::JointEntropicError;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::WorldModelError;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::evaluate_joint_action_table_controlled_v1;
use codex_hepta_bellman_operator::fit_joint_transition_model_controlled_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::modality_portfolio::ActionV1;
use crate::modality_portfolio::ActionValueV1;
use crate::modality_portfolio::PhaseV1;
use crate::modality_portfolio::PolicyV1;
use crate::modality_portfolio::PortfolioError;
use crate::modality_portfolio::SessionV1;
use crate::modality_portfolio::SnapshotV1;

const MAX_SAMPLES: usize = 32;
const MAX_CONTINUATIONS: usize = 16;
const MAX_DURATION_MILLIS: u64 = 2_000;
const MAX_STRUCTURAL_UNITS: u64 = 133;
const ACTION_NAMES: [&str; 5] = [
    "EMIT",
    "REFINE_text",
    "REFINE_audio",
    "REFINE_image",
    "REFINE_video",
];

#[derive(Debug)]
pub(super) enum JointProtocolError {
    Protocol(&'static str),
    Owner(PortfolioError),
    Model(WorldModelError),
    Target(JointEntropicError),
    Table(JointActionTableError),
    Control(WorkControlError),
}

impl fmt::Display for JointProtocolError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Protocol(error) => write!(output, "JointV1:Protocol({error:?})"),
            Self::Owner(error) => write!(output, "JointV1:Owner({error:?})"),
            Self::Model(error) => write!(output, "JointV1:Model({error:?})"),
            Self::Target(error) => write!(output, "JointV1:Target({error:?})"),
            Self::Table(error) => write!(output, "JointV1:Table({error:?})"),
            Self::Control(error) => write!(output, "JointV1:Control({error:?})"),
        }
    }
}

impl From<PortfolioError> for JointProtocolError {
    fn from(error: PortfolioError) -> Self {
        Self::Owner(error)
    }
}

fn stable(value: &str) -> Result<StableId, JointProtocolError> {
    StableId::new(value).map_err(|_| JointProtocolError::Protocol("stable id"))
}

/// One request-local count model and complete eligible table; no retained model,
/// neural execution, authority, or automatic acknowledgement. Errors before
/// selection leave the owner unchanged. Success enters its original pending state.
pub(super) fn command(
    current: &mut Option<SessionV1>,
    fields: &[&str],
) -> Result<String, JointProtocolError> {
    if fields.len() < 17 || fields[0] != "MP1" || fields[1] != "JOINT_CHOOSE_V1" {
        return Err(JointProtocolError::Protocol("header"));
    }
    let continuation_count: usize = super::parse(fields[15])?;
    if !(1..=MAX_CONTINUATIONS).contains(&continuation_count) {
        return Err(JointProtocolError::Protocol("continuation count"));
    }
    let sample_offset = 16 + 2 * continuation_count;
    let sample_count: usize = super::parse(
        fields
            .get(sample_offset)
            .ok_or(JointProtocolError::Protocol("sample count"))?,
    )?;
    if !(1..=MAX_SAMPLES).contains(&sample_count)
        || fields.len() != sample_offset + 1 + 5 * sample_count
    {
        return Err(JointProtocolError::Protocol("sample shape"));
    }
    let expected = SnapshotV1 {
        session_id: super::parse(fields[2])?,
        version: super::parse(fields[3])?,
        remaining_macs: super::parse(fields[4])?,
        counts: super::four(&fields[5..9])?,
        latent_digests: super::four(&fields[9..13])?,
        phase: PhaseV1::Ready,
    };
    let owner = current.as_mut().ok_or(PortfolioError::InvalidProtocol)?;
    let (control, _) = WorkControlV1::new(MAX_DURATION_MILLIS, MAX_STRUCTURAL_UNITS)
        .map_err(JointProtocolError::Control)?;
    let mut details = String::new();
    let (selected, _) = owner.choose_joint_v1(
        expected,
        |config, _snapshot, menu| -> Result<[ActionValueV1; 5], JointProtocolError> {
            let eligible_indices = menu
                .iter()
                .enumerate()
                .filter(|(_, row)| row.eligible)
                .map(|(index, _)| index)
                .collect::<Vec<_>>();
            let fit_units = (sample_count + eligible_indices.len()) as u64;
            let worst_units = fit_units + 3 * sample_count as u64;
            control
                .checkpoint(worst_units)
                .map_err(JointProtocolError::Control)?;
            let state_id = stable("mp1-joint-state-v1")?;
            let action_ids = ACTION_NAMES
                .into_iter()
                .map(stable)
                .collect::<Result<Vec<_>, _>>()?;
            let entries = fields[16..sample_offset]
                .chunks_exact(2)
                .map(|row| Ok((stable(row[0])?, super::parse(row[1])?)))
                .collect::<Result<Vec<_>, JointProtocolError>>()?;
            let target = FrozenJointEntropicTargetV1::new(
                stable("mp1-joint-target-v1")?,
                super::parse(fields[14])?,
                super::parse(fields[13])?,
                entries,
            )
            .map_err(JointProtocolError::Target)?;
            let mut samples = Vec::with_capacity(sample_count);
            let mut counts = [0_usize; 5];
            for row in fields[sample_offset + 1..].chunks_exact(5) {
                let index = match super::action(row[1])? {
                    ActionV1::Emit => 0,
                    ActionV1::Refine(modality) => 1 + modality as usize,
                };
                if !menu[index].eligible {
                    return Err(JointProtocolError::Protocol("ineligible sample action"));
                }
                counts[index] += 1;
                samples.push(WorldModelSampleV1 {
                    sample_id: stable(row[0])?,
                    state_id: state_id.clone(),
                    action_id: action_ids[index].clone(),
                    next_state_id: stable(row[2])?,
                    outcome: FixedQ32::from_raw(super::parse(row[3])?),
                    evidence_digest: super::parse(row[4])?,
                });
            }
            if eligible_indices.iter().any(|index| counts[*index] == 0) {
                return Err(JointProtocolError::Protocol("missing eligible action"));
            }
            let wire = fields.join("\t");
            let mut context = Vec::new();
            context.extend_from_slice(config.q_digest.as_array());
            context.extend_from_slice(&config.q_index.to_be_bytes());
            for hash in config.latent_digests {
                context.extend_from_slice(hash.as_array());
            }
            match &config.policy {
                PolicyV1::Adaptive => context.extend_from_slice(&[0, 0]),
                PolicyV1::Clean => context.extend_from_slice(&[1, 0]),
                PolicyV1::Committed(plan) => {
                    context.extend_from_slice(&[2, plan.len() as u8]);
                    context.extend(plan.iter().map(|modality| *modality as u8));
                }
            }
            let dataset_digest = Digest32::of_parts(&[
                b"hepta.mp1.joint-wire.v1\0",
                &context,
                wire.as_bytes(),
            ]);
            let model = fit_joint_transition_model_controlled_v1(
                stable("mp1-joint-model-v1")?,
                dataset_digest,
                samples,
                &control,
            )
            .map_err(JointProtocolError::Model)?;
            let eligible_actions = eligible_indices
                .iter()
                .map(|index| action_ids[*index].clone())
                .collect::<Vec<_>>();
            let table = evaluate_joint_action_table_controlled_v1(
                &model,
                &state_id,
                &eligible_actions,
                &target,
                &control,
            )
            .map_err(JointProtocolError::Table)?;
            if table.estimates().len() != eligible_indices.len() {
                return Err(JointProtocolError::Protocol("incomplete table"));
            }
            let mut values = menu.map(|row| ActionValueV1 {
                action: row.action,
                value: 0.0,
                cost_macs: row.cost_macs,
            });
            for (index, estimate) in eligible_indices.iter().zip(table.estimates()) {
                values[*index].value = estimate.value_f64;
            }
            let first = table
                .estimates()
                .first()
                .ok_or(JointProtocolError::Protocol("empty table"))?;
            let model_digest = first.source.model_digest;
            let target_digest = first.target_digest;
            let contract_digest = first.contract_digest;
            let table_digest = table.table_digest();
            let table_units = table.structural_work_units();
            let total_units = fit_units + table_units;
            let mask = eligible_indices
                .iter()
                .fold(/*init*/ 0_u8, |mask, &index| mask | (1_u8 << index));
            details = format!(
                "\t{dataset_digest}\t{model_digest}\t{target_digest}\t{contract_digest}\t{table_digest}\t{sample_count}\t{fit_units}\t{table_units}\t{total_units}\t{mask}"
            );
            for row in &values {
                details.push_str(&format!("\t{:016x}", row.value.to_bits()));
            }
            control
                .checkpoint(total_units)
                .map_err(JointProtocolError::Control)?;
            Ok(values)
        },
    )?;
    let index = match selected.action {
        ActionV1::Emit => 0,
        ActionV1::Refine(modality) => 1 + modality as usize,
    };
    let name = ACTION_NAMES[index];
    Ok(format!(
        "{}\t{name}\t{:.17e}{details}",
        super::response("JOINT_CHOOSE_V1", owner),
        selected.value
    ))
}

#[cfg(test)]
#[path = "modality_portfolio_joint_protocol_tests.rs"]
mod tests;
