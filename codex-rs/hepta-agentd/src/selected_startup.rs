//! Explicit V2 ordinary startup with original selection and owner admission.
//! This module neither signs claims nor changes Fleet lifecycle. The existing
//! configuration keeps its Starting incarnation and sole process-owner lock.
use std::path::Path;
use std::sync::Arc;

use codex_hepta_intelligence_eval::admit_self_evolution_selection_v1;
use codex_hepta_intelligence_eval::inspect_locked_file_final_holdout_v1;
use codex_hepta_intelligence_eval::prepare_self_evolution_selection_for_native_ledger_v1;
use codex_hepta_types::Digest32;

use super::SharedTerminalProcessActivationV1;
use crate::AgentdConfig;
use crate::AgentdError;
use crate::CurrentCognitiveSelectionTrust;
use crate::shared_terminal_process_ledger::open_existing;

#[path = "selected_startup_bundle.rs"]
mod bundle;
#[path = "selected_startup_codec.rs"]
mod codec;
#[path = "selected_startup_current.rs"]
mod current;
#[path = "selected_startup_descriptor.rs"]
mod descriptor;
#[path = "selected_startup_json.rs"]
mod json;

/// Load the operator-pinned V2 descriptor, recover the original shared owners,
/// and verify the original evaluation and independently signed selection before
/// attaching a ranker to this exact Starting configuration.
///
/// The descriptor contains public claims only. Holdout seals come from the
/// original locked journal; dataset CURRENT comes from the sole recovered
/// writer. Every later ranker use re-reads dataset and selection currentness.
/// This is not an atomic transaction across Fleet, Ledger, holdout and Artifact
/// owners, and grants no effect, promotion, merge or new publication authority.
pub fn load_selected_shared_terminal_process_v2(
    path: &Path,
    expected_digest: Digest32,
    config: AgentdConfig,
) -> Result<(AgentdConfig, SharedTerminalProcessActivationV1), AgentdError> {
    config.require_selected_startup_admission()?;
    let identity = config.identity().clone();
    let descriptor = descriptor::Descriptor::decode(
        &descriptor::pinned_bytes(path, expected_digest)?,
        &identity,
    )?;
    // Re-read the same pinned original descriptor for its Artifact input, not
    // a replacement owner supplied by an untrusted candidate or callback.
    let owner_claim: super::Descriptor = serde_json::from_slice(&descriptor::pinned_bytes(
        &descriptor.owners.path,
        descriptor.owners.digest,
    )?)
    .map_err(json::invalid)?;
    let (mut bootstrap, activation) = super::load_shared_terminal_process_bootstrap_v1(
        &descriptor.owners.path,
        descriptor.owners.digest,
        &identity,
    )?;
    let holdout = inspect_locked_file_final_holdout_v1(
        open_existing(&descriptor.holdout.path, false)?,
        descriptor.holdout.binding,
        descriptor.holdout.anchor,
    )
    .map_err(json::invalid)?;
    let retained = holdout
        .records
        .iter()
        .find(|record| record.sequence == descriptor.holdout.confirmed_sequence)
        .ok_or_else(|| json::invalid("confirmed original holdout record missing"))?;
    let evaluation = descriptor.evaluation;
    let evaluation_bundle = bundle::read_bundle(&evaluation.bundle, retained)?;
    let current = Arc::new(current::OriginalSelectionCurrent {
        learning: Arc::clone(&bootstrap.learning),
        trust: descriptor.trust,
        dataset: evaluation.dataset,
    });
    let active = current.current().map_err(json::invalid)?;
    let prepared = bootstrap
        .learning
        .with_writer(|writer| {
            let snapshot = writer
                .read_current_durable_snapshot()
                .map_err(json::invalid)?;
            prepare_self_evolution_selection_for_native_ledger_v1(
                &evaluation.policy,
                evaluation.request,
                evaluation_bundle,
                evaluation.roles,
                &evaluation.evidence,
                &evaluation.timing,
                &current.dataset,
                &snapshot,
                active.verifier(),
                current::clock().map_err(json::invalid)?,
            )
            .map_err(json::invalid)
        })
        .map_err(json::invalid)??;
    let active = current.current().map_err(json::invalid)?;
    let selected = admit_self_evolution_selection_v1(
        prepared,
        &evaluation.selector,
        active.verifier(),
        current::clock()
            .map_err(json::invalid)?
            .evidence_unix_micros(),
    )
    .map_err(json::invalid)?;
    selected
        .revalidate_current(
            active.verifier(),
            current::clock()
                .map_err(json::invalid)?
                .evidence_unix_micros(),
        )
        .map_err(json::invalid)?;
    let registry =
        crate::shared_terminal_process_artifacts::current_reader_for_original_service_v1(
            &owner_claim.artifacts.path,
            owner_claim.artifacts.digest,
            &identity,
            &bootstrap.artifacts,
        )?;
    match bootstrap.artifacts.signed_withdrawal_frontier_v1() {
        Some(stored) if stored == &descriptor.withdrawal_frontier => {}
        Some(_) => {
            return Err(json::invalid(
                "selected startup withdrawal statement differs from original store",
            ));
        }
        None => {
            let complete = bootstrap.artifacts.withdrawal_registry().clone();
            bootstrap
                .artifacts
                .install_signed_withdrawal_frontier_v1(
                    complete,
                    descriptor.withdrawal_frontier,
                    current::clock()
                        .map_err(json::invalid)?
                        .ledger_unix_millis(),
                )
                .map_err(json::invalid)?;
        }
    }
    let candidate = descriptor.candidate;
    let dataset = bootstrap.artifacts.bind_live_dataset_v1(
        candidate.rich_manifest, candidate.pin.dataset_digest,
        || current::clock().map(codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1::ledger_unix_millis)
            .map_err(|_| codex_hepta_learning_artifacts::ArtifactOwnerHostError::CurrentHeadContext),
    ).map_err(json::invalid)?;
    let ranker = config.load_live_dataset_cognitive_ranker(
        open_existing(&candidate.snapshot, false)?,
        open_existing(&candidate.payload, false)?,
        candidate.spec,
        candidate.pin,
        Arc::new(registry),
        selected,
        current,
        dataset,
    )?;
    let config = config
        .with_cognitive_ranker(ranker)?
        .with_shared_terminal_process_bootstrap(bootstrap)?;
    Ok((config, activation))
}

#[cfg(all(test, unix))]
#[path = "selected_startup_tests.rs"]
mod tests;
