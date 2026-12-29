//! Bounded canonical direct-pair bytes. No probabilities or cross-fold placeholders.
use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ProductArtifactIdentityV1;
use crate::ProductArtifactPairV1;
use crate::direct_pair_types::*;

type Error = DirectPairErrorV1;

pub(crate) struct Writer {
    pub(crate) bytes: Vec<u8>,
}

impl Writer {
    pub(crate) fn new(domain: &[u8]) -> Self {
        Self {
            bytes: domain.to_vec(),
        }
    }

    pub(crate) fn push(&mut self, bytes: &[u8]) -> Result<(), Error> {
        let size = self
            .bytes
            .len()
            .checked_add(bytes.len())
            .ok_or(Error::Arithmetic)?;
        if size > DIRECT_PAIR_MAX_ORIGINAL_BYTES_V1 {
            return Err(Error::Bounds("original bytes"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(())
    }

    pub(crate) fn id(&mut self, value: &StableId) -> Result<(), Error> {
        let raw = value.as_str().as_bytes();
        if raw.is_empty() || raw.len() > 128 {
            return Err(Error::Bounds("identity bytes"));
        }
        self.push(&(raw.len() as u16).to_be_bytes())?;
        self.push(raw)
    }

    fn digest(&mut self, value: Digest32) -> Result<(), Error> {
        self.push(value.as_array())
    }

    fn optional_digest(&mut self, value: Option<Digest32>) -> Result<(), Error> {
        self.push(&[u8::from(value.is_some())])?;
        if let Some(value) = value {
            self.digest(value)?;
        }
        Ok(())
    }

    fn count(&mut self, value: usize, maximum: usize) -> Result<(), Error> {
        if value > maximum {
            return Err(Error::Bounds("row count"));
        }
        self.push(&(value as u32).to_be_bytes())
    }

    fn artifact(&mut self, value: ProductArtifactIdentityV1) -> Result<(), Error> {
        self.digest(value.payload_digest)?;
        self.push(&value.encoded_size_bytes.to_be_bytes())?;
        self.push(&value.generation.get().to_be_bytes())?;
        self.digest(value.runtime_digest)?;
        self.digest(value.adapter_semantics_digest)
    }
}

pub(crate) fn nonzero(value: Digest32, field: &'static str) -> Result<(), Error> {
    if value.is_zero() {
        return Err(Error::Binding(field));
    }
    Ok(())
}

fn plan_bytes(
    request: &DirectPairPlanRequestV1,
    parent: ProductArtifactIdentityV1,
    candidate: ProductArtifactIdentityV1,
) -> Result<Vec<u8>, Error> {
    if request.tasks.is_empty()
        || request.cost_axes.is_empty()
        || request.arm_order[0] == request.arm_order[1]
        || request.parent_batch_call_id == request.candidate_batch_call_id
        || request.arm_wall_budget_ns == 0
        || request.arm_wall_budget_ns > 30_000_000_000
        || request.maximum_output_bytes == 0
        || request.maximum_output_bytes > 1024 * 1024
        || parent.payload_digest == candidate.payload_digest
    {
        return Err(Error::Binding("direct plan bounds or pair"));
    }
    for artifact in [parent, candidate] {
        if artifact.encoded_size_bytes == 0
            || artifact.encoded_size_bytes > 16 * 1024 * 1024
            || artifact.generation.get() == 0
        {
            return Err(Error::Bounds("artifact"));
        }
        for digest in [
            artifact.payload_digest,
            artifact.runtime_digest,
            artifact.adapter_semantics_digest,
        ] {
            nonzero(digest, "artifact identity")?;
        }
    }
    let mut writer = Writer::new(b"hepta.direct-pair.plan.v1\0");
    writer.digest(direct_pair_profile_digest_v1())?;
    for id in [
        &request.plan_id,
        &request.trial_id,
        &request.generator_id,
        &request.evaluator_id,
        &request.observer_id,
        &request.parent_batch_call_id,
        &request.candidate_batch_call_id,
    ] {
        writer.id(id)?;
    }
    for digest in [
        request.contract_digest,
        request.risk_reservation_digest,
        request.source_use_receipt_digest,
        request.rubric_digest,
    ] {
        nonzero(digest, "frozen contract/source/rubric")?;
        writer.digest(digest)?;
    }
    writer.artifact(parent)?;
    writer.artifact(candidate)?;
    writer.push(&[match request.failure_rule {
        DirectPairFailureRuleV1::NoNumericFailure => 0,
        DirectPairFailureRuleV1::ObservedDeadlineFailureIsZero => 1,
    }])?;
    for role in request.arm_order {
        writer.push(&[match role {
            DirectPairRoleV1::Parent => 0,
            DirectPairRoleV1::Candidate => 1,
        }])?;
    }
    writer.push(&request.arm_wall_budget_ns.to_be_bytes())?;
    writer.push(&request.maximum_output_bytes.to_be_bytes())?;
    writer.count(request.tasks.len(), DIRECT_PAIR_MAX_TASKS_V1)?;
    let mut tasks = BTreeSet::new();
    let mut calls = BTreeSet::from([
        request.parent_batch_call_id.clone(),
        request.candidate_batch_call_id.clone(),
    ]);
    let mut sources = BTreeMap::new();
    for task in &request.tasks {
        if !tasks.insert(task.task_id.clone()) || task.source_tokens.is_empty() {
            return Err(Error::Binding("duplicate task or missing source"));
        }
        writer.id(&task.task_id)?;
        for call in [&task.parent_call_id, &task.candidate_call_id] {
            if !calls.insert(call.clone()) {
                return Err(Error::Binding("duplicate frozen task call"));
            }
            writer.id(call)?;
        }
        for digest in [
            task.component_id,
            task.input_digest,
            task.environment_digest,
        ] {
            nonzero(digest, "task binding")?;
            writer.digest(digest)?;
        }
        writer.count(task.source_tokens.len(), DIRECT_PAIR_MAX_SOURCES_V1)?;
        let mut previous = None;
        for token in &task.source_tokens {
            nonzero(*token, "source token")?;
            let raw = *token.as_array();
            if previous.is_some_and(|value| value >= raw) {
                return Err(Error::Binding("noncanonical source tokens"));
            }
            previous = Some(raw);
            if sources
                .insert(raw, task.component_id)
                .is_some_and(|component| component != task.component_id)
            {
                return Err(Error::Binding("source split across components"));
            }
            writer.digest(*token)?;
        }
    }
    if sources.len() > DIRECT_PAIR_MAX_SOURCES_V1 {
        return Err(Error::Bounds("complete source closure"));
    }
    writer.count(request.cost_axes.len(), DIRECT_PAIR_MAX_COST_AXES_V1)?;
    let mut axes = BTreeSet::new();
    for axis in &request.cost_axes {
        if !axes.insert(axis.axis_id.clone()) || axis.maximum_batch_amount == 0 {
            return Err(Error::Binding("cost axis"));
        }
        nonzero(axis.measurement_scope_digest, "cost scope")?;
        writer.id(&axis.axis_id)?;
        writer.id(&axis.unit_id)?;
        writer.digest(axis.measurement_scope_digest)?;
        writer.push(&axis.maximum_batch_amount.to_be_bytes())?;
    }
    if writer.bytes.len() > 1024 * 1024 {
        return Err(Error::Bounds("signed plan bytes"));
    }
    Ok(writer.bytes)
}

pub fn freeze_direct_pair_plan_v1(
    request: DirectPairPlanRequestV1,
    artifacts: ProductArtifactPairV1<'_>,
) -> Result<DirectPairPlanV1, Error> {
    let parent = artifacts.baseline.identity();
    let candidate = artifacts.candidate.identity();
    let digest = Digest32::of_bytes(&plan_bytes(&request, parent, candidate)?);
    Ok(DirectPairPlanV1 {
        request,
        parent,
        candidate,
        digest,
    })
}

pub fn direct_pair_plan_signing_payload_v1(plan: &DirectPairPlanV1) -> Result<Vec<u8>, Error> {
    let bytes = plan_bytes(&plan.request, plan.parent, plan.candidate)?;
    if Digest32::of_bytes(&bytes) != plan.digest {
        return Err(Error::Binding("actual frozen plan"));
    }
    Ok(bytes)
}

fn arm(writer: &mut Writer, row: &DirectPairArmV1) -> Result<(), Error> {
    writer.id(&row.call_id)?;
    writer.digest(row.input_digest)?;
    writer.digest(row.environment_digest)?;
    writer.artifact(row.artifact)?;
    writer.push(&[match row.physical {
        DirectPairPhysicalStateV1::NotStarted => 0,
        DirectPairPhysicalStateV1::Completed => 1,
        DirectPairPhysicalStateV1::Failed => 2,
        DirectPairPhysicalStateV1::TimedOut => 3,
        DirectPairPhysicalStateV1::Cancelled => 4,
        DirectPairPhysicalStateV1::Indeterminate => 5,
    }])?;
    writer.optional_digest(row.original_run_digest)?;
    writer.optional_digest(row.original_output_digest)?;
    match &row.quality {
        DirectPairQualityV1::Observed { accepted } => writer.push(&[0, u8::from(*accepted)])?,
        DirectPairQualityV1::Pending => writer.push(&[1])?,
        DirectPairQualityV1::Censored { reason } => {
            writer.push(&[2])?;
            writer.id(reason)?;
        }
    }
    Ok(())
}

fn outcomes(writer: &mut Writer, original: &DirectPairOriginalV1) -> Result<(), Error> {
    for digest in [
        original.plan_digest,
        original.execution_claim_digest,
        original.observer_request_digest,
        original.execution_manifest_digest,
    ] {
        writer.digest(digest)?;
    }
    writer.push(&original.observed_at.to_be_bytes())?;
    writer.id(&original.parent_batch_call_id)?;
    writer.id(&original.candidate_batch_call_id)?;
    writer.optional_digest(original.parent_batch_receipt_digest)?;
    writer.optional_digest(original.candidate_batch_receipt_digest)?;
    writer.count(original.tasks.len(), DIRECT_PAIR_MAX_TASKS_V1)?;
    for row in &original.tasks {
        writer.id(&row.task_id)?;
        arm(writer, &row.parent)?;
        arm(writer, &row.candidate)?;
    }
    Ok(())
}

fn costs(writer: &mut Writer, rows: &[DirectPairMeasuredCostV1]) -> Result<(), Error> {
    writer.count(rows.len(), DIRECT_PAIR_MAX_COST_AXES_V1)?;
    for row in rows {
        writer.id(&row.axis_id)?;
        writer.push(&[u8::from(row.amount.is_some())])?;
        if let Some(amount) = row.amount {
            writer.push(&amount.to_be_bytes())?;
        }
        writer.push(&[u8::from(row.scope_complete)])?;
        writer.optional_digest(row.original_receipt_digest)?;
    }
    Ok(())
}

/// Encodes representable invalid responses too, before semantic admission.
/// The owner retains original signed evidence and raw execution artifacts separately.
pub fn direct_pair_original_bytes_v1(original: &DirectPairOriginalV1) -> Result<Vec<u8>, Error> {
    let mut writer = Writer::new(b"hepta.direct-pair.original.v1\0");
    outcomes(&mut writer, original)?;
    costs(&mut writer, &original.parent_costs)?;
    costs(&mut writer, &original.candidate_costs)?;
    costs(&mut writer, &original.common_costs)?;
    Ok(writer.bytes)
}

/// Outcomes exclude costs of returning/persisting the Observer response itself.
/// The Observer must inspect the original outputs before signing this exact payload.
pub fn direct_pair_observer_signing_payload_v1(
    original: &DirectPairOriginalV1,
) -> Result<Vec<u8>, Error> {
    let mut body = Writer::new(b"hepta.direct-pair.outcomes.v1\0");
    outcomes(&mut body, original)?;
    let mut writer = Writer::new(b"hepta.direct-pair.observer.v1\0");
    writer.push(&(body.bytes.len() as u64).to_be_bytes())?;
    writer.digest(Digest32::of_bytes(&body.bytes))?;
    Ok(writer.bytes)
}
