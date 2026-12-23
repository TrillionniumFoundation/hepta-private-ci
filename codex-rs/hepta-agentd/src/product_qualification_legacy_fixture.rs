//! Historical-format fixtures over real locked stores and real signatures.
//! The plan seal, envelope and outer writer below are the frozen original
//! producers (ec9df84f / 95004dcb / 7c8b53c9), not the new legacy readback code.
//! The old inner layout is obtained by removing only the documented V2 fields
//! from a complete current material image; no estimator result is invented.

use codex_hepta_intelligence_eval::LegacyProductEvaluationPlanV1;
use codex_hepta_intelligence_eval::MAX_PRODUCT_EVALUATION_EXECUTION_BYTES_V1 as LIMIT;
use codex_hepta_intelligence_eval::ProductMetricSourceV1;
use codex_hepta_intelligence_eval::ProductQualificationPublicationMaterialV1;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::super::original_support::*;
use super::super::*;
use crate::LegacyProductQualificationReadbackV1;
use crate::OriginalLegacyProductQualificationSourceV1;
use crate::learning_owner_journal::LearningOwnerJournalV1;

type Error = OriginalProductQualificationErrorV1;
const MAGIC: &[u8; 8] = b"HPOQP001";

#[derive(Clone, Copy, Eq, PartialEq)]
pub(super) enum Flavor {
    Legacy,
    LegacyWrongVersion,
    LegacyBadSignature,
    CurrentChangedCohort,
}

pub(super) struct LegacyFixture {
    pub current: OriginalQualificationFixture,
    pub plan: LegacyProductEvaluationPlanV1,
    pub record: Vec<u8>,
    pub decision: SignedEvaluationDecisionV1,
    pub execution_digest: Digest32,
    execution_file: &'static str,
}

impl LegacyFixture {
    pub(super) fn new(flavor: Flavor) -> Self {
        let mut current = OriginalQualificationFixture::new();
        let material = current.material();
        let plan = checked(LegacyProductEvaluationPlanV1::for_readback(
            current.plan.frozen_plan.clone(),
            current.plan.metric_roles.clone(),
            current.plan.metric_contracts.clone(),
            current.plan.metric_sources.clone(),
            current.plan.base_estimand_digest,
            current.plan.candidate_temporal_plan_digest,
            current.plan.baseline_temporal_plan_digest,
        ));
        let legacy_seal = checked(original_plan_seal(&current.plan));
        let old_key = original_key(&current.plan, legacy_seal, &current.context.evaluator);
        let (mut signed, mut body) = original_envelope(material.envelope());
        assert_eq!(&body[..8], b"HPEXR001");
        body[8..40].copy_from_slice(legacy_seal.as_array());
        let mut payload = b"hepta.intelligence-eval.signed-execution.v1".to_vec();
        push_id(&mut payload, &old_key.plan_id);
        payload.extend_from_slice(old_key.binding_digest.as_array());
        payload.extend_from_slice(Digest32::of_bytes(&body).as_array());
        signed.payload_digest = Digest32::of_bytes(&payload);
        signed.signature = SigningKey::from_bytes(&[42; 32])
            .sign(&signed.signing_bytes())
            .to_bytes();
        if flavor == Flavor::LegacyBadSignature {
            signed.signature[0] ^= 1;
        }
        let old_envelope = checked(encode_original_envelope(&signed, &body));
        let bundle = checked(
            current
                .runner
                .product
                .qualification_bundle(material.execution(), &current.context),
        );
        let decision = checked(current.runner.product.original_qualification_decision(
            &material,
            &current.context,
            &current.evidence,
            &current.verifier,
            clock(),
        ));
        let recorded_at = clock();
        let binding = original_owner_binding();
        let v2 = checked(material.qualification_record_bytes(
            &ProductQualificationPublicationMaterialV1 {
                candidate_plan: &current.candidate_plan,
                baseline_plan: &current.baseline_plan,
                bundle: &bundle,
                evidence: &current.evidence,
                decision: &decision,
                publication_binding: binding,
                recorded_at,
            },
        ));
        let layout = current_layout(&v2);
        let (execution_key, full_material, execution_file) =
            if flavor == Flavor::CurrentChangedCohort {
                let mut altered = v2;
                altered[layout.cohort_start] ^= 1;
                (material.key().clone(), altered, "executions")
            } else {
                let mut old = v2[..layout.key_start].to_vec();
                old[..8].copy_from_slice(b"HPQPUB01");
                old.extend_from_slice(old_key.binding_digest.as_array());
                old.extend_from_slice(&v2[layout.key_end..layout.envelope_start]);
                old.extend_from_slice(&(old_envelope.len() as u32).to_be_bytes());
                old.extend_from_slice(&old_envelope);
                old.extend_from_slice(&v2[layout.envelope_end..layout.cohort_start]);
                old.extend_from_slice(legacy_seal.as_array());
                old.extend_from_slice(&v2[layout.comparison_end..]);
                if flavor == Flavor::LegacyWrongVersion {
                    old[..8].copy_from_slice(b"HPQPUB02");
                }
                let mut legacy_executions =
                    checked(LockedFileProductEvaluationExecutionStoreV1::create(
                        file(&current.directory.path().join("legacy-executions")),
                        digest("execution-file"),
                    ));
                assert_eq!(
                    checked(legacy_executions.claim(&old_key)),
                    ProductEvaluationExecutionClaimV1::Claimed
                );
                checked(legacy_executions.complete(&old_key, &old_envelope));
                drop(std::mem::replace(
                    &mut current.executions,
                    legacy_executions,
                ));
                (old_key, old, "legacy-executions")
            };
        let record = checked(encode_original_outer(
            recorded_at,
            binding,
            &current.context,
            &current.evidence,
            &full_material,
        ));
        let key = original_publication_key(binding, &execution_key);
        let path = current.directory.path();
        let mut journal = checked(LearningOwnerJournalV1::create(
            file(&path.join("publication")),
            witness(file(&path.join("publication-witness"))),
            binding,
        ));
        assert_eq!(
            checked(journal.commit_once(&key, || Ok(record.clone()))),
            record
        );
        drop(journal);
        Self {
            current,
            plan,
            record,
            decision,
            execution_digest: material.execution().execution_digest,
            execution_file,
        }
    }

