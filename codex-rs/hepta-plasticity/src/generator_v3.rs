//! Deterministic, generator-complete parameter candidate construction.
//!
//! V2 accepts a caller-supplied candidate set. This V3 generator closes that
//! source-level gap by defining a bounded search space and emitting every unique
//! candidate admitted by that deterministic search. It still grants no selection,
//! acceptance, training, installation, promotion, release or runtime-mutation authority.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::LayerNormDenominatorV2;
use crate::ParameterCandidateKindV2;
use crate::ParameterCandidateRequestV2;
use crate::ParameterDeltaV2;
use crate::ParameterMutationPolicyErrorV1;
use crate::ParameterMutationPolicyV1;
use crate::ParameterMutationSurfaceV1;
use crate::ProposalWindowV2;
use crate::parameter_mutation_policy_v1::VerifiedParameterMutationPolicyV1;

const MAX_V3_CANDIDATES: usize = 32;
const MAX_V3_UPDATE_SCALES: usize = MAX_V3_CANDIDATES - 1;
const MAX_V3_PARAMETER_DELTAS: usize = 4_096;
const MAX_V3_NORM_LAYERS: usize = 256;
const PER_LAYER_MAX_RELATIVE_PPM: u32 = 5_000;
const GLOBAL_MAX_RELATIVE_PPM: u32 = 2_500;
const PPM_DENOMINATOR: u128 = 1_000_000;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ParameterPlasticitySignalV3 {
    pub layer_id: StableId,
    pub parameter_id: StableId,
    pub eligibility: FixedQ32,
    pub modulator: FixedQ32,
    pub learning_rate: FixedQ32,
    pub lower_bound: FixedQ32,
    pub upper_bound: FixedQ32,
    pub evidence_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ParameterGeneratorProfileV3 {
    pub selected_artifact_digest: Digest32,
    pub window: ProposalWindowV2,
    pub norm_layers: Vec<LayerNormDenominatorV2>,
    /// Typed allowlist/protected-surface policy bound to this artifact/window.
    pub mutation_policy: ParameterMutationPolicyV1,
    /// Positive deterministic multipliers in `(0, 1]`. Every admitted scale is
    /// evaluated; candidates that collapse to identical deltas are deduplicated.
    pub update_scales: Vec<FixedQ32>,
    /// Explicit parameter-group mapping. No implicit broadcast is performed.
    pub signals: Vec<ParameterPlasticitySignalV3>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GeneratedParameterCandidateSetV3 {
    pub selected_artifact_digest: Digest32,
    pub window: ProposalWindowV2,
    pub norm_layers: Vec<LayerNormDenominatorV2>,
    pub candidates: Vec<ParameterCandidateRequestV2>,
    pub generator_digest: Digest32,
}

/// Why one parameter declared learnable by the control-engineering grammar did
/// not enter the exact signal set consumed by deterministic generation.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum GeneratorCoverageGapReasonV1 {
    MissingOwnerEvidence,
    PolicyDisabled,
    ProtectedSurface,
    UnsupportedParameter,
}

impl GeneratorCoverageGapReasonV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::MissingOwnerEvidence => 0,
            Self::PolicyDisabled => 1,
            Self::ProtectedSurface => 2,
            Self::UnsupportedParameter => 3,
        }
    }
}

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct GeneratorCoverageGapV1 {
    pub parameter_id: StableId,
    pub reason: GeneratorCoverageGapReasonV1,
    /// Owner- or policy-produced evidence explaining why this parameter is absent.
    pub evidence_digest: Digest32,
}

/// Explicit terminal meaning for a generator-complete no-change result.
///
/// Empty signal and empty scale profiles are deliberately distinct from a search
/// that considered eligible signals and found no admissible trust-region update.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GeneratorCoverageTerminalV1 {
    UpdateCandidates,
    ZeroEligibleSignals,
    PolicyDisabledUpdates,
    NoAdmissibleUpdate,
}

impl GeneratorCoverageTerminalV1 {
    pub const fn tag(self) -> u8 {
        match self {
            Self::UpdateCandidates => 0,
            Self::ZeroEligibleSignals => 1,
            Self::PolicyDisabledUpdates => 2,
            Self::NoAdmissibleUpdate => 3,
        }
    }
}

