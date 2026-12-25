//! Bounded, owner-revalidated candidate preparation. Evidence membership binds
//! record identities; caller-supplied targets are not certified ledger outcomes.
//! These candidates and their payloads retain DENY_ALL and confer no authority.

use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::legacy_source16d_v1::LoadedTabularOperatorV1;
use crate::legacy_source16d_v1::StrictLearnedOperatorError;
use crate::legacy_source16d_v1::TabularOperatorArtifactV1;
use crate::legacy_source16d_v1::TabularOperatorPlanV1;
use crate::legacy_source16d_v1::TabularOperatorSampleV1;
use crate::legacy_source16d_v1::TabularPayloadError;
use crate::legacy_source16d_v1::TabularPayloadPinV1;
use crate::legacy_source16d_v1::TabularWorldModelV1;
use crate::legacy_source16d_v1::TrainingProfileV1;
use crate::legacy_source16d_v1::WorkCancellationV1;
use crate::legacy_source16d_v1::WorkControlError;
use crate::legacy_source16d_v1::WorkControlV1;
use crate::legacy_source16d_v1::WorldModelError;
use crate::legacy_source16d_v1::WorldModelProfileV1;
use crate::legacy_source16d_v1::WorldModelSampleV1;
use crate::legacy_source16d_v1::encode_tabular_payload_v1;
use crate::legacy_source16d_v1::fit_tabular_operator_strict_controlled_v3;
use crate::legacy_source16d_v1::fit_transition_model_controlled_v3;

const Q32_SCALE: u64 = 1_u64 << 32;

/// Caller-supplied values that are not themselves identity claims. Objective,
/// dataset, generation, profile digest, sensor-core digest and limits are all
/// derived from the canonical profile and owner receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct UnboundTabularOperatorPlanV3 {
    pub artifact_id: StableId,
    pub producer_id: StableId,
    pub sensor_ids: Vec<StableId>,
    pub action_ids: Vec<StableId>,
    pub samples: Vec<TabularOperatorSampleV1>,
}

/// One-shot capability. It intentionally does not implement `Clone`.
#[must_use]
pub struct VerifiedTabularOperatorPlanV3 {
    plan: TabularOperatorPlanV1,
    dataset: DatasetSnapshotReceiptV3,
    maximum_absolute_error: FixedQ32,
    control: WorkControlV1,
}

#[must_use]
pub struct FittedTabularCandidateV3 {
    artifact: TabularOperatorArtifactV1,
    dataset: DatasetSnapshotReceiptV3,
    control: WorkControlV1,
}

#[must_use]
pub struct PublicationReadyTabularCandidateV3 {
    artifact: TabularOperatorArtifactV1,
    dataset: DatasetSnapshotReceiptV3,
    control: WorkControlV1,
}

/// Product handoff contains bytes and their exact pin, never a mutable or
/// independently constructible raw artifact.
#[must_use]
pub struct PreparedTabularPayloadV3 {
    bytes: Vec<u8>,
    pin: TabularPayloadPinV1,
    artifact_id: StableId,
    producer_id: StableId,
    dataset: DatasetSnapshotReceiptV3,
    control: WorkControlV1,
}

impl PreparedTabularPayloadV3 {
    #[must_use]
    pub fn bytes(&self) -> &[u8] {
        &self.bytes
    }

    #[must_use]
    pub fn pin(&self) -> &TabularPayloadPinV1 {
        &self.pin
    }

    #[must_use]
    pub fn artifact_id(&self) -> &StableId {
        &self.artifact_id
    }

    #[must_use]
    pub fn producer_id(&self) -> &StableId {
        &self.producer_id
    }

    /// Recheck the retained owner receipt and work deadline at the final load.
    pub fn into_loaded(
        self,
        owner: &LedgerWriter,
        now: u64,
    ) -> Result<LoadedTabularOperatorV1, FinalUseError> {
        self.control.checkpoint(/*completed_operations*/ 0)?;
        owner.revalidate_dataset_snapshot(&self.dataset, now)?;
        let loaded = LoadedTabularOperatorV1::from_pinned_payload(&self.bytes, &self.pin)?;
        self.control.checkpoint(/*completed_operations*/ 0)?;
        owner.revalidate_dataset_snapshot(&self.dataset, now)?;
        Ok(loaded)
    }
}

