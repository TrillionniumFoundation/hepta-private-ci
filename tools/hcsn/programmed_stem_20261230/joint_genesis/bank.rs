use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, build_neuron_feature_receipt_v1,
};
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use std::fs::{File, OpenOptions};
use std::io::Read;
use std::time::Instant;

pub const Q: i64 = 1 << 24;
pub const TAU: u64 = 1_000_000;
pub const F: i128 = 1 << 37;
pub const MAX: usize = 512;
pub type Temporal = TemporalTraceConfigV2;
pub type Spec<K = Temporal> = CellJournalPartitionV1<K>;
pub type Journal<K = Temporal> = CellOwnerJournalV1<FileAnchorWitnessStore, K>;
pub fn id(s: &str) -> StableId {
    StableId::new(s.to_owned()).unwrap()
}
pub fn hash(b: &[u8]) -> Digest32 {
    Digest32::of_bytes(b)
}
pub fn tag(s: &str) -> Digest32 {
    hash(s.as_bytes())
}
pub fn generation(n: u64) -> Generation {
    Generation::new(n).unwrap()
}
pub fn file(name: &str, new: bool) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(new)
        .open(name)
        .unwrap()
}
pub fn witness(name: &str, g: u64, new: bool) -> FileAnchorWitnessStore {
    let scope = JournalScope {
        scope_digest: tag(name),
        objective_digest: tag("deadline-readout"),
    };
    FileAnchorWitnessStore::open(
        file(&format!("{name}.anchor"), new),
        scope,
        generation(g),
        MAX,
    )
    .unwrap()
}
pub struct Bank {
    pub cut: Vec<i64>,
    pub limit: Vec<usize>,
    pub weights: Digest32,
    pub head: Digest32,
    pub scale: Digest32,
    pub page: Digest32,
}
impl Bank {
    pub fn read() -> Self {
        let mut page = vec![];
        std::io::stdin().take(71681).read_to_end(&mut page).unwrap();
        assert_eq!(page.len(), 71680);
        assert!(page.iter().all(|&x| x <= 1));
        let page_id = hash(&page);
        assert_eq!(
            page_id.to_string(),
            "018d5b94b365ae728e9582def8473a66d1ff3da140821ab12efb05f9a60f85cf"
        );
        let w = &page[44336..50336];
        let weights = hash(w);
        assert_eq!(
            weights.to_string(),
            "196a6a95bfc000c8a4b97036a5d5a296c3aca3d9a76fe67a18cf4245c67ed0af"
        );
        let cut: Vec<i64> = w[654 * 8..]
            .chunks_exact(24)
            .map(|row| {
                row.iter()
                    .enumerate()
                    .map(|(j, &b)| (b as i64) << (j + 4))
                    .sum()
            })
            .collect();
        let limit: Vec<usize> = cut
            .iter()
            .map(|k| (0..16).find(|l| *k == (3i64 << (22 - l))).unwrap())
            .collect();
        for i in 0..32 {
            assert_eq!(limit[i], (5 * i + 3) % 16);
        }
        for n in 0..16 {
            assert_eq!(limit.iter().filter(|x| **x == n).count(), 2);
        }
        Self {
            cut,
            limit,
            weights,
            page: page_id,
            head: Digest32::of_parts(&[b"q24.pulse.minus.threshold.v1", weights.as_array()]),
            scale: tag("q24.pulse.v1"),
        }
    }
    pub fn drive(&self, map: &[usize], pulse: i64) -> Vec<i64> {
        map.iter()
            .map(|&i| if i >= 32 { 0 } else { pulse - self.cut[i] })
            .collect()
    }
    pub fn expect(&self, index: usize, age: usize) -> i128 {
        if index >= 32 {
            return 0;
        }
        ((Q + 1) as i128 * F >> age) - self.cut[index] as i128 * F
    }
    pub fn pick(&self, map: &[usize], age: usize) -> StableId {
        let mut best = None;
        for &i in map {
            if i < 32
                && age <= self.limit[i]
                && best.is_none_or(|j: usize| self.limit[i] > self.limit[j])
            {
                best = Some(i)
            }
        }
        best.map_or_else(|| id("abstain"), |i| id(&format!("slot-{i}")))
    }
    pub fn mapping(&self, name: &str) -> Vec<usize> {
        let (lo, hi, sentinels): (usize, usize, Vec<_>) = match name {
            "short" => (0, 8, vec![32, 33]),
            "long" => (8, 16, vec![34, 35]),
            "urgent" => (0, 4, vec![32]),
            "middle" => (4, 8, vec![33]),
            _ => (0, 16, vec![32, 33, 34, 35]),
        };
        let mut map: Vec<_> = (0..32)
            .filter(|&i| (lo..hi).contains(&self.limit[i]))
            .collect();
        map.extend(sentinels);
        map
    }
    pub fn spec(&self, name: &str, g: u64) -> Spec {
        let map = self.mapping(name);
        let cell = id(name);
        let scope = CellScopeV1 {
            agent_id: id("research"),
            cell_id: cell.clone(),
            run_id: id("isolated"),
            principal_digest: tag("lab"),
        };
        let native = Temporal {
            model_digest: self.head,
            normalization_digest: self.scale,
            generation: generation(g),
            width: map.len(),
            time_constant_micros: TAU,
        };
        let width = map.len();
        let manifest = Digest32::of_parts(&[
            self.page.as_array(),
            self.head.as_array(),
            name.as_bytes(),
            &g.to_le_bytes(),
            &map.iter().map(|v| *v as u8).collect::<Vec<u8>>(),
        ]);
        let runtime = NeuronRuntimeConfigV1 {
            config_id: id(&format!("{name}.config")),
            generation: generation(g),
            model_id: id(&format!("{name}.model")),
            model_manifest_digest: manifest,
            encoder_digest: tag("one-pulse"),
            head_digest: self.head,
            weights_digest: self.weights,
            tokenizer_digest: tag("no-text"),
            preprocessor_digest: self.scale,
            quantization_digest: tag("Q20-to-Q24"),
            runtime_digest: hash(include_bytes!("bank.rs")),
            device_digest: tag("isolated-host-cpu"),
            normalization_digest: self.scale,
            native_config_digest: native.digest().unwrap(),
            input_feature_dimension: 1,
            state_width: width,
            modulator_dimension: 1,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: tag("synthetic.permissive.not.calibrated"),
                ood_artifact_digest: tag("no.field.qualification"),
                generation: generation(g),
                valid_from_sequence: 1,
                expires_after_sequence: 256,
                zero_confidence_error_q24: 16 * Q,
                maximum_in_domain_error_q24: 16 * Q,
                minimum_confidence_ppm: 0,
                maximum_ood_ppm: 1_000_000,
                minimum_active_ppm: 0,
                maximum_active_ppm: 1_000_000,
                maximum_projection_count: 256,
                measured_ece_ppm: 1_000_000,
                maximum_ece_ppm: 1_000_000,
                measured_false_acceptance_ppm: 1_000_000,
                maximum_false_acceptance_ppm: 1_000_000,
            },
            resource_envelope: NeuronResourceEnvelopeV1 {
                p95_latency_micros: 100_000,
                p99_latency_micros: 1_000_000,
                transient_allocation_bytes: 1 << 20,
                checkpoint_bytes: 1 << 20,
                write_amplification_ppm: 4_000_000,
            },
        };
        let mut candidates: Vec<CellCandidateV1> = map
            .iter()
            .enumerate()
            .filter(|&(_, &i)| i < 32)
            .map(|(j, &i)| CellCandidateV1 {
                candidate_id: id(&format!("slot-{i}")),
                activation_index: j,
                kind: CellCandidateKindV1::SlowPath,
            })
            .collect();
        candidates.push(CellCandidateV1 {
            candidate_id: id("abstain"),
            activation_index: width - 1,
            kind: CellCandidateKindV1::Abstain,
        });
        let definition = CellDefinitionV1 {
            cell_id: cell,
            bundle_digest: manifest,
            state_schema_digest: tag("temporal.q61"),
            runtime,
            native,
            candidates,
            max_input_bytes: 8,
            max_queue_age_micros: 1_000_000,
            max_resident_bytes: 1 << 20,
        };
        definition.semantic_digest().unwrap();
        Spec {
            scope,
            definition,
            source_frontier: self.page,
            writer_epoch: 1,
        }
    }
}

