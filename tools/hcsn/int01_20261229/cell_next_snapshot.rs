//! Test-only successor rehearsal. The real CJ03 owner, typed role and inference interfaces are
//! used with a deterministic scalar prediction head. No adoption, publisher, or external effects.
use super::*;
use codex_hepta_types::{CellUpdateModeV1, Generation};
use pretty_assertions::assert_eq;
use std::io::{Read, Write};

type Ledger = CellOwnerJournalV1<FileAnchorWitnessStore, Bound>;
type Part = CellJournalPartitionV1<Bound>;

fn generation(n: u64) -> Generation {
    checked(Generation::new(n))
}

#[derive(Debug, Clone, Eq, PartialEq)]
struct Seal {
    request: CellUpdateRequestV1,
    candidate: CellUpdateCandidateV1,
    source: CellWitnessedCheckpointV1<Bound>,
    bytes: [u8; 8],
}

fn hash_words(domain: &[u8], ids: &[Digest32]) -> Digest32 {
    let mut data = domain.to_vec();
    for value in ids {
        data.extend_from_slice(value.as_array());
    }
    Digest32::of_bytes(&data)
}

fn scalar(value: i64) -> Digest32 {
    Digest32::of_bytes(&value.to_le_bytes())
}

fn head(value: i64) -> Digest32 {
    hash_words(b"cell-test-predict-bias", &[scalar(value)])
}

fn manifest(value: i64) -> Digest32 {
    hash_words(b"cell-test-model", &[scalar(value), head(value)])
}

fn config(i: usize, version: u64, value: i64, lineage: Digest32) -> Part {
    let mut scope = scope_of(i);
    if version == 2 {
        scope.run_id = id("shadow-run");
    }
    let mut b = if temporal(i) {
        let mut t = temporal_definition();
        t.runtime.encoder_digest = d("trace-input");
        t.into_mixed()
    } else {
        definition().into_mixed()
    };
    b.cell_id = scope.cell_id.clone();
    let v = generation(version);
    let hash = match &mut b.native {
        CellMixedKernelV1::Sparse(s) => {
            s.model_digest = head(value);
            s.generation = v;
            checked(s.digest())
        }
        CellMixedKernelV1::Temporal(t) => {
            t.model_digest = head(value);
            t.generation = v;
            checked(t.digest())
        }
    };
    b.runtime.native_config_digest = hash;
    b.runtime.model_manifest_digest = manifest(value);
    b.runtime.head_digest = head(value);
    b.runtime.weights_digest = scalar(value);
    b.runtime.generation = v;
    b.runtime.calibration.generation = v;
    b.bundle_digest = hash_words(b"cell-test-bundle", &[hash, manifest(value), lineage, scope.digest()]);
    let (mut descriptor, metric) = super::super::super::roles::describe(&b, SLOTS[i].1);
    descriptor.scope_digest = scope.digest();
    descriptor.lineage_digest = lineage;
    Part {
        definition: checked(b.bind_role(SLOTS[i].0, &scope, descriptor, metric)),
        scope,
        source_frontier: d("frontier"),
        writer_epoch: version,
    }
}

struct BiasPort {
    value: i64,
    calls: usize,
}

