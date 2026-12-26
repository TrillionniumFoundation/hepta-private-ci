//! Offline public prefix example. No feature, proposal, or receipt authorizes an effect.
//! Configuration and logical resource values follow the pinned crates' own test fixtures.
#![forbid(unsafe_code)]

use codex_hepta_infer_core::durable_control::{
    Assignment, DurableInferenceControl, InferenceRequest, RequestState, Reservation,
    TerminalObservation,
};
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, neuron_feature_request_digest_v1,
    verify_neuron_feature_receipt_v1,
};
use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, Digest32, Generation, StableId};
use serde::{Deserialize, Serialize, de::DeserializeOwned};
use std::{
    error::Error,
    fs::{File, OpenOptions},
    io::{self, BufRead, Write},
    time::Instant,
};

type R<T> = Result<T, Box<dyn Error>>;
const Q: i64 = 1 << 24;
const MAX: usize = 4096;
const DIM: usize = 64;
const MASK: &str = "binary-readout";

fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn id(s: &str) -> StableId {
    match StableId::new(s) {
        Ok(value) => value,
        Err(e) => panic!("invalid local identifier {e}"),
    }
}
fn get<T: DeserializeOwned>(lines: &mut impl Iterator<Item = io::Result<String>>) -> R<T> {
    let line = lines.next().ok_or("missing frame")??;
    if line.len() > 256 * 1024 {
        return Err("frame too long".into());
    }
    Ok(serde_json::from_str(&line)?)
}
fn send(value: &impl Serialize) -> R<()> {
    let mut out = io::stdout().lock();
    serde_json::to_writer(&mut out, value)?;
    writeln!(out)?;
    out.flush()?;
    Ok(())
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Session {
    domain: String,
    round: u64,
    generation: u64,
    prior: String,
    w: Vec<i64>,
    n: usize,
}
impl Session {
    fn cell(&self) -> StableId {
        id(&self.domain)
    }
    fn scope(&self) -> CellScopeV1 {
        CellScopeV1 {
            agent_id: id("public-shadow"),
            cell_id: self.cell(),
            run_id: id(&format!("window:{}", self.round)),
            principal_digest: d("public-fixture"),
        }
    }
    fn frontier(&self) -> Digest32 {
        d(&format!("{}:{}:{}", self.domain, self.round, self.prior))
    }
    fn input(&self, def: &CellDefinitionV1, i: usize, x: u64) -> CellStepInputV1 {
        let t = 1_000_000 * (i as u64 + 1);
        CellStepInputV1 {
            operation_id: id(&format!("prefix:{i}")),
            scope: self.scope(),
            source_frontier: self.frontier(),
            objective_digest: d("first-tool-vs-reply"),
            ndu_snapshot_digest: d("public-fixture-state"),
            monotonic_micros: t,
            deadline_micros: t + 500_000,
            observation: x.to_le_bytes().to_vec(),
            candidates: def
                .candidates
                .iter()
                .map(|c| CellCandidateMaskV1 {
                    candidate_id: c.candidate_id.clone(),
                    allowed: true,
                })
                .collect(),
        }
    }
    fn head(&self, values: &[i64], gen_no: u64) -> R<CellHeadV1> {
        let g = Generation::new(gen_no)?;
        if values.len() != DIM + 1 || values.iter().any(|&v| !(-Q..=Q).contains(&v)) {
            return Err("weights".into());
        }
        let mut w: Vec<i64> = values[..DIM].iter().map(|w| -w).collect();
        w.extend_from_slice(&values[..DIM]);
        w.resize(DIM * 4, 0);
        let b = vec![Q - values[DIM], Q + values[DIM], 0, 0];
        let encoder = d("public-prefix-first64-little-endian");
        let digest = canonical_cell_head_digest_v1(&self.cell(), g, encoder, DIM, 2, &w, &b, 0);
        Ok(CellHeadV1::new(
            self.cell(),
            g,
            encoder,
            digest,
            DIM,
            2,
            w,
            b,
            0,
        )?)
    }
    fn parts(&self, def: &CellDefinitionV1) -> Vec<CellJournalPartitionV1> {
        vec![CellJournalPartitionV1 {
            scope: self.scope(),
            definition: def.clone(),
            source_frontier: self.frontier(),
            writer_epoch: 1,
        }]
    }
    fn witness(&self, init: bool) -> R<FileAnchorWitnessStore> {
        Ok(FileAnchorWitnessStore::open(
            local("witness", init)?,
            JournalScope {
                scope_digest: self.scope().digest(),
                objective_digest: d("public-shadow-journal"),
            },
            Generation::new(self.generation)?,
            MAX,
        )?)
    }
}
fn local(name: &str, init: bool) -> io::Result<File> {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(init)
        .open(name)
}

fn definition(head: &CellHeadV1) -> R<CellDefinitionV1> {
    let native = SparseConfig {
        model_digest: head.head_digest(),
        normalization_digest: d("normalizer"),
        generation: head.generation(),
        width: 5,
        top_k: 1,
        temporal_decay_q24: 0,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: 0,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("config"),
        generation: native.generation,
        model_id: id("model"),
        model_manifest_digest: d(&format!("manifest:{}", head.head_digest())),
        encoder_digest: head.encoder_digest(),
        head_digest: native.model_digest,
        weights_digest: head.head_digest(),
        tokenizer_digest: d("tokenizer"),
        preprocessor_digest: d("preprocessor"),
        quantization_digest: d("quantization"),
        runtime_digest: d("runtime"),
        device_digest: d("device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: native.digest()?,
        input_feature_dimension: DIM,
        state_width: 5,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("calibration"),
            ood_artifact_digest: d("ood"),
            generation: native.generation,
            valid_from_sequence: 1,
            expires_after_sequence: 1024,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 1000,
            maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1000,
            p99_latency_micros: 2000,
            transient_allocation_bytes: 16384,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    Ok(CellDefinitionV1 {
        cell_id: head.cell_id().clone(),
        bundle_digest: d(&format!("bundle:{}", head.head_digest())),
        state_schema_digest: d("schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("reply"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("tool"),
                activation_index: 1,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 4,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 8,
        max_queue_age_micros: 1000,
        max_resident_bytes: 16384,
    })
}

struct PassThrough(usize);

impl SharedEncoderDriver for PassThrough {
    fn encode(
        &mut self,
        req: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.0 += 1;
        Ok(SharedEncoderOutputV1 {
            request_id: req.request_id.clone(),
            generation: req.generation,
            encoder_digest: req.encoder_digest,
            input_digest: req.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&req.input_features_q24),
            feature_vector_q24: req.input_features_q24.clone(),
        })
    }
}

struct Bits;
impl CellInputEncoderV1 for Bits {
    fn encode(
        &self,
        r: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let x = u64::from_le_bytes(
            r.observation
                .try_into()
                .map_err(|_| CellExecutionError::InvalidInput)?,
        );
        Ok(CellEncodedInputV1 {
            encoder_digest: r.encoder_digest,
            feature_vector_q24: (0..DIM).map(|j| ((x >> j) & 1) as i64 * Q).collect(),
            consumed_bytes: 8,
            truncated_bytes: 0,
        })
    }
}
struct Worker {
    log: DurableInferenceControl,
    head: CellHeadV1,
    calls: usize,
    reads: usize,
}
impl Worker {
    fn run(&mut self, r: &NeuronFeatureRequestV1) -> R<NeuronFeatureReceiptV1> {
        let h = &self.head;
        if r.generation != h.generation()
            || r.encoder_digest != h.encoder_digest()
            || r.head_digest != h.head_digest()
            || r.weights_digest != h.head_digest()
            || r.expected_output_width != 5
        {
            return Err("head binding".into());
        }
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: r.model_id.clone(),
            model_manifest_digest: d(&format!("manifest:{}", h.head_digest())),
            weights_digest: h.head_digest(),
            tokenizer_digest: d("tokenizer"),
            preprocessor_digest: d("preprocessor"),
            quantization_digest: d("quantization"),
            runtime_digest: d("runtime"),
            device_digest: d("device"),
        };
        let key = r.request_id.as_str();
        let payload = neuron_feature_request_digest_v1(r)?.to_string();
        let model = runtime.model_manifest_digest.to_string();
        let reservation = format!("hold:{key}");
        let gen_no = r.generation.get();
        let s = self.log.submit(
            10,
            InferenceRequest {
                request_id: key.to_owned(),
                principal_id: "fixture".into(),
                model_digest: model.clone(),
                payload_digest: payload.clone(),
                maximum_tokens: 1,
                deadline_ms: 500,
                semantic_digest: r.input_digest.to_string(),
            },
        )?;
        if s.idempotent {
            return Err("redispatch refused".into());
        }
        let b = self.log.reserve(
            10,
            key,
            s.revision,
            Reservation {
                reservation_id: reservation.clone(),
                quota_units: 1,
                maximum_tokens: 1,
                authority_epoch: 1,
                valid_until_ms: 500,
            },
        )?;
        let a = self.log.assign(
            key,
            b.revision,
            Assignment {
                worker_id: "shadow".into(),
                worker_generation: gen_no,
                assignment_digest: d(&format!("shadow:{payload}")).to_string(),
            },
        )?;
        self.log
            .begin_neuron_feature(10, r.clone(), runtime.clone())?;
        self.calls += 1;
        let mut encoder =
            SharedEncoderOwnerV1::new(h.encoder_digest(), r.generation, PassThrough(0))?;
        let req = SharedEncoderRequestV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: h.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&r.feature_vector_q24),
            input_features_q24: r.feature_vector_q24.clone(),
        };
        let features = encoder.encode_for_cells(&req, std::slice::from_ref(h.cell_id()))?;
        let out = h.evaluate(&features)?;
        assert!(!out.abstain && out.value_q24 == 0 && out.uncertainty_q24 == 0);
        let mut drive = out.action_logits_q24.to_vec();
        drive.resize(5, 0);
        // Simulated resource envelope and clock. Timing of the whole run is measured outside.
        let obs = NeuronFeatureObservationV1 {
            encoder_digest: r.encoder_digest,
            head_digest: r.head_digest,
            drive_q24: drive,
            prediction_q24: vec![0; 5],
            observed_memory_bytes: 4096,
            transient_allocation_bytes: 4096,
            queue_age_micros: 3,
            latency_micros: 20,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        };
        let receipt = self
            .log
            .record_neuron_feature_observation(r, runtime, obs)?;
        verify_neuron_feature_receipt_v1(r, &receipt)?;
        let end = self.log.settle(
            key,
            a.revision,
            receipt.receipt_digest.to_string(),
            TerminalObservation {
                request_id: key.to_owned(),
                reservation_id: reservation,
                worker_id: "shadow".into(),
                worker_generation: gen_no,
                model_digest: model,
                payload_digest: payload,
                terminal_observed: true,
                terminal_status: Some(RequestState::Completed),
                output_digest: Some(receipt.output_digest.to_string()),
                consumed_tokens: 0,
                usage_units: 1,
            },
        )?;
        assert!(end.terminal_observed && !end.idempotent && end.state == RequestState::Completed);
        Ok(receipt)
    }
}
impl NeuronInferenceControlPort for Worker {
    fn execute_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.run(r).map_err(|e| {
            eprintln!("fixture control {e}");
            NeuronModelError::Indeterminate
        })
    }
}
impl CellInferenceReadbackPortV1 for Worker {
    fn read_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.reads += 1;
        let row = self
            .log
            .get(r.request_id.as_str())
            .ok_or(NeuronModelError::Unavailable)?;
        let original = self
            .log
            .neuron_feature_record(r)
            .map_err(|_| NeuronModelError::Rejected)?
            .ok_or(NeuronModelError::Unavailable)?;
        let Some(receipt) = original.receipt.as_ref() else {
            return Ok(None);
        };
        if row.state != RequestState::Completed
            || row.usage_units != 1
            || row.terminal_observation_digest != Some(receipt.receipt_digest.to_string())
            || verify_neuron_feature_receipt_v1(r, receipt).is_err()
        {
            return Err(NeuronModelError::Rejected);
        }
        Ok(Some(receipt.clone()))
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Counts {
    n: i64,
    y: i64,
    x: Vec<i64>,
    xy: Vec<i64>,
}
impl Counts {
    fn solve(&self) -> Result<Vec<i64>, CellExecutionError> {
        let (n, y) = (self.n, self.y);
        if !(0..=65535).contains(&n)
            || !(0..=n).contains(&y)
            || self.x.len() != DIM
            || self.xy.len() != DIM
            || self.x[0] != n
            || self.xy[0] != y
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut w = Vec::with_capacity(DIM + 1);
        let mut intercept = 0;
        for (&x, &c) in self.x.iter().zip(&self.xy) {
            if !(0..=n).contains(&x) || !(0..=x.min(y)).contains(&c) || x - c > n - y {
                return Err(CellExecutionError::InvalidInput);
            }
            let v = Q * (n * c - x * y) / (DIM as i64 * (n + 8) * (n + 8));
            intercept -= x * v;
            w.push(v);
        }
        w.push(intercept / n.max(1));
        Ok(w)
    }
}
struct Learner<'a> {
    session: &'a Session,
    counts: Counts,
    next: Vec<i64>,
    invoked: usize,
}
impl CellUpdatePortV1 for Learner<'_> {
    fn propose(
        &mut self,
        r: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        self.invoked += 1;
        let start = Instant::now();
        let payload =
            serde_json::to_vec(&self.counts).map_err(|_| CellExecutionError::InvalidInput)?;
        if payload.len() as u64 != r.dataset_bytes
            || Digest32::of_bytes(&payload) != r.dataset_digest
            || r.credit_profile_digest != d("success-and-host-grant-v1")
            || r.trainable_parameters != [id(MASK)]
        {
            return Err(CellExecutionError::InvalidInput);
        }
        self.next = self.counts.solve()?;
        if self.session.w == self.next {
            return Ok(CellUpdateOutcomeV1::NoUpdate);
        }
        let candidate = self
            .session
            .head(&self.next, r.candidate_generation.get())
            .map_err(|_| CellExecutionError::InvalidInput)?;
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(
            CellUpdateCandidateV1 {
                proposal_id: r.proposal_id.clone(),
                base_bundle_digest: r.base_bundle_digest,
                dataset_digest: r.dataset_digest,
                credit_profile_digest: r.credit_profile_digest,
                trainable_mask_digest: r.trainable_mask_digest,
                candidate_generation: r.candidate_generation,
                candidate_artifact_digest: candidate.head_digest(),
                changed_parameters: vec![id(MASK)],
                executed_steps: 1,
                elapsed_micros: start.elapsed().as_micros() as u64,
                // Declared logical workspace for the small count projection, not a process RSS claim.
                peak_working_bytes: 65536,
                authority: AuthorityPosture::DENY_ALL,
            },
        )))
    }
}
type Log = CellOwnerJournalV1<FileAnchorWitnessStore>;

