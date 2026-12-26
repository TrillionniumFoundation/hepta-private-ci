// Offline component and cutover checks only. Never create a receipt or install a candidate.
#[path = "../../../../../codex-rs/hepta-learning-artifacts/src/cell_bundle.rs"]
mod cell_bundle;
#[path = "../../../../../codex-rs/hepta-learning-artifacts/src/iteration.rs"]
mod iteration;
#[path = "../../../../../codex-rs/hepta-learning-artifacts/src/learning_iteration.rs"]
mod learning_iteration;
#[path = "../../../../../codex-rs/hepta-learning-artifacts/src/learning_iteration_digest.rs"]
mod learning_iteration_digest;
#[path = "../../../../../codex-rs/hepta-learning-artifacts/src/learning_iteration_scope.rs"]
mod learning_iteration_scope;
#[path = "../../../../../codex-rs/hepta-learning-artifacts/src/learning_iteration_types.rs"]
mod learning_iteration_types;

pub use cell_bundle::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
pub use iteration::*;
pub use learning_iteration::*;
pub use learning_iteration_digest::learning_iteration_receipt_signing_bytes_v1;
pub use learning_iteration_scope::*;
pub use learning_iteration_types::*;
use std::error::Error;
use std::io::Read;
use std::io::{self};

fn id(name: &str) -> StableId {
    StableId::new(format!("offline:{name}")).expect("fixed offline label")
}

fn tag(value: &str) -> Digest32 {
    Digest32::of_parts(&[b"offline:readout:v1\0", value.as_bytes()])
}

fn main() -> Result<(), Box<dyn Error>> {
    let mut input = String::new();
    io::stdin().take(4097).read_to_string(&mut input)?;
    if input.len() > 4096 {
        return Err("oversized audit input".into());
    }
    let mut fields = input.split_ascii_whitespace();
    let mut digest = || -> Result<Digest32, Box<dyn Error>> {
        Ok(fields.next().ok_or("missing component")?.parse()?)
    };
    let selected_artifact_digest = digest()?;
    let dataset = digest()?;
    let update_rule = digest()?;
    let evaluation_profile = digest()?;
    let tokenizer = digest()?;
    let normalizer = digest()?;
    let numeric_profile = digest()?;
    let output_schema = digest()?;
    let state_schema = digest()?;
    let state_semantics = digest()?;
    let mut read_components = || -> Result<CellBundleComponentsV1, Box<dyn Error>> {
        Ok(CellBundleComponentsV1 {
            base: digest()?,
            encoder: digest()?,
            heads: digest()?,
            composition: digest()?,
            calibration: digest()?,
            cell_adapter: None,
            organ_adapter: None,
            tokenizer,
            normalizer,
            numeric_profile,
            output_schema,
            state_schema,
            state_semantics,
        })
    };
    let parent = CellCompatibilityBundleV1 {
        artifact_id: id("parent"),
        generation: Generation::new(1).expect("generation"),
        components: read_components()?,
        training_lineage: None,
        rollback_predecessor: None,
    };
    let original = parent.digest()?;
    let candidate = CellCompatibilityBundleV1 {
        artifact_id: id("candidate"),
        generation: Generation::new(2).expect("generation"),
        components: read_components()?,
        training_lineage: Some(CellTrainingLineageV1 {
            source_bundle: original,
            dataset,
            update_rule,
            evaluation_profile,
        }),
        rollback_predecessor: Some(original),
    };
    let steps = fields.next().ok_or("steps")?.parse()?;
    let milliseconds = fields.next().ok_or("time")?.parse()?;
    let artifact_bytes = fields.next().ok_or("bytes")?.parse()?;
    if fields.next().is_some() {
        return Err("unexpected trailing data".into());
    }
    let req = LearningIterationRequestV1 {
        operation_id: id("component-audit"),
        principal_id: id("research"),
        agent_id: id("agent"),
        cell_id: id("generator"),
        source_run_id: id("origin"),
        completed_task_receipt: tag("fixture-only"),
        selected_artifact_digest,
        evaluation_profile,
        selected_bundle: parent.clone(),
        envelope: IterationEnvelopeV1 {
            envelope_id: id("trial"),
            base_commit: tag("fixture-commit"),
            base_tree: tag("fixture-tree"),
            objective_digest: evaluation_profile,
            grammar_digest: tag("trial-grammar"),
            maximum_files: 1,
            maximum_diff_bytes: 1048576,
            maximum_candidates: 1,
            maximum_parallel_sandboxes: 1,
            expiry_unix_seconds: 1,
        },
        budget: LearningIterationBudgetV1 {
            maximum_dataset_rows: 10000,
            maximum_dataset_bytes: 1 << 30,
            maximum_training_steps: 16,
            maximum_training_milliseconds: 86400000,
            maximum_artifact_bytes: 1 << 20,
        },
    };
    let owners = LearningIterationOwnersV1 {
        evidence_trust_digest: tag("not-a-trust-root"),
        experience: id("experience"),
        dataset: id("dataset"),
        trainer: id("trainer"),
        evaluator: id("evaluator"),
        proposal: id("proposal"),
        selector: id("selector"),
        next_use_observer: id("next-use"),
    };
    let observed = LearningIterationObservationV1::Training {
        candidate: Box::new(candidate.clone()),
        steps,
        milliseconds,
        artifact_bytes,
    };
    for scope in [LearningUpdateScopeV2::Cell, LearningUpdateScopeV2::Organ] {
        let frozen = FrozenLearningScopeV2::freeze(&req, &owners, scope, update_rule)?;
        frozen.validate_request(&req, &owners)?;
        let status = match frozen.validate_observation(&observed) {
            Ok(()) => "within",
            Err(LearningIterationError::UpdateScopeMismatch) => "outside",
            Err(e) => return Err(e.into()),
        };
        println!("{scope:?} {status} {}", frozen.binding());
        let drift = FrozenLearningScopeV2::freeze(&req, &owners, scope, tag("other-rule"))?;
        if drift.validate_observation(&observed) != Err(LearningIterationError::UpdateScopeMismatch)
        {
            return Err("rule drift accepted".into());
        }
    }
    if FrozenLearningScopeV2::freeze(
        &req,
        &owners,
        LearningUpdateScopeV2::BaseRelease,
        update_rule,
    ) != Err(LearningIterationError::SlowReleaseRequired)
    {
        return Err("base release should require its own path".into());
    }
    let cut = |transition| {
        prepare_cell_bundle_cutover_v1(
            id("cut-test"),
            id("state-owner"),
            CellStatePartitionV1 {
                principal_id: id("research"),
                agent_id: id("agent"),
                cell_id: id("generator"),
                run_id: id("next"),
            },
            &parent,
            &candidate,
            transition,
        )
    };
    if cut(CellStateTransitionV1::Preserve {
        checkpoint: tag("fixture-checkpoint"),
    }) != Err(CellBundleError::IncompatiblePreservedState)
    {
        return Err("changed components cannot be carried over".into());
    }
    let reset = cut(CellStateTransitionV1::Reset {
        initializer: tag("fixture-initializer"),
        target_checkpoint: tag("fixture-reset"),
    })?;
    println!("parent {original}");
    println!("candidate {}", candidate.digest()?);
    println!("reset {}", reset.plan_digest());
    Ok(())
}
