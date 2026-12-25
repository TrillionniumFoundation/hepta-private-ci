//! Per-step Cell/current-input and NDU data binding for the existing Native owner.
//! No receipt below grants effect authority or manufactures model observations.

use std::collections::BTreeSet;
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;

use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_ndu::ContributionSet;
use codex_hepta_ndu::EvaluationPolicyV1;
use codex_hepta_ndu::FeasibilityPosture;
use codex_hepta_ndu::NduEvaluationReceiptV2;
use codex_hepta_ndu::ScalarizationProfile;
use codex_hepta_ndu::UtilityProfile;
use codex_hepta_ndu::evaluate_candidates_with_policy;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellOwnerJournalReadbackV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::GenerationCellObservationV1;
use super::Result;

#[path = "native_generation_binding_query.rs"]
mod query;
pub use query::NativeGenerationActionEntryV1;
pub use query::NativeGenerationFinalUseV1;
pub use query::NativeGenerationStepQueryV1;
pub use query::NativeGenerationUseV1;

#[path = "native_generation_binding_gate.rs"]
mod gate;
pub(crate) use gate::NativeGenerationBindingSessionV1;
pub(crate) use gate::NativeGenerationStepGateV1;

/// The host fixes this policy before entering the generation loop. Registered
/// utility/resource axes retain their original units; modeled DP units are not
/// physical MAC, token, memory or billing measurements.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeGenerationNduPolicyV1 {
    native_profile: Digest32,
    cell_definition: Digest32,
    cell_scope: CellScopeV1,
    source_template: FeatureSequenceIdentityV3,
    utility: UtilityProfile,
    scalarization: Option<ScalarizationProfile>,
    evaluation: EvaluationPolicyV1,
}

impl NativeGenerationNduPolicyV1 {
    pub fn new(
        native_profile: Digest32,
        cell_definition: Digest32,
        cell_scope: CellScopeV1,
        source_template: FeatureSequenceIdentityV3,
        utility: UtilityProfile,
        scalarization: Option<ScalarizationProfile>,
        evaluation: EvaluationPolicyV1,
    ) -> Result<Self> {
        if native_profile.is_zero() || cell_definition.is_zero()
            || cell_scope.agent_id != source_template.base.principal_id
        {
            return Err("native/Cell policy identities must be explicit".into());
        }
        source_template.digest()?;
        Ok(Self { native_profile, cell_definition, cell_scope, source_template,
            utility, scalarization, evaluation })
    }

    pub fn native_profile(&self) -> Digest32 { self.native_profile }
    pub fn cell_definition(&self) -> Digest32 { self.cell_definition }
    pub fn cell_scope(&self) -> &CellScopeV1 { &self.cell_scope }
    pub fn source_template(&self) -> &FeatureSequenceIdentityV3 { &self.source_template }
    pub fn utility(&self) -> &UtilityProfile { &self.utility }
    pub fn scalarization(&self) -> Option<&ScalarizationProfile> { self.scalarization.as_ref() }
    pub fn evaluation(&self) -> &EvaluationPolicyV1 { &self.evaluation }

    /// The host numeric producer must use this objective for ALL contributions.
    /// The Cell source belongs to its real owner, not to a caller-supplied receipt.
    pub fn objective_digest(
        &self, query: &NativeGenerationStepQueryV1,
        cell: &GenerationCellObservationV1, use_at: &NativeGenerationUseV1,
    ) -> Result<Digest32> {
        let input = query.encoder_input_digest();
        let observed = cell.observation_digest();
        let use_digest = use_at.digest()?;
        Ok(Digest32::of_parts(&[
            b"hepta.native-generation.current-ndu.v1\0",
            input.as_array(), observed.as_array(), use_digest.as_array(),
        ]))
    }

    fn require_source(
        &self, query: &NativeGenerationStepQueryV1,
        cell: &GenerationCellObservationV1, now_ms: u64,
    ) -> Result<()> {
        let mut expected = self.source_template.clone();
        // These are the two declared varying source fields. All encoder,
        // normalization, purpose, scope, generation and authority fields remain
        // the exact host-selected source profile, never a cross-format alias.
        expected.base.input_digest = query.encoder_input_digest();
        expected.base.source_frontier_digest = cell.state().source_frontier;
        if query.profile_digest() != self.native_profile
            || cell.state().definition_digest != self.cell_definition
            || cell.state().scope != self.cell_scope
            || cell.source_identity() != &expected
            || &expected.base.principal_id != query.principal_id()
            || now_ms >= cell.source_expires_at_ms()
        {
            return Err("native current input/Cell/profile/expiry binding differs".into());
        }
        Ok(())
    }
}

trait CurrentCell: Send + Sync {
    fn require_current(&self) -> Result<()>;
}

struct CellLease<W: AnchorWitnessStore> {
    view: Arc<CellOwnerJournalReadbackV1<W>>,
    cell: GenerationCellObservationV1,
}

