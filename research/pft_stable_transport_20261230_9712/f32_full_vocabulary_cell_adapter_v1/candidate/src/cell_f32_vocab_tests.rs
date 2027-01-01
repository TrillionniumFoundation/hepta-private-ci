//! Synthetic boundary controls only. They neither authenticate a real owner
//! nor execute a model, HIA gate or floating-point dot product.
use super::*;
use pretty_assertions::assert_eq;

fn d(value: u8) -> Digest32 { Digest32::from_array([value; 32]) }

fn fixture() -> (F32FieldPinsV1, F32FieldPayloadsV1) {
    let parent_head = vec![0; F32_HEAD_BYTES];
    let mut patch = vec![0; PATCH_BYTES];
    for (row, bits) in [0x3f80_0000_u32, 0x4000_0000, 0x4040_0000].into_iter().enumerate() {
        for word in patch[row * 512..(row + 1) * 512].chunks_exact_mut(4) {
            word.copy_from_slice(&bits.to_le_bytes());
        }
    }
    let mut field_body = vec![0; FIELD_BYTES];
    field_body[6240..].copy_from_slice(&patch);
    let mut gate_pack = vec![0; GATE_BYTES];
    for word in gate_pack[..12288].chunks_exact_mut(8) {
        word.copy_from_slice(&(BIAS as u64).to_le_bytes());
    }
    for row in 0..12 {
        field_body[6144 + row * 8..6152 + row * 8].copy_from_slice(&1_u64.to_le_bytes());
        gate_pack[12288 + row * 8..12296 + row * 8].copy_from_slice(&1_u64.to_le_bytes());
    }
    let pins = F32FieldPinsV1 {
        generation: u64::MAX, model: d(1), body: d(2),
        parent_head: Digest32::of_bytes(&parent_head), tokenizer: d(3), preprocessor: d(4),
        gate_rules: d(5), field_body: Digest32::of_bytes(&field_body),
        gate_pack: Digest32::of_bytes(&gate_pack), patch: Digest32::of_bytes(&patch),
        router: d(6), head_kernel: d(7), software: d(8), source_freeze: d(9),
    };
    (pins, F32FieldPayloadsV1 { parent_head, field_body, gate_pack, patch })
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Fault { None, FenceBefore, FenceAfter, BodyEvidence, ShortLogits, NonFinite, BodyUnknown, FinishUnknown }

struct TestOwner {
    route: u32, fault: Fault, admitted: Option<Digest32>, counts: [usize; 3],
    live_calls: usize, finishes: usize, selected: Option<Digest32>,
}
struct TestLease<'a> { owner: &'a mut TestOwner, request: F32RequestV1, digest: Digest32 }