impl NeuronInferenceControlPort for BiasPort {
    fn execute_feature(
        &mut self, r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        if r.weights_digest != scalar(self.value) || r.head_digest != head(self.value)
            || !matches!(r.expected_output_width, 2 | 5) || r.feature_vector_q24.len() != 2
        {
            return Err(NeuronModelError::Rejected);
        }
        self.calls += 1;
        let mut drive = vec![0; r.expected_output_width];
        drive[..2].copy_from_slice(&r.feature_vector_q24);
        let mut prediction = vec![0; drive.len()];
        prediction[0] = self.value;
        build_neuron_feature_receipt_v1(
            r,
            NeuronModelRuntimeTupleV1 {
                model_id: r.model_id.clone(),
                model_manifest_digest: manifest(self.value),
                weights_digest: scalar(self.value),
                tokenizer_digest: d("tokenizer"),
                preprocessor_digest: d("preprocessor"),
                quantization_digest: d("quantization"),
                runtime_digest: d("runtime"),
                device_digest: d("device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: r.encoder_digest,
                head_digest: r.head_digest,
                drive_q24: drive,
                prediction_q24: prediction,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                queue_age_micros: 3,
                latency_micros: 20,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        ).map_err(|_| NeuronModelError::Rejected)
    }
}

fn connect(f: &Fixture, specs: Vec<Part>) -> Result<Ledger, CellExecutionError> {
    Ledger::open(f.file("typed"), f.witness(), specs, 64)
}

fn event(i: usize, p: &Part) -> CellStepInputV1 {
    let mut s = step(i, "observed", 10, true);
    s.scope = p.scope.clone();
    s
}

fn observe(j: &mut Ledger, p: &Part, i: usize, m: &mut BiasPort) -> CellDecisionReceiptV1 {
    let e = BothEncoders { trace: TraceEncoder(Cell::new(0)) };
    let a = CellRoleEncoderV1(&e);
    match checked(enter_cell_step(&p.definition, j, &a, event(i, p), 10)) {
        CellStepEntryV1::Replayed(r) => *r,
        CellStepEntryV1::Ready(s) => {
            let inferred = checked(infer_cell(*s, j, m, 11));
            let z = checked(decide_cell(inferred, 12));
            checked(commit_cell_step(j, z, 13))
        }
    }
}

// The two local fixture values are the original drive and prediction, not an independent outcome.
// A one-coordinate midpoint is used only to exercise actual parameter transport and consumption.
struct Midpoint {
    from: i64,
    drive: i64,
    value: Option<i64>,
}

impl CellUpdatePortV1 for Midpoint {
    fn propose(&mut self, r: &CellUpdateRequestV1) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        self.value = Some((self.from + self.drive) / 2);
        let b = self.value.ok_or(CellExecutionError::InvalidInput)?;
        if self.from == b {
            return Ok(CellUpdateOutcomeV1::NoUpdate);
        }
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(CellUpdateCandidateV1 {
            proposal_id: r.proposal_id.clone(),
            base_bundle_digest: r.base_bundle_digest,
            dataset_digest: r.dataset_digest,
            credit_profile_digest: r.credit_profile_digest,
            trainable_mask_digest: r.trainable_mask_digest,
            candidate_generation: r.candidate_generation,
            candidate_artifact_digest: scalar(b),
            changed_parameters: vec![id("prediction-bias-0")],
            executed_steps: 1,
            // These fields describe the fixture port's accounting, not a benchmark.
            elapsed_micros: 0,
            peak_working_bytes: 24,
            authority: AuthorityPosture::DENY_ALL,
        })))
    }
}

fn prepare_preview(
    j: &Ledger, p: &Part, i: usize, withdrawn: bool,
) -> Result<Seal, CellExecutionError> {
    if withdrawn || p != &config(i, 1, 0, d("parent"))
        || p.definition.native.role().capability_profile.update_mode != CellUpdateModeV1::OutcomeProposal
    {
        return Err(CellExecutionError::StaleSource);
    }
    let e = event(i, p);
    let op = canonical_cell_step_request_digest_v1(&p.definition, &e)?;
    let src = j.witnessed_checkpoint(&p.scope, &e.operation_id, op)?;
    let snapshot = &src.partition_snapshot;
    if snapshot.definition_digest != p.definition.semantic_digest()? || snapshot.writer_epoch != p.writer_epoch
        || src.receipt.authority.grants_any() || src.receipt.deadline_exceeded
    {
        return Err(CellExecutionError::CommitConflict);
    }
    let sample = &src.receipt.representation;
    sample.validate()?;
    let mut pair = sample.drive_q24[0].to_le_bytes().to_vec();
    pair.extend_from_slice(&sample.prediction_q24[0].to_le_bytes());
    let dataset = hash_words(b"cell-test-observation", &[
        Digest32::of_bytes(&pair), op, snapshot.definition_digest, snapshot.source_frontier,
        src.journal_header_digest, src.shared_frame_anchor.checkpoint_digest,
        src.receipt.checkpoint_after, src.receipt.model_output_digest,
    ]);
    let key = id("prediction-bias-0");
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    mask.extend_from_slice(&(key.as_str().len() as u32).to_be_bytes());
    mask.extend_from_slice(key.as_str().as_bytes());
    let r = CellUpdateRequestV1 {
        proposal_id: id(&format!("shadow-{i}")),
        scope: p.scope.clone(),
        base_bundle_digest: p.definition.bundle_digest,
        source_frontier: p.source_frontier,
        dataset_digest: dataset,
        dataset_bytes: pair.len() as u64,
        credit_profile_digest: d("exercise-only"),
        trainable_mask_digest: Digest32::of_bytes(&mask),
        trainable_parameters: vec![key],
        from_generation: generation(1),
        candidate_generation: generation(2),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: 16,
            maximum_steps: 1,
            maximum_elapsed_micros: 1000,
            maximum_working_bytes: 1024,
        },
    };
    let mut learner = Midpoint {
        from: sample.prediction_q24[0], drive: sample.drive_q24[0], value: None,
    };
    let outcome = propose_cell_update(&p.definition, j, &mut learner, &r)?;
    let CellUpdateOutcomeV1::Candidate(c) = outcome else {
        return Err(CellExecutionError::InvalidInput);
    };
    let bytes = learner.value.ok_or(CellExecutionError::InvalidInput)?.to_le_bytes();
    if c.candidate_artifact_digest != Digest32::of_bytes(&bytes)
        || src != j.witnessed_checkpoint(&p.scope, &e.operation_id, op)?
    {
        return Err(CellExecutionError::CommitConflict);
    }
    Ok(Seal {request: r, candidate: *c, source: src, bytes})
}