fn update(session: &Session, def: &CellDefinitionV1, mut log: Log, counts: Counts) -> R<()> {
    let mut learner = Learner {
        session,
        counts,
        next: Vec::new(),
        invoked: 0,
    };
    let data = serde_json::to_vec(&learner.counts)?;
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    mask.extend_from_slice(&(MASK.len() as u32).to_be_bytes());
    mask.extend_from_slice(MASK.as_bytes());
    let current = log.snapshot(&session.scope())?;
    let mut r = CellUpdateRequestV1 {
        proposal_id: id(&format!("update:{}", session.round)),
        scope: session.scope(),
        base_bundle_digest: def.bundle_digest,
        source_frontier: current.source_frontier,
        dataset_digest: Digest32::of_bytes(&data),
        dataset_bytes: data.len() as u64,
        credit_profile_digest: d("success-and-host-grant-v1"),
        trainable_mask_digest: Digest32::of_bytes(&mask),
        trainable_parameters: vec![id(MASK)],
        from_generation: def.runtime.generation,
        candidate_generation: Generation::new(session.generation + 1)?,
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: 4096,
            maximum_steps: 1,
            maximum_elapsed_micros: 1_000_000,
            maximum_working_bytes: 65536,
        },
    };
    let mut bad = r.clone();
    bad.trainable_parameters[0] = id("encoder");
    assert_eq!(
        propose_cell_update(def, &log, &mut learner, &bad),
        Err(CellExecutionError::InvalidInput)
    );
    bad = r.clone();
    bad.budget.maximum_dataset_bytes = r.dataset_bytes - 1;
    assert_eq!(
        propose_cell_update(def, &log, &mut learner, &bad),
        Err(CellExecutionError::InvalidInput)
    );
    let replacement = d(&format!(
        "reset:{}:{}",
        current.source_frontier, r.dataset_digest
    ));
    assert_eq!(
        log.reset_at_frontier(&session.scope(), replacement, 1),
        Err(CellExecutionError::CommitConflict)
    );
    log.reset_at_frontier(&session.scope(), replacement, 2)?;
    let clean = log.snapshot(&session.scope())?;
    assert!(
        clean.checkpoint.is_none()
            && clean.writer_epoch == 2
            && clean.source_frontier == replacement
    );
    assert_eq!(
        propose_cell_update(def, &log, &mut learner, &r),
        Err(CellExecutionError::StaleSource)
    );
    assert_eq!(learner.invoked, 0);
    r.source_frontier = replacement;
    let (gen_no, artifact) = match propose_cell_update(def, &log, &mut learner, &r)? {
        CellUpdateOutcomeV1::NoUpdate => (session.generation, def.runtime.head_digest),
        CellUpdateOutcomeV1::Candidate(c) => {
            assert!(!c.authority.grants_any());
            (c.candidate_generation.get(), c.candidate_artifact_digest)
        }
    };
    assert_eq!(learner.invoked, 1);
    assert_eq!(log.snapshot(&session.scope())?, clean);
    drop(log);
    let check = CellOwnerJournalReadbackV1::open(
        File::open("journal")?,
        session.witness(false)?,
        session.parts(def),
        MAX,
    )?;
    assert_eq!(check.snapshot(&session.scope())?, clean);
    send(&(
        gen_no,
        artifact.to_string(),
        learner.next,
        r.dataset_digest.to_string(),
    ))
}