impl F32ControlOwnerV1 for TestOwner {
    type Lease<'a> = TestLease<'a> where Self: 'a;
    fn admit<'a>(
        &'a mut self, request: &F32RequestV1, digest: Digest32, _: &F32FieldV1,
    ) -> Result<Self::Lease<'a>, F32PortError> {
        if self.admitted.is_some() { return Err(F32PortError::Rejected); }
        self.admitted = Some(digest);
        Ok(TestLease { owner: self, request: request.clone(), digest })
    }
    fn read_original(
        &mut self, _: &codex_hepta_types::StableId, _: Digest32,
    ) -> Result<Option<F32AttemptV1>, F32PortError> { Ok(None) }
}
impl TestLease<'_> {
    fn live(&self) -> F32LiveV1 {
        F32LiveV1 {
            bundle: self.request.bundle, snapshot: self.request.snapshot.clone(),
            clock_epoch: self.request.clock_epoch, now_us: 20, lease_expires_us: 100,
            fenced: self.owner.fault == Fault::FenceBefore
                || (self.owner.fault == Fault::FenceAfter && self.owner.counts[2] == 1),
        }
    }
}
fn observed<T>(step: &F32StepV1, value: T) -> F32ObservedV1<T> {
    F32ObservedV1 {
        step: step.clone(), evidence: d(99), cost: F32ReportedCostV1::default(), outcome: Ok(value),
    }
}
impl F32ExecutionLeaseV1 for TestLease<'_> {
    fn admission(&self) -> F32AdmissionV1 {
        F32AdmissionV1 { request: self.digest, bundle: self.request.bundle,
            durable_intent: d(81), lease: d(82) }
    }
    fn current(&mut self) -> Result<F32LiveV1, F32PortError> {
        self.owner.live_calls += 1; Ok(self.live())
    }
    fn body(&mut self, step: &F32StepV1, _: &[u32]) -> F32ObservedV1<Vec<u8>> {
        self.owner.counts[0] += 1;
        let mut hidden = vec![0; 512];
        if self.owner.route == 2 { hidden[508..].copy_from_slice(&0x4380_8000_u32.to_le_bytes()); }
        let mut result = observed(step, hidden);
        if self.owner.fault == Fault::BodyEvidence { result.step.code = d(100); }
        if self.owner.fault == Fault::BodyUnknown { result.outcome = Err(F32PortError::Indeterminate); }
        result
    }
    fn gate(&mut self, step: &F32StepV1, hidden: &[u8], gate: &[u8]) -> F32ObservedV1<u32> {
        self.owner.counts[1] += 1;
        assert_eq!((hidden.len(), gate.len()), (512, GATE_BYTES));
        observed(step, self.owner.route)
    }
    fn full_head(
        &mut self, step: &F32StepV1, hidden: &[u8], weights: &[u8],
    ) -> F32ObservedV1<Vec<u8>> {
        self.owner.counts[2] += 1;
        assert_eq!((hidden.len(), weights.len()), (512, F32_HEAD_BYTES));
        self.owner.selected = Some(Digest32::of_bytes(weights));
        let mut logits = vec![0; F32_LOGIT_BYTES];
        logits[64..68].copy_from_slice(&0x8000_0000_u32.to_le_bytes());
        logits[F32_LOGIT_BYTES - 4..].copy_from_slice(&0x3f80_0000_u32.to_le_bytes());
        if self.owner.fault == Fault::ShortLogits { logits.truncate(64); }
        if self.owner.fault == Fault::NonFinite { logits[0..4].copy_from_slice(&0x7f80_0000_u32.to_le_bytes()); }
        observed(step, logits)
    }
    fn finish(&mut self, _: &F32AttemptV1) -> Result<F32FinalizationV1, F32PortError> {
        self.owner.finishes += 1;
        if self.owner.fault == Fault::FinishUnknown { return Err(F32PortError::Indeterminate); }
        Ok(F32FinalizationV1 { original_request: self.digest, retained_receipt: d(83),
            live_at_retention: self.live() })
    }
}
fn owner(route: u32, fault: Fault) -> TestOwner {
    TestOwner { route, fault, admitted: None, counts: [0; 3],
        live_calls: 0, finishes: 0, selected: None }
}
fn request(field: &F32FieldV1) -> F32RequestV1 {
    F32RequestV1 {
        operation_id: codex_hepta_types::StableId::new("synthetic-f32-vocab").unwrap(),
        bundle: field.binding(), input_evidence: d(25), snapshot: F32SnapshotV1 { scope: d(20),
            definition: d(21), source_frontier: d(22), writer_epoch: u64::MAX,
            revision: 7, checkpoint: Some(d(23)) }, clock_epoch: d(24),
        issued_us: 10, deadline_us: 90, token_ids: vec![0, 2502, 4797],
    }
}

#[test]
fn absolute_patch_preserves_every_other_row_and_does_not_accumulate() {
    let (pins, payloads) = fixture();
    let field = F32FieldV1::from_payloads(pins.clone(), payloads).unwrap();
    assert_eq!(field.pins(), &pins);
    assert_eq!(field.pins().generation, u64::MAX);
    for row in 0..F32_VOCAB {
        let start = row * 512;
        let expected = match row { 0 => 0x3f80_0000_u32,
            2502 => 0x4000_0000, 4797 => 0x4040_0000, _ => 0 };
        for word in field.patched_head_le()[start..start + 512].chunks_exact(4) {
            assert_eq!(word, expected.to_le_bytes().as_slice());
        }
    }
    assert!(field.parent_head_le().iter().all(|byte| *byte == 0));
    assert_eq!(Digest32::of_bytes(field.patched_head_le()), field.patched_head_digest());
    assert_eq!(field.retained_payload_bytes(),
        2 * F32_HEAD_BYTES + FIELD_BYTES + GATE_BYTES + PATCH_BYTES);
    let first = field.patched_head_digest();
    let second = Digest32::of_bytes(field.patched_head_le());
    assert_eq!(first, second);
}

