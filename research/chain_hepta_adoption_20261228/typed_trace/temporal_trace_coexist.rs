//! Independent typed owners over the same synthetic observations. No conversion
//! or mixed-enum registration is used. Only the historical queries are read-only.

use crate::cell_test_support::{checked, d, definition, id, input, scope};
use crate::temporal_trace_anchored::AnchoredTraceConfig;
use crate::*;
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, build_neuron_feature_receipt_v1,
};
use codex_hepta_types::{AuthorityPosture, Digest32, Generation};
use std::cell::Cell;
use std::fs::{self, OpenOptions};

const Q: i64 = 1 << 24;
const WIDTH: usize = 256;
const V2_BYTES: usize = 248 + 16 * WIDTH;
const RUN_BYTES: usize = 317 + 26 * WIDTH;

fn kernels() -> (TemporalTraceConfigV2, AnchoredTraceConfig) {
    let base = definition();
    let v2 = TemporalTraceConfigV2 {
        model_digest: base.native.model_digest,
        normalization_digest: base.native.normalization_digest,
        generation: base.native.generation,
        width: WIDTH,
        time_constant_micros: 10,
    };
    let run = checked(AnchoredTraceConfig::new(
        v2.model_digest,
        v2.normalization_digest,
        base.runtime.weights_digest,
        v2.generation,
        vec![(1_u128 << 102) / 10; WIDTH],
    ));
    (v2, run)
}

fn drive(index: usize) -> Vec<i64> {
    let mut v = vec![0; WIDTH];
    v[..32].fill(Q);
    v[1] = Q / 2;
    v[4] = 0;
    v[31] = 8 * Q;
    v[32] = -8 * Q;
    if index != 0 {
        v[100..104].copy_from_slice(&[Q, -Q, 1, -1]);
    }
    v
}

fn tick(sequence: u64, time: u64, index: usize) -> CellKernelTickV1 {
    let v = drive(index);
    CellKernelTickV1 {
        scope_digest: d("same-scope"),
        objective_digest: d("same-objective"),
        body_digest: d("same-body"),
        ndu_digest: d("same-ndu"),
        input_digest: Digest32::of_bytes(&time.to_be_bytes()),
        sequence,
        monotonic_micros: time,
        drive_q24: v.clone(),
        prediction_q24: v,
    }
}

#[test]
fn same_inputs_independent_checkpoints() {
    let (v2, run) = kernels();
    assert_ne!(checked(v2.digest()), checked(run.digest()));
    let init = tick(1, 10, 0);
    let (a, sa) = checked(v2.step(&init, None));
    let (b, sb) = checked(run.step(&init, None));
    assert_eq!(sa, sb);
    assert_eq!(a.bounded_encoded_bytes(), V2_BYTES);
    assert_eq!(b.bounded_encoded_bytes(), RUN_BYTES);
    assert_ne!(a.digest(), b.digest());
    let cut = tick(2, 20, 1);
    let (av, _) = checked(v2.step(&cut, Some(&a)));
    let (bv, _) = checked(run.step(&cut, Some(&b)));
    let cold = checked(run.restore(bv.encoded(), bv.digest()));
    assert_eq!(cold, bv);
    let last = tick(3, 30, 2);
    let (av, av_signal) = checked(v2.step(&last, Some(&av)));
    let (bv, bv_signal) = checked(run.step(&last, Some(&cold)));
    let one = tick(2, 30, 2);
    let (direct_v2, _) = checked(v2.step(&one, Some(&a)));
    let (direct_run, direct_signal) = checked(run.step(&one, Some(&b)));
    assert_eq!(direct_v2.trace_q61()[100], 1_537_228_672_809_129_301_i128);
    assert_eq!(av.trace_q61()[100], 1_729_382_256_910_270_464_i128);
    assert_eq!(direct_v2.trace_q24().nth(100), Some(11_184_810));
    assert_eq!(&av_signal.activation_q24[100..104], &[12_582_912, -12_582_912, 0, 0]);
    assert_eq!(&bv_signal.activation_q24[100..104], &[14_506_667, -14_506_667, 1, -1]);
    assert_eq!(checked(run.scaled(&bv)), checked(run.scaled(&direct_run)));
    assert_eq!(bv_signal, direct_signal);
    assert_ne!(bv.digest(), direct_run.digest());
    assert_ne!(av.digest(), bv.digest());
}

struct Encoder(Cell<usize>);

impl<K: CellKernelV1> CellInputEncoderV1<K> for Encoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, K>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0.set(self.0.get() + 1);
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: vec![Q, if request.checkpoint.is_none() { 0 } else { Q }],
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}

struct Model(usize);

impl NeuronInferenceControlPort for Model {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        assert_eq!(request.weights_digest, d("weights"));
        assert_eq!(request.expected_output_width, WIDTH);
        assert_eq!(request.feature_vector_q24, vec![Q, if self.0 == 0 { 0 } else { Q }]);
        let signal = drive(if request.feature_vector_q24[1] == Q { 1 } else { 0 });
        self.0 += 1;
        build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: d("manifest"),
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
                prediction_q24: signal.clone(),
                drive_q24: signal,
                queue_age_micros: 3,
                latency_micros: 20,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)
    }
}