fn preview(
    j: &Ledger, p: &Part, i: usize, old: &Seal, payload: &[u8], withdrawn: bool,
) -> Result<Part, CellExecutionError> {
    let regenerated = prepare_preview(j, p, i, withdrawn)?;
    if regenerated != *old || payload != regenerated.bytes.as_slice() {
        return Err(CellExecutionError::OperationConflict);
    }
    let generation_link = hash_words(b"cell-test-cold-state", &[
        old.request.dataset_digest, old.candidate.candidate_artifact_digest,
        old.source.partition_snapshot.definition_digest, old.source.receipt.checkpoint_after,
    ]);
    Ok(config(i, 2, i64::from_le_bytes(old.bytes), generation_link))
}

#[test]
fn mixed_ledger_history_and_seven_cold_successors_use_exact_payloads() {
    let parent = Fixture::new();
    let child = Fixture::new();
    let table: Vec<_> = (0..7).map(|i| config(i, 1, 0, d("parent"))).collect();
    let mut j = checked(connect(&parent, table.clone()));
    let mut model = BiasPort { value: 0, calls: 0 };
    let mut queries = Vec::new();
    let mut snapshots = Vec::new();
    for (i, part) in table.iter().enumerate() {
        let receipt = observe(&mut j, part, i, &mut model);
        let snapshot = checked(j.witnessed_checkpoint(
            &part.scope, &receipt.operation_id, receipt.semantic_request_digest,
        ));
        queries.push(CellHistoricalCheckpointQueryV1 {
            commit_frame_anchor: snapshot.shared_frame_anchor,
            scope: part.scope.clone(), operation_id: receipt.operation_id.clone(),
            semantic_request_digest: receipt.semantic_request_digest,
        });
        snapshots.push(snapshot.partition_snapshot);
    }
    let history = checked(j.witnessed_history(&queries));
    for (entry, expected) in history.checkpoints.iter().zip(&snapshots) {
        assert_eq!(&entry.partition_snapshot, expected);
    }
    assert_eq!(model.calls, 7);
    let seals: Vec<_> = table.iter().enumerate().map(|(i, p)| {
        let approved = checked(prepare_preview(&j, p, i, false));
        let mut file = parent.file(&format!("cold-{i}"));
        checked(file.write_all(&approved.bytes));
        checked(file.sync_all());
        approved
    }).collect();
    drop(j);
    let parent_bytes = checked(std::fs::read(parent.0.join("typed")));
    let witness_bytes = checked(std::fs::read(parent.0.join("witness")));
    let readback = checked(CellOwnerJournalReadbackV1::open(
        parent.file("typed"), parent.witness(), table.clone(), 64,
    ));
    for (part, snapshot) in table.iter().zip(&snapshots) {
        assert_eq!(&checked(readback.snapshot(&part.scope)), snapshot);
    }
    drop(readback);
    let j = checked(connect(&parent, table.clone()));
    let mut shadows = vec![];
    let mut values = vec![];
    for (i, p) in table.iter().enumerate() {
        let mut data = vec![];
        checked(parent.file(&format!("cold-{i}")).read_to_end(&mut data));
        let old = &seals[i];
        assert_eq!(old, &checked(prepare_preview(&j, p, i, false)));
        let next = checked(preview(&j, p, i, old, &data, false));
        assert_ne!(p.definition.bundle_digest, next.definition.bundle_digest);
        assert_ne!(p.definition.native.role().lineage_digest, next.definition.native.role().lineage_digest);
        assert_eq!(p.definition.state_schema_digest, next.definition.state_schema_digest);
        assert_eq!(next.definition.runtime.generation, generation(2));
        assert_eq!(next.definition.runtime.weights_digest, Digest32::of_bytes(&data));
        let value = i64::from_le_bytes(checked(data.try_into()));
        assert_eq!(value, old.source.receipt.representation.drive_q24[0] / 2);
        assert_ne!(value, 0);
        values.push(value);
        shadows.push(next);
    }
    assert_eq!(checked(std::fs::read(parent.0.join("typed"))), parent_bytes);
    assert_eq!(checked(std::fs::read(parent.0.join("witness"))), witness_bytes);
    drop(j);
    assert!(connect(&parent, shadows.clone()).is_err());
    let mut s = checked(connect(&child, shadows.clone()));
    let mut results = vec![];
    for (i, p) in shadows.iter().enumerate() {
        let before = checked(s.snapshot(&p.scope));
        assert_eq!(before.revision, 0);
        assert!(before.checkpoint.is_none());
        let mut m = BiasPort { value: values[i], calls: 0 };
        let result = observe(&mut s, p, i, &mut m);
        assert_eq!(m.calls, 1);
        assert_eq!(result.checkpoint_before, Digest32::ZERO);
        assert!(!result.authority.grants_any());
        assert_eq!(result.representation.prediction_q24[0], values[i]);
        let after = checked(s.snapshot(&p.scope));
        assert_eq!(after.revision, 1);
        assert_eq!(matches!(after.checkpoint, Some(CellMixedCheckpointV1::Temporal(_))),temporal(i));
        results.push(result);
    }
    drop(s);
    assert!(connect(&child, table.clone()).is_err());
    let mut restored = checked(connect(&child, shadows.clone()));
    for (i, p) in shadows.iter().enumerate() {
        let mut m = BiasPort { value: 0, calls: 0 };
        assert_eq!(observe(&mut restored, p, i, &mut m), results[i]);
        assert_eq!(m.calls, 0);
    }
    drop(restored);
    let j = checked(connect(&parent, table.clone()));
    for (i, p) in table.iter().enumerate() {
        assert_eq!(checked(j.snapshot(&p.scope)), snapshots[i]);
    }
    assert_eq!(checked(std::fs::read(parent.0.join("typed"))), parent_bytes);
    assert_eq!(checked(std::fs::read(parent.0.join("witness"))), witness_bytes);
}