#[test]
fn payload_and_late_geometry_failures_are_rejected() {
    let (pins, mut payloads) = fixture();
    payloads.parent_head.pop();
    assert!(matches!(F32FieldV1::from_payloads(pins, payloads),
        Err(F32AdapterError::PayloadLength)));
    let (pins, mut payloads) = fixture();
    payloads.patch[0] ^= 1;
    assert!(matches!(F32FieldV1::from_payloads(pins, payloads),
        Err(F32AdapterError::PayloadDigest)));
    let (mut pins, mut payloads) = fixture();
    payloads.gate_pack[12280..12288].copy_from_slice(&0_u64.to_le_bytes());
    pins.gate_pack = Digest32::of_bytes(&payloads.gate_pack);
    assert!(matches!(F32FieldV1::from_payloads(pins, payloads),
        Err(F32AdapterError::GeometryBinding)));
    let (mut pins, mut payloads) = fixture();
    payloads.field_body[6232..6240].copy_from_slice(&(RADIUS_CAP + 1).to_le_bytes());
    payloads.gate_pack[12376..12384].copy_from_slice(&(RADIUS_CAP + 1).to_le_bytes());
    pins.field_body = Digest32::of_bytes(&payloads.field_body);
    pins.gate_pack = Digest32::of_bytes(&payloads.gate_pack);
    assert!(matches!(F32FieldV1::from_payloads(pins, payloads),
        Err(F32AdapterError::GeometryBinding)));
}

#[test]
fn route_zero_preserves_complete_logits_and_uses_parent() {
    let (pins, payloads) = fixture();
    let field = F32FieldV1::from_payloads(pins.clone(), payloads).unwrap();
    let mut owner = owner(0, Fault::None);
    let attempt = infer_f32_field_once(&mut owner, &field, &request(&field));
    assert!(attempt.accepted_output);
    assert_eq!(attempt.calls, [F32CallCountV1 { attempted: 1, returned: 1, validated: 1 }; 3]);
    assert_eq!((owner.counts, owner.finishes, owner.selected),
        ([1, 1, 1], 1, Some(pins.parent_head)));
    let raw = attempt.full_head.as_ref().unwrap().outcome.as_ref().unwrap();
    let mut expected = vec![0; F32_LOGIT_BYTES];
    expected[64..68].copy_from_slice(&0x8000_0000_u32.to_le_bytes());
    expected[F32_LOGIT_BYTES - 4..].copy_from_slice(&0x3f80_0000_u32.to_le_bytes());
    assert_eq!(raw, &expected);
    assert_eq!(attempt.full_head.as_ref().unwrap().cost, F32ReportedCostV1::default());
    assert!(!attempt.redispatch_allowed);
}

#[test]
fn route_one_uses_absolute_rows_and_duplicate_never_dispatches() {
    let (pins, payloads) = fixture();
    let field = F32FieldV1::from_payloads(pins, payloads).unwrap();
    let mut owner = owner(1, Fault::None);
    let request = request(&field);
    let first = infer_f32_field_once(&mut owner, &field, &request);
    assert!(first.accepted_output);
    assert_eq!((owner.counts, owner.selected), ([1, 1, 1], Some(field.patched_head_digest())));
    let duplicate = infer_f32_field_once(&mut owner, &field, &request);
    assert!(!duplicate.accepted_output);
    assert_eq!(duplicate.admission_error, Some(F32PortError::Rejected));
    assert_eq!(duplicate.calls, [F32CallCountV1::default(); 3]);
    assert_eq!((owner.counts, owner.finishes), ([1, 1, 1], 1));
}

#[test]
fn invalid_query_falls_back_but_gate_errors_never_run_head() {
    let (pins, payloads) = fixture();
    let field = F32FieldV1::from_payloads(pins.clone(), payloads).unwrap();
    let request = request(&field);
    let mut fallback_owner = owner(2, Fault::None);
    let attempt = infer_f32_field_once(&mut fallback_owner, &field, &request);
    assert!(attempt.accepted_output && attempt.invalid_query_passthrough);
    assert_eq!((attempt.effective_route, fallback_owner.selected),
        (Some(0), Some(pins.parent_head)));
    for code in [3, 4, 12] {
        let mut rejected_owner = owner(code, Fault::None);
        let rejected = infer_f32_field_once(&mut rejected_owner, &field, &request);
        assert_eq!(rejected.validation_error, Some(F32AdapterError::GateCode));
        assert_eq!((rejected_owner.counts, rejected_owner.finishes), ([1, 1, 0], 1));
        assert_eq!(rejected.gate.as_ref().unwrap().outcome, Ok(code));
        assert!(!rejected.accepted_output);
    }
}

