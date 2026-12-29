//! Replay actual 32-feature owner records through typed CJ03 partition owners.
//! This module does not execute the network. Every dispatch is a checked read of evidence.
use super::*;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use serde_json::{json, Value};

type Host = CellOwnerJournalV1<FileAnchorWitnessStore, Bound>;
type Partition = CellJournalPartitionV1<Bound>;
const LIMIT: usize = 1024;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Record {
    index: u64,
    input_q24: Vec<i64>,
    scores_q24: Vec<i64>,
    prediction_q24: Vec<i64>,
    latency_micros: u64,
    observed_memory_bytes: u64,
    process_peak_bytes: u64,
    before: String,
    after: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Epoch {
    generation: u64,
    model_id: String,
    manifest_sha256: String,
    encoder_sha256: String,
    start_state: String,
    weights_sha256: String,
    seven_heads_sha256: String,
    runtime_sha256: String,
    patch_sha256: Option<String>,
    carry_forecast: bool,
    steps: Vec<Record>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Evidence {
    size: String,
    generations: Vec<Epoch>,
}

fn digest(hex: &str) -> Digest32 {
    assert!(hex.is_ascii() && hex.len() == 64);
    let raw = std::array::from_fn(|i| checked(u8::from_str_radix(&hex[2*i..2*i+2],16)));
    assert_ne!(raw, [0;32]);
    Digest32::from_array(raw)
}

fn version(k: u64) -> Generation {
    checked(Generation::new(k))
}

fn partition(i: usize, age: &Epoch, prior: Digest32) -> Partition {
    let mut scope = scope_of(i);
    let version = version(age.generation);
    scope.run_id = id(&format!("offline-gen-{}",age.generation));
    let mut def = if temporal(i) {
        temporal_definition().into_mixed()
    } else {
        definition().into_mixed()
    };
    def.cell_id = scope.cell_id.clone();
    def.max_input_bytes = 256;
    def.max_resident_bytes = 8 << 30;
    def.state_schema_digest = if temporal(i) {d("temporal8")} else {d("sparse8")};
    let weights = digest(&age.weights_sha256);
    let head = digest(&age.seven_heads_sha256);
    let patch = age.patch_sha256.as_deref().map_or(Digest32::ZERO,digest);
    let manifest = digest(&age.manifest_sha256);
    let lineage = Digest32::of_parts(&[b"typed.cell.offline.source",prior.as_array(),patch.as_array(),
                                        &[u8::from(age.carry_forecast)]]);
    let cfg = &mut def.runtime;
    cfg.config_id = id("neuron.config.1");
    cfg.model_id = id(&age.model_id);
    cfg.normalization_digest = d("normalization");
    cfg.model_manifest_digest = manifest;
    cfg.encoder_digest = digest(&age.encoder_sha256);
    cfg.weights_digest = weights;
    cfg.head_digest = head;
    cfg.generation = version;
    cfg.tokenizer_digest = d("panel.32.no-tokenizer");
    cfg.preprocessor_digest = d("panel.input.v1.Q24");
    cfg.quantization_digest = d("q24.rne.head.trunc");
    cfg.runtime_digest = digest(&age.runtime_sha256);
    cfg.device_digest = d("archive.linux.cpu.numpy");
    cfg.input_feature_dimension = 32;
    cfg.state_width = 8;
    cfg.modulator_dimension = 4;
    cfg.native_config_digest = match &mut def.native {
        CellMixedKernelV1::Sparse(k) => {
            k.width = 8;
            k.generation = version;
            k.normalization_digest = cfg.normalization_digest;
            k.model_digest = head;
            checked(k.digest())
        }
        CellMixedKernelV1::Temporal(k) => {
            k.width = 8;
            k.generation = version;
            k.normalization_digest = cfg.normalization_digest;
            k.model_digest = head;
            checked(k.digest())
        }
    };
    cfg.resource_envelope = NeuronResourceEnvelopeV1 {
        p95_latency_micros:30_000_000, p99_latency_micros:180_000_000,
        transient_allocation_bytes:8 << 30, checkpoint_bytes:1 << 20,
        write_amplification_ppm:4_000_000,
    };
    let cal = &mut cfg.calibration;
    cal.generation = version;
    cal.calibration_artifact_digest = d("no-calibration.must-abstain");
    cal.ood_artifact_digest = d("no-ood-data.must-abstain");
    cal.valid_from_sequence = 10_000;
    cal.expires_after_sequence = 10_000;
    cal.measured_ece_ppm = 1_000_000;
    cal.maximum_ece_ppm = 1_000_000;
    cal.measured_false_acceptance_ppm = 1_000_000;
    cal.maximum_false_acceptance_ppm = 1_000_000;
    def.bundle_digest = Digest32::of_parts(&[
        b"verified-cj03-frame-set",scope.digest().as_array(),cfg.native_config_digest.as_array(),
        manifest.as_array(),lineage.as_array(),head.as_array(),weights.as_array(),
    ]);
    let (mut description,profile)=super::super::super::roles::describe(&def,SLOTS[i].1);
    description.scope_digest=scope.digest();
    description.lineage_digest=lineage;
    Partition {
        definition:checked(def.bind_role(SLOTS[i].0,&scope,description,profile)),
        scope,source_frontier:lineage,writer_epoch:age.generation,
    }
}

struct Bytes32;

impl CellInputEncoderV1<CellMixedKernelV1> for Bytes32 {
    fn encode(&self,r:&CellEncodingRequestV1<'_,CellMixedKernelV1>)
    -> Result<CellEncodedInputV1,CellExecutionError> {
        if r.observation.len()!=256 {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let feature_vector_q24=r.observation.chunks_exact(8)
            .map(|chunk|i64::from_le_bytes(checked(chunk.try_into()))).collect();
        Ok(CellEncodedInputV1 {
            encoder_digest:r.encoder_digest,feature_vector_q24,
            consumed_bytes:256,truncated_bytes:0,
        })
    }
}

struct Archived<'a> {
    cfg:&'a NeuronRuntimeConfigV1,
    rec:&'a Record,
    calls:usize,
}

impl NeuronInferenceControlPort for Archived<'_> {
    fn execute_feature(&mut self,req:&NeuronFeatureRequestV1)
    -> Result<NeuronFeatureReceiptV1,NeuronModelError> {
        let c=self.cfg;
        let r=self.rec;
        if self.calls!=0 || req.generation!=c.generation || req.model_id!=c.model_id
            || req.weights_digest!=c.weights_digest || req.head_digest!=c.head_digest
            || req.encoder_digest!=c.encoder_digest || req.expected_output_width!=8
            || req.feature_vector_q24!=r.input_q24
        {
            return Err(NeuronModelError::Rejected);
        }
        self.calls+=1;
        let tuple=NeuronModelRuntimeTupleV1 {
            model_id:c.model_id.clone(),model_manifest_digest:c.model_manifest_digest,
            weights_digest:c.weights_digest,tokenizer_digest:c.tokenizer_digest,
            preprocessor_digest:c.preprocessor_digest,quantization_digest:c.quantization_digest,
            runtime_digest:c.runtime_digest,device_digest:c.device_digest,
        };
        let obs=NeuronFeatureObservationV1 {
            encoder_digest:c.encoder_digest,head_digest:c.head_digest,
            drive_q24:r.scores_q24[..8].to_vec(), prediction_q24:r.prediction_q24.clone(),
            queue_age_micros:0, latency_micros:r.latency_micros,
            observed_memory_bytes:r.observed_memory_bytes,
            // As in the original owner_tick adapter this field transports
            // observed process VmHWM. No per-step allocation is inferred.
            transient_allocation_bytes:r.process_peak_bytes,
            status:NeuronFeatureTerminalStatusV1::Succeeded,
        };
        build_neuron_feature_receipt_v1(req,tuple,obs).map_err(|_|NeuronModelError::Rejected)
    }
}

fn step_input(p:&Partition,record:&Record) -> CellStepInputV1 {
    let mut e=input("run1");
    e.scope=p.scope.clone();
    e.source_frontier=p.source_frontier;
    e.operation_id=id(&format!("step-{}",record.index));
    e.observation=record.input_q24.iter().flat_map(|x|x.to_le_bytes()).collect();
    e.candidates=p.definition.candidates.iter().map(|x|CellCandidateMaskV1 {
        candidate_id:x.candidate_id.clone(),allowed:true,
    }).collect();
    e.monotonic_micros=record.index*1000;
    e.deadline_micros=e.monotonic_micros+180_000_000;
    e
}

fn witness(f:&Fixture) -> FileAnchorWitnessStore {
    checked(FileAnchorWitnessStore::open(
        f.file("witness"),JournalScope {
            scope_digest:d("typed-owner-records"),objective_digest:d("objective"),
        },version(1),LIMIT,
    ))
}

fn owner(f:&Fixture,table:Table) -> Result<Host, CellExecutionError> {
    Host::open(f.file("typed"),witness(f),table,LIMIT)
}

fn consume(p:&Partition,j:&mut Host,r:&Record,replay:bool) -> CellDecisionReceiptV1 {
    let mut adapter=Archived {cfg:&p.definition.runtime,rec:r,calls:0};
    let e=step_input(p,r);
    let now=e.monotonic_micros;
    let c=&p.definition.runtime;
    let receipt=match checked(enter_cell_step(&p.definition,j,&CellRoleEncoderV1(&Bytes32),e.clone(),now)) {
        CellStepEntryV1::Replayed(prior) => *prior,
        CellStepEntryV1::Ready(query) => {
            let result=checked(infer_cell(*query,j,&mut adapter,now+1));
            let proposed=checked(decide_cell(result,now+2));
            checked(commit_cell_step(j,proposed,now+3))
        }
    };
    assert_eq!(adapter.calls,usize::from(!replay));
    assert_eq!(receipt.representation.drive_q24.as_slice(),&r.scores_q24[..8]);
    assert_eq!(receipt.representation.prediction_q24,r.prediction_q24);
    assert_eq!(receipt.cost.model_latency_micros,r.latency_micros);
    assert_eq!(receipt.cost.resident_bytes,r.observed_memory_bytes);
    assert_eq!(receipt.cost.transient_allocation_bytes,r.process_peak_bytes);
    assert_eq!(receipt.cost.consumed_input_bytes,256);
    assert_eq!(receipt.selected_candidate,id("abstain"));
    assert_eq!((receipt.confidence_ppm,receipt.ood_ppm),(0,1_000_000));
    assert!(!receipt.deadline_exceeded && !receipt.authority.grants_any());
    let mut changed=e;
    changed.observation[0]^=1;
    assert!(enter_cell_step(&p.definition,j,&CellRoleEncoderV1(&Bytes32),changed,now).is_err());
    assert_eq!(p.definition.native.role().generation,c.generation);
    receipt
}

fn frame_hash(root:&Fixture)->Digest32 {
    let data=checked(std::fs::read(root.0.join("typed")));
    assert_eq!(&data[..8],b"HPTACJ03");
    let anchors=checked(std::fs::read(root.0.join("witness")));
    Digest32::of_parts(&[b"disk-cj03",Digest32::of_bytes(&data).as_array(),
                         Digest32::of_bytes(&anchors).as_array()])
}

fn exercise(e:&Evidence)->Value {
    assert_eq!(e.generations.len(),2);
    let mut previous=[0i64;8];
    let mut parent=Digest32::ZERO;
    let mut physical_state=digest(&e.generations[0].start_state);
    let mut preceding:Option<(Fixture,Table)>=None;
    let mut info=vec![];
    for (k,age) in e.generations.iter().enumerate() {
        assert_eq!(age.generation,(k+1) as u64);
        assert_eq!(age.carry_forecast,k!=0);
        assert_eq!(age.patch_sha256.is_some(),k!=0);
        assert_eq!(age.steps.len(),2);
        assert_eq!(digest(&age.start_state),physical_state);
        let table:Table=(0..7).map(|i|partition(i,age,parent)).collect();
        let r=&table[0].definition.runtime;
        let expected=digest(&age.manifest_sha256);
        assert_eq!(r.model_manifest_digest,expected);
        assert_eq!(r.weights_digest,digest(&age.weights_sha256));
        assert_eq!(r.head_digest,digest(&age.seven_heads_sha256));
        let lab=Fixture::new();
        let mut h=checked(owner(&lab,table.clone()));
        let mut all=vec![];
        let mut state=[Digest32::ZERO;7];
        for (step,rec) in age.steps.iter().enumerate() {
            assert_eq!(rec.index,(step+1) as u64);
            assert_eq!(physical_state,digest(&rec.before));
            physical_state=digest(&rec.after);
            assert_eq!(rec.input_q24.len(),32);
            assert_eq!(rec.scores_q24.len(),28);
            assert_eq!(rec.prediction_q24.as_slice(),previous.as_slice());
            for (i,p) in table.iter().enumerate() {
                let cfg=&p.definition.runtime;
                assert_eq!(cfg.weights_digest,r.weights_digest);
                assert_eq!(cfg.head_digest,r.head_digest);
                let mut changed=p.definition.clone();
                changed.runtime.weights_digest=d("substitute");
                assert!(enter_cell_step(&changed,&h,&CellRoleEncoderV1(&Bytes32),
                                        step_input(p,rec),rec.index*1000).is_err());
                changed=p.definition.clone();
                changed.runtime.head_digest=d("substitute");
                assert!(enter_cell_step(&changed,&h,&CellRoleEncoderV1(&Bytes32),
                                        step_input(p,rec),rec.index*1000).is_err());
                let observed=consume(p,&mut h,rec,false);
                assert_eq!(observed.checkpoint_before,state[i]);
                state[i]=observed.checkpoint_after;
                let view=checked(h.witnessed_checkpoint(
                    &p.scope,&observed.operation_id,observed.semantic_request_digest,
                ));
                assert_eq!(view.receipt,observed);
                let snap=view.partition_snapshot;
                assert_eq!(snap.revision,rec.index);
                assert_eq!(snap.writer_epoch,age.generation);
                assert!(snap.checkpoint.is_some());
                assert_eq!(matches!(snap.checkpoint,Some(CellMixedCheckpointV1::Temporal(_))),temporal(i));
                all.push(observed);
            }
            for j in 0..4 {
                previous[j]=2*rec.scores_q24[8+j]-Q;
                previous[j+4]=rec.scores_q24[j+4];
            }
            drop(h);
            h=checked(owner(&lab,table.clone()));
        }
        let anchor=frame_hash(&lab);
        let mut count=0;
        for rec in &age.steps {
            for p in &table {
                let entry=consume(p,&mut h,rec,true);
                assert_eq!(entry,all[count]);
                count+=1;
            }
        }
        drop(h);
        assert_eq!(count,14);
        assert_eq!(frame_hash(&lab),anchor);
        let inspect=checked(CellOwnerJournalReadbackV1::open(
            lab.file("typed"),witness(&lab),table.clone(),LIMIT,
        ));
        for row in &all {
            assert_eq!(checked(inspect.lookup(&row.scope,&row.operation_id,row.semantic_request_digest)),
                       Some(row.clone()));
        }
        drop(inspect);
        assert_eq!(frame_hash(&lab),anchor);
        if let Some((f,former))=&preceding {
            assert_ne!(former[0].definition.runtime.weights_digest,r.weights_digest);
            assert_ne!(former[0].definition.runtime.head_digest,r.head_digest);
            assert!(owner(&lab,former.clone()).is_err());
            assert!(owner(f,table.clone()).is_err());
            assert_eq!(frame_hash(f),parent);
            assert_eq!(frame_hash(&lab),anchor);
        }
        let raw:Vec<u8>=all.iter().flat_map(|x| x.model_output_digest.as_array().iter().copied()).collect();
        let receipt_hash=Digest32::of_bytes(&raw);
        let list:Vec<_>=state.iter().map(|x|x.to_string()).collect();
        info.push(json!({
            "generation":age.generation,"weights":r.weights_digest.to_string(),"heads":r.head_digest.to_string(),
            "manifest":r.model_manifest_digest.to_string(),"encoder":r.encoder_digest.to_string(),
            "runtime":r.runtime_digest.to_string(),"parent":parent.to_string(),"journal_witness":anchor.to_string(),
            "start":age.start_state,"end":physical_state.to_string(),
            "checkpoints":list,"model_outputs":receipt_hash.to_string(),"fresh":all.len(),"replayed":count,
            "readback":all.len(),"final_forecast":previous,"new_kernel_state":true,
            "cross_open_rejected":preceding.is_some(),"real_forwards_in_consumer":0,
        }));
        preceding=Some((lab,table));
        parent=anchor;
    }
    json!({"size":e.size,"generations":info})
}

#[test]
fn consume_actual_twogeneration_frames_through_typed_cell_journals() {
    // The caller only stages non-sensitive public numerical evidence in the
    // throwaway workspace. Never take a path from the evidence itself.
    let raw=checked(std::fs::read("../verified-hcsn-stream.json"));
    let rows:Vec<Evidence>=checked(serde_json::from_slice(&raw));
    assert!(!rows.is_empty() && rows.len()<=3);
    let result:Vec<_>=rows.iter().map(exercise).collect();
    let packed=json!({"input_bytes_sha256":Digest32::of_bytes(&raw).to_string(),"records":result});
    checked(std::fs::write("../consumed-frames.json",checked(serde_json::to_vec(&packed))));
}
