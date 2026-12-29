//! Test-only external consumer of the production hepta-neuron rlib.
//! Fixed local advisory policy, synthetic calibration, logical times and cost inputs.
//! The model, Q61 state, inference receipts and journal/witness I/O use native APIs.
//! No authority, settlement, production dispatch or external effects.

use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, build_neuron_feature_receipt_v1,
};
use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, Digest32, Generation, StableId};
use std::fs::{self, File, OpenOptions};
use std::path::Path;

const MODEL: &[u8] = include_bytes!("../fixtures/hcsn-pen-phase-v1.bin");
const ROWS: &[u8] = include_bytes!("../fixtures/hcsn-pen-phase-v1-rows.bin");
const MODEL_PIN: &str = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74";
const ROWS_PIN: &str = "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10";
const Q: i64 = 1 << 24;
const W: usize = 11;
const SCALE: i64 = 1 << 20;
type Config = TemporalTraceConfigV2;
type Owner = CellOwnerJournalV1<FileAnchorWitnessStore, Config>;

fn ok<T, E: std::fmt::Debug>(r: Result<T, E>) -> T {
    r.expect("positive development fixture")
}
fn tag(s: &str) -> Digest32 { Digest32::of_bytes(s.as_bytes()) }
fn id(s: &str) -> StableId { ok(StableId::new(s)) }
fn hex(d: Digest32) -> String {
    d.as_array().iter().map(|x| format!("{x:02x}")).collect::<Vec<_>>().join("")
}
fn scope() -> CellScopeV1 {
    CellScopeV1 {
        cell_id: id("pen-cell"), agent_id: id("local-agent"), run_id: id("pen-run"),
        principal_digest: tag("development-only"),
    }
}
fn op(i: usize) -> StableId { id(&format!("pen-op-{i}")) }
fn definition() -> CellDefinitionV1<Config> {
    let generation = ok(Generation::new(1));
    let native = Config {
        generation, model_digest: tag("pen-class-signed-plus-quarter-memory-v1"),
        normalization_digest: Digest32::of_bytes(&MODEL[8..24]),
        time_constant_micros: 37, width: W,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("pen-v2-dev"), generation, model_id: id("hcsnpd01"),
        model_manifest_digest: tag("hcsnpd01-local-scalar-24"),
        tokenizer_digest: tag("eight-xy-pairs"),
        preprocessor_digest: tag("exact-u8-times-2pow20"),
        quantization_digest: tag("scalar-f32-to-signed-class-q24"),
        runtime_digest: tag("native-hcsn-pen-phase"),
        device_digest: tag("local-fixture-cpu"),
        weights_digest: ok(MODEL_PIN.parse()),
        encoder_digest: tag("sixteen-plus-eleven-v1"),
        head_digest: native.model_digest,
        normalization_digest: native.normalization_digest,
        native_config_digest: ok(native.digest()),
        input_feature_dimension: 16 + W, state_width: W, modulator_dimension: 1,
        // This test profile has no calibration or resource qualification standing.
        calibration: NeuronCalibrationProfileV1 {
            generation, calibration_artifact_digest: tag("test-calibration-only"),
            ood_artifact_digest: tag("test-ood-only"),
            valid_from_sequence: 1, expires_after_sequence: 32,
            zero_confidence_error_q24: 16 * Q, maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000, maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000, maximum_active_ppm: 300_000,
            maximum_projection_count: 8, measured_ece_ppm: 1000, maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 1000, maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1000, p99_latency_micros: 2000,
            transient_allocation_bytes: 16384, checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    CellDefinitionV1 {
        cell_id: scope().cell_id, bundle_digest: tag("pen-q61-research-v1"),
        state_schema_digest: tag("upstream-temporal-trace-v2"),
        native, runtime, max_input_bytes: 16, max_queue_age_micros: 1000, max_resident_bytes: 16384,
        candidates: (0..W).map(|i| CellCandidateV1 {
            candidate_id: id(&format!("readout-{i}")), activation_index: i,
            kind: if i==10 { CellCandidateKindV1::Abstain } else { CellCandidateKindV1::Action },
        }).collect(),
    }
}
fn open(root: &Path, cfg: &CellDefinitionV1<Config>, create: bool) -> Owner {
    fn file(dir: &Path, name: &str, create: bool) -> File {
        ok(OpenOptions::new().read(true).write(true).create_new(create).open(dir.join(name)))
    }
    let witness = ok(FileAnchorWitnessStore::open(
        file(root, "witness", create),
        JournalScope { scope_digest: tag("pen-owner-log"), objective_digest: tag("witness-objective") },
        cfg.runtime.generation, 64,
    ));
    ok(CellOwnerJournalV1::open(
        file(root, "journal", create), witness,
        vec![CellJournalPartitionV1 {
            scope:scope(), definition:cfg.clone(), source_frontier:tag("pen-input"), writer_epoch:1,
        }], 64,
    ))
}
fn row(i: usize) -> &'static [u8] { &ROWS[12 + i*61..12 + (i+1)*61] }

struct Encoder;
impl CellInputEncoderV1<Config> for Encoder {
    fn encode(&self, request: &CellEncodingRequestV1<'_,Config>)
        -> Result<CellEncodedInputV1, CellExecutionError> {
        if request.observation.len()!=16 || request.observation.iter().any(|x| *x>100) {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut features: Vec<i64> = request.observation.iter().map(|x| i64::from(*x)*SCALE).collect();
        if let Some(state)=request.checkpoint {
            features.extend(state.trace_q24());
        } else {
            features.resize(16+W,0);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest:request.encoder_digest, feature_vector_q24:features,
            consumed_bytes:16, truncated_bytes:0,
        })
    }
}

struct Controller<'a> {
    runtime: &'a NeuronRuntimeConfigV1,
    model: HcsnPenPhaseV1,
    offset: usize,
    calls: usize,
    class: usize,
    input_pin: Digest32,
    logits_pin: Digest32,
    spikes: u16,
}
impl NeuronInferenceControlPort for Controller<'_> {
    fn execute_feature(&mut self, request: &NeuronFeatureRequestV1)
        -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let runtime = self.runtime;
        assert_eq!(request.weights_digest,runtime.weights_digest);
        assert_eq!(request.encoder_digest,runtime.encoder_digest);
        assert_eq!(request.head_digest,runtime.head_digest);
        assert_eq!(request.model_id,runtime.model_id);
        assert_eq!(request.generation,runtime.generation);
        assert_eq!(request.expected_output_width, W);
        let features=&request.feature_vector_q24;
        assert_eq!(features.len(),16+W);
        let mut trace=[0u8;16];
        for (coord,&x) in trace.iter_mut().zip(features.iter()) {
            assert_eq!(x % SCALE,0);
            *coord=ok(u8::try_from(x/SCALE));
        }
        // Predict strictly from the live request. References are only compared afterwards.
        let pred=self.model.predict(&trace).map_err(|_|NeuronModelError::Rejected)?;
        self.input_pin=Digest32::of_bytes(&trace);
        self.class=usize::from(pred.class());
        self.spikes=pred.spike_count;
        let logits=pred.logits.iter().flat_map(|v|v.to_le_bytes()).collect::<Vec<_>>();
        self.logits_pin=Digest32::of_bytes(&logits);
        let frozen=row(self.offset+self.calls);
        assert_eq!(trace.as_slice(), &frozen[2..18]);
        assert_eq!(self.spikes,u16::from_le_bytes([frozen[19],frozen[20]]));
        assert_eq!(logits.as_slice(),&frozen[21..61]);
        assert_eq!(pred.logits[self.class], pred.logits[usize::from(frozen[18])]);
        self.calls+=1;
        // The upstream scalar prediction is independent per row. The feedback
        // head uses the prior Q24 projection. Candidate 10 is reserved for abstention.
        let prior=&features[16..];
        let mut drive: Vec<_>=(0..10).map(|k| {
            let sign=if k==self.class {1} else {-1};
            sign*(Q/2)+prior[k]/4
        }).collect();
        drive.push(Q/8);
        build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id:request.model_id.clone(), model_manifest_digest:runtime.model_manifest_digest,
                weights_digest:request.weights_digest, tokenizer_digest:runtime.tokenizer_digest,
                preprocessor_digest:runtime.preprocessor_digest,
                quantization_digest:runtime.quantization_digest, runtime_digest:runtime.runtime_digest,
                device_digest:runtime.device_digest,
            },
            NeuronFeatureObservationV1 {
                encoder_digest:request.encoder_digest, head_digest:request.head_digest,
                drive_q24:drive, prediction_q24:prior.to_vec(),
                // Deterministic test resource fields only. No physical timing claims.
                queue_age_micros:3, latency_micros:20,
                observed_memory_bytes:10664, transient_allocation_bytes:4096,
                status:NeuronFeatureTerminalStatusV1::Succeeded,
            },
        ).map_err(|_|NeuronModelError::Rejected)
    }
}