fn inspect(
    s: &Session,
    def: &CellDefinitionV1,
    lines: &mut impl Iterator<Item = io::Result<String>>,
) -> R<()> {
    let reader = CellOwnerJournalReadbackV1::open(
        File::open("journal")?,
        s.witness(false)?,
        s.parts(def),
        MAX,
    )?;
    let snapshot = reader.snapshot(&s.scope())?;
    assert!(reader.pending_inference(&s.scope())?.is_none());
    assert_eq!(snapshot.writer_epoch, 1);
    let mut last = Digest32::ZERO;
    for i in 0..s.n {
        let (label, score, semantic, after): (u8, i64, String, String) = get(lines)?;
        let row = reader
            .lookup(&s.scope(), &id(&format!("prefix:{i}")), semantic.parse()?)?
            .ok_or("readback missing")?;
        assert!(!row.authority.grants_any());
        assert_eq!(row.checkpoint_before, last);
        assert_eq!(row.checkpoint_after.to_string(), after);
        assert_eq!(
            row.selected_candidate.as_str(),
            if label == 0 { "reply" } else { "tool" }
        );
        assert_eq!(
            row.representation.drive_q24,
            [Q - score, Q + score, 0, 0, 0]
        );
        last = row.checkpoint_after;
    }
    assert_eq!(
        snapshot.checkpoint.as_ref().ok_or("checkpoint")?.digest(),
        last
    );
    drop(reader);
    let owner = Log::open(
        local("journal", false)?,
        s.witness(false)?,
        s.parts(def),
        MAX,
    )?;
    assert_eq!(owner.snapshot(&s.scope())?, snapshot);
    send(&("ready", s.n, def.runtime.head_digest.to_string()))?;
    update(s, def, owner, get(lines)?)
}

