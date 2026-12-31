//! Selection of one original owner source for the existing process bootstrap.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::RwLock;

use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::JournalScope;

use super::neuron_chain_recovery::recover_neuron_chain_v1;
use super::neuron_chain_recovery::select_neuron_segments_v1;
use super::*;

enum Source<'a> {
    Legacy(&'a NeuronDescriptorV1),
    Cell(&'a CellSparseHistoryDescriptorV1),
}

fn selected(descriptor: &ProcessBootstrapDescriptorV1) -> Result<Source<'_>, AgentdError> {
    match (&descriptor.neuron, &descriptor.cell_history) {
        (Some(neuron), None) => Ok(Source::Legacy(neuron)),
        (None, Some(cell)) => Ok(Source::Cell(cell)),
        _ => invalid("plasticity bootstrap requires exactly one neuron or cell_history source"),
    }
}

pub(super) fn owner_id(descriptor: &ProcessBootstrapDescriptorV1) -> Result<StableId, AgentdError> {
    match selected(descriptor)? {
        Source::Legacy(neuron) => stable_id(&neuron.owner_id, "neuron owner"),
        Source::Cell(cell) => Ok(cell.owner_id().clone()),
    }
}

pub(super) fn source_paths(
    descriptor: &ProcessBootstrapDescriptorV1,
) -> Result<Vec<PathBuf>, AgentdError> {
    match selected(descriptor)? {
        Source::Legacy(neuron) => Ok(select_neuron_segments_v1(
            neuron.journal_path.as_deref(),
            neuron.max_records,
            neuron.segment_chain.as_deref(),
        )?
        .into_iter()
        .map(|segment| segment.journal_path)
        .collect()),
        Source::Cell(cell) => Ok(cell.paths().into_iter().map(Path::to_path_buf).collect()),
    }
}

pub(super) fn open_dynamic(
    descriptor: &ProcessBootstrapDescriptorV1,
    identity: &AgentdIdentity,
    objective: Digest32,
    ndu_journal: NduProjectionJournalV1,
    artifacts: &ArtifactRegistry,
) -> Result<PlasticityDynamicOwnerEvidenceResolverV1, AgentdError> {
    let subject = digest(&descriptor.ndu.subject_digest, "NDU subject")?;
    let ndu_owner = stable_id(&descriptor.ndu.owner_id, "NDU owner")?;
    let source_owner = owner_id(descriptor)?;
    let ndu = Arc::new(RwLock::new(ndu_journal));
    let modulators = descriptor
        .ndu
        .modulator_values_raw_q32
        .iter()
        .copied()
        .map(FixedQ32::from_raw)
        .collect();
    let bindings = descriptor
        .signal_bindings
        .iter()
        .map(signal_binding)
        .collect::<Result<Vec<_>, _>>()?;
    let broadcast = stable_id(
        &descriptor.artifacts.broadcast_artifact_id,
        "broadcast artifact id",
    )?;
    let result = match selected(descriptor)? {
        Source::Legacy(neuron) => {
            let neuron_objective = digest(&neuron.objective_digest, "neuron objective")?;
            if neuron_objective != objective {
                return invalid("neuron objective does not match plasticity descriptor");
            }
            let segments = select_neuron_segments_v1(
                neuron.journal_path.as_deref(),
                neuron.max_records,
                neuron.segment_chain.as_deref(),
            )?;
            let anchor = JournalAnchor {
                sequence: neuron.anchor_sequence,
                checkpoint_digest: digest(
                    &neuron.anchor_checkpoint_digest,
                    "neuron checkpoint anchor",
                )?,
            };
            let journal = recover_neuron_chain_v1(
                &segments,
                sparse_config(&neuron.config)?,
                JournalScope {
                    scope_digest: digest(&neuron.scope_digest, "neuron scope")?,
                    objective_digest: neuron_objective,
                },
                anchor,
            )?;
            PlasticityDynamicOwnerEvidenceResolverV1::new(
                objective,
                subject,
                ndu_owner,
                source_owner,
                ndu,
                modulators,
                Arc::new(Mutex::new(journal)),
                anchor,
                artifacts.clone(),
                broadcast,
                bindings,
                descriptor.artifacts.observed_at,
                descriptor.artifacts.expires_at,
            )
        }
        Source::Cell(cell) => {
            return super::cell_bootstrap::open_cell_history(
                cell,
                super::cell_bootstrap::CellDynamicOwnerInputsV1 {
                    agent_id: &identity.agent_id,
                    objective,
                    subject,
                    ndu_owner,
                    ndu,
                    modulators,
                    artifacts: artifacts.clone(),
                    broadcast,
                    bindings,
                    observed_at: descriptor.artifacts.observed_at,
                    expires_at: descriptor.artifacts.expires_at,
                },
            )
            .map_err(AgentdError::Invalid);
        }
    };
    result.map_err(|error| AgentdError::Invalid(format!("invalid dynamic owner evidence: {error}")))
}
