//! Conditional scalar-to-Group comparison; no dispatch, commit, retry or authority.
//! Supplied coverage/cost documents remain claims of their existing fact owner.
//! This module checks bindings and arithmetic; it does not establish their truth.

use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;
use codex_hepta_ndu::GroupBudgetPreflightErrorV1;
use codex_hepta_ndu::GroupBudgetPreflightV1;
use codex_hepta_ndu::GroupCellObservationV1;
use codex_hepta_ndu::GroupContinuationCandidateV1;
use codex_hepta_ndu::GroupDecisionTraceV1;
use codex_hepta_ndu::GroupNduSubjectV1;
use codex_hepta_ndu::GroupSubjectClassV1;
use codex_hepta_ndu::GroupSystem2DecisionV1;
use codex_hepta_ndu::GroupSystem2Error;
use codex_hepta_ndu::canonical_group_candidate_set_digest_v1;
use codex_hepta_ndu::canonical_group_subject_binding_digest_v1;
use codex_hepta_ndu::decide_bound_group_continuation_v1;
use codex_hepta_ndu::preflight_bound_group_future_cost_v1;
use codex_hepta_neuron::CellCandidateKindV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::LocalModelRuntimeReceiptV1;
use codex_hepta_neuron::RouteACellAttemptV1;
use codex_hepta_neuron::RouteACellInputV1;
use codex_hepta_neuron::canonical_cell_step_request_digest_v1;
use codex_hepta_neuron::canonical_model_output_digest_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

const MAX_SLOTS: usize = 128;
const MAX_DOCUMENT: usize = 4096;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RouteAGroupRoleV1 {
    pub candidate_id: StableId,
    pub definition: CellDefinitionV1,
    pub scalar_head_digest: Digest32,
}

/// Slot zero is the actual baseline. Freeze this query before its head calls.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RouteAGroupQueryV1 {
    subject: GroupNduSubjectV1,
    roles: Vec<RouteAGroupRoleV1>,
    contract: Vec<u8>,
    digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RouteAGroupRadiiV1 {
    ExplicitQ24(Vec<i64>),
    HeadUncertainty,
}

/// A statement supplied by the fact owner, not an authenticated bound.
/// It must cover all slots simultaneously at every comparison time in this window,
/// including the elapsed common prefix and current budget/state.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RouteAGroupBoundsV1 {
    pub query_digest: Digest32,
    pub frame_digest: Digest32,
    pub valid_from_micros: u64,
    pub valid_until_micros: u64,
    pub radii: RouteAGroupRadiiV1,
    pub coverage_document: Vec<u8>,
}

/// Exact, non-overlapping past charges in the declared scope, and future quotes.
/// These are neither measured nor authenticated by this comparison function.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RouteAGroupCostsV1 {
    pub query_digest: Digest32,
    pub frame_digest: Digest32,
    pub charged_micros: Vec<u64>,
    pub future_micros: Vec<u64>,
    pub scope_document: Vec<u8>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RouteAGroupObservedSlotV1 {
    pub input: RouteACellInputV1,
    pub attempt: RouteACellAttemptV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RouteAGroupHoldV1 {
    InvalidQuery,
    IncompleteSlots,
    MissingObservation,
    OriginalCellError,
    NativeUnresolved,
    BindingMismatch,
    FrameMismatch,
    DeadlineOrAbstention,
    UnknownBounds,
    UnknownCosts,
    InvalidBounds,
    InvalidCosts,
    Arithmetic,
    GroupRejected(GroupSystem2Error),
    FutureBudgetRejected(GroupBudgetPreflightErrorV1),
}

/// All raw inputs survive both conditional selection and a hold, including errors.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RouteAGroupReportV1 {
    slots: Vec<RouteAGroupObservedSlotV1>,
    bounds: Option<RouteAGroupBoundsV1>,
    costs: Option<RouteAGroupCostsV1>,
    outcome: Result<RouteAGroupConditionalV1, RouteAGroupHoldV1>,
}