fn main() -> R<()> {
    let arg = std::env::args().nth(1).ok_or("mode")?;
    let mut lines = io::stdin().lock().lines();
    let s: Session = get(&mut lines)?;
    if !matches!(s.domain.as_str(), "retail" | "airline")
        || !(1..=1024).contains(&s.n)
        || s.round > 1000
        || s.generation > 1002
    {
        return Err("session".into());
    }
    let _: Digest32 = s.prior.parse()?;
    let head = s.head(&s.w, s.generation)?;
    let def = definition(&head)?;
    if arg == "inspect" {
        return inspect(&s, &def, &mut lines);
    }
    let init = arg == "cut";
    if !init && arg != "resume" {
        return Err("mode".into());
    }
    if std::path::Path::new("control").exists() == init {
        return Err("control presence".into());
    }
    let mut owner = Log::open(
        local("journal", init)?,
        s.witness(init)?,
        s.parts(&def),
        MAX,
    )?;
    let mut worker = Worker {
        log: DurableInferenceControl::open("control", MAX)?,
        head,
        calls: 0,
        reads: 0,
    };
    if init {
        let input = s.input(&def, 0, get(&mut lines)?);
        let now = input.monotonic_micros;
        let ready = prepare_cell_step(&def, &owner, &Bits, input, now)?;
        let mut t = now;
        let _inferred = infer_cell_with_clock(ready, &mut owner, &mut worker, || {
            t += 1;
            t
        })?;
        assert!(owner.pending_inference(&s.scope())?.is_some());
        assert_eq!(
            owner.reset_at_frontier(&s.scope(), d("hold"), 2),
            Err(CellExecutionError::InferencePending)
        );
        send(&(
            "pending",
            worker.calls,
            worker.reads,
            def.runtime.head_digest.to_string(),
        ))?;
        // Test process termination after durable control and queue age, before decision.
        std::process::exit(73);
    }
    for i in 0..s.n {
        let input = s.input(&def, i, get(&mut lines)?);
        let now = input.monotonic_micros;
        let inferred = if i == 0 {
            let mut changed = input.clone();
            changed.observation[0] ^= 2;
            assert!(matches!(
                recover_cell_inference(&def, &owner, &Bits, changed, &mut worker, now + 3),
                Err(CellExecutionError::OperationConflict)
            ));
            assert_eq!(worker.reads, 0);
            assert!(matches!(
                prepare_cell_step(&def, &owner, &Bits, input.clone(), now + 3),
                Err(CellExecutionError::InferencePending)
            ));
            recover_cell_inference(&def, &owner, &Bits, input.clone(), &mut worker, now + 4)?
        } else {
            let ready = prepare_cell_step(&def, &owner, &Bits, input.clone(), now)?;
            let mut t = now;
            infer_cell_with_clock(ready, &mut owner, &mut worker, || {
                t += 1;
                t
            })?
        };
        let decision = decide_cell(inferred, now + 30)?;
        let receipt = commit_cell_step(&mut owner, decision, now + 31)?;
        let CellStepEntryV1::Replayed(retried) =
            enter_cell_step(&def, &owner, &Bits, input, now + 32)?
        else {
            return Err("replay".into());
        };
        assert_eq!(*retried, receipt);
        assert!(!receipt.authority.grants_any() && !receipt.deadline_exceeded);
        assert_eq!(receipt.cost.queue_age_micros, 4);
        let y = match receipt.selected_candidate.as_str() {
            "reply" => 0,
            "tool" => 1,
            _ => return Err("abstention".into()),
        };
        send(&(
            y,
            receipt.representation.drive_q24[1] - Q,
            receipt.semantic_request_digest.to_string(),
            receipt.checkpoint_after.to_string(),
        ))?;
    }
    send(&(
        "resumed",
        worker.calls,
        worker.reads,
        owner.snapshot(&s.scope())?.revision,
    ))?;
    Ok(())
}