#[test]
fn withdraw_payload_drift_stale_source_and_pending_reject_both_kernels() {
    for i in 0..2 {
        let f = Fixture::new();
        let p = config(i, 1, 0, d("parent"));
        let mut j = checked(connect(&f, vec![p.clone()]));
        let mut m = BiasPort { value: 0, calls: 0 };
        assert!(prepare_preview(&j, &p, i, false).is_err());
        observe(&mut j, &p, i, &mut m);
        let seal = checked(prepare_preview(&j, &p, i, false));
        let b = seal.bytes;
        let old = checked(std::fs::read(f.0.join("typed")));
        assert!(preview(&j, &p, i, &seal, &b, true).is_err());
        assert!(preview(&j, &p, i, &seal, &b[..7], false).is_err());
        let mut changed = b;
        changed[0] ^= 1;
        assert!(preview(&j, &p, i, &seal, &changed, false).is_err());
        let mut drift = seal.clone();
        drift.request.candidate_generation = generation(3);
        assert!(preview(&j, &p, i, &drift, &b, false).is_err());
        drift = seal.clone();
        drift.candidate.candidate_artifact_digest = d("other");
        assert!(preview(&j, &p, i, &drift, &b, false).is_err());
        drift = seal.clone();
        drift.source.partition_snapshot.writer_epoch = 2;
        assert!(preview(&j, &p, i, &drift, &b, false).is_err());
        let mut wrong = p.clone();
        wrong.definition.bundle_digest = d("different");
        assert!(preview(&j, &wrong, i, &seal, &b, false).is_err());
        assert_eq!(old, checked(std::fs::read(f.0.join("typed"))));
        checked(j.reset_at_frontier(&p.scope, d("changed"), 2));
        drop(j);
        let j = checked(connect(&f, vec![p.clone()]));
        assert!(checked(j.snapshot(&p.scope)).checkpoint.is_none());
        assert!(preview(&j, &p, i, &seal, &b, false).is_err());
        let f2 = Fixture::new();
        let mut j2 = checked(connect(&f2, vec![p.clone()]));
        observe(&mut j2, &p, i, &mut m);
        let prior = checked(prepare_preview(&j2, &p, i, false));
        let adapter = BothEncoders { trace: TraceEncoder(Cell::new(0)) };
        let s = checked(prepare_cell_step(
            &p.definition, &j2, &CellRoleEncoderV1(&adapter), step(i, "pending", 30, false), 30,
        ));
        let _inferred = checked(infer_cell(s, &mut j2, &mut m, 31));
        drop(j2);
        let j2 = checked(connect(&f2, vec![p.clone()]));
        assert!(checked(j2.pending_inference(&p.scope)).is_some());
        assert!(preview(&j2, &p, i, &prior, &prior.bytes, false).is_err());
    }
}