/// Freeze a one-shot tabular training capability whose deadline, cancellation
/// state and operation budget are created from the canonical profile itself.
pub fn verify_tabular_operator_plan_v3(
    owner: &LedgerWriter,
    input: UnboundTabularOperatorPlanV3,
    profile: &TrainingProfileV1,
    dataset: DatasetSnapshotReceiptV3,
    now: u64,
) -> Result<(VerifiedTabularOperatorPlanV3, WorkCancellationV1), FinalUseError> {
    let (control, cancellation) = profile.start_work()?;
    control.checkpoint(/*completed_operations*/ 0)?;
    if input.samples.is_empty()
        || input.samples.len() > crate::legacy_source16d_v1::learned::MAX_QUALIFIED_SAMPLES
    {
        return Err(FinalUseError::Learned(
            crate::legacy_source16d_v1::LearnedOperatorError::SampleLimit.into(),
        ));
    }
    owner.revalidate_dataset_snapshot(&dataset, now)?;
    if dataset.snapshot.objective_digest != profile.objective_digest() {
        return Err(FinalUseError::Binding("objective/profile"));
    }
    if dataset.snapshot.eligible_frontier != profile.dataset_frontier() {
        return Err(FinalUseError::Binding("dataset frontier/profile"));
    }
    verify_evidence_membership(
        &dataset.snapshot.source_record_digests,
        input.samples.iter().map(|sample| sample.evidence_digest),
        &control,
        "dataset evidence membership",
    )?;
    let plan = TabularOperatorPlanV1 {
        artifact_id: input.artifact_id,
        producer_id: input.producer_id,
        generation: profile.generation(),
        objective_digest: profile.objective_digest(),
        dataset_digest: dataset.snapshot.dataset_digest,
        sensor_core_digest: profile.sensor_core_digest(),
        training_profile_digest: profile.digest(),
        minimum_samples_per_cell: profile.minimum_samples_per_cell(),
        sensor_ids: input.sensor_ids,
        action_ids: input.action_ids,
        samples: input.samples,
    };
    Ok((
        VerifiedTabularOperatorPlanV3 {
            plan,
            dataset,
            maximum_absolute_error: profile.maximum_absolute_error(),
            control,
        },
        cancellation,
    ))
}

pub fn fit_tabular_operator_verified_v3(
    owner: &LedgerWriter,
    verified: VerifiedTabularOperatorPlanV3,
    now: u64,
) -> Result<FittedTabularCandidateV3, FinalUseError> {
    let VerifiedTabularOperatorPlanV3 {
        plan,
        dataset,
        maximum_absolute_error,
        control,
    } = verified;
    control.checkpoint(/*completed_operations*/ 0)?;
    owner.revalidate_dataset_snapshot(&dataset, now)?;
    let operations = u64::try_from(plan.samples.len()).map_err(|_| FinalUseError::Arithmetic)?;
    let artifact = fit_tabular_operator_strict_controlled_v3(plan, &control)?;
    validate_tabular_error_budget(&artifact, maximum_absolute_error, &control)?;
    control.checkpoint(operations)?;
    owner.revalidate_dataset_snapshot(&dataset, now)?;
    Ok(FittedTabularCandidateV3 {
        artifact,
        dataset,
        control,
    })
}

/// Final publication/selection fence. A correction, revocation, unlearning,
/// cancellation or expired deadline between fit and handoff rejects the value.
pub fn revalidate_tabular_candidate_for_publication_v3(
    owner: &LedgerWriter,
    fitted: FittedTabularCandidateV3,
    now: u64,
) -> Result<PublicationReadyTabularCandidateV3, FinalUseError> {
    fitted.control.checkpoint(/*completed_operations*/ 0)?;
    owner.revalidate_dataset_snapshot(&fitted.dataset, now)?;
    if fitted.artifact.authority != AuthorityPosture::DENY_ALL {
        return Err(FinalUseError::Binding("candidate authority"));
    }
    Ok(PublicationReadyTabularCandidateV3 {
        artifact: fitted.artifact,
        dataset: fitted.dataset,
        control: fitted.control,
    })
}