impl RouteAGroupReportV1 {
    pub fn slots(&self) -> &[RouteAGroupObservedSlotV1] {
        &self.slots
    }
    pub fn bounds(&self) -> Option<&RouteAGroupBoundsV1> {
        self.bounds.as_ref()
    }
    pub fn costs(&self) -> Option<&RouteAGroupCostsV1> {
        self.costs.as_ref()
    }
    pub fn outcome(&self) -> &Result<RouteAGroupConditionalV1, RouteAGroupHoldV1> {
        &self.outcome
    }
    pub const fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

/// This is a next-continuation suggestion, never a rewrite of a committed Cell.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RouteAGroupConditionalV1 {
    intervals_q32: Vec<[i64; 2]>,
    candidates: Vec<GroupContinuationCandidateV1>,
    trace: GroupDecisionTraceV1,
    decision: GroupSystem2DecisionV1,
    budget: GroupBudgetPreflightV1,
    gap_upper_q32: u64,
}

impl RouteAGroupConditionalV1 {
    pub fn intervals_q32(&self) -> &[[i64; 2]] {
        &self.intervals_q32
    }
    pub fn candidates(&self) -> &[GroupContinuationCandidateV1] {
        &self.candidates
    }
    pub fn trace(&self) -> &GroupDecisionTraceV1 {
        &self.trace
    }
    pub fn decision(&self) -> &GroupSystem2DecisionV1 {
        &self.decision
    }
    pub fn budget(&self) -> &GroupBudgetPreflightV1 {
        &self.budget
    }
    /// Conditional on the supplied simultaneous coverage and common feasibility.
    pub fn gap_upper_q32(&self) -> u64 {
        self.gap_upper_q32
    }
    pub const fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

pub fn route_a_group_profile_digest_v1(contract: &[u8]) -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.route-a.group-root-net-unit-one.robust-gain.v1",
        contract,
    ])
}

