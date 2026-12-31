//! Actual public calibration-load qualification for a prepared canonical run.
//! Four separate fixture Ledgers and two independent selection receipts are
//! retained. Explicit labels are functional test data, not measured usefulness.
use crate::AgentdConfig;
use crate::AgentdState;
use crate::CognitiveContextItem;
use crate::CurrentCognitiveSelectionTrust;
use crate::MemoryContextValueCalibrationRowV1;
use crate::MemoryContextValueCalibrationV1;
use crate::PinnedCognitiveRanker;
use crate::PinnedMemoryContextValueOwnerV1;
use crate::cognitive_action_id;
use crate::cognitive_sensor_id;
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_intelligence_eval::selection_signing_payload_v1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[path = "objective_memory_canonical_calibration_artifacts.rs"]
mod artifacts;
#[path = "objective_memory_canonical_calibration_dataset.rs"]
mod dataset;
#[path = "objective_memory_canonical_calibration_evaluation.rs"]
mod evaluation;
#[path = "objective_memory_canonical_calibration_provider.rs"]
mod provider;
#[path = "objective_memory_canonical_calibration_registry.rs"]
mod registry;
#[path = "objective_memory_canonical_calibration_signing.rs"]
mod signing;

struct KeepAlive {
    _datasets: Vec<dataset::DatasetOwner>,
    _registry: registry::RegistryFixture,
    _selection_current: Arc<dyn CurrentCognitiveSelectionTrust>,
    _raw_evaluation: evaluation::Evaluation,
    _value_evaluation: evaluation::Evaluation,
}

pub(super) struct CanonicalCalibrationFixture {
    pub(super) ranker: Arc<PinnedCognitiveRanker>,
    pub(super) values: Arc<PinnedMemoryContextValueOwnerV1>,
    pub(super) model: TabularOperatorArtifactV1,
    pub(super) model_pin: TabularPayloadPinV1,
    _owners: Mutex<KeepAlive>,
    _directory: tempfile::TempDir,
}

fn reward_index(targets: &[FixedQ32]) -> TestResult<usize> {
    if targets.len() != 2 || targets[0] == targets[1] {
        return Err("independent functional choice requires two distinct explicit labels".into());
    }
    Ok(usize::from(targets[1] > targets[0]))
}

#[allow(clippy::too_many_arguments)]
fn calibration(
    name: &str,
    generation: u64,
    record: &RunStartRecordV1,
    query: &str,
    items: &[CognitiveContextItem],
    raw: &TabularOperatorArtifactV1,
    target_model: &TabularOperatorArtifactV1,
    target_dataset: &dataset::DatasetOwner,
) -> TestResult<MemoryContextValueCalibrationV1> {
    let raw_pin = artifacts::model_pin(raw)?;
    let raw_model =
        LoadedTabularOperatorV1::from_pinned_payload(&encode_tabular_payload_v1(raw)?, &raw_pin)?;
    let observed_model = LoadedTabularOperatorV1::from_pinned_payload(
        &encode_tabular_payload_v1(target_model)?,
        &artifacts::model_pin(target_model)?,
    )?;
    assert_eq!(
        target_model.dataset_digest,
        target_dataset.receipt.snapshot.dataset_digest
    );
    assert_eq!(target_dataset.writer.snapshot()?, target_dataset.snapshot);
    let sensor = cognitive_sensor_id(query)?;
    let mut rows = Vec::new();
    for item in items {
        let action = cognitive_action_id(item)?;
        let prediction = raw_model.predict(&sensor, &action)?;
        let observed = observed_model.predict(&sensor, &action)?;
        if observed.value < FixedQ32::ZERO || observed.value > FixedQ32::ONE {
            return Err(
                "explicit calibration labels are outside the Context bounded domain".into(),
            );
        }
        let mut evidence = b"qualification.explicit-calibration-record-binding.v1\0".to_vec();
        for digest in [
            target_dataset.receipt.snapshot.dataset_digest,
            target_model.artifact_digest,
            observed.cell_evidence_digest,
            record.admission.intent_digest,
            record.objective_function_v1_digest,
        ] {
            evidence.extend_from_slice(digest.as_array());
        }
        rows.push(MemoryContextValueCalibrationRowV1 {
            sensor_id: sensor.clone(),
            action_id: action,
            raw_value: prediction.value,
            cell_evidence_digest: prediction.cell_evidence_digest,
            expected_value: observed.value,
            calibration_evidence_digest: Digest32::of_bytes(&evidence),
        });
    }
    rows.sort_by(|left, right| {
        (&left.sensor_id, &left.action_id).cmp(&(&right.sensor_id, &right.action_id))
    });
    Ok(MemoryContextValueCalibrationV1 {
        artifact_id: signing::id(name),
        task_digest: record.admission.intent_digest,
        objective_protocol_digest: record.objective_function_v1_digest,
        model_artifact_id: raw.artifact_id.clone(),
        model_pin: raw_pin,
        calibration_dataset_digest: target_dataset.receipt.snapshot.dataset_digest,
        value_profile_digest: signing::digest(
            "qualification.explicit-bounded-memory-labels.v1.not-user-efficacy",
        ),
        generation: Generation::new(generation)?,
        rows,
    })
}