fn history<K: CellKernelV1>(
    native: K,
    config: Digest32,
    schema: &'static str,
    bytes: usize,
    inspect: impl Fn(&K, &K::Checkpoint, usize),
) -> (Digest32, Vec<Digest32>) {
    let base = definition();
    let mut runtime = base.runtime;
    runtime.native_config_digest = config;
    runtime.state_width = WIDTH;
    assert_eq!(runtime.resource_envelope.checkpoint_bytes, 8192);
    let spec = CellDefinitionV1 {
        cell_id: base.cell_id,
        bundle_digest: d("paired-synthetic"),
        state_schema_digest: d(schema),
        runtime,
        native,
        candidates: base.candidates,
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    };
    let dir = std::env::temp_dir().join(format!("pair-{schema}-{}", std::process::id()));
    checked(fs::create_dir(&dir));
    let file = |name: &str| {
        checked(OpenOptions::new().read(true).write(true)
            .create(true).truncate(false).open(dir.join(name)))
    };
    let open = || {
        let witness = checked(FileAnchorWitnessStore::open(
            file("witness"),
            JournalScope {
                scope_digest: d(schema),
                objective_digest: d("typed-objective"),
            },
            checked(Generation::new(1)),
            64,
        ));
        checked(CellOwnerJournalV1::open(
            file("journal"),
            witness,
            vec![CellJournalPartitionV1 {
                scope: scope("run1"),
                definition: spec.clone(),
                source_frontier: d("frontier"),
                writer_epoch: 1,
            }],
            64,
        ))
    };
    let encoder = Encoder(Cell::new(0));
    let mut model = Model(0);
    let mut journal = open();
    let mut records = Vec::new();
    let mut queries = Vec::new();
    for (i, op) in ["first", "second", "third"].into_iter().enumerate() {
        let now = 10 * (i as u64 + 1);
        let mut frame = input("run1");
        frame.operation_id = id(op);
        frame.monotonic_micros = now;
        let prepared = checked(prepare_cell_step(&spec, &journal, &encoder, frame, now));
        let inferred = checked(infer_cell(prepared, &mut journal, &mut model, now + 1));
        let proposal = checked(decide_cell(inferred, now + 2));
        let receipt = checked(commit_cell_step(&mut journal, proposal, now + 3));
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(receipt.cost.checkpoint_bytes, bytes as u64);
        assert_eq!(receipt.representation.drive_q24, drive(i));
        let observed = checked(journal.witnessed_checkpoint(
            &receipt.scope, &receipt.operation_id, receipt.semantic_request_digest,
        ));
        assert_eq!(observed.receipt, receipt);
        queries.push(CellHistoricalCheckpointQueryV1 {
            commit_frame_anchor: observed.shared_frame_anchor,
            scope: receipt.scope.clone(),
            operation_id: receipt.operation_id.clone(),
            semantic_request_digest: receipt.semantic_request_digest,
        });
        records.push(observed);
        if i == 1 {
            drop(journal);
            journal = open();
        }
    }
    drop(journal);
    let mut journal = open();
    let images = || [checked(fs::read(dir.join("journal"))), checked(fs::read(dir.join("witness")))];
    let before = images();
    let current = checked(journal.snapshot(&scope("run1")));
    // Read two older commits out of order. The most recent commit is a
    // nonempty suffix and must be replayed up to the shared witness.
    let restored = checked(journal.witnessed_history(&[queries[1].clone(), queries[0].clone()]));
    assert_eq!(restored.checkpoints.len(), 2);
    assert_eq!(restored.observed_current_head, records[2].shared_frame_anchor);
    assert_eq!(restored.journal_header_digest, records[2].journal_header_digest);
    assert_eq!(current, records[2].partition_snapshot);
    for (item, i) in restored.checkpoints.iter().zip([1_usize, 0]) {
        assert_eq!(item.commit_frame_anchor, records[i].shared_frame_anchor);
        assert_eq!(item.receipt, records[i].receipt);
        assert_eq!(item.partition_snapshot, records[i].partition_snapshot);
        let state = checked(item.partition_snapshot.checkpoint.as_ref().ok_or("missing state"));
        assert_eq!(state.digest(), item.receipt.checkpoint_after);
        assert_eq!(state.sequence(), i as u64 + 1);
        inspect(&spec.native, state, i);
    }
    inspect(&spec.native, checked(current.checkpoint.as_ref().ok_or("current state")), 2);
    assert_eq!(checked(journal.snapshot(&scope("run1"))), current);
    assert_eq!(images(), before);
    assert_eq!((encoder.0.get(), model.0), (3, 3));
    let ids = records.iter().map(|r| r.receipt.checkpoint_after).collect();
    drop(journal);
    checked(fs::remove_file(dir.join("journal")));
    checked(fs::remove_file(dir.join("witness")));
    checked(fs::remove_dir(&dir));
    (restored.journal_header_digest, ids)
}

#[test]
fn typed_histories_after_reopen() {
    let (v2, run) = kernels();
    let left = history(v2.clone(), checked(v2.digest()), "paired-v2", V2_BYTES, |_, p, i| {
        assert_eq!(p.trace_q61()[100], [0_i128, 1_i128 << 60, 3_i128 << 59][i]);
        assert_eq!(p.trace_q24().nth(100), Some([0, 8_388_608, 12_582_912][i]));
    });
    let right = history(run.clone(), checked(run.digest()), "paired-run", RUN_BYTES, |k, p, i| {
        assert_eq!(checked(k.scaled(p))[100], [
            0_i128, 2_985_104_940_144_810_583_365, 4_083_263_677_363_395_280_969,
        ][i]);
        assert_eq!(checked(k.trace_q24(p))[100], [0, 10_605_223, 14_506_667][i]);
        assert_eq!(&checked(k.restore(p.encoded(), p.digest())), p);
    });
    assert_ne!(left.0, right.0);
    assert_eq!(left.1.len(), 3);
    assert_eq!(right.1.len(), 3);
    assert!(left.1.iter().zip(&right.1).all(|(a,b)| a != b));
}