    pub(super) fn readback(
        &mut self,
        owner: &mut OriginalProductQualificationOwnerV1<FileAnchorWitnessStore>,
    ) -> Result<LegacyProductQualificationReadbackV1, Error> {
        owner.readback_legacy(
            &mut self.current.runner.product,
            &mut self.current.executions,
            &OriginalLegacyProductQualificationSourceV1 {
                plan: &self.plan,
                candidate_plan: &self.current.candidate_plan,
                baseline_plan: &self.current.baseline_plan,
                evaluator: &self.current.trust.signers[1].principal,
                verifier: &self.current.verifier,
            },
        )
    }

    pub(super) fn snapshot_sources(self) -> (Self, Vec<Vec<u8>>) {
        let (current, bytes) = reopen_sources(self.current, self.execution_file);
        (Self { current, ..self }, bytes)
    }
}

fn reopen_sources(
    original: OriginalQualificationFixture,
    execution_file: &str,
) -> (OriginalQualificationFixture, Vec<Vec<u8>>) {
    let holdout_anchor = original.runner.product.holdout_anchor();
    let execution_anchor = original.executions.anchor();
    drop(original.runner);
    drop(original.executions);
    let bytes = [
        "holdout",
        execution_file,
        "original-evaluator",
        "original-evaluator-witness",
    ]
    .into_iter()
    .map(|name| checked(std::fs::read(original.directory.path().join(name))))
    .collect();
    let holdout = checked(LockedFileFinalHoldoutCasStoreV1::recover(
        existing(&original.directory.path().join("holdout")),
        digest("binding"),
        Some(holdout_anchor),
    ));
    let product = ProductEvaluationRunnerV1::new(checked(FencedFinalHoldoutOwnerV1::recover(
        holdout,
        digest("binding"),
        fence(),
    )));
    let executions = checked(LockedFileProductEvaluationExecutionStoreV1::recover(
        existing(&original.directory.path().join(execution_file)),
        digest("execution-file"),
        execution_anchor,
    ));
    (
        OriginalQualificationFixture {
            runner: CellEvaluationRunnerV1::new(product),
            executions,
            ..original
        },
        bytes,
    )
}