#[test]
fn returned_bad_body_and_head_payloads_survive_validation_failure() {
    let (pins, payloads) = fixture();
    let field = F32FieldV1::from_payloads(pins, payloads).unwrap();
    let request = request(&field);
    for (fault, error, counts) in [
        (Fault::BodyEvidence, F32AdapterError::StepEvidence, [1, 0, 0]),
        (Fault::BodyUnknown, F32AdapterError::StepEvidence, [1, 0, 0]),
        (Fault::ShortLogits, F32AdapterError::OutputShape, [1, 1, 1]),
        (Fault::NonFinite, F32AdapterError::NonFiniteOutput, [1, 1, 1]),
    ] {
        let mut owner = owner(0, fault);
        let attempt = infer_f32_field_once(&mut owner, &field, &request);
        assert_eq!(attempt.validation_error, Some(error));
        assert_eq!((owner.counts, owner.finishes), (counts, 1));
        assert!(attempt.body.is_some());
        assert_eq!(attempt.calls[0].returned, 1);
        if counts[2] == 1 {
            assert!(attempt.full_head.is_some());
            assert_eq!(attempt.calls[2], F32CallCountV1 { attempted: 1, returned: 1, validated: 0 });
        }
        assert!(!attempt.accepted_output);
        assert!(!attempt.redispatch_allowed);
    }
}

#[test]
fn live_fences_block_or_keep_raw_output_without_acceptance() {
    let (pins, payloads) = fixture();
    let field = F32FieldV1::from_payloads(pins, payloads).unwrap();
    let request = request(&field);
    for (fault, counts) in [(Fault::FenceBefore, [0, 0, 0]), (Fault::FenceAfter, [1, 1, 1])] {
        let mut owner = owner(0, fault);
        let attempt = infer_f32_field_once(&mut owner, &field, &request);
        assert_eq!(attempt.validation_error, Some(F32AdapterError::LiveFence));
        assert_eq!((owner.counts, owner.finishes), (counts, 1));
        assert_eq!(attempt.full_head.is_some(), counts[2] == 1);
        assert!(!attempt.accepted_output);
    }
}

#[test]
fn indeterminate_retention_stays_pending_without_second_dispatch() {
    let (pins, payloads) = fixture();
    let field = F32FieldV1::from_payloads(pins, payloads).unwrap();
    let request = request(&field);
    let mut owner = owner(1, Fault::FinishUnknown);
    let attempt = infer_f32_field_once(&mut owner, &field, &request);
    assert_eq!(attempt.validation_error, Some(F32AdapterError::OwnerRetention));
    assert_eq!(attempt.finalization, Some(Err(F32PortError::Indeterminate)));
    assert!(attempt.full_head.is_some() && attempt.output_digest.is_some());
    assert!(!attempt.accepted_output);
    let duplicate = infer_f32_field_once(&mut owner, &field, &request);
    assert_eq!(duplicate.admission_error, Some(F32PortError::Rejected));
    assert_eq!((owner.counts, owner.finishes), ([1, 1, 1], 1));
}

#[test]
fn bundle_and_token_changes_are_rejected_before_owner_admission() {
    let (pins, payloads) = fixture();
    let field = F32FieldV1::from_payloads(pins, payloads).unwrap();
    for variant in 0..4 {
        let mut request = request(&field);
        match variant {
            0 => request.bundle = d(100),
            1 => request.token_ids.push(F32_VOCAB as u32),
            2 => request.deadline_us = request.issued_us,
            _ => request.input_evidence = Digest32::ZERO,
        }
        let mut owner = owner(0, Fault::None);
        let attempt = infer_f32_field_once(&mut owner, &field, &request);
        assert_eq!(attempt.validation_error, Some(F32AdapterError::InvalidRequest));
        assert!(!attempt.admission_attempted && owner.admitted.is_none());
        assert_eq!(owner.counts, [0, 0, 0]);
    }
}