impl PublicationReadyTabularCandidateV3 {
    pub fn prepare_pinned_payload(
        self,
        owner: &LedgerWriter,
        now: u64,
    ) -> Result<PreparedTabularPayloadV3, FinalUseError> {
        self.control.checkpoint(/*completed_operations*/ 0)?;
        owner.revalidate_dataset_snapshot(&self.dataset, now)?;
        let bytes = encode_tabular_payload_v1(&self.artifact)?;
        self.control.checkpoint(/*completed_operations*/ 0)?;
        owner.revalidate_dataset_snapshot(&self.dataset, now)?;
        let pin = TabularPayloadPinV1 {
            payload_digest: Digest32::of_bytes(&bytes),
            artifact_digest: self.artifact.artifact_digest,
            objective_digest: self.artifact.objective_digest,
            dataset_digest: self.artifact.dataset_digest,
            sensor_core_digest: self.artifact.sensor_core_digest,
            training_profile_digest: self.artifact.training_profile_digest,
            generation: self.artifact.generation,
        };
        Ok(PreparedTabularPayloadV3 {
            bytes,
            pin,
            artifact_id: self.artifact.artifact_id,
            producer_id: self.artifact.producer_id,
            dataset: self.dataset,
            control: self.control,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct UnboundWorldModelDatasetV3 {
    pub model_id: StableId,
    pub samples: Vec<WorldModelSampleV1>,
}

#[must_use]
pub struct VerifiedWorldModelDatasetV3 {
    input: UnboundWorldModelDatasetV3,
    dataset: DatasetSnapshotReceiptV3,
    profile: WorldModelProfileV1,
    control: WorkControlV1,
}

#[must_use]
pub struct FittedWorldModelCandidateV3 {
    model: TabularWorldModelV1,
    dataset: DatasetSnapshotReceiptV3,
    profile_digest: Digest32,
    generation: Generation,
    control: WorkControlV1,
}

/// World-model publication remains qualification-only. The raw model is kept
/// private until a separately qualified pinned loader exists.
#[must_use]
pub struct PublicationReadyWorldModelCandidateV3 {
    model: TabularWorldModelV1,
    profile_digest: Digest32,
    generation: Generation,
}

impl PublicationReadyWorldModelCandidateV3 {
    #[must_use]
    pub fn model_digest(&self) -> Digest32 {
        self.model.model_digest
    }

    #[must_use]
    pub fn dataset_digest(&self) -> Digest32 {
        self.model.dataset_digest
    }

    #[must_use]
    pub fn profile_digest(&self) -> Digest32 {
        self.profile_digest
    }

    #[must_use]
    pub fn generation(&self) -> Generation {
        self.generation
    }
}

/// Freeze a one-shot world-model capability whose runtime controls are derived
/// from the canonical world-model profile rather than supplied separately.
pub fn verify_world_model_dataset_v3(
    owner: &LedgerWriter,
    input: UnboundWorldModelDatasetV3,
    profile: &WorldModelProfileV1,
    dataset: DatasetSnapshotReceiptV3,
    now: u64,
) -> Result<(VerifiedWorldModelDatasetV3, WorkCancellationV1), FinalUseError> {
    let (control, cancellation) = profile.start_work()?;
    control.checkpoint(/*completed_operations*/ 0)?;
    if input.samples.is_empty() {
        return Err(WorldModelError::EmptyDataset.into());
    }
    if input.samples.len() > crate::legacy_source16d_v1::world_model::MAX_QUALIFIED_SAMPLES {
        return Err(WorldModelError::SampleLimit.into());
    }
    owner.revalidate_dataset_snapshot(&dataset, now)?;
    if dataset.snapshot.objective_digest != profile.objective_digest() {
        return Err(FinalUseError::Binding("world objective/profile"));
    }
    if dataset.snapshot.eligible_frontier != profile.dataset_frontier() {
        return Err(FinalUseError::Binding("world dataset frontier/profile"));
    }
    verify_evidence_membership(
        &dataset.snapshot.source_record_digests,
        input.samples.iter().map(|sample| sample.evidence_digest),
        &control,
        "world dataset evidence membership",
    )?;
    Ok((
        VerifiedWorldModelDatasetV3 {
            input,
            dataset,
            profile: profile.clone(),
            control,
        },
        cancellation,
    ))
}

pub fn fit_transition_model_verified_v3(
    owner: &LedgerWriter,
    verified: VerifiedWorldModelDatasetV3,
    now: u64,
) -> Result<FittedWorldModelCandidateV3, FinalUseError> {
    let VerifiedWorldModelDatasetV3 {
        input,
        dataset,
        profile,
        control,
    } = verified;
    control.checkpoint(/*completed_operations*/ 0)?;
    owner.revalidate_dataset_snapshot(&dataset, now)?;
    let operations = u64::try_from(input.samples.len()).map_err(|_| FinalUseError::Arithmetic)?;
    let model = fit_transition_model_controlled_v3(
        input.model_id,
        dataset.snapshot.dataset_digest,
        input.samples,
        &control,
    )?;
    for estimate in &model.estimates {
        let support =
            usize::try_from(estimate.sample_count).map_err(|_| FinalUseError::Arithmetic)?;
        if support < profile.minimum_support_per_state_action() {
            return Err(FinalUseError::Binding("world minimum support"));
        }
    }
    validate_world_uncertainty_budget(&model, profile.maximum_uncertainty(), &control)?;
    control.checkpoint(operations)?;
    owner.revalidate_dataset_snapshot(&dataset, now)?;
    Ok(FittedWorldModelCandidateV3 {
        model,
        dataset,
        profile_digest: profile.digest(),
        generation: profile.generation(),
        control,
    })
}

pub fn revalidate_world_model_candidate_for_publication_v3(
    owner: &LedgerWriter,
    fitted: FittedWorldModelCandidateV3,
    now: u64,
) -> Result<PublicationReadyWorldModelCandidateV3, FinalUseError> {
    fitted.control.checkpoint(/*completed_operations*/ 0)?;
    owner.revalidate_dataset_snapshot(&fitted.dataset, now)?;
    if fitted.model.authority != AuthorityPosture::DENY_ALL {
        return Err(FinalUseError::Binding("world candidate authority"));
    }
    Ok(PublicationReadyWorldModelCandidateV3 {
        model: fitted.model,
        profile_digest: fitted.profile_digest,
        generation: fitted.generation,
    })
}

fn verify_evidence_membership(
    frozen: &[Digest32],
    actual: impl ExactSizeIterator<Item = Digest32>,
    control: &WorkControlV1,
    label: &'static str,
) -> Result<(), FinalUseError> {
    let count = actual.len();
    if count != frozen.len() {
        return Err(FinalUseError::Binding(label));
    }
    let mut seen = BTreeSet::new();
    for (index, digest) in actual.enumerate() {
        if index % 1_024 == 0 {
            control.checkpoint(u64::try_from(index).map_err(|_| FinalUseError::Arithmetic)?)?;
        }
        if frozen.binary_search(&digest).is_err() || !seen.insert(digest) {
            return Err(FinalUseError::Binding(label));
        }
    }
    control.checkpoint(u64::try_from(count).map_err(|_| FinalUseError::Arithmetic)?)?;
    Ok(())
}

fn validate_tabular_error_budget(
    artifact: &TabularOperatorArtifactV1,
    maximum_absolute_error: FixedQ32,
    control: &WorkControlV1,
) -> Result<(), FinalUseError> {
    let budget =
        u128::try_from(maximum_absolute_error.raw()).map_err(|_| FinalUseError::Arithmetic)?;
    for (index, cell) in artifact.cells.iter().enumerate() {
        if index % 256 == 0 {
            control.checkpoint(u64::try_from(index).map_err(|_| FinalUseError::Arithmetic)?)?;
        }
        let mean = i128::from(cell.mean_target.raw());
        let lower = (mean - i128::from(cell.minimum_target.raw())).unsigned_abs();
        let upper = (i128::from(cell.maximum_target.raw()) - mean).unsigned_abs();
        if lower.max(upper) > budget {
            return Err(FinalUseError::Binding("tabular error budget"));
        }
    }
    Ok(())
}

fn validate_world_uncertainty_budget(
    model: &TabularWorldModelV1,
    maximum_uncertainty: FixedQ32,
    control: &WorkControlV1,
) -> Result<(), FinalUseError> {
    let budget = u64::try_from(maximum_uncertainty.raw()).map_err(|_| FinalUseError::Arithmetic)?;
    for (index, estimate) in model.estimates.iter().enumerate() {
        if index % 256 == 0 {
            control.checkpoint(u64::try_from(index).map_err(|_| FinalUseError::Arithmetic)?)?;
        }
        let maximum_probability = estimate
            .branches
            .iter()
            .map(|branch| branch.probability.raw())
            .max()
            .ok_or(FinalUseError::Arithmetic)?;
        let uncertainty = Q32_SCALE
            .checked_sub(maximum_probability)
            .ok_or(FinalUseError::Arithmetic)?;
        if uncertainty > budget {
            return Err(FinalUseError::Binding("world uncertainty budget"));
        }
    }
    Ok(())
}

#[derive(Debug)]
pub enum FinalUseError {
    Ledger(ProductionLedgerError),
    Learned(StrictLearnedOperatorError),
    WorldModel(WorldModelError),
    WorkControl(WorkControlError),
    Payload(TabularPayloadError),
    Binding(&'static str),
    Arithmetic,
}

impl fmt::Display for FinalUseError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for FinalUseError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Ledger(error) => Some(error),
            Self::Learned(error) => Some(error),
            Self::WorldModel(error) => Some(error),
            Self::WorkControl(error) => Some(error),
            Self::Payload(error) => Some(error),
            Self::Binding(_) | Self::Arithmetic => None,
        }
    }
}

impl From<ProductionLedgerError> for FinalUseError {
    fn from(value: ProductionLedgerError) -> Self {
        Self::Ledger(value)
    }
}

impl From<StrictLearnedOperatorError> for FinalUseError {
    fn from(value: StrictLearnedOperatorError) -> Self {
        Self::Learned(value)
    }
}

impl From<WorldModelError> for FinalUseError {
    fn from(value: WorldModelError) -> Self {
        Self::WorldModel(value)
    }
}

impl From<WorkControlError> for FinalUseError {
    fn from(value: WorkControlError) -> Self {
        Self::WorkControl(value)
    }
}

impl From<TabularPayloadError> for FinalUseError {
    fn from(value: TabularPayloadError) -> Self {
        Self::Payload(value)
    }
}