fn original_owner_binding() -> Digest32 {
    let mut bytes = b"hepta.original-product-qualification-owner.v1".to_vec();
    bytes.extend_from_slice(digest("publication-namespace").as_array());
    Digest32::of_bytes(&bytes)
}

fn original_publication_key(
    binding: Digest32,
    execution: &ProductEvaluationExecutionKeyV1,
) -> ProductEvaluationExecutionKeyV1 {
    let mut bytes = b"hepta.original-product-qualification-key.v1".to_vec();
    bytes.extend_from_slice(binding.as_array());
    bytes.extend_from_slice(execution.binding_digest.as_array());
    ProductEvaluationExecutionKeyV1 {
        plan_id: execution.plan_id.clone(),
        binding_digest: Digest32::of_bytes(&bytes),
    }
}

fn original_key(
    plan: &ProductFrozenEvaluationPlanV1,
    seal: Digest32,
    evaluator: &AuthenticatedPrincipalV1,
) -> ProductEvaluationExecutionKeyV1 {
    let mut bytes = b"hepta.intelligence-eval.execution-key.v1".to_vec();
    bytes.extend_from_slice(digest("binding").as_array());
    bytes.extend_from_slice(seal.as_array());
    push_id(&mut bytes, &evaluator.principal_id);
    for value in [
        evaluator.credential_chain_digest,
        evaluator.signing_key_digest,
        evaluator.scope_digest,
    ] {
        bytes.extend_from_slice(value.as_array());
    }
    for value in [
        evaluator.authority_epoch,
        evaluator.authenticated_at,
        evaluator.expires_at,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    ProductEvaluationExecutionKeyV1 {
        plan_id: plan.frozen_plan.plan_id.clone(),
        binding_digest: Digest32::of_bytes(&bytes),
    }
}

fn original_envelope(bytes: &[u8]) -> (SignedLearningEvidenceV1, Vec<u8>) {
    let mut input = FixtureReader { bytes, offset: 0 };
    assert_eq!(input.take(8), b"HPEXEV01");
    let signed = SignedLearningEvidenceV1 {
        evidence_id: input.id16(),
        principal_id: input.id16(),
        role: LearningEvidenceRoleV1::Evaluator,
        trust_digest: input.digest(),
        scope_digest: input.digest(),
        objective_digest: input.digest(),
        payload_digest: input.digest(),
        authority_epoch: input.u64(),
        issued_at: input.u64(),
        expires_at: input.u64(),
        signature: checked(input.take(64).try_into()),
    };
    let size = input.u32() as usize;
    let body = input.take(size).to_vec();
    assert!(input.bytes.is_empty());
    (signed, body)
}

struct CurrentLayout {
    key_start: usize,
    key_end: usize,
    envelope_start: usize,
    envelope_end: usize,
    cohort_start: usize,
    comparison_end: usize,
}

fn current_layout(bytes: &[u8]) -> CurrentLayout {
    let mut input = FixtureReader { bytes, offset: 0 };
    assert_eq!(input.take(8), b"HPQPUB02");
    input.take(8 + 32);
    input.blob32();
    let key_start = input.offset;
    input.take(32);
    let key_end = input.offset;
    let envelope_start = input.offset;
    input.blob32();
    let envelope_end = input.offset;
    input.take(1 + 8 + 32 + 32);
    input.blob32();
    input.take(1);
    input.blob32();
    let roles = input.u32();
    for _ in 0..roles {
        input.blob32();
        match input.take(1)[0] {
            0 | 1 => {
                input.take(8);
            }
            2 => {}
            _ => panic!("original metric role"),
        }
    }
    let contracts = input.u32();
    for _ in 0..contracts {
        input.blob32();
        input.take(1);
        match input.take(1)[0] {
            0 => {}
            1 => {
                input.take(8);
            }
            _ => panic!("original optional metric floor"),
        }
    }
    let sources = input.u32();
    for _ in 0..sources {
        input.blob32();
        input.take(1);
    }
    input.take(3 * 32);
    let cohort_start = input.offset;
    input.take(3 * 32);
    assert_eq!(input.take(1), &[0]);
    CurrentLayout {
        key_start,
        key_end,
        envelope_start,
        envelope_end,
        cohort_start,
        comparison_end: input.offset,
    }
}

struct FixtureReader<'a> {
    bytes: &'a [u8],
    offset: usize,
}