struct Encoder;
impl<K: CellKernelV1> CellInputEncoderV1<K> for Encoder {
    fn encode(
        &self,
        r: &CellEncodingRequestV1<'_, K>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let pulse = i64::from_le_bytes(
            r.observation
                .try_into()
                .map_err(|_| CellExecutionError::EncodingMismatch)?,
        );
        if pulse != 0 && pulse != Q + 1 {
            return Err(CellExecutionError::EncodingMismatch);
        }
        Ok(CellEncodedInputV1 {
            feature_vector_q24: vec![pulse],
            encoder_digest: r.encoder_digest,
            consumed_bytes: 8,
            truncated_bytes: 0,
        })
    }
}
struct Local<'a> {
    bank: &'a Bank,
    cfg: &'a NeuronRuntimeConfigV1,
    map: Vec<usize>,
    calls: usize,
}
impl NeuronInferenceControlPort for Local<'_> {
    fn execute_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let start = Instant::now();
        let cfg = self.cfg;
        if r.generation != cfg.generation
            || r.model_id != cfg.model_id
            || r.encoder_digest != cfg.encoder_digest
            || r.head_digest != self.bank.head
            || r.weights_digest != self.bank.weights
            || r.expected_output_width != self.map.len()
            || r.feature_vector_q24.len() != 1
        {
            return Err(NeuronModelError::Rejected);
        }
        self.calls += 1;
        let drive_q24 = self.bank.drive(&self.map, r.feature_vector_q24[0]);
        let prediction_q24 = vec![0; self.map.len()];
        let transient = 8 * (drive_q24.capacity() + prediction_q24.capacity());
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: cfg.model_id.clone(),
            model_manifest_digest: cfg.model_manifest_digest,
            weights_digest: cfg.weights_digest,
            tokenizer_digest: cfg.tokenizer_digest,
            preprocessor_digest: cfg.preprocessor_digest,
            quantization_digest: cfg.quantization_digest,
            runtime_digest: cfg.runtime_digest,
            device_digest: cfg.device_digest,
        };
        let receipt = build_neuron_feature_receipt_v1(
            r,
            runtime,
            NeuronFeatureObservationV1 {
                encoder_digest: cfg.encoder_digest,
                head_digest: cfg.head_digest,
                drive_q24,
                prediction_q24,
                observed_memory_bytes: (self.bank.cut.len() * 8
                    + self.bank.limit.len() * 8
                    + self.map.len() * 8) as u64,
                transient_allocation_bytes: transient as u64,
                queue_age_micros: 0,
                latency_micros: start.elapsed().as_micros() as u64,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .unwrap();
        assert!(!receipt.authority.grants_any());
        Ok(receipt)
    }
}