fn verify_evaluation(evaluation: &evaluation::Evaluation) -> TestResult<()> {
    assert_eq!(
        evaluation.bundle.candidate_id,
        evaluation.request.candidate_id
    );
    assert_eq!(evaluation.roles.len(), 1);
    assert_eq!(
        evaluation.policy.no_change_baseline_id,
        evaluation.request.predecessor_id
    );
    assert_eq!(evaluation.policy.minimum_dataset_records, 2);
    assert_eq!(evaluation.policy.minimum_future_window_micros, 50_000);
    assert_eq!(evaluation.timing.windows.len(), 2);
    for window in &evaluation.timing.windows {
        assert_eq!(window.observation_count, 4096);
        assert!(
            window
                .ends_unix_micros
                .checked_sub(window.starts_unix_micros)
                .is_some_and(|elapsed| elapsed >= 50_000)
        );
    }
    assert!(!evaluation.evidence.generator_plan.payload_digest.is_zero());
    assert!(
        !evaluation
            .evidence
            .evaluator_bundle
            .payload_digest
            .is_zero()
    );
    assert_eq!(
        evaluation.selector.payload_digest,
        Digest32::of_bytes(&selection_signing_payload_v1(
            evaluation.selected.receipt()
        )?)
    );
    assert_eq!(evaluation.holdout_anchor.fence_generation, 1);
    assert_eq!(evaluation.holdout_anchor.record_count, 2);
    assert!(!evaluation.holdout_anchor.state_digest.is_zero());
    Ok(())
}

