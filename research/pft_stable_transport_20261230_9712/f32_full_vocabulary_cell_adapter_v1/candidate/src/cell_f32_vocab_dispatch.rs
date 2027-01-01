//! Synchronous, once-admitted orchestration; no implementation grants authority.
//! A real inference.control owner must implement the two traits below.
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::*;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32SnapshotV1 {
    pub scope: Digest32,
    pub definition: Digest32,
    pub source_frontier: Digest32,
    pub writer_epoch: u64,
    pub revision: u64,
    pub checkpoint: Option<Digest32>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32RequestV1 {
    pub operation_id: StableId,
    pub bundle: Digest32,
    /// Owner-authenticated tokenization or direct-token fact record.
    pub input_evidence: Digest32,
    pub snapshot: F32SnapshotV1,
    pub clock_epoch: Digest32,
    pub issued_us: u64,
    pub deadline_us: u64,
    pub token_ids: Vec<u32>,
}

impl F32RequestV1 {
    pub fn digest(&self, field: &F32FieldV1) -> Result<Digest32, F32AdapterError> {
        if self.operation_id.as_str().len() > 96 || self.bundle != field.binding
            || self.input_evidence.is_zero()
            || self.snapshot.scope.is_zero() || self.snapshot.definition.is_zero()
            || self.snapshot.source_frontier.is_zero() || self.snapshot.writer_epoch == 0
            || self.snapshot.checkpoint.is_some_and(Digest32::is_zero)
            || self.clock_epoch.is_zero() || self.issued_us >= self.deadline_us
            || self.token_ids.is_empty() || self.token_ids.len() > 64
            || self.token_ids.iter().any(|token| *token >= F32_VOCAB as u32)
        {
            return Err(F32AdapterError::InvalidRequest);
        }
        let mut bytes = b"hepta.cell.f32-vocab.request.v1\0".to_vec();
        let id = self.operation_id.as_str().as_bytes();
        bytes.extend_from_slice(&(id.len() as u64).to_be_bytes());
        bytes.extend_from_slice(id);
        for digest in [self.bundle, self.input_evidence, self.snapshot.scope, self.snapshot.definition,
            self.snapshot.source_frontier, self.clock_epoch]
        { bytes.extend_from_slice(digest.as_array()); }
        for value in [self.snapshot.writer_epoch, self.snapshot.revision,
            self.issued_us, self.deadline_us]
        { bytes.extend_from_slice(&value.to_be_bytes()); }
        match self.snapshot.checkpoint {
            Some(digest) => { bytes.push(1); bytes.extend_from_slice(digest.as_array()); }
            None => bytes.push(0),
        }
        bytes.extend_from_slice(&(self.token_ids.len() as u64).to_be_bytes());
        for token in &self.token_ids { bytes.extend_from_slice(&token.to_le_bytes()); }
        Ok(Digest32::of_bytes(&bytes))
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum F32PortError { Rejected, Unavailable, Indeterminate }

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum F32StageV1 { Body, Gate, FullHead }

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32StepV1 {
    pub request: Digest32,
    pub stage: F32StageV1,
    pub code: Digest32,
    pub operands: Digest32,
}

/// Costs are reported by the actual owner/backend. None is unknown, never zero.
/// Stage costs exclude complete process/loader/transport and owner-journal cost.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct F32ReportedCostV1 {
    pub cpu_us: Option<u64>,
    pub wall_us: Option<u64>,
    pub peak_rss_bytes: Option<u64>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32ObservedV1<T> {
    pub step: F32StepV1,
    pub evidence: Digest32,
    pub cost: F32ReportedCostV1,
    pub outcome: Result<T, F32PortError>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32LiveV1 {
    pub bundle: Digest32,
    pub snapshot: F32SnapshotV1,
    pub clock_epoch: Digest32,
    pub now_us: u64,
    pub lease_expires_us: u64,
    pub fenced: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32AdmissionV1 {
    pub request: Digest32,
    pub bundle: Digest32,
    pub durable_intent: Digest32,
    pub lease: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32FinalizationV1 {
    pub original_request: Digest32,
    pub retained_receipt: Digest32,
    pub live_at_retention: F32LiveV1,
}

/// Authenticate the entire tuple, input fact and final-use lease, persist the original
/// request BEFORE returning a lease, and reject every existing operation,
/// including identical pending/unknown requests. Lease holds a publication/fence
/// guard through finish; model state/code cannot change while the guard is held.
/// Validate the fixed boolean12/shared-absolute rules and every external code /
/// body / tokenizer / kernel manifest against its authentic producer record.
/// No default implementation. Research schema acceptance is not this authority.
pub trait F32ControlOwnerV1 {
    type Lease<'a>: F32ExecutionLeaseV1 where Self: 'a;
    fn admit<'a>(
        &'a mut self, request: &F32RequestV1, digest: Digest32, field: &F32FieldV1,
    ) -> Result<Self::Lease<'a>, F32PortError>;
    /// Observe only the original durable operation; never dispatch or repair.
    fn read_original(
        &mut self, operation: &StableId, request: Digest32,
    ) -> Result<Option<F32AttemptV1>, F32PortError>;
}

/// Synchronous authenticated backend under one owner guard. Body yields only
/// final-position raw F32LE hidden. FullHead executes the pinned native FULL
/// 50304x128 no-bias head once with the exact contiguous weights and hidden.
/// No three-row dot/score splice, hidden recomputation, Q24/F64 surrogate or
/// asynchronous retained pointer. Input borrows expire only after completion.
/// Backend enforces bounded replies before allocation and its deadline. finish
/// retains all failures/costs under the original identity; uncertain writes are
/// Indeterminate. This interface does not install or publish an active field.
pub trait F32ExecutionLeaseV1 {
    fn admission(&self) -> F32AdmissionV1;
    fn current(&mut self) -> Result<F32LiveV1, F32PortError>;
    fn body(&mut self, step: &F32StepV1, token_ids: &[u32]) -> F32ObservedV1<Vec<u8>>;
    /// BOOLEAN Core: 0 miss, 1 shared-patch hit, 2 invalid query, 3 bad body,
    /// 4 allocation error. This is not the indexed12 or variable-N ABI.
    fn gate(
        &mut self, step: &F32StepV1, hidden_le: &[u8], gate_pack: &[u8],
    ) -> F32ObservedV1<u32>;
    fn full_head(
        &mut self, step: &F32StepV1, hidden_le: &[u8], weights_le: &[u8],
    ) -> F32ObservedV1<Vec<u8>>;
    fn finish(&mut self, attempt: &F32AttemptV1) -> Result<F32FinalizationV1, F32PortError>;
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct F32CallCountV1 { pub attempted: u8, pub returned: u8, pub validated: u8 }

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32AttemptV1 {
    pub request: Option<Digest32>,
    pub admission_attempted: bool,
    pub admission_returned: bool,
    pub admission: Option<F32AdmissionV1>,
    pub admission_error: Option<F32PortError>,
    pub calls: [F32CallCountV1; 3],
    pub live_observations: Vec<Result<F32LiveV1, F32PortError>>,
    pub body: Option<F32ObservedV1<Vec<u8>>>,
    pub gate: Option<F32ObservedV1<u32>>,
    pub full_head: Option<F32ObservedV1<Vec<u8>>>,
    pub effective_route: Option<u32>,
    pub selected_head: Option<Digest32>,
    pub output_digest: Option<Digest32>,
    pub invalid_query_passthrough: bool,
    pub validation_error: Option<F32AdapterError>,
    pub finish_attempted: bool,
    pub finalization: Option<Result<F32FinalizationV1, F32PortError>>,
    pub accepted_output: bool,
    pub redispatch_allowed: bool,
}

fn check_live(live: &F32LiveV1, request: &F32RequestV1) -> bool {
    live.bundle == request.bundle && live.snapshot == request.snapshot
        && live.clock_epoch == request.clock_epoch && !live.fenced
        && request.issued_us <= live.now_us && live.now_us < request.deadline_us
        && request.deadline_us <= live.lease_expires_us
}

fn observe_live(
    lease: &mut impl F32ExecutionLeaseV1, request: &F32RequestV1, attempt: &mut F32AttemptV1,
) -> Result<(), F32AdapterError> {
    let observation = lease.current();
    let valid = observation.as_ref().is_ok_and(|live| check_live(live, request))
        && attempt.live_observations.iter().filter_map(|x| x.as_ref().ok())
            .all(|prior| observation.as_ref().is_ok_and(|live| prior.now_us <= live.now_us));
    attempt.live_observations.push(observation);
    if valid { Ok(()) } else { Err(F32AdapterError::LiveFence) }
}

fn payload<'a, T>(
    observation: &'a F32ObservedV1<T>, step: &F32StepV1,
) -> Result<&'a T, F32AdapterError> {
    if observation.step != *step || observation.evidence.is_zero() {
        return Err(F32AdapterError::StepEvidence);
    }
    observation.outcome.as_ref().map_err(|_| F32AdapterError::StepEvidence)
}

/// One body -> one boolean gate -> one full vocabulary head. No retry path.
/// Returned payloads are retained BEFORE validation. Uncertain admission,
/// dispatch or finalization never becomes a second call or zero cost.
pub fn infer_f32_field_once(
    owner: &mut impl F32ControlOwnerV1, field: &F32FieldV1, request: &F32RequestV1,
) -> F32AttemptV1 {
    let mut attempt = F32AttemptV1 {
        request: None, admission_attempted: false, admission_returned: false,
        admission: None, admission_error: None, calls: [F32CallCountV1::default(); 3],
        live_observations: Vec::new(), body: None, gate: None, full_head: None,
        effective_route: None, selected_head: None, output_digest: None,
        invalid_query_passthrough: false, validation_error: None,
        finish_attempted: false, finalization: None, accepted_output: false,
        redispatch_allowed: false,
    };
    let digest = match request.digest(field) {
        Ok(value) => value,
        Err(error) => { attempt.validation_error = Some(error); return attempt; }
    };
    attempt.request = Some(digest);
    attempt.admission_attempted = true;
    let admission = owner.admit(request, digest, field);
    attempt.admission_returned = true;
    let mut lease = match admission {
        Ok(value) => value,
        Err(error) => { attempt.admission_error = Some(error); return attempt; }
    };
    attempt.admission = Some(lease.admission());
    let result = (|| -> Result<(), F32AdapterError> {
        let proof = attempt.admission.as_ref().unwrap();
        if proof.request != digest || proof.bundle != field.binding
            || proof.durable_intent.is_zero() || proof.lease.is_zero()
        { return Err(F32AdapterError::Admission); }
        observe_live(&mut lease, request, &mut attempt)?;
        let step = F32StepV1 { request: digest, stage: F32StageV1::Body,
            code: field.pins.body, operands: digest };
        attempt.calls[0].attempted += 1;
        attempt.body = Some(lease.body(&step, &request.token_ids));
        attempt.calls[0].returned += 1;
        let hidden = payload(attempt.body.as_ref().unwrap(), &step)?;
        if hidden.len() != F32_HIDDEN * 4 { return Err(F32AdapterError::BodyShape); }
        let hidden = hidden.clone();
        let hidden_digest = Digest32::of_bytes(&hidden);
        attempt.calls[0].validated += 1;
        observe_live(&mut lease, request, &mut attempt)?;
        let step = F32StepV1 { request: digest, stage: F32StageV1::Gate,
            code: field.pins.router, operands: Digest32::of_parts(&[
                hidden_digest.as_array(), field.pins.gate_pack.as_array(),
            ]) };
        attempt.calls[1].attempted += 1;
        attempt.gate = Some(lease.gate(&step, &hidden, &field.gate_pack));
        attempt.calls[1].returned += 1;
        let raw_route = *payload(attempt.gate.as_ref().unwrap(), &step)?;
        let valid_query = hidden.chunks_exact(4).all(|word| {
            u32::from_le_bytes(word.try_into().unwrap()) & 0x7fff_ffff <= 0x4380_0000
        });
        let route = match raw_route {
            0 | 1 if valid_query => raw_route,
            2 if !valid_query => { attempt.invalid_query_passthrough = true; 0 }
            _ => return Err(F32AdapterError::GateCode),
        };
        attempt.calls[1].validated += 1;
        attempt.effective_route = Some(route);
        observe_live(&mut lease, request, &mut attempt)?;
        let (weights, head_digest) = if route == 0 {
            (&field.parent, field.pins.parent_head)
        } else { (&field.patched, field.patched_digest) };
        attempt.selected_head = Some(head_digest);
        let step = F32StepV1 { request: digest, stage: F32StageV1::FullHead,
            code: field.pins.head_kernel, operands: Digest32::of_parts(&[
                hidden_digest.as_array(), head_digest.as_array(),
            ]) };
        attempt.calls[2].attempted += 1;
        attempt.full_head = Some(lease.full_head(&step, &hidden, weights));
        attempt.calls[2].returned += 1;
        let logits = payload(attempt.full_head.as_ref().unwrap(), &step)?;
        if logits.len() != F32_LOGIT_BYTES { return Err(F32AdapterError::OutputShape); }
        if !finite_words(logits) { return Err(F32AdapterError::NonFiniteOutput); }
        attempt.output_digest = Some(Digest32::of_parts(&[
            b"hepta.cell.f32-vocab.output.v1\0", digest.as_array(),
            hidden_digest.as_array(), head_digest.as_array(), &route.to_be_bytes(), logits,
        ]));
        attempt.calls[2].validated += 1;
        observe_live(&mut lease, request, &mut attempt)?;
        Ok(())
    })();
    attempt.validation_error = result.err();
    attempt.finish_attempted = true;
    let finalization = lease.finish(&attempt);
    let retained = finalization.as_ref().is_ok_and(|value| {
        value.original_request == digest && !value.retained_receipt.is_zero()
            && check_live(&value.live_at_retention, request)
            && attempt.live_observations.iter().filter_map(|x| x.as_ref().ok())
                .all(|prior| prior.now_us <= value.live_at_retention.now_us)
    });
    attempt.finalization = Some(finalization);
    attempt.accepted_output = attempt.validation_error.is_none() && retained;
    if !retained && attempt.validation_error.is_none() {
        attempt.validation_error = Some(F32AdapterError::OwnerRetention);
    }
    attempt
}