impl<W: AnchorWitnessStore + Send + Sync> CurrentCell for CellLease<W> {
    fn require_current(&self) -> Result<()> {
        self.cell.require_current(&self.view).map_err(Into::into)
    }
}

/// Private construction and an original shared journal lease prevent copied
/// evaluation/Cell receipts from becoming a new Native step admission.
pub struct NativeGenerationStepInputsV1 {
    policy: NativeGenerationNduPolicyV1,
    cell: GenerationCellObservationV1,
    current: Box<dyn CurrentCell>,
    objective: Digest32,
    evaluation: NduEvaluationReceiptV2,
    binding_digest: Digest32,
}

impl NativeGenerationStepInputsV1 {
    pub fn evaluate_current<W: AnchorWitnessStore + Send + Sync + 'static>(
        policy: &NativeGenerationNduPolicyV1,
        query: &NativeGenerationStepQueryV1,
        use_at: &NativeGenerationUseV1,
        view: Arc<CellOwnerJournalReadbackV1<W>>,
        cell: GenerationCellObservationV1,
        contributions: ContributionSet,
    ) -> Result<Self> {
        cell.require_current(&view)?;
        policy.require_source(query, &cell, use_at.now_ms())?;
        let objective = policy.objective_digest(query, &cell, use_at)?;
        let mut expected: BTreeSet<_> = query.catalog().iter()
            .map(|row| row.candidate_id.clone()).collect();
        expected.insert(StableId::new("abstain")?);
        if contributions.contributions.len() > 4096 {
            return Err("native current contribution envelope exceeds original NDU cap".into());
        }
        let actual: BTreeSet<_> = contributions.contributions.iter()
            .map(|row| row.candidate_id.clone()).collect();
        if actual != expected || contributions.objective_digest != objective
            || contributions.generation != cell.source_identity().base.generation
        {
            return Err("native NDU contribution input/generation/action catalog differs".into());
        }
        for row in query.catalog().iter().filter(|row| !row.eligible) {
            if !contributions.contributions.iter().any(|value|
                value.candidate_id == row.candidate_id
                    && value.feasibility == FeasibilityPosture::HardConstraintViolation)
            {
                return Err("native modeled-ineligible action lacks explicit hard rejection".into());
            }
        }
        // This is the original evaluator, including required organs, registered
        // axes, complete aggregation, abstain and feasibility. The supplied
        // numbers remain a responsibility of the explicit host numeric producer.
        let evaluation = evaluate_candidates_with_policy(
            contributions, policy.utility.clone(), policy.scalarization.clone(),
            policy.evaluation.clone(),
        )?;
        let selected = query.selected_candidate();
        if !evaluation.base.evaluated_candidates.iter()
            .any(|row| &row.candidate_id == selected)
            || evaluation.base.rejected_candidates.iter()
                .any(|row| &row.candidate_id == selected)
        {
            return Err("native selected action is not feasible in this exact NDU evaluation".into());
        }
        let binding_digest = Digest32::of_parts(&[
            b"hepta.native-generation.step-inputs.v1\0",
            objective.as_array(), evaluation.evaluation_digest_v2.as_array(),
        ]);
        let current = Box::new(CellLease { view, cell: cell.clone() });
        current.require_current()?;
        Ok(Self { policy: policy.clone(), cell, current, objective,
            evaluation, binding_digest })
    }

    pub fn cell(&self) -> &GenerationCellObservationV1 { &self.cell }
    pub fn evaluation(&self) -> &NduEvaluationReceiptV2 { &self.evaluation }
    pub fn binding_digest(&self) -> Digest32 { self.binding_digest }

    fn require(
        &self, policy: &NativeGenerationNduPolicyV1,
        query: &NativeGenerationStepQueryV1, use_at: &NativeGenerationUseV1,
    ) -> Result<()> {
        self.current.require_current()?;
        policy.require_source(query, &self.cell, use_at.now_ms())?;
        if &self.policy != policy
            || self.objective != policy.objective_digest(query, &self.cell, use_at)?
            || self.evaluation.base.objective_digest != self.objective
        {
            return Err("native step inputs belong to another current query/use/policy".into());
        }
        Ok(())
    }
}

pub type NativeGenerationBindingFutureV1<'a> =
    Pin<Box<dyn Future<Output = Result<NativeGenerationStepInputsV1>> + Send + 'a>>;

/// A real host must supply its encoder/Cell and model-to-NDU numeric mapping.
/// Missing or stale inputs are errors. This port neither owns physical effects
/// nor asserts that Cell.selected_candidate is a finite generation action.
/// Partial encoder/Cell costs must remain in their original owner journals.
pub trait NativeGenerationStepProviderV1: Send {
    fn produce<'a>(
        &'a mut self,
        policy: &'a NativeGenerationNduPolicyV1,
        query: &'a NativeGenerationStepQueryV1,
        use_at: &'a NativeGenerationUseV1,
    ) -> NativeGenerationBindingFutureV1<'a>;
}