impl CanonicalCalibrationFixture {
    #[allow(clippy::too_many_arguments)]
    pub(super) fn new(
        config: &AgentdConfig,
        agentd: &AgentdState,
        record: &RunStartRecordV1,
        query: &str,
        items: &[CognitiveContextItem],
        raw_targets: &[FixedQ32],
        calibrated_targets: &[FixedQ32],
    ) -> TestResult<Self> {
        let current_generation = agentd.current_generation()?;
        let identity = config.identity();
        if identity != agentd.identity()
            || record.snapshot.generation != current_generation
            || record.snapshot.objective_digest.is_zero()
            || calibrated_targets
                .iter()
                .any(|value| *value < FixedQ32::ZERO || *value > FixedQ32::ONE)
        {
            return Err("original canonical identity or explicit calibration labels differ".into());
        }
        let raw_reward = reward_index(raw_targets)?;
        let value_reward = reward_index(calibrated_targets)?;
        let directory = tempfile::tempdir()?;
        let root = directory.path();
        let raw_baseline_targets = [raw_targets[1], raw_targets[0]];
        let value_baseline_targets = [calibrated_targets[1], calibrated_targets[0]];
        let (raw_baseline, raw_baseline_owner) = dataset::fit(
            &root.join("raw-baseline-ledger"),
            "canonical-raw-baseline",
            record,
            query,
            items,
            &raw_baseline_targets,
            1,
        )?;
        let (model, raw_owner) = dataset::fit(
            &root.join("raw-candidate-ledger"),
            "canonical-raw-candidate",
            record,
            query,
            items,
            raw_targets,
            2,
        )?;
        let (value_baseline_model, value_baseline_owner) = dataset::fit(
            &root.join("value-baseline-ledger"),
            "canonical-value-baseline-labels",
            record,
            query,
            items,
            &value_baseline_targets,
            1,
        )?;
        let (value_model, value_owner) = dataset::fit(
            &root.join("value-candidate-ledger"),
            "canonical-value-candidate-labels",
            record,
            query,
            items,
            calibrated_targets,
            2,
        )?;
        let value_baseline = calibration(
            "canonical-calibration-baseline",
            1,
            record,
            query,
            items,
            &model,
            &value_baseline_model,
            &value_baseline_owner,
        )?;
        let value_candidate = calibration(
            "canonical-calibration-candidate",
            2,
            record,
            query,
            items,
            &model,
            &value_model,
            &value_owner,
        )?;
        let raw_baseline = artifacts::EvaluationArtifact::raw(&raw_baseline)?;
        let raw_candidate = artifacts::EvaluationArtifact::raw(&model)?;
        let value_baseline = artifacts::EvaluationArtifact::calibrated(&value_baseline, &model)?;
        let value_candidate = artifacts::EvaluationArtifact::calibrated(&value_candidate, &model)?;
        let (_, signing) = signing::signing(
            evaluation::clock()?.evidence_unix_micros(),
            1_000,
            record.authentication.scope_digest,
            record.snapshot.objective_digest,
        );
        let selection_current =
            registry::selection_current(&root.join("selection-CURRENT"), &signing)?;
        let raw_evaluation = evaluation::qualify(
            &root.join("raw-independent-evaluation"),
            &raw_candidate,
            &raw_baseline,
            &raw_owner.receipt,
            &raw_owner.snapshot,
            query,
            items,
            raw_reward,
            &signing,
        )?;
        let value_evaluation = evaluation::qualify(
            &root.join("value-independent-evaluation"),
            &value_candidate,
            &value_baseline,
            &value_owner.receipt,
            &value_owner.snapshot,
            query,
            items,
            value_reward,
            &signing,
        )?;
        verify_evaluation(&raw_evaluation)?;
        verify_evaluation(&value_evaluation)?;
        assert_ne!(
            raw_evaluation.selected.receipt().candidate_id,
            value_evaluation.selected.receipt().candidate_id
        );
        let published = registry::publish(
            &root.join("registry"),
            &raw_baseline,
            &raw_candidate,
            &value_baseline,
            &value_candidate,
            record.authentication.scope_digest,
        )?;
        assert_eq!(
            published.registry.snapshot().head_digest,
            published.receipt.head_digest
        );
        let model_pin = artifacts::model_pin(&model)?;
        let ranker = Arc::new(PinnedCognitiveRanker::load_evaluated_for_config(
            config,
            File::open(&published.snapshot)?,
            File::open(&published.raw_payload)?,
            published.raw_spec.clone(),
            model_pin.clone(),
            Arc::clone(&published.current),
            raw_evaluation.selected.clone(),
            Arc::clone(&selection_current),
        )?);
        let value_pin = value_candidate.calibration.ok_or("actual Parameters pin")?;
        // A valid raw-model selection cannot authorize this Parameters artifact.
        assert!(
            PinnedMemoryContextValueOwnerV1::load_evaluated_for_config(
                config,
                File::open(&published.snapshot)?,
                File::open(&published.value_payload)?,
                published.value_spec.clone(),
                value_pin.clone(),
                &published.current,
                raw_evaluation.selected.clone(),
                &selection_current,
            )
            .is_err()
        );
        let mut changed_pin = value_pin.clone();
        changed_pin.task_digest = signing::digest("different-canonical-task");
        assert!(
            PinnedMemoryContextValueOwnerV1::load_evaluated_for_config(
                config,
                File::open(&published.snapshot)?,
                File::open(&published.value_payload)?,
                published.value_spec.clone(),
                changed_pin,
                &published.current,
                value_evaluation.selected.clone(),
                &selection_current,
            )
            .is_err()
        );
        let values = PinnedMemoryContextValueOwnerV1::load_evaluated_for_config(
            config,
            File::open(&published.snapshot)?,
            File::open(&published.value_payload)?,
            published.value_spec.clone(),
            value_pin,
            &published.current,
            value_evaluation.selected.clone(),
            &selection_current,
        )?;
        values.revalidate()?;
        assert_eq!(
            ranker.current_policy_digest(
                &config.identity().agent_id,
                config.identity().spawn_generation,
            )?,
            model_pin.payload_digest
        );
        if agentd.current_generation()? != current_generation {
            return Err(
                "original canonical generation changed during calibration qualification".into(),
            );
        }
        Ok(Self {
            ranker,
            values,
            model,
            model_pin,
            _owners: Mutex::new(KeepAlive {
                _datasets: vec![
                    raw_baseline_owner,
                    raw_owner,
                    value_baseline_owner,
                    value_owner,
                ],
                _registry: published,
                _selection_current: selection_current,
                _raw_evaluation: raw_evaluation,
                _value_evaluation: value_evaluation,
            }),
            _directory: directory,
        })
    }
}
