//! Immutable split binding and bounded canonical graph/feature validation.

use super::*;
use crate::episode_work_meter::EpisodeWorkMeter;
use codex_hepta_neuron::task_head_pullback_feature_digest_v1;
use std::collections::BTreeSet;
use std::mem::size_of;

/// Templates carry this explicit zero-valued placeholder, never a claimed
/// learned assessment. The training owner fills every terminal from a forward.
pub fn task_loss_placeholder_digest_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.ndu.task-loss.terminal-placeholder.v1")
}

impl FrozenTaskLossDatasetV1 {
    pub fn new(
        account: &EpisodeWorkAccountV1,
        context: TaskLossContextV1,
        split: TaskLossSplitV1,
        identity: TaskFeatureIdentityV1,
        graph: RiccatiGraphV1,
        rows: Vec<TaskLossTerminalInputV1>,
    ) -> Result<Self, TaskLossTrainingErrorV1> {
        use TaskLossTrainingErrorV1 as Failure;
        let mut counter = account.counter().map_err(Failure::Work)?;
        let mut guard = super::AttemptGuard {
            account: account.clone(),
            returned: false,
        };
        let result = (|| {
            counter.charge(/*units*/ 1024).map_err(Failure::Work)?;
            let objective = context.objective_digest()?;
            if graph.objective_digest != objective
                || graph.units_digest != context.units_digest
                || graph.query_digest != context.query_digest
                || graph.information_contract_digest != context.information_contract_digest
            {
                return Err(Failure::Context);
            }
            if rows.is_empty()
                || rows.len() > TASK_LOSS_MAX_ROWS_V1
                || graph.nodes.is_empty()
                || graph.nodes.len() > super::super::RICCATI_GRAPH_MAX_NODES_V1
                || identity.encoder_sha256.len() != 64
                || identity.preprocess_sha256.len() != 64
                || identity.checkpoint_revision.len() != 40
                || identity.scope_id.len() > 128
                || identity.purpose.len() > 128
            {
                return Err(Failure::Dataset);
            }
            // Prepay the bounded graph shape walk; the original validator then
            // charges its original canonical copy/hash work on this same counter.
            counter
                .charge(64 * 4096 + 32 * 16_384)
                .map_err(Failure::Work)?;
            let mut work = counter.spent();
            let (template_digest, _) = {
                let mut meter = EpisodeWorkMeter::new(&mut counter, work)
                    .map_err(super::super::solve::meter_error)
                    .map_err(Failure::Graph)?;
                super::super::validate::check(&graph, &mut meter, &mut work)
                    .map_err(Failure::Graph)?
            };
            let mut copy_bytes = size_of::<RiccatiGraphV1>() as u64;
            let mut terminal_nodes = BTreeSet::new();
            for (index, node) in graph.nodes.iter().enumerate() {
                counter.checkpoint().map_err(Failure::Work)?;
                copy_bytes += (size_of::<super::super::RiccatiGraphNodeV1>() + 128) as u64;
                match &node.kind {
                    super::super::RiccatiGraphNodeKindV1::Terminal {
                        gross_assessment_q32,
                        evidence_digest,
                    } => {
                        if gross_assessment_q32.raw() != 0
                            || *evidence_digest != task_loss_placeholder_digest_v1()
                            || node.accumulated_cost_q32.raw() > 3 * (1_i64 << 32)
                        {
                            return Err(Failure::Dataset);
                        }
                        terminal_nodes.insert(index);
                    }
                    super::super::RiccatiGraphNodeKindV1::Decision {
                        legal_catalog,
                        actions,
                    } => {
                        copy_bytes += (legal_catalog.len() * (size_of::<StableId>() + 128)) as u64;
                        for action in actions {
                            copy_bytes +=
                                (size_of::<super::super::RiccatiGraphActionV1>() + 128) as u64;
                            copy_bytes += (action.children.len()
                                * size_of::<super::super::RiccatiGraphEdgeV1>())
                                as u64;
                        }
                    }
                }
            }
            let clone_units = copy_bytes
                .checked_mul(2)
                .and_then(|value| value.checked_add(1024))
                .ok_or(Failure::Dataset)?;
            if terminal_nodes.len() != rows.len() {
                return Err(Failure::Dataset);
            }
            let mut feature_units = 1024_u64;
            for row in &rows {
                if row.feature_words.is_empty()
                    || row.feature_words.len() > 4096
                    || row.target_class >= 256
                    || row.present_mask != 0b11
                    || row.source_digest.is_zero()
                    || row.feature_archive_digest.is_zero()
                {
                    return Err(Failure::Feature);
                }
                feature_units += 512 + 32 * row.feature_words.len() as u64;
            }
            counter.charge(feature_units).map_err(Failure::Work)?;
            let mut samples = BTreeSet::new();
            let mut sources = BTreeSet::new();
            let mut nodes = BTreeSet::new();
            let mut binding = b"hepta.ndu.task-loss.frozen-dataset.v1\0".to_vec();
            binding.extend_from_slice(objective.as_array());
            binding.extend_from_slice(template_digest.as_array());
            binding.push(match split {
                TaskLossSplitV1::Training => 0,
                TaskLossSplitV1::Heldout => 1,
            });
            for text in [
                &identity.encoder_sha256,
                &identity.checkpoint_revision,
                &identity.preprocess_sha256,
                &identity.scope_id,
                &identity.purpose,
            ] {
                append_string(&mut binding, text);
            }
            binding.extend_from_slice(&identity.generation.to_be_bytes());
            binding.extend_from_slice(&identity.revocation_epoch.to_be_bytes());
            for row in &rows {
                let index = usize::from(row.node_index);
                if !terminal_nodes.contains(&index)
                    || !nodes.insert(index)
                    || !samples.insert(row.sample_id.as_str())
                    || !sources.insert(row.source_digest)
                {
                    return Err(Failure::Dataset);
                }
                let feature_digest =
                    task_head_pullback_feature_digest_v1(&row.feature_words, row.present_mask)
                        .map_err(|error| Failure::HeadLoss(TaskHeadLossErrorV1::Numeric(error)))?;
                binding.extend_from_slice(&row.node_index.to_be_bytes());
                append_string(&mut binding, row.sample_id.as_str());
                binding.extend_from_slice(row.source_digest.as_array());
                binding.extend_from_slice(row.feature_archive_digest.as_array());
                binding.extend_from_slice(&row.target_class.to_be_bytes());
                binding.push(row.present_mask);
                binding.extend_from_slice(feature_digest.as_array());
            }
            counter.checkpoint().map_err(Failure::Work)?;
            Ok(Self {
                account: account.clone(),
                context,
                split,
                identity,
                graph,
                rows,
                binding_digest: Digest32::of_bytes(&binding),
                clone_units,
                charged_work_units: counter.spent(),
            })
        })();
        guard.returned = true;
        if result.is_err() {
            counter.reject(EpisodeWorkFailureV1::Consumer("task-loss dataset"));
        }
        result
    }
}

fn append_string(output: &mut Vec<u8>, text: &str) {
    output.extend_from_slice(&(text.len() as u64).to_be_bytes());
    output.extend_from_slice(text.as_bytes());
}