fn files(root: &Path) -> [Vec<u8>;2] {
    [ok(fs::read(root.join("journal"))),ok(fs::read(root.join("witness")))]
}
fn get(owner:&Owner, root:&Path, i:usize)->CellDecisionReceiptV1 {
    let pin=ok(fs::read(root.join(format!("request-{i}"))));
    let expected=Digest32::from_array(ok(pin.try_into()));
    let receipt=ok(owner.lookup(&scope(),&op(i),expected)).expect("committed operation");
    assert_eq!(receipt.semantic_request_digest,expected);
    assert_eq!(receipt.operation_id,op(i));
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    receipt
}
fn current(owner:&Owner, receipt:&CellDecisionReceiptV1)
    ->(CellHistoricalCheckpointQueryV1,CellHistoricalCheckpointV1<Config>) {
    let retained=ok(owner.witnessed_checkpoint(&scope(),&receipt.operation_id,receipt.semantic_request_digest));
    assert_eq!(&retained.receipt,receipt);
    assert_eq!(retained.partition_snapshot,ok(owner.snapshot(&scope())));
    let cp=retained.partition_snapshot.checkpoint.as_ref().expect("checkpoint");
    assert_eq!(cp.digest(),receipt.checkpoint_after);
    (
        CellHistoricalCheckpointQueryV1 {
            commit_frame_anchor:retained.shared_frame_anchor, scope:scope(),
            operation_id:receipt.operation_id.clone(), semantic_request_digest:receipt.semantic_request_digest,
        },
        CellHistoricalCheckpointV1 {
            commit_frame_anchor:retained.shared_frame_anchor,
            partition_snapshot:retained.partition_snapshot, receipt:retained.receipt,
        }
    )
}
fn run(dir:&str, begin:usize, end:usize) {
    assert_eq!(ROWS.len(),12+8*61);
    let reference:Digest32=ok(ROWS_PIN.parse());
    assert_eq!(Digest32::of_bytes(ROWS),reference);
    let root=Path::new(dir);
    if begin==0 { ok(fs::create_dir(root)); }
    let cfg=definition();
    let prior_files=(begin>0).then(||files(root));
    let mut owner=open(root,&cfg,begin==0);
    let mut queries=Vec::new();
    let mut checkpoints=Vec::new();
    if let Some(before)=prior_files {
        assert_eq!(files(root),before);
        for i in 0..begin {
            let receipt=get(&owner,root,i);
            if i+1==begin {
                let (q,s)=current(&owner,&receipt);
                queries.push(q);
                checkpoints.push(s);
            }
        }
        assert_eq!(files(root),before);
    }
    let mut calls=0;
    if begin<end {
        let mut control=Controller {
            runtime:&cfg.runtime, model:ok(HcsnPenPhaseV1::load(MODEL,cfg.runtime.weights_digest)),
            offset:begin, calls:0, class:0,input_pin:Digest32::ZERO,logits_pin:Digest32::ZERO,spikes:0,
        };
        for i in begin..end {
            let snapshot=ok(owner.snapshot(&scope()));
            let prior:Vec<i64>=snapshot.checkpoint.as_ref()
                .map_or_else(||vec![0;W],|s|s.trace_q24().collect());
            let t=1+1000*(i as u64);
            let task=CellStepInputV1 {
                operation_id:op(i), scope:scope(), source_frontier:tag("pen-input"),
                objective_digest:tag("pen-decision"),ndu_snapshot_digest:tag("test-frozen-ndu"),
                monotonic_micros:t,deadline_micros:t+90,observation:row(i)[2..18].to_vec(),
                candidates:cfg.candidates.iter().map(|c|CellCandidateMaskV1 {
                    candidate_id:c.candidate_id.clone(),allowed:true,
                }).collect(),
            };
            let prepared=ok(prepare_cell_step(&cfg,&owner,&Encoder,task,t));
            let inferred=ok(infer_cell(prepared,&mut owner,&mut control,t+1));
            let proposal=ok(decide_cell(inferred,t+24));
            let receipt=ok(commit_cell_step(&mut owner,proposal,t+25));
            assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
            assert!(!receipt.deadline_exceeded);
            assert_eq!(receipt.selected_candidate,cfg.candidates[control.class].candidate_id);
            assert_eq!(receipt.representation.prediction_q24,prior);
            assert_eq!(receipt.cost.consumed_input_bytes,16);
            assert_eq!(receipt.cost.truncated_input_bytes,0);
            assert_eq!(receipt.cost.checkpoint_bytes,424);
            assert!(ok(owner.pending_inference(&scope())).is_none());
            ok(fs::write(root.join(format!("request-{i}")),receipt.semantic_request_digest.as_array()));
            assert_eq!(get(&owner,root,i),receipt);
            let (q,s)=current(&owner,&receipt);
            let cp=s.partition_snapshot.checkpoint.as_ref().expect("state");
            assert_eq!(cp.sequence(),i as u64+1);
            assert_eq!(cp.monotonic_micros(),t);
            let x=cp.trace_q61();
            println!("STEP {} {} {} {} {} {} {} {} {} {} {} {} {:?} {:?} {:?}",
                i, control.class, control.spikes,hex(control.input_pin),hex(control.logits_pin),
                hex(receipt.semantic_request_digest),hex(receipt.operation_digest),hex(receipt.model_output_digest),
                hex(receipt.checkpoint_before),hex(receipt.checkpoint_after),receipt.confidence_ppm,receipt.ood_ppm,
                prior,receipt.representation.drive_q24,x);
            queries.push(q);
            checkpoints.push(s);
        }
        calls=control.calls;
        assert_eq!(calls,end-begin);
    }
    // Even the read-only phase reopens the native journal with its witness.
    let before=files(root);
    let saved=ok(owner.snapshot(&scope()));
    queries.reverse();
    checkpoints.reverse();
    let restored=ok(owner.witnessed_history(&queries));
    assert_eq!(restored.checkpoints,checkpoints);
    assert_eq!(ok(owner.snapshot(&scope())),saved);
    assert_eq!(files(root),before);
    drop(owner);
    assert_eq!(files(root),before);
    println!("END {} {} {} {} {} {} {} {} {}",
        begin,end,calls,queries.len(),before[0].len(),before[1].len(),
        hex(Digest32::of_bytes(&before[0])),hex(Digest32::of_bytes(&before[1])),
        hex(saved.checkpoint.expect("final state").digest()));
}

#[test]
fn uninterrupted() { run("pen399-full",0,8); }
#[test]
fn prefix() { run("pen399-split",0,3); }
#[test]
fn resume() { run("pen399-split",3,8); }
#[test]
fn read_only() { run("pen399-split",8,8); }
