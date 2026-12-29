//! Two fresh weighted synthetic owners. The second process reimports the
//! external, independently pinned bundle, reopens the halted owner and resumes.
//! The read-only aggregate is never an instruction, commitment or authorization.
use crate::cell_test_support::{checked, d, definition, id, input, scope};
use crate::temporal_trace_anchored::{AnchoredCheckpoint, AnchoredTraceConfig};
use crate::*;
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, build_neuron_feature_receipt_v1,
};
use codex_hepta_types::{AuthorityPosture, Digest32, Generation};
use std::cell::Cell;
use std::fs::{self, OpenOptions};
use std::path::Path;

const Q: i64 = 1 << 24;
const WIDTH: usize = 256;
const BYTES: usize = 317 + 26 * WIDTH;
const TIMES: [u64; 4] = [10, 20, 39, 65];
const OPS: [&str; 4] = ["first", "second", "third", "fourth"];
type Spec = CellDefinitionV1<AnchoredTraceConfig>;
type Owner = CellOwnerJournalV1<FileAnchorWitnessStore, AnchoredTraceConfig>;
type Query = CellHistoricalCheckpointQueryV1;
type Record = CellWitnessedCheckpointV1<AnchoredTraceConfig>;

const UNITS: i128 = 1 << 48;
const N: usize = 151;

fn load_spec(dir: &Path) -> (Spec, Vec<i128>) {
    let block = checked(fs::read(dir.join("bundle433.bin")));
    let pin = checked(fs::read(dir.join("expected.pin")));
    let digest = Digest32::from_array(checked(pin.try_into()));
    assert_eq!(block.len(), 896 + 171);
    let (cfg, weights) = checked(crate::weight_reader::read_bundle(
        &block[..896], &block[896..], digest,
    ));
    assert_eq!(weights.len(), N);
    assert_eq!(weights.iter().sum::<i128>(), UNITS);
    assert!(weights.iter().all(|&x| x > 0));
    let base = definition();
    assert_eq!(checked(cfg.digest()), digest);
    assert_eq!(cfg.model_digest, base.native.model_digest);
    assert_eq!(cfg.normalization_digest, base.native.normalization_digest);
    assert_ne!(cfg.weights_digest, base.runtime.weights_digest);
    assert_eq!(cfg.generation, base.native.generation);
    assert_eq!(cfg.rates_q102.len(), WIDTH);
    assert!(cfg.rates_q102[..151].iter().all(|&r| r > 0));
    assert!(cfg.rates_q102[151..].iter().all(|&r| r == 0));
    assert_eq!(checked(cfg.encoded_len()), BYTES);
    let mut runtime = base.runtime;
    assert_eq!(runtime.resource_envelope.checkpoint_bytes, 8192);
    runtime.config_id = id("weighted433");
    runtime.model_manifest_digest = d("weighted433-manifest");
    runtime.weights_digest = cfg.weights_digest;
    runtime.native_config_digest = digest;
    runtime.state_width = WIDTH;
    let spec = CellDefinitionV1 {
        cell_id: base.cell_id,
        bundle_digest: Digest32::of_bytes(&block),
        state_schema_digest: d("weighted433-anchored"),
        runtime,
        native: cfg,
        candidates: base.candidates,
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    };
    (spec, weights)
}