impl<'a> FixtureReader<'a> {
    fn take(&mut self, count: usize) -> &'a [u8] {
        let (head, tail) = checked(
            self.bytes
                .split_at_checked(count)
                .ok_or("complete fixture span"),
        );
        self.bytes = tail;
        self.offset += count;
        head
    }
    fn u32(&mut self) -> u32 {
        u32::from_be_bytes(checked(self.take(4).try_into()))
    }
    fn u64(&mut self) -> u64 {
        u64::from_be_bytes(checked(self.take(8).try_into()))
    }
    fn digest(&mut self) -> Digest32 {
        Digest32::from_array(checked(self.take(32).try_into()))
    }
    fn id16(&mut self) -> StableId {
        let count = u16::from_be_bytes(checked(self.take(2).try_into())) as usize;
        checked(StableId::new(checked(std::str::from_utf8(
            self.take(count),
        ))))
    }
    fn blob32(&mut self) {
        let count = self.u32() as usize;
        self.take(count);
    }
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(&(value.as_str().len() as u32).to_be_bytes());
    bytes.extend_from_slice(value.as_str().as_bytes());
}

fn put_execution_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(&(value.as_str().len() as u16).to_be_bytes());
    bytes.extend_from_slice(value.as_str().as_bytes());
}

fn invalid() -> ProductEvaluationError {
    ProductEvaluationError::Integrity("execution encoding")
}