impl RouteAGroupQueryV1 {
    pub fn new(
        subject: GroupNduSubjectV1,
        roles: Vec<RouteAGroupRoleV1>,
        contract: Vec<u8>,
    ) -> Result<Self, RouteAGroupHoldV1> {
        if subject.subject_class != GroupSubjectClassV1::Agent
            || subject.subject_id.is_empty()
            || subject.group_id.is_empty()
            || subject.subject_id.len() > 256
            || subject.group_id.len() > 256
            || subject.generation == 0
            || subject.resource_ceiling_micros == 0
            || subject.objective_digest.is_zero()
            || subject.encoder_digest.is_zero()
            || !document(&contract)
            || roles.is_empty()
            || roles.len() > MAX_SLOTS
            || subject.utility_profile_digest != route_a_group_profile_digest_v1(&contract)
        {
            return Err(RouteAGroupHoldV1::InvalidQuery);
        }
        let mut bytes = b"hepta.route-a.group-query.v1".to_vec();
        bytes.extend_from_slice(canonical_group_subject_binding_digest_v1(&subject).as_array());
        bytes.extend_from_slice(&(roles.len() as u64).to_be_bytes());
        for (index, role) in roles.iter().enumerate() {
            let action = role
                .definition
                .candidates
                .iter()
                .find(|c| c.candidate_id == role.candidate_id)
                .ok_or(RouteAGroupHoldV1::InvalidQuery)?;
            if (action.kind == CellCandidateKindV1::Abstain) != (index == 0) {
                return Err(RouteAGroupHoldV1::InvalidQuery);
            }
            let definition = role
                .definition
                .semantic_digest()
                .map_err(|_| RouteAGroupHoldV1::InvalidQuery)?;
            if role.scalar_head_digest.is_zero()
                || role.definition.runtime.generation.get() != subject.generation
                || role.definition.runtime.encoder_digest != subject.encoder_digest
                || roles[..index].iter().any(|old| {
                    old.candidate_id == role.candidate_id
                        || old.definition.cell_id == role.definition.cell_id
                })
            {
                return Err(RouteAGroupHoldV1::InvalidQuery);
            }
            append(&mut bytes, role.candidate_id.as_str().as_bytes());
            bytes.extend_from_slice(definition.as_array());
            bytes.extend_from_slice(role.scalar_head_digest.as_array());
        }
        let digest = Digest32::of_bytes(&bytes);
        Ok(Self {
            subject,
            roles,
            contract,
            digest,
        })
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn subject(&self) -> &GroupNduSubjectV1 {
        &self.subject
    }
    pub fn contract(&self) -> &[u8] {
        &self.contract
    }
}

/// Identity of actual shared bytes and full recurrent feature values; not provenance.
pub fn route_a_group_frame_digest_v1(slot: &RouteAGroupObservedSlotV1) -> Option<Digest32> {
    let base = slot.input.original();
    let input = base.step_input();
    let observed = slot.attempt.observation()?;
    let mut bytes = b"hepta.route-a.group-frame.v1".to_vec();
    for text in [input.scope.agent_id.as_str(), input.scope.run_id.as_str()] {
        append(&mut bytes, text.as_bytes());
    }
    for digest in [
        input.scope.principal_digest,
        input.objective_digest,
        input.source_frontier,
        input.ndu_snapshot_digest,
        observed.request().encoder_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    append(&mut bytes, &input.observation);
    bytes.extend_from_slice(&input.monotonic_micros.to_be_bytes());
    bytes.extend_from_slice(&input.deadline_micros.to_be_bytes());
    bytes.extend_from_slice(&(input.candidates.len() as u64).to_be_bytes());
    for mask in &input.candidates {
        append(&mut bytes, mask.candidate_id.as_str().as_bytes());
        bytes.push(u8::from(mask.allowed));
    }
    bytes.extend_from_slice(&(observed.request().feature_vector_q24.len() as u64).to_be_bytes());
    for value in &observed.request().feature_vector_q24 {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Some(Digest32::of_bytes(&bytes))
}

fn document(bytes: &[u8]) -> bool {
    !bytes.is_empty() && bytes.len() <= MAX_DOCUMENT
}
fn append(bytes: &mut Vec<u8>, value: &[u8]) {
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}

fn validate_slots(
    query: &RouteAGroupQueryV1,
    slots: &[RouteAGroupObservedSlotV1],
    now: u64,
) -> Result<Digest32, RouteAGroupHoldV1> {
    use RouteAGroupHoldV1 as H;
    if slots.len() != query.roles.len() {
        return Err(H::IncompleteSlots);
    }
    let base = slots[0].input.original();
    let original = base.step_input();
    if original.candidates.len() != query.roles.len()
        || original.candidates.iter().any(|mask| {
            !query
                .roles
                .iter()
                .any(|r| r.candidate_id == mask.candidate_id)
        })
    {
        return Err(H::IncompleteSlots);
    }
    let first = slots[0]
        .attempt
        .observation()
        .ok_or(H::MissingObservation)?;
    let frame = route_a_group_frame_digest_v1(&slots[0]).ok_or(H::MissingObservation)?;
    for (slot, role) in slots.iter().zip(&query.roles) {
        let receipt = slot
            .attempt
            .result()
            .as_ref()
            .map_err(|_| H::OriginalCellError)?;
        let observed = slot.attempt.observation().ok_or(H::MissingObservation)?;
        let scalar = observed
            .scalar()
            .as_ref()
            .map_err(|_| H::NativeUnresolved)?;
        let native = observed
            .native()
            .ok_or(H::NativeUnresolved)?
            .as_ref()
            .map_err(|_| H::NativeUnresolved)?;
        let bound = slot.input.original();
        let input = bound.step_input();
        let request = observed.request();
        let definition = &role.definition;
        let runtime = &definition.runtime;
        if slot.attempt.replayed()
            || receipt.deadline_exceeded
            || scalar.abstain
            || now < input.monotonic_micros
            || now >= input.deadline_micros
        {
            return Err(H::DeadlineOrAbstention);
        }
        if bound.stem() != base.stem()
            || bound.state() != base.state()
            || bound.feature_vector_q24() != base.feature_vector_q24()
            || input.scope.agent_id != original.scope.agent_id
            || input.scope.run_id != original.scope.run_id
            || input.scope.principal_digest != original.scope.principal_digest
            || input.source_frontier != original.source_frontier
            || input.objective_digest != original.objective_digest
            || input.ndu_snapshot_digest != original.ndu_snapshot_digest
            || input.monotonic_micros != original.monotonic_micros
            || input.deadline_micros != original.deadline_micros
            || input.observation != original.observation
            || input.candidates != original.candidates
            || request.feature_vector_q24 != first.request().feature_vector_q24
            || route_a_group_frame_digest_v1(slot) != Some(frame)
        {
            return Err(H::FrameMismatch);
        }
        if input.scope.agent_id.as_str() != query.subject.subject_id.as_str()
            || input.scope.cell_id != definition.cell_id
            || input.objective_digest != query.subject.objective_digest
            || scalar.cell_id != definition.cell_id
            || scalar.head_digest != role.scalar_head_digest
            || scalar.action_logits_q24.len() != definition.candidates.len()
            || observed.bundle_digest() != definition.bundle_digest
            || request.generation != runtime.generation
            || request.model_id != runtime.model_id
            || request.encoder_digest != runtime.encoder_digest
            || request.head_digest != runtime.head_digest
            || request.weights_digest != runtime.weights_digest
            || request.expected_output_width != runtime.state_width
            || request.feature_vector_q24.len() != runtime.input_feature_dimension
            || receipt.operation_id != input.operation_id
            || receipt.scope != input.scope
            || receipt.source_frontier != input.source_frontier
            || receipt.bundle_digest != definition.bundle_digest
            || receipt.operation_digest != request.input_digest
            || receipt.semantic_request_digest
                != canonical_cell_step_request_digest_v1(definition, input)
                    .map_err(|_| H::BindingMismatch)?
            || receipt.authority.grants_any()
        {
            return Err(H::BindingMismatch);
        }
        verify_neuron_feature_receipt_v1(request, native).map_err(|_| H::BindingMismatch)?;
        let tuple = &native.runtime_tuple;
        if native.status != NeuronFeatureTerminalStatusV1::Succeeded
            || tuple.model_manifest_digest != runtime.model_manifest_digest
            || tuple.tokenizer_digest != runtime.tokenizer_digest
            || tuple.preprocessor_digest != runtime.preprocessor_digest
            || tuple.quantization_digest != runtime.quantization_digest
            || tuple.runtime_digest != runtime.runtime_digest
            || tuple.device_digest != runtime.device_digest
            || native.drive_q24 != receipt.representation.drive_q24
            || native.prediction_q24 != receipt.representation.prediction_q24
            || native.latency_micros != receipt.cost.model_latency_micros
            || native.observed_memory_bytes != receipt.cost.resident_bytes
            || native.transient_allocation_bytes != receipt.cost.transient_allocation_bytes
            || native.queue_age_micros > receipt.cost.queue_age_micros
        {
            return Err(H::BindingMismatch);
        }
        let local = LocalModelRuntimeReceiptV1 {
            model_id: tuple.model_id.clone(),
            model_manifest_digest: tuple.model_manifest_digest,
            weights_digest: tuple.weights_digest,
            tokenizer_digest: tuple.tokenizer_digest,
            preprocessor_digest: tuple.preprocessor_digest,
            quantization_id: StableId::new(format!("quantization:{}", tuple.quantization_digest))
                .map_err(|_| H::BindingMismatch)?,
            quantization_digest: tuple.quantization_digest,
            backend_id: StableId::new(format!("runtime:{}", tuple.runtime_digest))
                .map_err(|_| H::BindingMismatch)?,
            runtime_digest: tuple.runtime_digest,
            device_identity_digest: tuple.device_digest,
            latency_micros: native.latency_micros,
            resident_bytes: native.observed_memory_bytes,
        };
        if receipt.model_output_digest
            != canonical_model_output_digest_v1(&native.drive_q24, &native.prediction_q24, &local)
                .map_err(|_| H::BindingMismatch)?
            || receipt.policy.len() != input.candidates.len()
            || receipt
                .policy
                .iter()
                .zip(&input.candidates)
                .any(|(p, mask)| {
                    p.candidate_id != mask.candidate_id
                        || p.allowed != mask.allowed
                        || p.probability_ppm
                            != if p.candidate_id == receipt.selected_candidate {
                                1_000_000
                            } else {
                                0
                            }
                })
            || !receipt
                .policy
                .iter()
                .any(|p| p.candidate_id == receipt.selected_candidate && p.allowed)
        {
            return Err(H::BindingMismatch);
        }
    }
    Ok(frame)
}

/// No operation is invoked here. Raw attempts remain accessible on every return.
pub fn assess_route_a_group_v1(
    query: &RouteAGroupQueryV1,
    slots: Vec<RouteAGroupObservedSlotV1>,
    bounds: Option<RouteAGroupBoundsV1>,
    costs: Option<RouteAGroupCostsV1>,
    now_micros: u64,
) -> RouteAGroupReportV1 {
    let outcome = assess(query, &slots, bounds.as_ref(), costs.as_ref(), now_micros);
    RouteAGroupReportV1 {
        slots,
        bounds,
        costs,
        outcome,
    }
}

fn widen(value: i128) -> Result<i64, RouteAGroupHoldV1> {
    i64::try_from(value * 256).map_err(|_| RouteAGroupHoldV1::Arithmetic)
}

fn assess(
    query: &RouteAGroupQueryV1,
    slots: &[RouteAGroupObservedSlotV1],
    bounds: Option<&RouteAGroupBoundsV1>,
    costs: Option<&RouteAGroupCostsV1>,
    now: u64,
) -> Result<RouteAGroupConditionalV1, RouteAGroupHoldV1> {
    use RouteAGroupHoldV1 as H;
    let frame = validate_slots(query, slots, now)?;
    let bounds = bounds.ok_or(H::UnknownBounds)?;
    let costs = costs.ok_or(H::UnknownCosts)?;
    let radii = match &bounds.radii {
        RouteAGroupRadiiV1::ExplicitQ24(values) if values.len() == slots.len() => values.clone(),
        RouteAGroupRadiiV1::ExplicitQ24(_) => return Err(H::InvalidBounds),
        RouteAGroupRadiiV1::HeadUncertainty => slots
            .iter()
            .map(|slot| {
                slot.attempt
                    .observation()
                    .and_then(|o| o.scalar().as_ref().ok())
                    .map(|s| s.uncertainty_q24)
                    .ok_or(H::MissingObservation)
            })
            .collect::<Result<Vec<_>, _>>()?,
    };
    if bounds.query_digest != query.digest
        || bounds.frame_digest != frame
        || radii.iter().any(|r| *r < 0)
        || bounds.valid_from_micros > now
        || now >= bounds.valid_until_micros
        || !document(&bounds.coverage_document)
    {
        return Err(H::InvalidBounds);
    }
    if costs.query_digest != query.digest
        || costs.frame_digest != frame
        || costs.charged_micros.len() != slots.len()
        || costs.future_micros.len() != slots.len()
        || costs.future_micros[0] != 0
        || !document(&costs.scope_document)
    {
        return Err(H::InvalidCosts);
    }
    let mut intervals = Vec::with_capacity(slots.len());
    let mut cells = Vec::with_capacity(slots.len());
    let mut outcome_bytes = b"hepta.route-a.group-original-outcomes.v1".to_vec();
    let mut behavior = b"hepta.route-a.group-supplied-claims.v1".to_vec();
    for digest in [query.digest, frame] {
        behavior.extend_from_slice(digest.as_array());
    }
    behavior.push(u8::from(matches!(
        &bounds.radii,
        RouteAGroupRadiiV1::HeadUncertainty
    )));
    append(&mut behavior, &bounds.coverage_document);
    append(&mut behavior, &costs.scope_document);
    for time in [now, bounds.valid_from_micros, bounds.valid_until_micros] {
        behavior.extend_from_slice(&time.to_be_bytes());
    }
    let mut charged_total = 0_u64;
    for (index, slot) in slots.iter().enumerate() {
        let receipt = slot
            .attempt
            .result()
            .as_ref()
            .map_err(|_| H::OriginalCellError)?;
        let observation = slot.attempt.observation().ok_or(H::MissingObservation)?;
        let scalar = observation
            .scalar()
            .as_ref()
            .map_err(|_| H::NativeUnresolved)?;
        let native = observation
            .native()
            .ok_or(H::NativeUnresolved)?
            .as_ref()
            .map_err(|_| H::NativeUnresolved)?;
        let metered = receipt
            .cost
            .model_latency_micros
            .checked_add(receipt.cost.queue_age_micros)
            .ok_or(H::Arithmetic)?;
        if costs.charged_micros[index] < metered {
            return Err(H::InvalidCosts);
        }
        charged_total = charged_total
            .checked_add(costs.charged_micros[index])
            .ok_or(H::Arithmetic)?;
        let value = i128::from(scalar.value_q24);
        let radius = i128::from(radii[index]);
        intervals.push([widen(value - radius)?, widen(value + radius)?]);
        behavior.extend_from_slice(&radii[index].to_be_bytes());
        behavior.extend_from_slice(&costs.charged_micros[index].to_be_bytes());
        behavior.extend_from_slice(&costs.future_micros[index].to_be_bytes());
        let mut evidence = b"hepta.route-a.group-cell-facts.v1".to_vec();
        for digest in [
            receipt.semantic_request_digest,
            receipt.operation_digest,
            receipt.bundle_digest,
            receipt.model_output_digest,
            receipt.checkpoint_before,
            receipt.checkpoint_after,
            scalar.head_digest,
            scalar.action_digest,
            native.receipt_digest,
        ] {
            evidence.extend_from_slice(digest.as_array());
        }
        for value in [
            receipt.cost.model_latency_micros,
            receipt.cost.queue_age_micros,
        ] {
            evidence.extend_from_slice(&value.to_be_bytes());
        }
        let evidence_digest = Digest32::of_bytes(&evidence);
        outcome_bytes.extend_from_slice(evidence_digest.as_array());
        cells.push(GroupCellObservationV1 {
            cell_id: scalar.cell_id.as_str().to_owned(),
            head_digest: scalar.head_digest,
            action_digest: scalar.action_digest,
            evidence_digest,
            value_q32: widen(value)?,
            uncertainty_q32: widen(i128::from(scalar.uncertainty_q24))?,
            cost_micros: costs.charged_micros[index],
            abstain: scalar.abstain,
        });
    }
    let remaining = query
        .subject
        .resource_ceiling_micros
        .checked_sub(charged_total)
        .ok_or(H::InvalidCosts)?;
    let wall_remaining = slots[0]
        .input
        .original()
        .step_input()
        .deadline_micros
        .checked_sub(now)
        .ok_or(H::InvalidCosts)?;
    let masks = &slots[0].input.original().step_input().candidates;
    let legal: Vec<bool> = query
        .roles
        .iter()
        .map(|role| {
            masks
                .iter()
                .any(|mask| mask.candidate_id == role.candidate_id && mask.allowed)
        })
        .collect();
    if !legal[0]
        || costs
            .future_micros
            .iter()
            .enumerate()
            .skip(1)
            .any(|(i, cost)| {
                if legal[i] {
                    *cost == 0 || *cost > remaining || *cost > wall_remaining
                } else {
                    *cost != 0
                }
            })
    {
        return Err(H::InvalidCosts);
    }
    let baseline_upper = intervals[0][1];
    let candidates: Vec<_> = query
        .roles
        .iter()
        .enumerate()
        .map(|(index, role)| GroupContinuationCandidateV1 {
            candidate_id: role.candidate_id.as_str().to_owned(),
            current_value_q32: baseline_upper,
            continuation_value_q32: if index == 0 {
                baseline_upper
            } else {
                intervals[index][0]
            },
            cost_q32: 0,
            risk_q32: 0,
            legal: legal[index],
            abstain: index == 0,
        })
        .collect();
    let trace = GroupDecisionTraceV1 {
        run_id: slots[0]
            .input
            .original()
            .step_input()
            .scope
            .run_id
            .as_str()
            .to_owned(),
        subject_id: query.subject.subject_id.clone(),
        input_digest: frame,
        generation: query.subject.generation,
        route_digest: query.digest,
        complete_candidate_set_digest: canonical_group_candidate_set_digest_v1(&candidates)
            .map_err(H::GroupRejected)?,
        behavior_digest: Digest32::of_bytes(&behavior),
        terminal_outcome_digest: Digest32::of_bytes(&outcome_bytes),
        cells,
    };
    let subject_binding = canonical_group_subject_binding_digest_v1(&query.subject);
    let decision =
        decide_bound_group_continuation_v1(&query.subject, &trace, &candidates, subject_binding)
            .map_err(H::GroupRejected)?;
    let selected = candidates
        .iter()
        .position(|candidate| candidate.candidate_id == decision.selected_candidate_id)
        .ok_or(H::BindingMismatch)?;
    let budget = preflight_bound_group_future_cost_v1(
        &query.subject,
        &trace,
        &candidates,
        subject_binding,
        &decision,
        costs.future_micros[selected],
    )
    .map_err(H::FutureBudgetRejected)?;
    let largest_upper = intervals
        .iter()
        .zip(&legal)
        .filter(|(_, legal)| **legal)
        .map(|(interval, _)| interval[1])
        .max()
        .ok_or(H::BindingMismatch)?;
    let gap_upper_q32 =
        u64::try_from(i128::from(largest_upper) - i128::from(intervals[selected][0]))
            .map_err(|_| H::Arithmetic)?;
    Ok(RouteAGroupConditionalV1 {
        intervals_q32: intervals,
        candidates,
        trace,
        decision,
        budget,
        gap_upper_q32,
    })
}

#[cfg(test)]
#[path = "route_a_group_tests.rs"]
mod tests;