/// Coverage proof for the exact bounded search profile consumed by V3.
///
/// `expected_parameter_set_digest` is reconstructed from the union of the actual
/// signal identities and the explicitly explained gaps. That complete set must
/// cover every learnable parameter in the owner mutation policy, so a caller cannot
/// manufacture a no-change result by silently omitting a learnable parameter.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GeneratorCoverageReceiptV1 {
    pub expected_parameter_set_digest: Digest32,
    pub actual_signal_set_digest: Digest32,
    pub gaps: Vec<GeneratorCoverageGapV1>,
    pub scale_policy_digest: Digest32,
    pub mutation_grammar_digest: Digest32,
    pub selected_artifact_digest: Digest32,
    pub window: ProposalWindowV2,
    pub owner_frontier_digest: Digest32,
    pub terminal: GeneratorCoverageTerminalV1,
    pub coverage_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ParameterGeneratorErrorV3 {
    EmptyDigest(&'static str),
    NormLayerCountOutOfRange,
    DuplicateNormLayer(String),
    ZeroNormDenominator(String),
    ScaleCountOutOfRange,
    InvalidScale,
    DuplicateScale,
    SignalLimitExceeded,
    DuplicateParameter(String),
    MissingNormLayer(String),
    EmptySignalEvidence(String),
    InvertedBounds(String),
    MutationPolicy(ParameterMutationPolicyErrorV1),
    Arithmetic,
    CandidateIdentity,
    GeneratorDigestMismatch,
    EmptyExpectedParameterSet,
    EmptyOwnerFrontier,
    DuplicateExpectedParameter(String),
    DuplicateCoverageGap(String),
    CoverageGapEvidenceMissing(String),
    UnexpectedCoverageGap(String),
    MissingCoverageGap(String),
    UnexpectedSignal(String),
    CoverageDigestMismatch,
}

impl fmt::Display for ParameterGeneratorErrorV3 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for ParameterGeneratorErrorV3 {}
impl From<ParameterMutationPolicyErrorV1> for ParameterGeneratorErrorV3 {
    fn from(value: ParameterMutationPolicyErrorV1) -> Self {
        Self::MutationPolicy(value)
    }
}

/// Generate the complete bounded candidate set for the declared V3 search profile.
///
/// Completeness is relative to this exact deterministic generator: one explicit
/// no-change candidate plus every unique trust-region-admissible candidate obtained
/// by applying each declared scale to every declared signal. It is not a claim that
/// this search profile spans every useful model update.
pub fn generate_parameter_candidates_v3(
    mut profile: ParameterGeneratorProfileV3,
) -> Result<GeneratedParameterCandidateSetV3, ParameterGeneratorErrorV3> {
    validate_header(&profile)?;
    canonicalize_profile(&mut profile)?;

    let denominator_by_layer = profile
        .norm_layers
        .iter()
        .map(|layer| (layer.layer_id.clone(), layer.baseline_squared_l2_raw_q64))
        .collect::<BTreeMap<_, _>>();
    let global_baseline = profile.norm_layers.iter().try_fold(0_u128, |sum, layer| {
        sum.checked_add(layer.baseline_squared_l2_raw_q64)
            .ok_or(ParameterGeneratorErrorV3::Arithmetic)
    })?;

    let mut candidates = vec![ParameterCandidateRequestV2 {
        candidate_id: context_no_change_id(profile.selected_artifact_digest, &profile.window)?,
        kind: ParameterCandidateKindV2::NoChange,
        parameter_deltas: Vec::new(),
    }];
    let mut seen_candidate_ids = BTreeSet::new();
    seen_candidate_ids.insert(candidates[0].candidate_id.clone());

    for scale in &profile.update_scales {
        let mut deltas = Vec::with_capacity(profile.signals.len());
        for signal in &profile.signals {
            let delta = signal
                .eligibility
                .checked_mul(signal.modulator)
                .and_then(|value| value.checked_mul(signal.learning_rate))
                .and_then(|value| value.checked_mul(*scale))
                .map_err(|_| ParameterGeneratorErrorV3::Arithmetic)?
                .clamp(signal.lower_bound, signal.upper_bound)
                .map_err(|_| ParameterGeneratorErrorV3::Arithmetic)?;
            if delta == FixedQ32::ZERO {
                continue;
            }
            deltas.push(ParameterDeltaV2 {
                layer_id: signal.layer_id.clone(),
                parameter_id: signal.parameter_id.clone(),
                delta,
                lower_bound: signal.lower_bound,
                upper_bound: signal.upper_bound,
                evidence_digest: signal.evidence_digest,
            });
        }
        if deltas.is_empty()
            || !within_trust_region(&deltas, &denominator_by_layer, global_baseline)?
        {
            continue;
        }
        let candidate_id =
            content_candidate_id(profile.selected_artifact_digest, &profile.window, &deltas)?;
        if !seen_candidate_ids.insert(candidate_id.clone()) {
            continue;
        }
        candidates.push(ParameterCandidateRequestV2 {
            candidate_id,
            kind: ParameterCandidateKindV2::Update,
            parameter_deltas: deltas,
        });
    }

    candidates.sort_by(|left, right| left.candidate_id.cmp(&right.candidate_id));
    if candidates.len() > MAX_V3_CANDIDATES {
        return Err(ParameterGeneratorErrorV3::ScaleCountOutOfRange);
    }
    let generator_digest = digest_generated_set(&profile, &candidates)?;
    Ok(GeneratedParameterCandidateSetV3 {
        selected_artifact_digest: profile.selected_artifact_digest,
        window: profile.window,
        norm_layers: profile.norm_layers,
        candidates,
        generator_digest,
    })
}

pub fn verify_generated_parameter_candidates_v3(
    profile: ParameterGeneratorProfileV3,
    generated: &GeneratedParameterCandidateSetV3,
) -> Result<(), ParameterGeneratorErrorV3> {
    let expected = generate_parameter_candidates_v3(profile)?;
    if &expected != generated {
        return Err(ParameterGeneratorErrorV3::GeneratorDigestMismatch);
    }
    Ok(())
}

/// Exact bytes that an authenticated generator signs at the external trust boundary.
pub fn parameter_generator_signing_payload_v3(
    generated: &GeneratedParameterCandidateSetV3,
) -> Vec<u8> {
    let mut bytes = b"hepta.plasticity.parameter-generator.v3\0".to_vec();
    bytes.extend_from_slice(generated.generator_digest.as_array());
    bytes
}

pub fn build_generator_coverage_receipt_v1(
    profile: &ParameterGeneratorProfileV3,
    generated: &GeneratedParameterCandidateSetV3,
    mut expected_parameters: Vec<StableId>,
    mut gaps: Vec<GeneratorCoverageGapV1>,
    owner_frontier_digest: Digest32,
) -> Result<GeneratorCoverageReceiptV1, ParameterGeneratorErrorV3> {
    verify_generated_parameter_candidates_v3(profile.clone(), generated)?;
    if expected_parameters.is_empty() {
        return Err(ParameterGeneratorErrorV3::EmptyExpectedParameterSet);
    }
    if owner_frontier_digest.is_zero() {
        return Err(ParameterGeneratorErrorV3::EmptyOwnerFrontier);
    }
    expected_parameters.sort();
    if let Some(duplicate) = expected_parameters
        .windows(2)
        .find(|pair| pair[0] == pair[1])
        .map(|pair| pair[0].to_string())
    {
        return Err(ParameterGeneratorErrorV3::DuplicateExpectedParameter(
            duplicate,
        ));
    }

    let mut actual = profile
        .signals
        .iter()
        .map(|signal| signal.parameter_id.clone())
        .collect::<Vec<_>>();
    actual.sort();
    if let Some(unexpected) = actual
        .iter()
        .find(|parameter| expected_parameters.binary_search(parameter).is_err())
    {
        return Err(ParameterGeneratorErrorV3::UnexpectedSignal(
            unexpected.to_string(),
        ));
    }

    gaps.sort();
    for gap in &gaps {
        if gap.evidence_digest.is_zero() {
            return Err(ParameterGeneratorErrorV3::CoverageGapEvidenceMissing(
                gap.parameter_id.to_string(),
            ));
        }
        if actual.binary_search(&gap.parameter_id).is_ok()
            || expected_parameters
                .binary_search(&gap.parameter_id)
                .is_err()
        {
            return Err(ParameterGeneratorErrorV3::UnexpectedCoverageGap(
                gap.parameter_id.to_string(),
            ));
        }
    }
    if let Some(duplicate) = gaps
        .windows(2)
        .find(|pair| pair[0].parameter_id == pair[1].parameter_id)
        .map(|pair| pair[0].parameter_id.to_string())
    {
        return Err(ParameterGeneratorErrorV3::DuplicateCoverageGap(duplicate));
    }
    // The owner policy defines the minimum complete set. A caller must not
    // erase a learnable parameter from both the expected set and its gaps.
    if let Some(missing) = profile
        .mutation_policy
        .rules
        .iter()
        .filter(|rule| rule.surface == ParameterMutationSurfaceV1::LearnableParameter)
        .find(|rule| {
            expected_parameters
                .binary_search(&rule.parameter_id)
                .is_err()
        })
    {
        return Err(ParameterGeneratorErrorV3::MissingCoverageGap(
            missing.parameter_id.to_string(),
        ));
    }
    for expected in &expected_parameters {
        if actual.binary_search(expected).is_err()
            && gaps
                .binary_search_by(|gap| gap.parameter_id.cmp(expected))
                .is_err()
        {
            return Err(ParameterGeneratorErrorV3::MissingCoverageGap(
                expected.to_string(),
            ));
        }
    }

    let expected_parameter_set_digest = digest_parameter_ids(
        b"hepta.plasticity.expected-parameter-set.v1\0",
        &expected_parameters,
    )?;
    let actual_signal_set_digest =
        digest_parameter_ids(b"hepta.plasticity.actual-signal-set.v1\0", &actual)?;
    let scale_policy_digest = digest_scale_policy(&profile.update_scales)?;
    let has_update = generated
        .candidates
        .iter()
        .any(|candidate| candidate.kind == ParameterCandidateKindV2::Update);
    let terminal = if has_update {
        GeneratorCoverageTerminalV1::UpdateCandidates
    } else if profile.signals.is_empty() {
        GeneratorCoverageTerminalV1::ZeroEligibleSignals
    } else if profile.update_scales.is_empty() {
        GeneratorCoverageTerminalV1::PolicyDisabledUpdates
    } else {
        GeneratorCoverageTerminalV1::NoAdmissibleUpdate
    };
    let mut receipt = GeneratorCoverageReceiptV1 {
        expected_parameter_set_digest,
        actual_signal_set_digest,
        gaps,
        scale_policy_digest,
        mutation_grammar_digest: profile.mutation_policy.mutation_grammar_digest,
        selected_artifact_digest: profile.selected_artifact_digest,
        window: profile.window.clone(),
        owner_frontier_digest,
        terminal,
        coverage_digest: Digest32::ZERO,
    };
    receipt.coverage_digest = digest_generator_coverage_receipt_v1(&receipt)?;
    Ok(receipt)
}

pub fn verify_generator_coverage_receipt_v1(
    profile: &ParameterGeneratorProfileV3,
    generated: &GeneratedParameterCandidateSetV3,
    receipt: &GeneratorCoverageReceiptV1,
) -> Result<(), ParameterGeneratorErrorV3> {
    let mut expected_parameters = profile
        .signals
        .iter()
        .map(|signal| signal.parameter_id.clone())
        .collect::<Vec<_>>();
    expected_parameters.extend(receipt.gaps.iter().map(|gap| gap.parameter_id.clone()));
    let expected = build_generator_coverage_receipt_v1(
        profile,
        generated,
        expected_parameters,
        receipt.gaps.clone(),
        receipt.owner_frontier_digest,
    )?;
    if &expected != receipt {
        return Err(ParameterGeneratorErrorV3::CoverageDigestMismatch);
    }
    Ok(())
}

/// Canonical bytes independently signed by the Observer that resolved the
/// expected parameter set and owner frontier.
pub fn generator_coverage_signing_payload_v1(receipt: &GeneratorCoverageReceiptV1) -> Vec<u8> {
    let mut bytes = b"hepta.plasticity.generator-coverage.v1\0".to_vec();
    bytes.extend_from_slice(receipt.coverage_digest.as_array());
    bytes
}

fn digest_generator_coverage_receipt_v1(
    receipt: &GeneratorCoverageReceiptV1,
) -> Result<Digest32, ParameterGeneratorErrorV3> {
    let mut bytes = b"hepta.plasticity.generator-coverage-receipt.v1\0".to_vec();
    for digest in [
        receipt.expected_parameter_set_digest,
        receipt.actual_signal_set_digest,
        receipt.scale_policy_digest,
        receipt.mutation_grammar_digest,
        receipt.selected_artifact_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    push_id(&mut bytes, &receipt.window.window_id)?;
    bytes.extend_from_slice(receipt.window.window_digest.as_array());
    bytes.extend_from_slice(receipt.owner_frontier_digest.as_array());
    bytes.push(receipt.terminal.tag());
    push_len(&mut bytes, receipt.gaps.len())?;
    for gap in &receipt.gaps {
        push_id(&mut bytes, &gap.parameter_id)?;
        bytes.push(gap.reason.tag());
        bytes.extend_from_slice(gap.evidence_digest.as_array());
    }
    Ok(Digest32::of_bytes(&bytes))
}

fn digest_parameter_ids(
    domain: &[u8],
    parameters: &[StableId],
) -> Result<Digest32, ParameterGeneratorErrorV3> {
    let mut bytes = domain.to_vec();
    push_len(&mut bytes, parameters.len())?;
    for parameter in parameters {
        push_id(&mut bytes, parameter)?;
    }
    Ok(Digest32::of_bytes(&bytes))
}

fn digest_scale_policy(scales: &[FixedQ32]) -> Result<Digest32, ParameterGeneratorErrorV3> {
    let mut canonical = scales.to_vec();
    canonical.sort();
    let mut bytes = b"hepta.plasticity.scale-policy.v1\0".to_vec();
    push_len(&mut bytes, canonical.len())?;
    for scale in canonical {
        bytes.extend_from_slice(&scale.raw().to_be_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
}

fn validate_header(profile: &ParameterGeneratorProfileV3) -> Result<(), ParameterGeneratorErrorV3> {
    if profile.selected_artifact_digest.is_zero() {
        return Err(ParameterGeneratorErrorV3::EmptyDigest("selected artifact"));
    }
    if profile.window.window_digest.is_zero() {
        return Err(ParameterGeneratorErrorV3::EmptyDigest("window"));
    }
    if !(1..=MAX_V3_NORM_LAYERS).contains(&profile.norm_layers.len()) {
        return Err(ParameterGeneratorErrorV3::NormLayerCountOutOfRange);
    }
    if profile.update_scales.len() > MAX_V3_UPDATE_SCALES {
        return Err(ParameterGeneratorErrorV3::ScaleCountOutOfRange);
    }
    let product = profile
        .signals
        .len()
        .checked_mul(profile.update_scales.len().max(1))
        .ok_or(ParameterGeneratorErrorV3::Arithmetic)?;
    if profile.signals.len() > MAX_V3_PARAMETER_DELTAS || product > MAX_V3_PARAMETER_DELTAS {
        return Err(ParameterGeneratorErrorV3::SignalLimitExceeded);
    }
    Ok(())
}

fn canonicalize_profile(
    profile: &mut ParameterGeneratorProfileV3,
) -> Result<(), ParameterGeneratorErrorV3> {
    let mutation_policy = VerifiedParameterMutationPolicyV1::new(&profile.mutation_policy)?;
    if profile.mutation_policy.selected_artifact_digest != profile.selected_artifact_digest {
        return Err(ParameterMutationPolicyErrorV1::ArtifactMismatch.into());
    }
    if profile.mutation_policy.window != profile.window {
        return Err(ParameterMutationPolicyErrorV1::WindowMismatch.into());
    }
    profile
        .norm_layers
        .sort_by(|left, right| left.layer_id.cmp(&right.layer_id));
    let mut layer_ids = BTreeSet::new();
    for layer in &profile.norm_layers {
        if !layer_ids.insert(layer.layer_id.clone()) {
            return Err(ParameterGeneratorErrorV3::DuplicateNormLayer(
                layer.layer_id.to_string(),
            ));
        }
        if layer.baseline_squared_l2_raw_q64 == 0 {
            return Err(ParameterGeneratorErrorV3::ZeroNormDenominator(
                layer.layer_id.to_string(),
            ));
        }
    }

    profile.update_scales.sort();
    if profile
        .update_scales
        .windows(2)
        .any(|pair| pair[0] == pair[1])
    {
        return Err(ParameterGeneratorErrorV3::DuplicateScale);
    }
    if profile
        .update_scales
        .iter()
        .any(|scale| *scale <= FixedQ32::ZERO || *scale > FixedQ32::ONE)
    {
        return Err(ParameterGeneratorErrorV3::InvalidScale);
    }

    profile.signals.sort_by(|left, right| {
        left.layer_id
            .cmp(&right.layer_id)
            .then_with(|| left.parameter_id.cmp(&right.parameter_id))
    });
    let mut parameter_ids = BTreeSet::new();
    for signal in &profile.signals {
        if !parameter_ids.insert(signal.parameter_id.clone()) {
            return Err(ParameterGeneratorErrorV3::DuplicateParameter(
                signal.parameter_id.to_string(),
            ));
        }
        if !layer_ids.contains(&signal.layer_id) {
            return Err(ParameterGeneratorErrorV3::MissingNormLayer(
                signal.layer_id.to_string(),
            ));
        }
        if signal.evidence_digest.is_zero() {
            return Err(ParameterGeneratorErrorV3::EmptySignalEvidence(
                signal.parameter_id.to_string(),
            ));
        }
        if signal.lower_bound > signal.upper_bound {
            return Err(ParameterGeneratorErrorV3::InvertedBounds(
                signal.parameter_id.to_string(),
            ));
        }
        mutation_policy.authorize(
            profile.selected_artifact_digest,
            &profile.window,
            &signal.layer_id,
            &signal.parameter_id,
            signal.lower_bound,
            signal.upper_bound,
        )?;
    }
    Ok(())
}

fn within_trust_region(
    deltas: &[ParameterDeltaV2],
    denominator_by_layer: &BTreeMap<StableId, u128>,
    global_baseline: u128,
) -> Result<bool, ParameterGeneratorErrorV3> {
    let mut delta_by_layer = BTreeMap::<StableId, u128>::new();
    let mut global_delta = 0_u128;
    for delta in deltas {
        let raw = i128::from(delta.delta.raw());
        let squared =
            u128::try_from(raw * raw).map_err(|_| ParameterGeneratorErrorV3::Arithmetic)?;
        let total = delta_by_layer.entry(delta.layer_id.clone()).or_default();
        *total = total
            .checked_add(squared)
            .ok_or(ParameterGeneratorErrorV3::Arithmetic)?;
        global_delta = global_delta
            .checked_add(squared)
            .ok_or(ParameterGeneratorErrorV3::Arithmetic)?;
    }
    for (layer_id, delta_squared) in delta_by_layer {
        let baseline = denominator_by_layer
            .get(&layer_id)
            .copied()
            .ok_or_else(|| ParameterGeneratorErrorV3::MissingNormLayer(layer_id.to_string()))?;
        if !within_relative_limit(delta_squared, baseline, PER_LAYER_MAX_RELATIVE_PPM)? {
            return Ok(false);
        }
    }
    within_relative_limit(global_delta, global_baseline, GLOBAL_MAX_RELATIVE_PPM)
}

fn within_relative_limit(
    delta_squared: u128,
    baseline_squared: u128,
    maximum_relative_ppm: u32,
) -> Result<bool, ParameterGeneratorErrorV3> {
    if baseline_squared == 0 {
        return Ok(false);
    }
    let ppm_squared = u128::from(maximum_relative_ppm)
        .checked_mul(u128::from(maximum_relative_ppm))
        .ok_or(ParameterGeneratorErrorV3::Arithmetic)?;
    let denominator_squared = PPM_DENOMINATOR
        .checked_mul(PPM_DENOMINATOR)
        .ok_or(ParameterGeneratorErrorV3::Arithmetic)?;
    let left = delta_squared
        .checked_mul(denominator_squared)
        .ok_or(ParameterGeneratorErrorV3::Arithmetic)?;
    let right = baseline_squared
        .checked_mul(ppm_squared)
        .ok_or(ParameterGeneratorErrorV3::Arithmetic)?;
    Ok(left <= right)
}

fn context_no_change_id(
    selected_artifact_digest: Digest32,
    window: &ProposalWindowV2,
) -> Result<StableId, ParameterGeneratorErrorV3> {
    let mut bytes = b"hepta.plasticity.parameter-candidate.no-change.v3\0".to_vec();
    push_candidate_context(&mut bytes, selected_artifact_digest, window)?;
    stable_id(&format!(
        "candidate:no-change:{}",
        Digest32::of_bytes(&bytes)
    ))
}

fn content_candidate_id(
    selected_artifact_digest: Digest32,
    window: &ProposalWindowV2,
    deltas: &[ParameterDeltaV2],
) -> Result<StableId, ParameterGeneratorErrorV3> {
    let mut bytes = b"hepta.plasticity.parameter-candidate.update.v3\0".to_vec();
    push_candidate_context(&mut bytes, selected_artifact_digest, window)?;
    push_deltas(&mut bytes, deltas)?;
    stable_id(&format!("candidate:update:{}", Digest32::of_bytes(&bytes)))
}

fn push_candidate_context(
    bytes: &mut Vec<u8>,
    selected_artifact_digest: Digest32,
    window: &ProposalWindowV2,
) -> Result<(), ParameterGeneratorErrorV3> {
    bytes.extend_from_slice(selected_artifact_digest.as_array());
    push_id(bytes, &window.window_id)?;
    bytes.extend_from_slice(window.window_digest.as_array());
    Ok(())
}

fn digest_generated_set(
    profile: &ParameterGeneratorProfileV3,
    candidates: &[ParameterCandidateRequestV2],
) -> Result<Digest32, ParameterGeneratorErrorV3> {
    let mut bytes = b"hepta.plasticity.parameter-generator-profile.v3\0".to_vec();
    bytes.extend_from_slice(profile.selected_artifact_digest.as_array());
    push_id(&mut bytes, &profile.window.window_id)?;
    bytes.extend_from_slice(profile.window.window_digest.as_array());
    push_len(&mut bytes, profile.norm_layers.len())?;
    for layer in &profile.norm_layers {
        push_id(&mut bytes, &layer.layer_id)?;
        bytes.extend_from_slice(&layer.baseline_squared_l2_raw_q64.to_be_bytes());
    }
    bytes.extend_from_slice(profile.mutation_policy.policy_digest.as_array());
    push_len(&mut bytes, profile.update_scales.len())?;
    for scale in &profile.update_scales {
        bytes.extend_from_slice(&scale.raw().to_be_bytes());
    }
    push_len(&mut bytes, profile.signals.len())?;
    for signal in &profile.signals {
        push_id(&mut bytes, &signal.layer_id)?;
        push_id(&mut bytes, &signal.parameter_id)?;
        for value in [
            signal.eligibility,
            signal.modulator,
            signal.learning_rate,
            signal.lower_bound,
            signal.upper_bound,
        ] {
            bytes.extend_from_slice(&value.raw().to_be_bytes());
        }
        bytes.extend_from_slice(signal.evidence_digest.as_array());
    }
    push_len(&mut bytes, candidates.len())?;
    for candidate in candidates {
        push_id(&mut bytes, &candidate.candidate_id)?;
        bytes.push(match candidate.kind {
            ParameterCandidateKindV2::NoChange => 0,
            ParameterCandidateKindV2::Update => 1,
        });
        push_deltas(&mut bytes, &candidate.parameter_deltas)?;
    }
    Ok(Digest32::of_bytes(&bytes))
}

fn push_deltas(
    bytes: &mut Vec<u8>,
    deltas: &[ParameterDeltaV2],
) -> Result<(), ParameterGeneratorErrorV3> {
    push_len(bytes, deltas.len())?;
    for delta in deltas {
        push_id(bytes, &delta.layer_id)?;
        push_id(bytes, &delta.parameter_id)?;
        bytes.extend_from_slice(&delta.delta.raw().to_be_bytes());
        bytes.extend_from_slice(&delta.lower_bound.raw().to_be_bytes());
        bytes.extend_from_slice(&delta.upper_bound.raw().to_be_bytes());
        bytes.extend_from_slice(delta.evidence_digest.as_array());
    }
    Ok(())
}

fn stable_id(value: &str) -> Result<StableId, ParameterGeneratorErrorV3> {
    StableId::new(value).map_err(|_| ParameterGeneratorErrorV3::CandidateIdentity)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) -> Result<(), ParameterGeneratorErrorV3> {
    let raw = value.as_str().as_bytes();
    let length = u32::try_from(raw.len()).map_err(|_| ParameterGeneratorErrorV3::Arithmetic)?;
    bytes.extend_from_slice(&length.to_be_bytes());
    bytes.extend_from_slice(raw);
    Ok(())
}

fn push_len(bytes: &mut Vec<u8>, value: usize) -> Result<(), ParameterGeneratorErrorV3> {
    let value = u32::try_from(value).map_err(|_| ParameterGeneratorErrorV3::Arithmetic)?;
    bytes.extend_from_slice(&value.to_be_bytes());
    Ok(())
}

#[cfg(test)]
#[path = "generator_v3_context_tests.rs"]
mod context_tests;

#[cfg(test)]
mod tests {
    use super::*;
    use crate::ParameterMutationRuleV1;
    use crate::ParameterMutationSurfaceV1;
    use crate::build_parameter_mutation_policy_v1;

    fn id(value: &str) -> StableId {
        StableId::new(value).unwrap_or_else(|error| panic!("id {value}: {error}"))
    }
    fn digest(value: &[u8]) -> Digest32 {
        Digest32::of_bytes(value)
    }
    fn profile() -> ParameterGeneratorProfileV3 {
        ParameterGeneratorProfileV3 {
            selected_artifact_digest: digest(b"artifact"),
            window: ProposalWindowV2 {
                window_id: id("window:1"),
                window_digest: digest(b"window"),
            },
            norm_layers: vec![LayerNormDenominatorV2 {
                layer_id: id("layer:1"),
                baseline_squared_l2_raw_q64: 1_u128 << 64,
            }],
            mutation_policy: build_parameter_mutation_policy_v1(
                id("policy:generator-test"),
                digest(b"mutation-grammar"),
                digest(b"artifact"),
                ProposalWindowV2 {
                    window_id: id("window:1"),
                    window_digest: digest(b"window"),
                },
                vec![ParameterMutationRuleV1 {
                    parameter_id: id("parameter:1"),
                    layer_id: id("layer:1"),
                    surface: ParameterMutationSurfaceV1::LearnableParameter,
                    minimum_delta: FixedQ32::from_raw(-(1_i64 << 24)),
                    maximum_delta: FixedQ32::from_raw(1_i64 << 24),
                }],
            )
            .expect("policy"),
            update_scales: vec![FixedQ32::ONE, FixedQ32::from_raw(1_i64 << 31)],
            signals: vec![ParameterPlasticitySignalV3 {
                layer_id: id("layer:1"),
                parameter_id: id("parameter:1"),
                eligibility: FixedQ32::ONE,
                modulator: FixedQ32::ONE,
                learning_rate: FixedQ32::from_raw(1_i64 << 20),
                lower_bound: FixedQ32::from_raw(-(1_i64 << 24)),
                upper_bound: FixedQ32::from_raw(1_i64 << 24),
                evidence_digest: digest(b"signal-evidence"),
            }],
        }
    }

    #[test]
    fn generator_is_deterministic_complete_and_content_identified() {
        let first = generate_parameter_candidates_v3(profile()).expect("generate");
        let second = generate_parameter_candidates_v3(profile()).expect("generate again");
        assert_eq!(first, second);
        assert_eq!(first.candidates.len(), 3);
        assert_eq!(
            first
                .candidates
                .iter()
                .filter(|candidate| candidate.kind == ParameterCandidateKindV2::NoChange)
                .count(),
            1
        );
        for candidate in first
            .candidates
            .iter()
            .filter(|candidate| candidate.kind == ParameterCandidateKindV2::Update)
        {
            assert!(
                candidate
                    .candidate_id
                    .as_str()
                    .starts_with("candidate:update:")
            );
            assert_eq!(candidate.parameter_deltas.len(), 1);
        }
        verify_generated_parameter_candidates_v3(profile(), &first).expect("verify");
        assert!(!first.generator_digest.is_zero());
    }

    #[test]
    fn generator_is_invariant_to_independent_input_order() {
        let mut canonical = profile();
        let layer = id("layer:second");
        let parameter = id("parameter:second");
        let mut denominator = canonical.norm_layers[0].clone();
        denominator.layer_id = layer.clone();
        canonical.norm_layers.push(denominator);
        let mut signal = canonical.signals[0].clone();
        signal.layer_id = layer.clone();
        signal.parameter_id = parameter.clone();
        signal.evidence_digest = digest(b"separate-parameter-evidence");
        canonical.signals.push(signal);

        let policy = canonical.mutation_policy.clone();
        let mut rules = policy.rules.clone();
        let mut rule = rules[0].clone();
        rule.layer_id = layer;
        rule.parameter_id = parameter;
        rules.push(rule);
        let build_policy = |rules| {
            build_parameter_mutation_policy_v1(
                policy.policy_id.clone(),
                policy.mutation_grammar_digest,
                policy.selected_artifact_digest,
                policy.window.clone(),
                rules,
            )
            .expect("canonical mutation policy")
        };
        canonical.mutation_policy = build_policy(rules.clone());
        let mut permuted = canonical.clone();
        permuted.norm_layers.reverse();
        permuted.signals.reverse();
        permuted.update_scales.reverse();
        rules.reverse();
        permuted.mutation_policy = build_policy(rules);

        let expected = generate_parameter_candidates_v3(canonical).expect("canonical");
        let observed = generate_parameter_candidates_v3(permuted).expect("permuted");
        assert_eq!(observed, expected);
    }

    #[test]
    fn candidate_identity_changes_with_artifact_or_window_context() {
        let base = generate_parameter_candidates_v3(profile()).expect("base");
        let base_update = base
            .candidates
            .iter()
            .find(|candidate| candidate.kind == ParameterCandidateKindV2::Update)
            .expect("base update")
            .candidate_id
            .clone();

        let mut artifact = profile();
        artifact.selected_artifact_digest = digest(b"other-artifact");
        artifact.mutation_policy = build_parameter_mutation_policy_v1(
            id("policy:artifact-context"),
            digest(b"mutation-grammar"),
            artifact.selected_artifact_digest,
            artifact.window.clone(),
            artifact.mutation_policy.rules.clone(),
        )
        .expect("artifact policy");
        let artifact_update = generate_parameter_candidates_v3(artifact)
            .expect("artifact")
            .candidates
            .into_iter()
            .find(|candidate| candidate.kind == ParameterCandidateKindV2::Update)
            .expect("artifact update")
            .candidate_id;
        assert_ne!(base_update, artifact_update);

        let mut window = profile();
        window.window.window_digest = digest(b"other-window");
        window.mutation_policy = build_parameter_mutation_policy_v1(
            id("policy:window-context"),
            digest(b"mutation-grammar"),
            window.selected_artifact_digest,
            window.window.clone(),
            window.mutation_policy.rules.clone(),
        )
        .expect("window policy");
        let window_update = generate_parameter_candidates_v3(window)
            .expect("window")
            .candidates
            .into_iter()
            .find(|candidate| candidate.kind == ParameterCandidateKindV2::Update)
            .expect("window update")
            .candidate_id;
        assert_ne!(base_update, window_update);
    }

    #[test]
    fn generator_rejects_duplicate_parameters_and_oversized_searches() {
        let mut duplicate = profile();
        duplicate.signals.push(duplicate.signals[0].clone());
        assert!(matches!(
            generate_parameter_candidates_v3(duplicate),
            Err(ParameterGeneratorErrorV3::DuplicateParameter(_))
        ));

        let mut oversized = profile();
        oversized.update_scales = (1..=32).map(FixedQ32::from_raw).collect();
        assert_eq!(
            generate_parameter_candidates_v3(oversized),
            Err(ParameterGeneratorErrorV3::ScaleCountOutOfRange)
        );
    }

    #[test]
    fn generator_filters_updates_outside_the_trust_region() {
        let mut value = profile();
        value.signals[0].learning_rate = FixedQ32::ONE;
        let generated = generate_parameter_candidates_v3(value).expect("generate");
        assert_eq!(generated.candidates.len(), 1);
        assert!(matches!(
            generated.candidates[0].kind,
            ParameterCandidateKindV2::NoChange
        ));
    }

    #[test]
    fn generator_authorizes_the_maximum_bounded_signal_set() {
        let mut value = profile();
        let template = value.signals[0].clone();
        value.update_scales = vec![FixedQ32::ONE];
        value.signals = (0..MAX_V3_PARAMETER_DELTAS)
            .map(|index| ParameterPlasticitySignalV3 {
                parameter_id: id(&format!("parameter:{index:04}")),
                learning_rate: FixedQ32::from_raw(1),
                ..template.clone()
            })
            .collect();
        let rules = value
            .signals
            .iter()
            .map(|signal| ParameterMutationRuleV1 {
                parameter_id: signal.parameter_id.clone(),
                layer_id: signal.layer_id.clone(),
                surface: ParameterMutationSurfaceV1::LearnableParameter,
                minimum_delta: signal.lower_bound,
                maximum_delta: signal.upper_bound,
            })
            .collect();
        value.mutation_policy = build_parameter_mutation_policy_v1(
            id("policy:maximum-signals"),
            digest(b"mutation-grammar"),
            value.selected_artifact_digest,
            value.window.clone(),
            rules,
        )
        .expect("maximum policy");

        let generated =
            generate_parameter_candidates_v3(value.clone()).expect("maximum generation");
        assert_eq!(generated.candidates.len(), 2);
        let update = generated
            .candidates
            .iter()
            .find(|candidate| candidate.kind == ParameterCandidateKindV2::Update)
            .expect("maximum update");
        assert_eq!(update.parameter_deltas.len(), MAX_V3_PARAMETER_DELTAS);
        assert!(
            update
                .parameter_deltas
                .iter()
                .all(|delta| delta.delta == FixedQ32::from_raw(1))
        );
        verify_generated_parameter_candidates_v3(value, &generated).expect("maximum verification");
    }
}

#[cfg(test)]
#[path = "generator_policy_coverage_tests.rs"]
mod policy_coverage_tests;

#[cfg(test)]
mod coverage_tests {
    use super::*;
    use crate::ParameterMutationRuleV1;
    use crate::ParameterMutationSurfaceV1;
    use crate::build_parameter_mutation_policy_v1;

    pub(super) fn id(value: &str) -> StableId {
        StableId::new(value).unwrap_or_else(|error| panic!("id {value}: {error}"))
    }
    pub(super) fn digest(value: &[u8]) -> Digest32 {
        Digest32::of_bytes(value)
    }
    pub(super) fn profile_with(
        signals: Vec<ParameterPlasticitySignalV3>,
        scales: Vec<FixedQ32>,
    ) -> ParameterGeneratorProfileV3 {
        let artifact = digest(b"coverage-artifact");
        let window = ProposalWindowV2 {
            window_id: id("window:coverage"),
            window_digest: digest(b"coverage-window"),
        };
        let rules = ["parameter:a", "parameter:b"]
            .into_iter()
            .map(|parameter| ParameterMutationRuleV1 {
                parameter_id: id(parameter),
                layer_id: id("layer:coverage"),
                surface: ParameterMutationSurfaceV1::LearnableParameter,
                minimum_delta: FixedQ32::from_raw(-(1_i64 << 24)),
                maximum_delta: FixedQ32::from_raw(1_i64 << 24),
            })
            .collect();
        ParameterGeneratorProfileV3 {
            selected_artifact_digest: artifact,
            window: window.clone(),
            norm_layers: vec![LayerNormDenominatorV2 {
                layer_id: id("layer:coverage"),
                baseline_squared_l2_raw_q64: 1_u128 << 64,
            }],
            mutation_policy: build_parameter_mutation_policy_v1(
                id("policy:coverage"),
                digest(b"grammar:coverage"),
                artifact,
                window,
                rules,
            )
            .expect("policy"),
            update_scales: scales,
            signals,
        }
    }
    pub(super) fn signal(parameter: &str) -> ParameterPlasticitySignalV3 {
        ParameterPlasticitySignalV3 {
            layer_id: id("layer:coverage"),
            parameter_id: id(parameter),
            eligibility: FixedQ32::ONE,
            modulator: FixedQ32::ONE,
            learning_rate: FixedQ32::from_raw(1_i64 << 20),
            lower_bound: FixedQ32::from_raw(-(1_i64 << 24)),
            upper_bound: FixedQ32::from_raw(1_i64 << 24),
            evidence_digest: digest(parameter.as_bytes()),
        }
    }
    pub(super) fn gap(
        parameter: &str,
        reason: GeneratorCoverageGapReasonV1,
    ) -> GeneratorCoverageGapV1 {
        GeneratorCoverageGapV1 {
            parameter_id: id(parameter),
            reason,
            evidence_digest: digest(format!("gap:{parameter}").as_bytes()),
        }
    }

    #[test]
    fn coverage_binds_expected_actual_gap_scale_grammar_and_frontier() {
        let profile = profile_with(vec![signal("parameter:a")], vec![FixedQ32::ONE]);
        let generated = generate_parameter_candidates_v3(profile.clone()).expect("generated");
        let receipt = build_generator_coverage_receipt_v1(
            &profile,
            &generated,
            vec![id("parameter:b"), id("parameter:a")],
            vec![gap(
                "parameter:b",
                GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
            )],
            digest(b"owner-frontier"),
        )
        .expect("coverage");
        assert_eq!(
            receipt.terminal,
            GeneratorCoverageTerminalV1::UpdateCandidates
        );
        verify_generator_coverage_receipt_v1(&profile, &generated, &receipt).expect("verify");

        let mut changed = receipt;
        changed.owner_frontier_digest = digest(b"other-frontier");
        assert_eq!(
            verify_generator_coverage_receipt_v1(&profile, &generated, &changed),
            Err(ParameterGeneratorErrorV3::CoverageDigestMismatch)
        );
    }

    #[test]
    fn coverage_distinguishes_empty_signal_empty_scale_and_filtered_search() {
        let empty_signal = profile_with(Vec::new(), vec![FixedQ32::ONE]);
        let generated = generate_parameter_candidates_v3(empty_signal.clone()).expect("generated");
        let receipt = build_generator_coverage_receipt_v1(
            &empty_signal,
            &generated,
            vec![id("parameter:a"), id("parameter:b")],
            vec![
                gap(
                    "parameter:a",
                    GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
                ),
                gap(
                    "parameter:b",
                    GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
                ),
            ],
            digest(b"frontier"),
        )
        .expect("coverage");
        assert_eq!(
            receipt.terminal,
            GeneratorCoverageTerminalV1::ZeroEligibleSignals
        );

        let no_scales = profile_with(vec![signal("parameter:a")], Vec::new());
        let generated = generate_parameter_candidates_v3(no_scales.clone()).expect("generated");
        let receipt = build_generator_coverage_receipt_v1(
            &no_scales,
            &generated,
            vec![id("parameter:a"), id("parameter:b")],
            vec![gap(
                "parameter:b",
                GeneratorCoverageGapReasonV1::PolicyDisabled,
            )],
            digest(b"frontier"),
        )
        .expect("coverage");
        assert_eq!(
            receipt.terminal,
            GeneratorCoverageTerminalV1::PolicyDisabledUpdates
        );

        let mut filtered_signal = signal("parameter:a");
        filtered_signal.learning_rate = FixedQ32::ONE;
        let filtered = profile_with(vec![filtered_signal], vec![FixedQ32::ONE]);
        let generated = generate_parameter_candidates_v3(filtered.clone()).expect("generated");
        let receipt = build_generator_coverage_receipt_v1(
            &filtered,
            &generated,
            vec![id("parameter:a"), id("parameter:b")],
            vec![gap(
                "parameter:b",
                GeneratorCoverageGapReasonV1::PolicyDisabled,
            )],
            digest(b"frontier"),
        )
        .expect("coverage");
        assert_eq!(
            receipt.terminal,
            GeneratorCoverageTerminalV1::NoAdmissibleUpdate
        );
    }

    #[test]
    fn coverage_rejects_silent_parameter_omission_and_unexplained_gap() {
        let profile = profile_with(vec![signal("parameter:a")], vec![FixedQ32::ONE]);
        let generated = generate_parameter_candidates_v3(profile.clone()).expect("generated");
        assert_eq!(
            build_generator_coverage_receipt_v1(
                &profile,
                &generated,
                vec![id("parameter:a"), id("parameter:b")],
                Vec::new(),
                digest(b"frontier"),
            ),
            Err(ParameterGeneratorErrorV3::MissingCoverageGap(
                "parameter:b".to_string()
            ))
        );
    }
}