pub fn pulse(age: usize) -> i64 {
    if age == 0 { Q + 1 } else { 0 }
}
pub fn input<K: CellKernelV1>(spec: &Spec<K>, age: usize) -> CellStepInputV1 {
    let def = &spec.definition;
    CellStepInputV1 {
        operation_id: id(&format!("{}.age-{age}", spec.scope.cell_id.as_str())),
        scope: spec.scope.clone(),
        source_frontier: spec.source_frontier,
        objective_digest: tag("deadline-readout"),
        ndu_snapshot_digest: tag("frozen"),
        monotonic_micros: (age as u64 + 1) * TAU,
        deadline_micros: (age as u64 + 2) * TAU,
        observation: pulse(age).to_le_bytes().to_vec(),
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
pub fn commit<K: CellKernelV1>(
    bank: &Bank,
    owner: &mut Journal<K>,
    spec: &Spec<K>,
    age: usize,
) -> CellDecisionReceiptV1 {
    let def = &spec.definition;
    let op = input(spec, age);
    let time = op.monotonic_micros;
    // All step times are virtual. This exercise checks state transitions, not a wall-time SLA.
    let clock = || time;
    let mut head = Local {
        bank,
        cfg: &def.runtime,
        map: bank.mapping(def.cell_id.as_str()),
        calls: 0,
    };
    let prepared = prepare_cell_step(def, owner, &Encoder, op.clone(), clock()).unwrap();
    let inferred = infer_cell_with_clock(prepared, owner, &mut head, clock).unwrap();
    let proposal = decide_cell(inferred, clock()).unwrap();
    let receipt = commit_cell_step(owner, proposal, clock()).unwrap();
    assert!(!receipt.authority.grants_any());
    assert!(!receipt.deadline_exceeded);
    assert_eq!(head.calls, 1);
    assert_eq!(
        receipt.representation.drive_q24,
        bank.drive(&head.map, pulse(age))
    );
    assert_eq!(
        receipt.semantic_request_digest,
        canonical_cell_step_request_digest_v1(def, &op).unwrap()
    );
    match enter_cell_step(def, owner, &Encoder, op, clock()).unwrap() {
        CellStepEntryV1::Replayed(v) => assert_eq!(receipt, *v),
        _ => panic!("did not replay"),
    }
    receipt
}
pub fn blocked<K: CellKernelV1>(j: &Journal<K>, spec: &Spec<K>, age: usize) -> CellExecutionError {
    let op = input(spec, age);
    let time = op.monotonic_micros;
    match prepare_cell_step(&spec.definition, j, &Encoder, op, time) {
        Ok(_) => panic!("accepted"),
        Err(e) => e,
    }
}