fn original_plan_seal(
    plan: &ProductFrozenEvaluationPlanV1,
) -> Result<Digest32, ProductEvaluationError> {
    let mut bytes = b"hepta.intelligence-eval.product-frozen-plan.v1".to_vec();
    for digest in [
        plan.frozen_plan.plan_digest,
        plan.frozen_plan.metric_contract_digest,
        plan.base_estimand_digest,
        plan.candidate_temporal_plan_digest,
        plan.baseline_temporal_plan_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for contract in &plan.metric_contracts {
        push_id(&mut bytes, &contract.metric_id);
        bytes.push(match contract.direction {
            EvaluationDirectionV1::Maximize => 0,
            EvaluationDirectionV1::Minimize => 1,
        });
        match contract.safety_floor {
            Some(value) => {
                bytes.push(1);
                bytes.extend_from_slice(&value.raw().to_be_bytes());
            }
            None => bytes.push(0),
        }
    }
    for role in &plan.metric_roles {
        push_id(&mut bytes, &role.metric_id);
        match role.role {
            MetricRoleV2::PrimarySuperiority {
                minimum_improvement,
            } => {
                bytes.push(0);
                bytes.extend_from_slice(&minimum_improvement.raw().to_be_bytes());
            }
            MetricRoleV2::NonInferiority { maximum_regression } => {
                bytes.push(1);
                bytes.extend_from_slice(&maximum_regression.raw().to_be_bytes());
            }
            MetricRoleV2::AbsoluteConstraint => bytes.push(2),
        }
    }
    for source in &plan.metric_sources {
        push_id(&mut bytes, &source.metric_id);
        bytes.push(match source.source {
            ProductMetricSourceV1::Ips => 0,
            ProductMetricSourceV1::Snips => 1,
            ProductMetricSourceV1::DoublyRobust => 2,
            ProductMetricSourceV1::ResourceLatencySeconds
            | ProductMetricSourceV1::ResourceResidentMiB
            | ProductMetricSourceV1::ResourceCommunicationMiB
            | ProductMetricSourceV1::ResourceTrainingSteps
            | ProductMetricSourceV1::ResourceFailureRate
            | ProductMetricSourceV1::ResourceRollbackRate => {
                return Err(ProductEvaluationError::Binding(
                    "resource qualification encoding",
                ));
            }
        });
    }
    Ok(Digest32::of_bytes(&bytes))
}

fn encode_original_envelope(
    signed: &SignedLearningEvidenceV1,
    body: &[u8],
) -> Result<Vec<u8>, ProductEvaluationError> {
    if signed.role != LearningEvidenceRoleV1::Evaluator || body.len() > LIMIT {
        return Err(invalid());
    }
    let mut bytes = b"HPEXEV01".to_vec();
    put_execution_id(&mut bytes, &signed.evidence_id);
    put_execution_id(&mut bytes, &signed.principal_id);
    for digest in [
        signed.trust_digest,
        signed.scope_digest,
        signed.objective_digest,
        signed.payload_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for value in [signed.authority_epoch, signed.issued_at, signed.expires_at] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes.extend_from_slice(&signed.signature);
    bytes.extend_from_slice(&(body.len() as u32).to_be_bytes());
    bytes.extend_from_slice(body);
    if bytes.len() > LIMIT {
        return Err(invalid());
    }
    Ok(bytes)
}

fn encode_original_outer(
    recorded_at: u64,
    binding: Digest32,
    context: &ProductQualificationContextV1,
    evidence: &SignedEvaluationEvidenceV1,
    material: &[u8],
) -> Result<Vec<u8>, Error> {
    let mut out = Writer(Vec::new());
    out.raw(MAGIC)?;
    out.raw(&recorded_at.to_be_bytes())?;
    out.raw(binding.as_array())?;
    for principal in [&context.generator, &context.evaluator] {
        out.id(&principal.principal_id)?;
        for digest in [
            principal.credential_chain_digest,
            principal.signing_key_digest,
            principal.scope_digest,
        ] {
            out.raw(digest.as_array())?;
        }
        for value in [
            principal.authority_epoch,
            principal.authenticated_at,
            principal.expires_at,
        ] {
            out.raw(&value.to_be_bytes())?;
        }
    }
    out.count(context.retention_receipt_digests.len())?;
    for digest in &context.retention_receipt_digests {
        out.raw(digest.as_array())?;
    }
    out.raw(context.unlearning_receipt_digest.as_array())?;
    for (expected, signed) in [
        (LearningEvidenceRoleV1::Generator, &evidence.generator_plan),
        (
            LearningEvidenceRoleV1::Evaluator,
            &evidence.evaluator_bundle,
        ),
    ] {
        if signed.role != expected {
            return Err(Error::Binding("original qualification roles"));
        }
        out.id(&signed.evidence_id)?;
        out.id(&signed.principal_id)?;
        for digest in [
            signed.trust_digest,
            signed.scope_digest,
            signed.objective_digest,
            signed.payload_digest,
        ] {
            out.raw(digest.as_array())?;
        }
        for value in [signed.authority_epoch, signed.issued_at, signed.expires_at] {
            out.raw(&value.to_be_bytes())?;
        }
        out.raw(&signed.signature)?;
    }
    out.count(material.len())?;
    out.raw(material)?;
    Ok(out.0)
}

struct Writer(Vec<u8>);
impl Writer {
    fn raw(&mut self, bytes: &[u8]) -> Result<(), Error> {
        if self
            .0
            .len()
            .checked_add(bytes.len())
            .is_none_or(|len| len > LIMIT)
        {
            return Err(Error::Binding("qualification record capacity"));
        }
        self.0.extend_from_slice(bytes);
        Ok(())
    }
    fn count(&mut self, count: usize) -> Result<(), Error> {
        let count = u32::try_from(count)
            .ok()
            .filter(|v| *v as usize <= LIMIT)
            .ok_or(Error::Binding("qualification record capacity"))?;
        self.raw(&count.to_be_bytes())
    }
    fn id(&mut self, id: &StableId) -> Result<(), Error> {
        self.count(id.as_str().len())?;
        self.raw(id.as_str().as_bytes())
    }
}