fn open(dir: &Path, spec: &Spec, fresh: bool) -> Owner {
    if fresh {
        checked(fs::create_dir(dir));
    }
    let file = |name: &str| {
        checked(OpenOptions::new().read(true).write(true).create_new(fresh).open(dir.join(name)))
    };
    let witness = checked(FileAnchorWitnessStore::open(
        file("witness"),
        JournalScope { scope_digest: d("weighted433-owner"), objective_digest: d("weighted433-objective") },
        checked(Generation::new(1)),
        64,
    ));
    checked(CellOwnerJournalV1::open(
        file("journal"),
        witness,
        vec![CellJournalPartitionV1 {
            scope: scope("run433"),
            definition: spec.clone(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        64,
    ))
}

fn images(dir: &Path) -> [Vec<u8>; 2] {
    [checked(fs::read(dir.join("journal"))), checked(fs::read(dir.join("witness")))]
}

fn drive(i: usize) -> Vec<i64> {
    let mut v = vec![0; WIDTH];
    v[..28].fill(Q);
    v[1] = Q / 2;
    v[4] = 0;
    if i > 0 {
        for (j, x) in v.iter_mut().enumerate().take(N).skip(40) {
            *x = if i == 2 && (90..131).contains(&j) { Q } else { -Q };
        }
    }
    v
}

struct Encoder(Cell<usize>);

impl CellInputEncoderV1<AnchoredTraceConfig> for Encoder {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, AnchoredTraceConfig>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let n = query.checkpoint.map_or(0, |c| c.sequence());
        self.0.set(self.0.get() + 1);
        Ok(CellEncodedInputV1 {
            encoder_digest: query.encoder_digest,
            feature_vector_q24: vec![Q, (n as i64) * Q],
            consumed_bytes: query.observation.len(),
            truncated_bytes: 0,
        })
    }
}

struct Model {
    start: usize,
    calls: usize,
}

impl NeuronInferenceControlPort for Model {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let i = self.start + self.calls;
        assert_eq!(request.expected_output_width, WIDTH);
        assert_eq!(request.feature_vector_q24, vec![Q, (i as i64) * Q]);
        let v = drive(i);
        self.calls += 1;
        build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: d("weighted433-manifest"),
                weights_digest: request.weights_digest,
                tokenizer_digest: d("tokenizer"),
                preprocessor_digest: d("preprocessor"),
                quantization_digest: d("quantization"),
                runtime_digest: d("runtime"),
                device_digest: d("device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                prediction_q24: v.clone(),
                drive_q24: v,
                queue_age_micros: 3,
                latency_micros: 20,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        ).map_err(|_| NeuronModelError::Rejected)
    }
}

fn commit(spec: &Spec, owner: &mut Owner, encoder: &Encoder, model: &mut Model, i: usize) -> Record {
    let now = TIMES[i];
    let mut frame = input("run433");
    frame.monotonic_micros = now;
    frame.operation_id = id(OPS[i]);
    let prepared = checked(prepare_cell_step(spec, owner, encoder, frame, now));
    let inferred = checked(infer_cell(prepared, owner, model, now + 1));
    let proposal = checked(decide_cell(inferred, now + 2));
    let receipt = checked(commit_cell_step(owner, proposal, now + 3));
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(receipt.cost.checkpoint_bytes, BYTES as u64);
    assert_eq!(receipt.representation.drive_q24, drive(i));
    let record = checked(owner.witnessed_checkpoint(
        &receipt.scope, &receipt.operation_id, receipt.semantic_request_digest,
    ));
    assert_eq!(record.receipt, receipt);
    record
}

fn key(record: &Record) -> Query {
    Query {
        commit_frame_anchor: record.shared_frame_anchor,
        scope: record.receipt.scope.clone(),
        operation_id: record.receipt.operation_id.clone(),
        semantic_request_digest: record.receipt.semantic_request_digest,
    }
}

fn save_lookup(path: &Path, q: &Query) {
    let mut bytes = q.commit_frame_anchor.sequence.to_be_bytes().to_vec();
    bytes.extend_from_slice(q.commit_frame_anchor.checkpoint_digest.as_array());
    bytes.extend_from_slice(q.semantic_request_digest.as_array());
    assert_eq!(bytes.len(), 72);
    checked(fs::write(path, bytes));
}

fn load_lookup(path: &Path, i: usize) -> Query {
    let bytes = checked(fs::read(path));
    assert_eq!(bytes.len(), 72);
    Query {
        commit_frame_anchor: JournalAnchor {
            sequence: u64::from_be_bytes(checked(bytes[..8].try_into())),
            checkpoint_digest: Digest32::from_array(checked(bytes[8..40].try_into())),
        },
        scope: scope("run433"),
        operation_id: id(OPS[i]),
        semantic_request_digest: Digest32::from_array(checked(bytes[40..].try_into())),
    }
}

fn nearest(n: i128, shift: u32) -> i128 {
    let den = 1_i128 << shift;
    let (floor, rem) = (n.div_euclid(den), n.rem_euclid(den));
    floor + i128::from(rem > den - rem || (rem == den - rem && floor % 2 != 0))
}

fn aggregate(weights: &[i128], values: &[i128]) -> [i128; 6] {
    assert_eq!(weights.len(), N);
    assert_eq!(values.len(), WIDTH);
    let dot = |shift| {
        let mut acc = 0_i128;
        for (&w, &x) in weights.iter().zip(values) {
            let product = checked(w.checked_mul(nearest(x, shift)).ok_or("Q48 product"));
            acc = checked(acc.checked_add(product).ok_or("weighted sum"));
            assert!(acc.unsigned_abs() <= 1_u128 << 123);
        }
        acc
    };
    let exact = dot(0);
    [
        exact,
        nearest(exact, 48),
        nearest(exact, 59),
        nearest(exact, 96),
        nearest(dot(11), 48),
        nearest(dot(48), 48),
    ]
}

fn emit(path: &Path, spec: &Spec, weights: &[i128], s: &AnchoredCheckpoint, i: usize) {
    assert_eq!(s.sequence(), i as u64 + 1);
    assert_eq!(s.monotonic_micros(), TIMES[i]);
    assert_eq!(s.encoded().len(), BYTES);
    let check = checked(spec.native.restore(s.encoded(), s.digest()));
    assert_eq!(s, &check);
    let hidden = checked(spec.native.scaled(s));
    let out = checked(spec.native.trace_q24(s));
    assert_eq!(hidden.len(), WIDTH);
    assert_eq!(out.len(), WIDTH);
    if i > 0 {
        assert!(hidden.iter().zip(&out).any(|(&x, &y)| x != 0 && y == 0));
        assert!(out[40..151].iter().any(|&x| x < 0));
        assert!(hidden[151..].iter().all(|&x| x == 0));
    }
    let projection = aggregate(weights, &hidden);
    assert_eq!(projection[0].signum(), if i % 2 == 0 { 1 } else { -1 });
    assert_eq!(projection[2].signum(), projection[0].signum());
    let mut bytes = s.encoded().to_vec();
    for value in hidden {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    for value in out {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    for value in projection {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    assert_eq!(bytes.len(), BYTES + 6144 + 96);
    checked(fs::write(path, bytes));
}

fn previous(dir: &Path, spec: &Spec, weights: &[i128], owner: &mut Owner, queries: &[Query], stage: &str) {
    let before = images(dir);
    let live = checked(owner.snapshot(&scope("run433")));
    let reverse: Vec<_> = queries.iter().rev().cloned().collect();
    let observed = checked(owner.witnessed_history(&reverse));
    assert_eq!(observed.checkpoints.len(), queries.len());
    assert_eq!(observed.observed_current_head, reverse[0].commit_frame_anchor);
    assert_eq!(observed.checkpoints[0].partition_snapshot, live);
    for (i, item) in observed.checkpoints.iter().rev().enumerate() {
        assert_eq!(item.commit_frame_anchor, queries[i].commit_frame_anchor);
        assert_eq!(item.receipt.operation_id, queries[i].operation_id);
        assert_eq!(item.receipt.semantic_request_digest, queries[i].semantic_request_digest);
        assert_eq!(item.receipt.representation.drive_q24, drive(i));
        let s = checked(item.partition_snapshot.checkpoint.as_ref().ok_or("typed state"));
        assert_eq!(s.digest(), item.receipt.checkpoint_after);
        assert_eq!(item.receipt.authority, AuthorityPosture::DENY_ALL);
        emit(&dir.join(format!("{stage}-{i}")), spec, weights, s, i);
    }
    assert_eq!(checked(owner.snapshot(&scope("run433"))), live);
    assert_eq!(images(dir), before);
}

#[test]
fn hot_cold_weighted() {
    let root = std::env::temp_dir().join("owner433");
    let (spec, weights) = load_spec(&root);
    let control = root.join("control");
    let stopped = root.join("stopped");
    let encoder = Encoder(Cell::new(0));
    if !stopped.exists() {
        let mut full = open(&control, &spec, true);
        let mut part = open(&stopped, &spec, true);
        let mut control_model = Model { start: 0, calls: 0 };
        let mut part_model = Model { start: 0, calls: 0 };
        for i in 0..4 {
            let r = commit(&spec, &mut full, &encoder, &mut control_model, i);
            emit(&control.join(format!("state-{i}")), &spec, &weights,
                 checked(r.partition_snapshot.checkpoint.as_ref().ok_or("reference")), i);
            if i < 2 {
                let recorded = commit(&spec, &mut part, &encoder, &mut part_model, i);
                assert_eq!(recorded, r);
                save_lookup(&stopped.join(format!("query-{i}")), &key(&recorded));
                assert_eq!(images(&control), images(&stopped));
            }
        }
        assert_eq!((control_model.calls,part_model.calls,encoder.0.get()),(4,2,6));
    } else {
        assert!(!control.exists());
        let before = images(&stopped);
        let mut owner = open(&stopped, &spec, false);
        assert_eq!(images(&stopped), before);
        let mut model = Model { start: 2, calls: 0 };
        let mut keys: Vec<Query> = (0..2)
            .map(|i| load_lookup(&stopped.join(format!("query-{i}")), i)).collect();
        previous(&stopped, &spec, &weights, &mut owner, &keys, "cold");
        assert_eq!((encoder.0.get(),model.calls),(0,0));
        for i in 2..4 {
            keys.push(key(&commit(&spec, &mut owner, &encoder, &mut model, i)));
        }
        previous(&stopped, &spec, &weights, &mut owner, &keys, "after");
        assert_eq!((encoder.0.get(),model.calls),(2,2));
    }
}
